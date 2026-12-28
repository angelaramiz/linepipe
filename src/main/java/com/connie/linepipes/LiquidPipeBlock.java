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
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.material.Fluid;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.minecraftforge.common.capabilities.ForgeCapabilities;

/**
 * Tuberia de liquidos multi-canal (H6-F1): marco metalico + ventana de vidrio
 * azulada, con los mismos cuatro metales que las tuberias de items y cinco
 * grosores (1x/2x/4x/8x/16x; el 16x es exclusivo de liquidos y Tier 5). Cada
 * bloque tiene 1, 2, 4, 6 o 9 canales independientes segun su grosor; nunca
 * mezcla fluidos distintos.
 *
 * <p>Reglas de red: solo conecta con tuberias de liquidos del mismo metal y
 * grosor (o a traves del Adaptador universal del mismo metal), y a un tanque o
 * contenedor con {@code ForgeCapabilities.FLUID_HANDLER} SOLO si esa cara tiene
 * un puerto instalado. Sin puerto no hay brazo ni conexion a tanques.
 */
public class LiquidPipeBlock extends BaseEntityBlock {
    /** Estado de cada brazo: sin brazo, conectado OUT (insertar) o conectado IN (extraer). */
    public static final Map<Direction, EnumProperty<ArmState>> ARMS = Map.of(
        Direction.NORTH, EnumProperty.create("north_arm", ArmState.class),
        Direction.SOUTH, EnumProperty.create("south_arm", ArmState.class),
        Direction.EAST, EnumProperty.create("east_arm", ArmState.class),
        Direction.WEST, EnumProperty.create("west_arm", ArmState.class),
        Direction.UP, EnumProperty.create("up_arm", ArmState.class),
        Direction.DOWN, EnumProperty.create("down_arm", ArmState.class)
    );

    private static final VoxelShape[][] SHAPES =
        new VoxelShape[PipeThickness.values().length][64];

    static {
        for (PipeThickness value : PipeThickness.values()) {
            float low = value.low();
            float high = value.high();
            VoxelShape[] parts = new VoxelShape[7];
            parts[0] = Block.box(low, low, low, high, high, high);
            parts[1] = Block.box(low, low, 0, high, high, low);
            parts[2] = Block.box(low, low, high, high, high, 16);
            parts[3] = Block.box(0, low, low, low, high, high);
            parts[4] = Block.box(high, low, low, 16, high, high);
            parts[5] = Block.box(low, 0, low, high, low, high);
            parts[6] = Block.box(low, high, low, high, 16, high);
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
        int mask = 0;
        for (Direction direction : Direction.values()) {
            if (state.getValue(ARMS.get(direction)).connected()) {
                mask |= 1 << direction.ordinal();
            }
        }
        return SHAPES[thickness.ordinal()][mask];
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
     * Conexiones de una tuberia de liquidos: mismo metal y grosor entre
     * tuberias de liquidos, Adaptador entre grosores, y tanque/contenedor con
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
                        connect = other.tier() == ownTier && other.thickness() == ownThickness;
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
            && other.tier() == pipe.tier()
            && other.thickness() == pipe.thickness()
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
        if (!level.isClientSide && player != null && player.isCreative()
            && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe) {
            pipe.suppressDrops();
        }
        super.playerWillDestroy(level, pos, state, player);
    }

    @Override
    public void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState, boolean isMoving) {
        if (!level.isClientSide) {
            LiquidNetwork.invalidate(level);
        }
        if (!state.is(newState.getBlock()) && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe
            && !pipe.dropsSuppressed()) {
            for (Direction direction : Direction.values()) {
                if (pipe.hasPort(direction)) {
                    Containers.dropItemStack(level, pos.getX() + 0.5, pos.getY() + 0.5,
                        pos.getZ() + 0.5, new ItemStack(LinePipes.portItemFor(pipe.portTier(direction))));
                }
            }
        }
        super.onRemove(state, level, pos, newState, isMoving);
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
            Fluid fluid = FluidFilter.fluidFromContainer(held);
            if (fluid == null) {
                return InteractionResult.PASS;
            }
            if (!level.isClientSide) {
                if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
                    return InteractionResult.PASS;
                }
                Direction port = installedPortFor(pipe, hit.getDirection(), hit.getLocation());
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
        Direction port = installedPortFor(pipe, hit.getDirection(), hit.getLocation());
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
    public static Direction installedPortFor(LiquidPipeBlockEntity pipe, Direction face, Vec3 hit) {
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
}
