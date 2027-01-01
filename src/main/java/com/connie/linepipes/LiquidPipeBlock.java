package com.connie.linepipes;

import java.util.Map;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.Containers;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.material.Fluid;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.minecraftforge.common.capabilities.ForgeCapabilities;

/**
 * Tuberia de liquidos multi-canal (H6-F1): 1x conserva el tubo legado con
 * marco metalico, cristal y sello verde; de 2x a 16x cada tramo es una carcasa
 * continua del metal del tier (2x 9.4x4.2, 4x 9.4x9.4, 8x 14.6x9.4 y 16x
 * 14.6x14.6 px) con ventanas laterales de cristal transparente, marco de
 * bordes y travesanos, sello verde de slime y flechas de flujo; las puntas
 * muestran rejillas de bocas 2x1/2x2/3x2/3x3 en puntas libres, puertos y
 * Adaptador. Cada grosor tiene 1, 2, 4, 6 o 9 canales independientes y nunca
 * mezcla fluidos distintos. Las formas de colision son propias del envolvente
 * de la carcasa (nucleo y brazos con su labio de 0.02 px) y no cambian los
 * limites compartidos de PipeThickness.
 *
 * <p>Reglas de red: conecta directamente con tuberias de liquidos del mismo
 * grosor y canales aunque sean de otro metal (H8-F8); cambiar de grosor usa un
 * acople de liquidos o el Adaptador universal del mismo metal. A un tanque o
 * contenedor con {@code ForgeCapabilities.FLUID_HANDLER} SOLO si esa cara tiene
 * un puerto instalado. Sin puerto no hay brazo ni conexion a tanques.
 */
public class LiquidPipeBlock extends BaseEntityBlock {
    /** Etapa visual/funcional de oxidacion del Cobre (H8-F9). */
    public static final EnumProperty<CopperOxidation> OXIDATION = PipeBlock.OXIDATION;
    /** Encerado con panal: detiene la oxidacion en la etapa actual. */
    public static final BooleanProperty WAXED = PipeBlock.WAXED;
    /** Desgaste abrasivo del Oro (solo GoldLiquidPipeBlock). */
    public static final EnumProperty<GoldWear> GOLD_WEAR = PipeBlock.GOLD_WEAR;

    /** Estado de cada brazo: sin brazo, conectado OUT (insertar) o conectado IN (extraer). */
    public static final Map<Direction, EnumProperty<ArmState>> ARMS = Map.of(
        Direction.NORTH, EnumProperty.create("north_arm", ArmState.class),
        Direction.SOUTH, EnumProperty.create("south_arm", ArmState.class),
        Direction.EAST, EnumProperty.create("east_arm", ArmState.class),
        Direction.WEST, EnumProperty.create("west_arm", ArmState.class),
        Direction.UP, EnumProperty.create("up_arm", ArmState.class),
        Direction.DOWN, EnumProperty.create("down_arm", ArmState.class)
    );

    /** Medidas de la carcasa metalica cerrada H8-F9 (seccion cuadrada 1x..16x). */
    private static final float BUNDLE_TUBE = 4.2F;
    private static final float BUNDLE_GAP = 1.0F;
    /** Labio de las tapas de punta y del marco de los brazos (0.02 px). */
    private static final float BUNDLE_BULGE = 0.02F;

    private static final VoxelShape[][] SHAPES =
        new VoxelShape[PipeThickness.values().length][64];

    static {
        for (PipeThickness value : PipeThickness.values()) {
            VoxelShape[] parts = bundleParts(value);
            for (int mask = 0; mask < 64; mask++) {
                VoxelShape shape = parts[0];
                for (Direction direction : Direction.values()) {
                    if ((mask & (1 << direction.ordinal())) != 0) {
                        shape = Shapes.or(shape, parts[1 + direction.ordinal()]);
                    }
                }
                SHAPES[value.ordinal()][mask] = shape;
            }
        }
    }

