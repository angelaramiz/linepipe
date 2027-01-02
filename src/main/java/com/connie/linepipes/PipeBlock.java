package com.connie.linepipes;

import java.util.Map;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.Containers;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.SimpleMenuProvider;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelAccessor;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.network.NetworkHooks;
import net.minecraft.network.chat.Component;

/**
 * Pipe block. Each face connects to another pipe or physically reaches an
 * inventory. An inventory only takes part in the network through a connection
 * port item installed on that face ({@link PortItem}).
 */
public class PipeBlock extends BaseEntityBlock {
    public static final Map<Direction, BooleanProperty> CONNECTIONS = Map.of(
        Direction.NORTH, BlockStateProperties.NORTH,
        Direction.SOUTH, BlockStateProperties.SOUTH,
        Direction.WEST, BlockStateProperties.WEST,
        Direction.EAST, BlockStateProperties.EAST,
        Direction.UP, BlockStateProperties.UP,
        Direction.DOWN, BlockStateProperties.DOWN
    );

    /** Arrow drawn on each arm; it fixes whether the junction lets items in or out. */
    public static final Map<Direction, EnumProperty<FlowArrow>> ARROWS = Map.of(
        Direction.NORTH, EnumProperty.create("north_arrow", FlowArrow.class),
        Direction.SOUTH, EnumProperty.create("south_arrow", FlowArrow.class),
        Direction.WEST, EnumProperty.create("west_arrow", FlowArrow.class),
        Direction.EAST, EnumProperty.create("east_arrow", FlowArrow.class),
        Direction.UP, EnumProperty.create("up_arrow", FlowArrow.class),
        Direction.DOWN, EnumProperty.create("down_arrow", FlowArrow.class)
    );

    /** Etapa visual y funcional de oxidación del Cobre (0..3). */
    public static final EnumProperty<CopperOxidation> OXIDATION =
        EnumProperty.create("oxidation", CopperOxidation.class);
    /** Etapa visual y funcional de herrumbre del Hierro (0..2), solo en IronPipeBlock. */
    public static final EnumProperty<IronOxidation> RUST =
        EnumProperty.create("rust", IronOxidation.class);
    /** Etapa de desgaste abrasivo del Oro (0..2), solo en GoldPipeBlock/GoldLiquidPipeBlock. */
    public static final EnumProperty<GoldWear> GOLD_WEAR =
        EnumProperty.create("wear", GoldWear.class);
    /** Encerada con panal de abeja: la oxidación no avanza. */
    public static final BooleanProperty WAXED = BooleanProperty.create("waxed");

    private static final VoxelShape CORE = Block.box(5.45, 5.45, 5.45, 10.55, 10.55, 10.55);
    private static final VoxelShape ARM_NORTH = Block.box(5.45, 5.45, 0, 10.55, 10.55, 5.45);
    private static final VoxelShape ARM_SOUTH = Block.box(5.45, 5.45, 10.55, 10.55, 10.55, 16);
    private static final VoxelShape ARM_WEST = Block.box(0, 5.45, 5.45, 5.45, 10.55, 10.55);
    private static final VoxelShape ARM_EAST = Block.box(10.55, 5.45, 5.45, 16, 10.55, 10.55);
    private static final VoxelShape ARM_DOWN = Block.box(5.45, 0, 5.45, 10.55, 5.45, 10.55);
    private static final VoxelShape ARM_UP = Block.box(5.45, 10.55, 5.45, 10.55, 16, 10.55);
    /**
     * Formas precalculadas por grosor y mascara de 6 conexiones (64 por grosor).
     * Evita recombinar cajas en cada consulta de soporte/colision: el estado
     * tiene muchas combinaciones de flechas/oxidacion que no afectan la forma.
     */
    private static final VoxelShape[][] SHAPES =
        new VoxelShape[PipeThickness.values().length][64];

    static {
        for (PipeThickness value : PipeThickness.values()) {
            float low = value.low();
            float high = value.high();
            VoxelShape[] parts = new VoxelShape[7];
            parts[0] = value == PipeThickness.NORMAL
                ? CORE : Block.box(low, low, low, high, high, high);
            // indice = 1 + Direction.ordinal() (DOWN, UP, NORTH, SOUTH, WEST, EAST):
            // cada brazo debe coincidir con su direccion real (H7-F5).
            parts[1 + Direction.NORTH.ordinal()] = value == PipeThickness.NORMAL
                ? ARM_NORTH : Block.box(low, low, 0, high, high, low);
            parts[1 + Direction.SOUTH.ordinal()] = value == PipeThickness.NORMAL
                ? ARM_SOUTH : Block.box(low, low, high, high, high, 16);
            parts[1 + Direction.WEST.ordinal()] = value == PipeThickness.NORMAL
                ? ARM_WEST : Block.box(0, low, low, low, high, high);
            parts[1 + Direction.EAST.ordinal()] = value == PipeThickness.NORMAL
                ? ARM_EAST : Block.box(high, low, low, 16, high, high);
            parts[1 + Direction.DOWN.ordinal()] = value == PipeThickness.NORMAL
                ? ARM_DOWN : Block.box(low, 0, low, high, low, high);
            parts[1 + Direction.UP.ordinal()] = value == PipeThickness.NORMAL
                ? ARM_UP : Block.box(low, high, low, high, 16, high);
            for (int mask = 0; mask < 64; mask++) {
                VoxelShape shape = parts[0];
                for (int bit = 0; bit < 6; bit++) {
                    if ((mask & (1 << bit)) != 0) {
                        shape = Shapes.or(shape, parts[bit + 1]);
                    }
                }
                SHAPES[value.ordinal()][mask] = shape;
            }
        }
    }

    /** Material tier of this pipe; only pipes of the same tier connect. */
    private final PipeTier tier;
    /** Grosor exponencial de esta tubería (1x, 2x, 4x u 8x). */
    private final PipeThickness thickness;

    public PipeBlock(Properties properties) {
        this(properties, PipeTier.COPPER, PipeThickness.NORMAL);
    }

    public PipeBlock(Properties properties, PipeTier tier) {
        this(properties, tier, PipeThickness.NORMAL);
    }

    public PipeBlock(Properties properties, PipeTier tier, PipeThickness thickness) {
        super(properties);
        this.tier = tier == null ? PipeTier.COPPER : tier;
        this.thickness = thickness == null ? PipeThickness.NORMAL : thickness;
        BlockState state = this.stateDefinition.any();
        for (BooleanProperty property : CONNECTIONS.values()) {
            state = state.setValue(property, Boolean.FALSE);
        }
        for (EnumProperty<FlowArrow> property : ARROWS.values()) {
            state = state.setValue(property, FlowArrow.OUT);
        }
        if (state.hasProperty(OXIDATION)) {
            state = state.setValue(OXIDATION, CopperOxidation.NONE);
        }
        if (state.hasProperty(RUST)) {
            state = state.setValue(RUST, IronOxidation.NEW);
        }
        if (state.hasProperty(GOLD_WEAR)) {
            state = state.setValue(GOLD_WEAR, GoldWear.POLISHED);
        }
        if (state.hasProperty(WAXED)) {
            state = state.setValue(WAXED, Boolean.FALSE);
        }
        this.registerDefaultState(state);
    }

    public PipeTier tier() {
        return tier;
    }

    public PipeThickness thickness() {
        return thickness;
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        CONNECTIONS.values().forEach(builder::add);
        ARROWS.values().forEach(builder::add);
    }