    /** Caja del nucleo y de los 6 brazos para un grosor (indice 0 = nucleo). */
    private static VoxelShape[] bundleParts(PipeThickness thickness) {
        VoxelShape[] parts = new VoxelShape[7];
        float low = thickness.low();
        float high = thickness.high();
        VoxelShape core = Block.box(low, low, low, high, high, high);
        parts[0] = core;
        if (thickness == PipeThickness.TITANIC) {
            for (int i = 1; i <= 6; i++) {
                parts[i] = core;
            }
            return parts;
        }
        parts[1 + Direction.NORTH.ordinal()] = Block.box(low, low, 0, high, high, low);
        parts[1 + Direction.SOUTH.ordinal()] = Block.box(low, low, high, high, high, 16);
        parts[1 + Direction.WEST.ordinal()] = Block.box(0, low, low, low, high, high);
        parts[1 + Direction.EAST.ordinal()] = Block.box(high, low, low, 16, high, high);
        parts[1 + Direction.DOWN.ordinal()] = Block.box(low, 0, low, high, low, high);
        parts[1 + Direction.UP.ordinal()] = Block.box(low, high, low, high, 16, high);
        return parts;
    }

    private final PipeTier tier;
    private final PipeThickness thickness;

    public LiquidPipeBlock(Properties properties, PipeTier tier, PipeThickness thickness) {
        super(properties);
        this.tier = tier == null ? PipeTier.COPPER : tier;
        this.thickness = thickness == null ? PipeThickness.NORMAL : thickness;
        BlockState state = this.stateDefinition.any();
        for (EnumProperty<ArmState> property : ARMS.values()) {
            state = state.setValue(property, ArmState.NONE);
        }
        if (state.hasProperty(OXIDATION)) {
            state = state.setValue(OXIDATION, CopperOxidation.NONE);
        }
        if (state.hasProperty(WAXED)) {
            state = state.setValue(WAXED, Boolean.FALSE);
        }
        if (state.hasProperty(GOLD_WEAR)) {
            state = state.setValue(GOLD_WEAR, GoldWear.POLISHED);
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
        ARMS.values().forEach(builder::add);
    }

    @Override
    public RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL;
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

    /** Forma base de la carcasa union de las cajas visibles de puertos (H7-F2). */
    private VoxelShape shapeFor(BlockState state, @Nullable BlockGetter level, @Nullable BlockPos pos) {
        int mask = 0;
        for (Direction direction : Direction.values()) {
            if (state.getValue(ARMS.get(direction)).connected()) {
                mask |= 1 << direction.ordinal();
            }
        }
        int ports = 0;
        int couplingMask = 0;
        int[] neighbors = new int[6];
        if (level != null && pos != null && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe) {
            ports = pipe.portMask();
            for (Direction direction : Direction.values()) {
                int coupling = PipeCouplings.activeLiquidTier(level, pos, direction);
                if (coupling > 0) {
                    couplingMask |= 1 << direction.ordinal();
                    PipeThickness neighbor = PipeCouplings.neighborLiquidThickness(level, pos, direction);
                    neighbors[direction.ordinal()] = neighbor == null ? thickness.ordinal() : neighbor.ordinal();
                }
            }
        }
        return PipePortShapes.withPorts(SHAPES[thickness.ordinal()][mask], thickness, mask, ports,
            couplingMask, neighbors, true);
    }

    @Nullable
    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new LiquidPipeBlockEntity(pos, state);
    }

    @Nullable
    @Override
    public <T extends BlockEntity> BlockEntityTicker<T> getTicker(Level level, BlockState state,
                                                                 BlockEntityType<T> type) {
        if (level.isClientSide) {
            return null;
        }
        return (tickLevel, pos, tickState, entity) -> {
            if (entity instanceof LiquidPipeBlockEntity pipe) {
                LiquidPipeBlockEntity.serverTick(tickLevel, pos, tickState, pipe);
            }
        };
    }

    @Nullable
    @Override
    public BlockState getStateForPlacement(BlockPlaceContext context) {
        BlockState state = computeConnections(context.getLevel(), context.getClickedPos(),
            defaultBlockState());
        Direction against = context.getClickedFace().getOpposite();
        if (state.getValue(ARMS.get(against)).connected()) {
            state = state.setValue(ARMS.get(against), ArmState.IN);
        }
        return state;
    }