    @Override
    public RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL;
    }

    @Override
    public boolean isSignalSource(BlockState state) {
        return true;
    }

    @Override
    public int getSignal(BlockState state, BlockGetter level, BlockPos pos, Direction direction) {
        return level.getBlockEntity(pos) instanceof PipeBlockEntity pipe ? pipe.gateRedstonePower() : 0;
    }

    @Override
    public int getDirectSignal(BlockState state, BlockGetter level, BlockPos pos, Direction direction) {
        return getSignal(state, level, pos, direction);
    }

    /**
     * New pipes are born pointing the way the line is being laid: the face
     * against the block that was clicked starts as IN when it touches a
     * same-tier pipe or an inventory (even if the inventory has no port yet, so
     * the arm stays hidden until the port is installed), and the opposite
     * face keeps the default OUT. When the clicked block does not qualify
     * (stone, air, another tier) every arrow stays OUT as before. Later
     * connection refreshes only touch CONNECTIONS, never the arrows.
     */
    @Nullable
    @Override
    public BlockState getStateForPlacement(BlockPlaceContext context) {
        BlockState state = computeConnections(context.getLevel(), context.getClickedPos(),
            defaultBlockState());
        Direction against = context.getClickedFace().getOpposite();
        if (state.getValue(CONNECTIONS.get(against))
            || hasInventoryAt(context.getLevel(), context.getClickedPos(), against)) {
            state = state.setValue(ARROWS.get(against), FlowArrow.IN);
        }
        return state;
    }

    @Override
    public VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        return shapeFor(state, level, pos);
    }

    @Override
    public VoxelShape getCollisionShape(BlockState state, BlockGetter level, BlockPos pos,
                                        CollisionContext context) {
        return shapeFor(state, level, pos);
    }

    /** Forma base (nucleo+brazos) union de las cajas visibles de puertos instalados (H7-F2). */
    private VoxelShape shapeFor(BlockState state, @Nullable BlockGetter level, @Nullable BlockPos pos) {
        int mask = 0;
        for (Direction direction : Direction.values()) {
            if (state.getValue(CONNECTIONS.get(direction))) {
                mask |= 1 << direction.ordinal();
            }
        }
        int ports = 0;
        int couplingMask = 0;
        int[] neighbors = new int[6];
        if (level != null && pos != null && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            ports = pipe.portMask();
            for (Direction direction : Direction.values()) {
                int coupling = PipeCouplings.activeItemTier(level, pos, direction);
                if (coupling > 0) {
                    couplingMask |= 1 << direction.ordinal();
                    PipeThickness neighbor = PipeCouplings.neighborItemThickness(level, pos, direction);
                    neighbors[direction.ordinal()] = neighbor == null ? thickness.ordinal() : neighbor.ordinal();
                }
            }
        }
        return PipePortShapes.withPorts(SHAPES[thickness.ordinal()][mask], thickness, mask, ports,
            couplingMask, neighbors, false);
    }

    @Nullable
    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new PipeBlockEntity(pos, state);
    }

    @Nullable
    @Override
    public <T extends BlockEntity> BlockEntityTicker<T> getTicker(Level level, BlockState state,
                                                                 BlockEntityType<T> type) {
        if (level.isClientSide) {
            return null;
        }
        return (tickLevel, pos, tickState, entity) -> {
            if (entity instanceof PipeBlockEntity pipe) {
                PipeBlockEntity.serverTick(tickLevel, pos, tickState, pipe);
            }
        };
    }

    @Override
    public void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState, boolean movedByPiston) {
        super.onPlace(state, level, pos, oldState, movedByPiston);
        if (!level.isClientSide) {
            LineNetwork.invalidate(level);
            level.setBlock(pos, computeConnections(level, pos, state), Block.UPDATE_ALL);
        }
    }

    @Override
    public void neighborChanged(BlockState state, Level level, BlockPos pos, Block block,
                                BlockPos fromPos, boolean isMoving) {
        super.neighborChanged(state, level, pos, block, fromPos, isMoving);
        if (level.isClientSide) {
            return;
        }
        LineNetwork.invalidate(level);
        if (level instanceof ServerLevel server && level.getBlockEntity(pos) instanceof PipeBlockEntity gatePipe) {
            GateEngine.onNeighborChanged(server, pos, gatePipe);
        }
        if (level instanceof ServerLevel server && PortMarks.get(server).pruneAt(fromPos)) {
            refreshVisualsAround(server, fromPos);
        }
        BlockState updated = computeConnections(level, pos, state);
        if (updated != state) {
            level.setBlock(pos, updated, Block.UPDATE_ALL);
        }
        for (Direction direction : Direction.values()) {
            BlockPos neighbour = pos.relative(direction);
            if (!level.isLoaded(neighbour)) {
                continue;
            }
            BlockState neighbourState = level.getBlockState(neighbour);
            if (neighbourState.getBlock() instanceof PipeBlock) {
                BlockState fixed = computeConnections(level, neighbour, neighbourState);
                if (fixed != neighbourState) {
                    level.setBlock(neighbour, fixed, Block.UPDATE_ALL);
                }
            } else if (neighbourState.getBlock() instanceof AdapterBlock) {
                AdapterBlock.refreshConnectionsAt(level, neighbour);
            }
        }
    }

    /** True when the position is inside a loaded chunk; never forces a chunk load. */
    static boolean isLoaded(LevelAccessor level, BlockPos pos) {
        if (level instanceof Level actual) {
            return actual.isLoaded(pos);
        }
        return !level.isOutsideBuildHeight(pos) && level.hasChunkAt(pos);
    }

    /**
     * Connects directly to loaded pipes of the same thickness regardless of
     * metal (H8-F8), or through an item coupling when thicknesses/metals
     * differ; and, only when this pipe has a port installed on that face, to
     * loaded inventories that offer an item handler. Without a port the face
     * stays disconnected (no arm, no socket and no arm hitbox); a pipe without
     * a block entity counts as having no ports. A manual disconnection always
     * wins. Changing thickness still requires an Adapter or coupling.
     */
    public static BlockState computeConnections(LevelAccessor level, BlockPos pos, BlockState state) {
        PipeTier ownTier = state.getBlock() instanceof PipeBlock pipe ? pipe.tier() : PipeTier.COPPER;
        PipeBlockEntity pipeEntity = isLoaded(level, pos)
            && level.getBlockEntity(pos) instanceof PipeBlockEntity entity ? entity : null;
        PipeThickness ownThickness = state.getBlock() instanceof PipeBlock ownPipe
            ? ownPipe.thickness() : PipeThickness.NORMAL;
        for (Direction direction : Direction.values()) {
            boolean connect = false;
            if (pipeEntity == null || !pipeEntity.isDisconnected(direction)) {
                BlockPos neighbour = pos.relative(direction);
                if (isLoaded(level, neighbour)) {
                    Block neighbourBlock = level.getBlockState(neighbour).getBlock();
                    if (neighbourBlock instanceof PipeBlock other) {
                        // H8-F8: metales distintos del mismo grosor conectan
                        // directo (incluida la familia Ender). Cambiar de grosor
                        // sigue exigiendo Adaptador o acople de items.
                        connect = other.thickness() == ownThickness
                            || PipeCouplings.itemCoupled(level, pos, direction);
                    } else if (neighbourBlock instanceof AdapterBlock) {
                        // El Adaptador universal une grosores distintos del mismo
                        // metal; la red decide el tier al atravesarlo.
                        connect = true;
                    } else if (pipeEntity != null && pipeEntity.hasPort(direction)) {
                        BlockEntity entity = level.getBlockEntity(neighbour);
                        if (entity != null) {
                            connect = entity
                                .getCapability(ForgeCapabilities.ITEM_HANDLER, direction.getOpposite())
                                .isPresent();
                        }
                    }
                }
            }
            state = state.setValue(CONNECTIONS.get(direction), connect);
        }
        return state;
    }

    /**
     * True cuando dos tuberias pueden unirse fisicamente sin Adaptador:
     * mismo grosor (cualquier metal, H8-F8) o acople de items en la junta.
     * Cambiar de grosor sigue requiriendo Adaptador (mismo metal) o acople.
     */
    public static boolean physicallyCompatible(BlockState aState, PipeBlock a,
                                               BlockState bState, PipeBlock b) {
        return a.thickness() == b.thickness();
    }

    /**
     * Toggles the manual disconnection of one face. A face disconnected by
     * hand stays with CONNECTIONS=false whatever lies next to it, until it is
     * toggled again. When the neighbour is a pipe of the same tier its
     * opposite face follows the same state, so both ends of a joint hide and
     * come back together. Both pipes are recomputed, synced to clients and the
     * cached network topology is dropped. Returns true when the selected face
     * is left manually disconnected.
     */
    public static boolean toggleManualConnection(Level level, BlockPos pos, Direction direction) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock pipe)
            || !(level.getBlockEntity(pos) instanceof PipeBlockEntity entity)) {
            return false;
        }
        boolean disconnected = !entity.isDisconnected(direction);
        entity.setDisconnected(direction, disconnected);
        BlockPos neighbourPos = pos.relative(direction);
        PipeBlockEntity neighbourEntity = null;
        BlockState neighbourState = isLoaded(level, neighbourPos)
            ? level.getBlockState(neighbourPos) : null;
        if (neighbourState != null && neighbourState.getBlock() instanceof PipeBlock other
            && (physicallyCompatible(state, pipe, neighbourState, other)
                || PipeCouplings.itemCoupled(level, pos, direction))
            && level.getBlockEntity(neighbourPos) instanceof PipeBlockEntity otherEntity) {
            neighbourEntity = otherEntity;
            neighbourEntity.setDisconnected(direction.getOpposite(), disconnected);
        }
        refreshManualConnection(level, pos, entity);
        if (neighbourEntity != null) {
            refreshManualConnection(level, neighbourPos, neighbourEntity);
        }
        LineNetwork.invalidate(level);
        return disconnected;
    }

    private static void refreshManualConnection(Level level, BlockPos pos, PipeBlockEntity entity) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock)) {
            return;
        }
        BlockState updated = computeConnections(level, pos, state);
        if (updated != state) {
            level.setBlock(pos, updated, Block.UPDATE_ALL);
        }
        entity.refreshVisualState();
    }

    /** Recomputes this pipe and its loaded pipe neighbours (used after a chunk loads). */
    static void refreshConnectionsAround(Level level, BlockPos pos) {
        if (level.isClientSide) {
            return;
        }
        refreshConnectionsAt(level, pos);
        for (Direction direction : Direction.values()) {
            BlockPos neighbour = pos.relative(direction);
            if (!level.isLoaded(neighbour)) {
                continue;
            }
            Block neighbourBlock = level.getBlockState(neighbour).getBlock();
            if (neighbourBlock instanceof PipeBlock) {
                refreshConnectionsAt(level, neighbour);
            } else if (neighbourBlock instanceof AdapterBlock) {
                AdapterBlock.refreshConnectionsAt(level, neighbour);
            }
        }
    }

    private static void refreshConnectionsAt(Level level, BlockPos pos) {
        if (!level.isLoaded(pos)) {
            return;
        }
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock)) {
            return;
        }
        BlockState updated = computeConnections(level, pos, state);
        if (updated != state) {
            level.setBlock(pos, updated, Block.UPDATE_ALL);
        }
    }

    /** Recomputation and client notification after installing/removing a coupling (H8). */
    public static void refreshCouplingAt(ServerLevel server, BlockPos pos, Direction face) {
        BlockPos neighborPos = pos.relative(face);
        for (BlockPos target : new BlockPos[] {pos, neighborPos}) {
            if (!server.isLoaded(target)) {
                continue;
            }
            BlockState state = server.getBlockState(target);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            BlockState updated = computeConnections(server, target, state);
            if (updated != state) {
                server.setBlock(target, updated, Block.UPDATE_ALL);
            } else {
                server.sendBlockUpdated(target, state, state, 3);
            }
        }
        LineNetwork.invalidate(server);
    }

    /** Refreshes every pipe touching an inventory whose port marker changed. */
    public static void refreshVisualsAround(Level level, BlockPos inventoryPos) {
        if (!(level instanceof ServerLevel server)) {
            return;
        }
        LineNetwork.invalidate(server);
        for (Direction direction : Direction.values()) {
            BlockPos pipePos = inventoryPos.relative(direction);
            if (!server.isLoaded(pipePos)) {
                continue;
            }
            if (server.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe) {
                pipe.refreshVisualState();
            }
        }
    }

    /**
     * Creative breaks do not throw ports nor filter items. playerWillDestroy runs
     * right before the block is removed, so it flags the block entity in time;
     * non-player breaks (commands, explosions, pistons) never set the flag and
     * keep dropping everything as before.
     */
    @Override
    public void playerWillDestroy(Level level, BlockPos pos, BlockState state, Player player) {
        if (!level.isClientSide && player != null
            && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            if (player.isCreative()) {
                pipe.suppressDrops();
            } else {
                pipe.markPlayerBroken();
            }
        }
        super.playerWillDestroy(level, pos, state, player);
    }

    @Override
    public void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState, boolean isMoving) {
        if (!level.isClientSide) {
            LineNetwork.invalidate(level);
        }
        PipeBlockEntity removedPipe = null;
        if (!state.is(newState.getBlock())
            && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            removedPipe = pipe;
            // Las cargas reales en transito (y el buffer legado) nunca se
            // pierden al romper la tuberia, tampoco en creativo; los puertos y
            // filtros de referencia siguen la regla de no soltarse en creativo.
            pipe.dropBuffer(level, pos);
            // Las compuertas son items reales: se devuelven una sola vez.
            pipe.dropGates(level, pos);
        }
        super.onRemove(state, level, pos, newState, isMoving);
        // El item de la tuberia lo suelta una sola vez el loot table vanilla
        // (tambien respeta creativo); aqui solo se conservan aditamentos.
        if (removedPipe != null && level instanceof ServerLevel server
            && state.getBlock() instanceof PipeBlock block) {
            LooseAdoption.onPipeRemoved(server, pos, state, newState, block, removedPipe);
        }
    }

    @Override
    public InteractionResult use(BlockState state, Level level, BlockPos pos, Player player,
                                 InteractionHand hand, BlockHitResult hit) {
        ItemStack held = player.getItemInHand(hand);
        if (!held.isEmpty()) {
            if ((tier == PipeTier.COPPER || tier == PipeTier.IRON) && held.is(Items.HONEYCOMB)) {
                return waxCopper(state, level, pos, player, hand, held);
            }
            if ((tier == PipeTier.COPPER || tier == PipeTier.IRON) && held.is(ItemTags.AXES)) {
                return scrapeOxidation(state, level, pos, player, hand, held, hit);
            }
            if (tier == PipeTier.GOLD && held.is(Items.GOLD_NUGGET)) {
                return repairGoldWear(state, level, pos, player, hand, held);
            }
            return InteractionResult.PASS;
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit);
        // Compuerta instalada en la cara apuntada: abrir su pantalla o quitarla.
        Direction gateFace = pointed.direction() != null ? pointed.direction() : hit.getDirection();
        if (gateFace != null && pipe.hasGate(gateFace)) {
            if (level.isClientSide) {
                return InteractionResult.SUCCESS;
            }
            if (player.isShiftKeyDown()) {
                pipe.uninstallGate(level, gateFace, player);
                level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM, SoundSource.BLOCKS,
                    0.7F, 1.0F);
                player.displayClientMessage(Component.translatable("linepipes.message.gate_removed",
                    Component.translatable("linepipes.face." + gateFace.getName())), true);
                return InteractionResult.CONSUME;
            }
            if (player instanceof ServerPlayer serverPlayer) {
                openGateScreen(serverPlayer, pos, gateFace);
            }
            return InteractionResult.CONSUME;
        }
        // H8 v1.2.8: solo el collar del puerto abre el puerto; el cuerpo/brazo
        // de la tuberia es la tuberia (nada o info), nunca el puerto.
        Direction port = pointed.isPort() ? pointed.direction() : null;
        if (port == null) {
            if (level.isClientSide) {
                return InteractionResult.PASS;
            }
            if (player.isShiftKeyDown()) {
                player.displayClientMessage(Component.translatable("linepipes.message.no_port"), true);
                return InteractionResult.CONSUME;
            }
            return InteractionResult.PASS;
        }
        if (level.isClientSide) {
            return InteractionResult.SUCCESS;
        }
        if (player.isShiftKeyDown()) {
            pipe.uninstallPort(level, port, player);
            level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM, SoundSource.BLOCKS, 0.7F, 1.0F);
            player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                Component.translatable("linepipes.face." + port.getName())), true);
            return InteractionResult.CONSUME;
        }
        if (!hasInventoryAt(level, pos, port)) {
            player.displayClientMessage(Component.translatable("linepipes.message.port_no_inventory",
                Component.translatable("linepipes.face." + port.getName())), true);
            return InteractionResult.CONSUME;
        }
        if (player instanceof ServerPlayer serverPlayer) {
            openPortScreen(serverPlayer, pos, port);
        }
        return InteractionResult.CONSUME;
    }

    /**
     * Encera una tubería de Cobre con panal de abeja: detiene la oxidación en
     * la etapa actual (y conserva el blockstate `waxed=true`). Consume un panal
     * en supervivencia; en creativo no lo gasta.
     */
    private static InteractionResult waxCopper(BlockState state, Level level, BlockPos pos,
                                               Player player, InteractionHand hand, ItemStack held) {
        if (!(state.getBlock() instanceof PipeBlock pipe)
            || (pipe.tier() != PipeTier.COPPER && pipe.tier() != PipeTier.IRON)
            || !state.hasProperty(WAXED)
            || (pipe.tier() == PipeTier.COPPER && !state.hasProperty(OXIDATION))
            || (pipe.tier() == PipeTier.IRON && !state.hasProperty(RUST))) {
            return InteractionResult.PASS;
        }
        boolean iron = pipe.tier() == PipeTier.IRON;
        if (state.getValue(WAXED)) {
            if (!level.isClientSide && player != null) {
                player.displayClientMessage(Component.translatable(iron
                    ? "linepipes.message.already_waxed_iron" : "linepipes.message.already_waxed"), true);
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        if (!level.isClientSide) {
            level.setBlock(pos, state.setValue(WAXED, Boolean.TRUE), Block.UPDATE_ALL);
            level.playSound(null, pos, SoundEvents.HONEYCOMB_WAX_ON, SoundSource.BLOCKS, 1.0F, 1.0F);
            if (level instanceof ServerLevel server) {
                server.sendParticles(ParticleTypes.WAX_ON, pos.getX() + 0.5,
                    pos.getY() + 0.7, pos.getZ() + 0.5, 8, 0.25, 0.25, 0.25, 0.0);
            }
            if (player != null) {
                if (!player.getAbilities().instabuild) {
                    held.shrink(1);
                }
                player.displayClientMessage(Component.translatable(iron
                    ? "linepipes.message.waxed_iron" : "linepipes.message.waxed"), true);
            }
        }
        return InteractionResult.sidedSuccess(level.isClientSide);
    }

    /** Reparacion del desgaste abrasivo del Oro: una pepita sube una etapa. */
    private static InteractionResult repairGoldWear(BlockState state, Level level, BlockPos pos,
                                                    Player player, InteractionHand hand,
                                                    ItemStack held) {
        if (!(state.getBlock() instanceof PipeBlock pipe) || pipe.tier() != PipeTier.GOLD
            || !state.hasProperty(GOLD_WEAR)) {
            return InteractionResult.PASS;
        }
        GoldWear wear = state.getValue(GOLD_WEAR);
        if (wear == GoldWear.POLISHED) {
            if (!level.isClientSide && player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.gold_already_polished"), true);
            }
            return InteractionResult.PASS;
        }
        if (!level.isClientSide) {
            GoldWear previous = wear.previous();
            level.setBlock(pos, state.setValue(GOLD_WEAR, previous), Block.UPDATE_ALL);
            LineNetwork.invalidate(level);
            level.playSound(null, pos, SoundEvents.ARMOR_EQUIP_GOLD, SoundSource.BLOCKS, 1.0F, 1.0F);
            if (player != null) {
                if (!player.getAbilities().instabuild) {
                    held.shrink(1);
                }
                player.displayClientMessage(Component.translatable("linepipes.message.gold_repaired",
                    Component.translatable("linepipes.gold_wear." + previous.id())), true);
            }
        }
        return InteractionResult.sidedSuccess(level.isClientSide);
    }

    /**
     * Raspado con hacha (v1.2.9): en Cobre o Hierro oxidado baja UNA etapa;
     * si la tuberia esta encerada, primero quita la cera sin bajar la etapa.
     * Gasta 1 de durabilidad (salvo creativo), suena y suelta particulas
     * vanilla de raspado/cera, y nunca rompe la tuberia, el puerto ni abre GUI.
     * En etapa nueva sin cera no hace nada.
     */
    private static InteractionResult scrapeOxidation(BlockState state, Level level, BlockPos pos,
                                                     Player player, InteractionHand hand,
                                                     ItemStack held, BlockHitResult hit) {
        if (!(state.getBlock() instanceof PipeBlock pipe) || !state.hasProperty(WAXED)) {
            return InteractionResult.PASS;
        }
        boolean copper = pipe.tier() == PipeTier.COPPER && state.hasProperty(OXIDATION);
        boolean iron = pipe.tier() == PipeTier.IRON && state.hasProperty(RUST);
        if (!copper && !iron) {
            return InteractionResult.PASS;
        }
        boolean waxed = state.getValue(WAXED);
        boolean hasOxidation = copper
            ? state.getValue(OXIDATION) != CopperOxidation.NONE
            : state.getValue(RUST) != IronOxidation.NEW;
        if (!waxed && !hasOxidation) {
            return InteractionResult.PASS;
        }
        if (level.isClientSide) {
            return InteractionResult.SUCCESS;
        }
        BlockState updated;
        if (waxed) {
            updated = state.setValue(WAXED, Boolean.FALSE);
            level.playSound(null, pos, SoundEvents.AXE_WAX_OFF, SoundSource.BLOCKS, 1.0F, 1.0F);
            if (level instanceof ServerLevel server) {
                server.sendParticles(ParticleTypes.WAX_OFF, pos.getX() + 0.5,
                    pos.getY() + 0.7, pos.getZ() + 0.5, 12, 0.3, 0.3, 0.3, 0.0);
            }
            player.displayClientMessage(Component.translatable("linepipes.message.scraped_waxed"), true);
        } else if (copper) {
            CopperOxidation stage = state.getValue(OXIDATION).previous();
            updated = state.setValue(OXIDATION, stage);
            level.playSound(null, pos, SoundEvents.AXE_SCRAPE, SoundSource.BLOCKS, 1.0F, 1.0F);
            if (level instanceof ServerLevel server) {
                server.sendParticles(ParticleTypes.SCRAPE, pos.getX() + 0.5,
                    pos.getY() + 0.7, pos.getZ() + 0.5, 12, 0.3, 0.3, 0.3, 0.0);
            }
            player.displayClientMessage(Component.translatable("linepipes.message.scraped",
                Component.translatable("linepipes.oxidation." + stage.id())), true);
        } else {
            IronOxidation stage = state.getValue(RUST).previous();
            updated = state.setValue(RUST, stage);
            level.playSound(null, pos, SoundEvents.AXE_SCRAPE, SoundSource.BLOCKS, 1.0F, 1.0F);
            if (level instanceof ServerLevel server) {
                server.sendParticles(ParticleTypes.SCRAPE, pos.getX() + 0.5,
                    pos.getY() + 0.7, pos.getZ() + 0.5, 12, 0.3, 0.3, 0.3, 0.0);
            }
            player.displayClientMessage(Component.translatable("linepipes.message.scraped",
                Component.translatable("linepipes.iron_oxidation." + stage.id())), true);
        }
        level.setBlock(pos, updated, Block.UPDATE_ALL);
        LineNetwork.invalidate(level);
        if (!player.getAbilities().instabuild) {
            held.hurtAndBreak(1, player, p -> p.broadcastBreakEvent(hand));
        }
        return InteractionResult.CONSUME;
    }

    /**
     * Sets the arrow of one arm, refreshes the port visual state of the pipe
     * (so the collar changes colour at once) and invalidates the network cache.
     */
    public static void setArrow(Level level, BlockPos pos, Direction direction, FlowArrow arrow) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock)) {
            return;
        }
        if (state.getValue(ARROWS.get(direction)) != arrow) {
            level.setBlock(pos, state.setValue(ARROWS.get(direction), arrow), Block.UPDATE_ALL);
        }
        if (level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            pipe.onArrowChanged(direction);
        }
        LineNetwork.invalidate(level);
    }

    /** Opens the configuration screen of one installed connection port. */
    /** Opens the logic gate screen of a pipe face (H10-F1). */
    public static void openGateScreen(ServerPlayer player, BlockPos pos, Direction face) {
        NetworkHooks.openScreen(player,
            new SimpleMenuProvider((id, inventory, p) -> new GateMenu(id, inventory, pos, face),
                Component.translatable("container.linepipes.gate")),
            buffer -> {
                buffer.writeBlockPos(pos);
                buffer.writeEnum(face);
            });
    }

    public static void openPortScreen(ServerPlayer player, BlockPos pos, Direction port) {
        Component name = PortMenu.connectedInventoryName(player.level(), pos, port);
        boolean extracting = PortMenu.arrowExtracts(player.level(), pos, port);
        PipeTier tier = player.level().getBlockEntity(pos) instanceof PipeBlockEntity pipe
            ? pipe.portTier(port) : PipeTier.COPPER;
        NetworkHooks.openScreen(player,
            new SimpleMenuProvider(
                (id, inventory, p) -> new PortMenu(id, inventory, pos, port, name, extracting, tier),
                Component.translatable("container.linepipes.port")),
            buffer -> {
                buffer.writeBlockPos(pos);
                buffer.writeEnum(port);
                buffer.writeComponent(name);
                buffer.writeBoolean(extracting);
                buffer.writeEnum(tier);
            });
    }

    /** Opens the Ender pipe configuration screen (frequency, scope, link state). */
    public static void openEnderScreen(ServerPlayer player, BlockPos pos) {
        // Las tuberias Ender de guardados antiguos no tienen dueno: el primer
        // jugador que abre su GUI las reclama para las frecuencias privadas.
        if (player.level().getBlockEntity(pos) instanceof PipeBlockEntity pipe
            && pipe.isWireless() && pipe.wirelessOwner() == null) {
            pipe.setWirelessOwner(player.getUUID());
            pipe.syncWirelessConfig();
        }
        NetworkHooks.openScreen(player,
            new SimpleMenuProvider(
                (id, inventory, p) -> new EnderMenu(id, inventory, pos),
                Component.translatable("linepipes.ender.gui.title")),
            buffer -> buffer.writeBlockPos(pos));
    }

    /**
     * The inventory face a new port would attach to. The clicked face wins when
     * it touches an inventory; otherwise the nearest inventory face to the
     * point clicked, so a chest hiding its own face can still get a port.
     */
    @Nullable
    public static Direction inventoryFaceFor(Level level, BlockPos pos, Direction face, Vec3 hit) {
        BlockState state = level.getBlockState(pos);
        if (state.getBlock() instanceof PipeBlock) {
            PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit, face);
            if ((pointed.isArm() || pointed.isPort()) && pointed.direction() != null
                && hasInventoryAt(level, pos, pointed.direction())) {
                return pointed.direction();
            }
            if (pointed.isCore() && pointed.direction() != null
                && hasInventoryAt(level, pos, pointed.direction())) {
                return pointed.direction();
            }
        }
        if (hasInventoryAt(level, pos, face)) {
            return face;
        }
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        for (Direction direction : Direction.values()) {
            if (!hasInventoryAt(level, pos, direction)) {
                continue;
            }
            double distance = hit.distanceToSqr(faceCenter(pos, direction));
            if (distance < bestDistance) {
                bestDistance = distance;
                best = direction;
            }
        }
        return best;
    }

    /**
     * Puerto instalado al que apunta un clic: si el hit-test comun apunta a la
     * caja visible de un puerto o al brazo con puerto, manda esa parte; si no,
     * se conserva el respaldo por cara/ cercania (H7-F2).
     */
    @Nullable
    public static Direction portForHit(PipeHitTest.Hit hit, PipeBlockEntity pipe,
                                       Direction face, Vec3 hitLocation) {
        if (hit.isPort()) {
            return hit.direction();
        }
        if (hit.isArm() && pipe.hasPort(hit.direction())) {
            return hit.direction();
        }
        if (hit.isCore() && pipe.hasPort(face)) {
            return face;
        }
        return installedPortFor(pipe, face, hitLocation);
    }

    /**
     * The installed port a click refers to: the clicked face when it has a
     * port, otherwise the installed port nearest to the point clicked.
     */
    @Nullable
    public static Direction installedPortFor(PipeBlockEntity pipe, Direction face, Vec3 hit) {
        Level pipeLevel = pipe.getLevel();
        if (pipeLevel != null) {
            BlockPos pipePos = pipe.getBlockPos();
            PipeHitTest.Hit pointed = PipeHitTest.test(pipe.getBlockState(), pipeLevel, pipePos, hit, face);
            if (pointed.isPort()) {
                return pointed.direction();
            }
            if (pointed.isArm() && pointed.direction() != null && pipe.hasPort(pointed.direction())) {
                return pointed.direction();
            }
        }
        if (pipe.hasPort(face)) {
            return face;
        }
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        for (Direction direction : Direction.values()) {
            if (!pipe.hasPort(direction)) {
                continue;
            }
            double distance = hit.distanceToSqr(faceCenter(pipe.getBlockPos(), direction));
            if (distance < bestDistance) {
                bestDistance = distance;
                best = direction;
            }
        }
        return best;
    }

    /** True when the loaded block on the other side of this face offers an item handler. */
    public static boolean hasInventoryAt(Level level, BlockPos pos, Direction direction) {
        BlockPos neighbourPos = pos.relative(direction);
        if (!level.isLoaded(neighbourPos)) {
            return false;
        }
        BlockEntity neighbour = level.getBlockEntity(neighbourPos);
        return neighbour != null && neighbour
            .getCapability(ForgeCapabilities.ITEM_HANDLER, direction.getOpposite())
            .isPresent();
    }

    private static Vec3 faceCenter(BlockPos pos, Direction direction) {
        return Vec3.atCenterOf(pos).add(
            direction.getStepX() * 0.5, direction.getStepY() * 0.5, direction.getStepZ() * 0.5);
    }
}