    @Override
    public void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState, boolean movedByPiston) {
        super.onPlace(state, level, pos, oldState, movedByPiston);
        if (!level.isClientSide) {
            LiquidNetwork.invalidate(level);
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
        LiquidNetwork.invalidate(level);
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
            if (neighbourState.getBlock() instanceof LiquidPipeBlock) {
                BlockState fixed = computeConnections(level, neighbour, neighbourState);
                if (fixed != neighbourState) {
                    level.setBlock(neighbour, fixed, Block.UPDATE_ALL);
                }
            } else if (neighbourState.getBlock() instanceof AdapterBlock) {
                AdapterBlock.refreshConnectionsAt(level, neighbour);
            }
        }
    }

    /**
     * Conexiones de una tuberia de liquidos: mismo grosor/canales entre
     * tuberias de liquidos de cualquier metal (H8-F8) o acople para distinto
     * grosor, Adaptador entre grosores del mismo metal, y tanque/contenedor con
     * FLUID_HANDLER solo con puerto instalado en esa cara. Sin puerto no hay
     * conexion ni brazo hacia tanques.
     */
    public static BlockState computeConnections(Level level, BlockPos pos, BlockState state) {
        PipeTier ownTier = state.getBlock() instanceof LiquidPipeBlock pipe ? pipe.tier() : PipeTier.COPPER;
        PipeThickness ownThickness = state.getBlock() instanceof LiquidPipeBlock pipe
            ? pipe.thickness() : PipeThickness.NORMAL;
        LiquidPipeBlockEntity pipeEntity = isLoaded(level, pos)
            && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity entity ? entity : null;
        for (Direction direction : Direction.values()) {
            boolean connect = false;
            if (pipeEntity == null || !pipeEntity.isDisconnected(direction)) {
                BlockPos neighbour = pos.relative(direction);
                if (isLoaded(level, neighbour)) {
                    BlockState neighbourState = level.getBlockState(neighbour);
                    Block neighbourBlock = neighbourState.getBlock();
                    if (neighbourBlock instanceof LiquidPipeBlock other) {
                        connect = other.thickness() == ownThickness
                            || PipeCouplings.liquidCoupled(level, pos, direction);
                    } else if (neighbourBlock instanceof AdapterBlock) {
                        connect = true;
                    } else if (pipeEntity != null && pipeEntity.hasPort(direction)) {
                        BlockEntity entity = level.getBlockEntity(neighbour);
                        if (entity != null) {
                            connect = entity.getCapability(ForgeCapabilities.FLUID_HANDLER,
                                direction.getOpposite()).isPresent();
                        }
                    }
                }
            }
            ArmState current = state.getValue(ARMS.get(direction));
            if (!connect) {
                state = state.setValue(ARMS.get(direction), ArmState.NONE);
            } else if (current == ArmState.NONE) {
                state = state.setValue(ARMS.get(direction), ArmState.OUT);
            }
        }
        return state;
    }

    static boolean isLoaded(Level level, BlockPos pos) {
        return level.isLoaded(pos);
    }

    /** True si la cara toca un bloque cargado con IFluidHandler (tanque). */
    public static boolean hasFluidHandlerAt(Level level, BlockPos pos, Direction direction) {
        BlockPos neighbourPos = pos.relative(direction);
        if (!level.isLoaded(neighbourPos)) {
            return false;
        }
        BlockEntity neighbour = level.getBlockEntity(neighbourPos);
        return neighbour != null && neighbour
            .getCapability(ForgeCapabilities.FLUID_HANDLER, direction.getOpposite())
            .isPresent();
    }

    public static boolean toggleManualConnection(Level level, BlockPos pos, Direction direction) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof LiquidPipeBlock pipe)
            || !(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity entity)) {
            return false;
        }
        boolean disconnected = !entity.isDisconnected(direction);
        entity.setDisconnected(direction, disconnected);
        BlockPos neighbourPos = pos.relative(direction);
        LiquidPipeBlockEntity neighbourEntity = null;
        if (level.isLoaded(neighbourPos)
            && level.getBlockState(neighbourPos).getBlock() instanceof LiquidPipeBlock other
            && (other.thickness() == pipe.thickness()
                || PipeCouplings.liquidCoupled(level, pos, direction))
            && level.getBlockEntity(neighbourPos) instanceof LiquidPipeBlockEntity otherEntity) {
            neighbourEntity = otherEntity;
            neighbourEntity.setDisconnected(direction.getOpposite(), disconnected);
        }
        refreshManualConnection(level, pos, entity);
        if (neighbourEntity != null) {
            refreshManualConnection(level, neighbourPos, neighbourEntity);
        }
        LiquidNetwork.invalidate(level);
        return disconnected;
    }

    /** Recomputation and client notification after installing/removing a liquid coupling. */
    public static void refreshCouplingAt(ServerLevel server, BlockPos pos, Direction face) {
        BlockPos neighborPos = pos.relative(face);
        for (BlockPos target : new BlockPos[] {pos, neighborPos}) {
            if (!server.isLoaded(target)) {
                continue;
            }
            BlockState state = server.getBlockState(target);
            if (!(state.getBlock() instanceof LiquidPipeBlock)) {
                continue;
            }
            BlockState updated = computeConnections(server, target, state);
            if (updated != state) {
                server.setBlock(target, updated, Block.UPDATE_ALL);
            } else {
                server.sendBlockUpdated(target, state, state, 3);
            }
        }
        LiquidNetwork.invalidate(server);
    }

    private static void refreshManualConnection(Level level, BlockPos pos, LiquidPipeBlockEntity entity) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        BlockState updated = computeConnections(level, pos, state);
        if (updated != state) {
            level.setBlock(pos, updated, Block.UPDATE_ALL);
        }
        entity.setChanged();
    }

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
            if (neighbourBlock instanceof LiquidPipeBlock) {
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
        if (!(state.getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        BlockState updated = computeConnections(level, pos, state);
        if (updated != state) {
            level.setBlock(pos, updated, Block.UPDATE_ALL);
        }
    }

    @Override
    public void playerWillDestroy(Level level, BlockPos pos, BlockState state, Player player) {
        if (!level.isClientSide && player != null
            && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe) {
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
            LiquidNetwork.invalidate(level);
        }
        LiquidPipeBlockEntity removedPipe = null;
        if (!state.is(newState.getBlock())
            && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe) {
            removedPipe = pipe;
        }
        super.onRemove(state, level, pos, newState, isMoving);
        // El item de la tuberia lo suelta una sola vez el loot table vanilla
        // (tambien respeta creativo); aqui solo se conservan aditamentos.
        if (removedPipe != null && level instanceof ServerLevel server
            && state.getBlock() instanceof LiquidPipeBlock block) {
            LooseAdoption.onPipeRemoved(server, pos, state, newState, block, removedPipe);
        }
    }

    /**
     * Clic derecho con cubeta/contenedor de fluido sobre una cara con puerto:
     * anade ese fluido al filtro de extraccion (flecha IN) o insercion (OUT).
     */
    @Override
    public InteractionResult use(BlockState state, Level level, BlockPos pos, Player player,
                                 InteractionHand hand, BlockHitResult hit) {
        ItemStack held = player.getItemInHand(hand);
        if (!held.isEmpty()) {
            if (tier == PipeTier.COPPER && held.is(Items.HONEYCOMB)) {
                return waxCopper(state, level, pos, player, hand, held);
            }
            if (tier == PipeTier.GOLD && held.is(Items.GOLD_NUGGET)) {
                return repairGoldWear(state, level, pos, player, hand, held);
            }
            Fluid fluid = FluidFilter.fluidFromContainer(held);
            if (fluid == null) {
                return InteractionResult.PASS;
            }
            if (!level.isClientSide) {
                if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
                    return InteractionResult.PASS;
                }
                PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit);
                Direction port = portForHit(pointed, pipe, hit.getDirection(), hit.getLocation());
                if (port == null) {
                    player.displayClientMessage(
                        Component.translatable("linepipes.message.no_port"), true);
                    return InteractionResult.CONSUME;
                }
                boolean extract = pipe.arrow(port) == FlowArrow.IN;
                FluidFilter filter = extract ? pipe.extractFilter(port) : pipe.insertFilter(port);
                boolean added = filter.addFluid(fluid);
                Component fluidName = Component.translatable(fluid.getFluidType().getDescriptionId());
                Component side = Component.translatable(
                    extract ? "linepipes.port.extract" : "linepipes.port.insert");
                player.displayClientMessage(Component.translatable(
                    added ? "linepipes.message.fluid_filter_added"
                        : "linepipes.message.fluid_filter_exists",
                    side, Component.translatable("linepipes.face." + port.getName()), fluidName), true);
                LiquidNetwork.invalidate(level);
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        if (level.isClientSide) {
            return InteractionResult.SUCCESS;
        }
        if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit);
        Direction port = portForHit(pointed, pipe, hit.getDirection(), hit.getLocation());
        if (player.isShiftKeyDown()) {
            if (port == null) {
                player.displayClientMessage(Component.translatable("linepipes.message.no_port"), true);
                return InteractionResult.CONSUME;
            }
            pipe.uninstallPort(level, port, player);
            level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM, SoundSource.BLOCKS, 0.7F, 1.0F);
            player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                Component.translatable("linepipes.face." + port.getName())), true);
            return InteractionResult.CONSUME;
        }
        if (port != null && !hasFluidHandlerAt(level, pos, port)) {
            player.displayClientMessage(Component.translatable("linepipes.message.port_no_fluid_tank",
                Component.translatable("linepipes.face." + port.getName())), true);
            return InteractionResult.CONSUME;
        }
        Component status = Component.literal(String.join(" · ",
            LiquidNetwork.describeStatus(level, pos, pipe)));
        player.displayClientMessage(status, true);
        return InteractionResult.CONSUME;
    }

    public static void setArrow(Level level, BlockPos pos, Direction direction, FlowArrow arrow) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        ArmState current = state.getValue(ARMS.get(direction));
        if (!current.connected()) {
            return;
        }
        ArmState next = ArmState.of(arrow);
        if (current != next) {
            level.setBlock(pos, state.setValue(ARMS.get(direction), next), Block.UPDATE_ALL);
        }
        if (level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe) {
            pipe.onArrowChanged(direction);
        }
        LiquidNetwork.invalidate(level);
    }

    /** Cara de tanque para instalar un puerto de liquido (clic primero, luego la mas cercana). */
    @Nullable
    public static Direction fluidFaceFor(Level level, BlockPos pos, Direction face, Vec3 hit) {
        BlockState state = level.getBlockState(pos);
        if (state.getBlock() instanceof LiquidPipeBlock) {
            PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit, face);
            if ((pointed.isArm() || pointed.isPort()) && pointed.direction() != null
                && hasFluidHandlerAt(level, pos, pointed.direction())) {
                return pointed.direction();
            }
            if (pointed.isCore() && pointed.direction() != null
                && hasFluidHandlerAt(level, pos, pointed.direction())) {
                return pointed.direction();
            }
        }
        if (hasFluidHandlerAt(level, pos, face)) {
            return face;
        }
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        for (Direction direction : Direction.values()) {
            if (!hasFluidHandlerAt(level, pos, direction)) {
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

    @Nullable
    public static Direction portForHit(PipeHitTest.Hit hit, LiquidPipeBlockEntity pipe,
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

    @Nullable
    public static Direction installedPortFor(LiquidPipeBlockEntity pipe, Direction face, Vec3 hit) {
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

    private static Vec3 faceCenter(BlockPos pos, Direction direction) {
        return Vec3.atCenterOf(pos).add(
            direction.getStepX() * 0.5, direction.getStepY() * 0.5, direction.getStepZ() * 0.5);
    }

    /** Reparacion del desgaste abrasivo del Oro liquido con una pepita. */
    private static InteractionResult repairGoldWear(BlockState state, Level level, BlockPos pos,
                                                    Player player, InteractionHand hand,
                                                    ItemStack held) {
        if (!(state.getBlock() instanceof LiquidPipeBlock pipe) || pipe.tier() != PipeTier.GOLD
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
            LiquidNetwork.invalidate(level);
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

    /** Encera una tuberia de liquidos de Cobre: detiene la oxidacion en su etapa. */
    private static InteractionResult waxCopper(BlockState state, Level level, BlockPos pos,
                                               Player player, InteractionHand hand, ItemStack held) {
        if (!(state.getBlock() instanceof LiquidPipeBlock pipe) || pipe.tier() != PipeTier.COPPER) {
            return InteractionResult.PASS;
        }
        if (state.getValue(WAXED)) {
            if (!level.isClientSide && player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.already_waxed"), true);
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        if (!level.isClientSide) {
            level.setBlock(pos, state.setValue(WAXED, Boolean.TRUE), Block.UPDATE_ALL);
            level.playSound(null, pos, SoundEvents.HONEYCOMB_WAX_ON, SoundSource.BLOCKS, 1.0F, 1.0F);
            if (player != null) {
                if (!player.getAbilities().instabuild) {
                    held.shrink(1);
                }
                player.displayClientMessage(
                    Component.translatable("linepipes.message.waxed"), true);
            }
        }
        return InteractionResult.sidedSuccess(level.isClientSide);
    }

}
