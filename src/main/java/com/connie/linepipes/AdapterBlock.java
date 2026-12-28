package com.connie.linepipes;

import java.util.Map;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Adaptador universal (H4-F3): bloque intermedio que une tuberías de distinto
 * grosor del mismo metal (1x-2x, 2x-4x, 4x-8x o cualquier combinación).
 *
 * <p>El Adaptador no tiene entidad de bloque ni puertos: no se conecta a
 * cofres ni máquinas (sin puerto no hay conexión a contenedores), y tampoco
 * mezcla metales distintos: la red de cada tier solo atraviesa el Adaptador
 * entre tuberías de su mismo metal. El caudal de la red resultante queda
 * limitado por el tramo más angosto (menor grosor) del componente. Sin
 * Adaptador, dos tuberías de distinto grosor no conectan directamente.
 */
public class AdapterBlock extends Block {
    public static final Map<Direction, BooleanProperty> CONNECTIONS = PipeBlock.CONNECTIONS;

    private static final VoxelShape CORE = Block.box(2.5, 2.5, 2.5, 13.5, 13.5, 13.5);
    private static final VoxelShape[] STUBS = new VoxelShape[6];
    private static final VoxelShape[] SHAPES = new VoxelShape[64];

    static {
        STUBS[Direction.NORTH.ordinal()] = Block.box(4.5, 4.5, 0, 11.5, 11.5, 2.5);
        STUBS[Direction.SOUTH.ordinal()] = Block.box(4.5, 4.5, 13.5, 11.5, 11.5, 16);
        STUBS[Direction.WEST.ordinal()] = Block.box(0, 4.5, 4.5, 2.5, 11.5, 11.5);
        STUBS[Direction.EAST.ordinal()] = Block.box(13.5, 4.5, 4.5, 16, 11.5, 11.5);
        STUBS[Direction.DOWN.ordinal()] = Block.box(4.5, 0, 4.5, 11.5, 2.5, 11.5);
        STUBS[Direction.UP.ordinal()] = Block.box(4.5, 13.5, 4.5, 11.5, 16, 11.5);
        for (int mask = 0; mask < 64; mask++) {
            VoxelShape shape = CORE;
            for (Direction direction : Direction.values()) {
                if ((mask & (1 << direction.ordinal())) != 0) {
                    shape = Shapes.or(shape, STUBS[direction.ordinal()]);
                }
            }
            SHAPES[mask] = shape;
        }
    }

    public AdapterBlock(Properties properties) {
        super(properties);
        BlockState state = this.stateDefinition.any();
        for (BooleanProperty property : CONNECTIONS.values()) {
            state = state.setValue(property, Boolean.FALSE);
        }
        this.registerDefaultState(state);
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        CONNECTIONS.values().forEach(builder::add);
    }

    @Override
    public RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL;
    }

    @Override
    public VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        int mask = 0;
        for (Direction direction : Direction.values()) {
            if (state.getValue(CONNECTIONS.get(direction))) {
                mask |= 1 << direction.ordinal();
            }
        }
        return SHAPES[mask];
    }

    @Nullable
    @Override
    public BlockState getStateForPlacement(BlockPlaceContext context) {
        return computeConnections(context.getLevel(), context.getClickedPos(), defaultBlockState());
    }

    @Override
    public void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState, boolean moved) {
        super.onPlace(state, level, pos, oldState, moved);
        if (!level.isClientSide) {
            LineNetwork.invalidate(level);
            BlockState updated = computeConnections(level, pos, state);
            if (updated != state) {
                level.setBlock(pos, updated, Block.UPDATE_ALL);
            }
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
        BlockState updated = computeConnections(level, pos, state);
        if (updated != state) {
            level.setBlock(pos, updated, Block.UPDATE_ALL);
        }
        for (Direction direction : Direction.values()) {
            BlockPos neighbourPos = pos.relative(direction);
            if (!level.isLoaded(neighbourPos)) {
                continue;
            }
            BlockState neighbourState = level.getBlockState(neighbourPos);
            if (neighbourState.getBlock() instanceof PipeBlock) {
                BlockState fixed = PipeBlock.computeConnections(level, neighbourPos, neighbourState);
                if (fixed != neighbourState) {
                    level.setBlock(neighbourPos, fixed, Block.UPDATE_ALL);
                }
            } else if (neighbourState.getBlock() instanceof LiquidPipeBlock) {
                BlockState fixed = LiquidPipeBlock.computeConnections(level, neighbourPos, neighbourState);
                if (fixed != neighbourState) {
                    level.setBlock(neighbourPos, fixed, Block.UPDATE_ALL);
                }
            } else if (neighbourState.getBlock() instanceof AdapterBlock) {
                BlockState fixed = computeConnections(level, neighbourPos, neighbourState);
                if (fixed != neighbourState) {
                    level.setBlock(neighbourPos, fixed, Block.UPDATE_ALL);
                }
            }
        }
    }

    /** Recalcula las caras del Adaptador que tocan una tubería o otro Adaptador. */
    public static BlockState computeConnections(Level level, BlockPos pos, BlockState state) {
        for (Direction direction : Direction.values()) {
            boolean connect = false;
            BlockPos neighbourPos = pos.relative(direction);
            if (PipeBlock.isLoaded(level, neighbourPos)) {
                Block neighbour = level.getBlockState(neighbourPos).getBlock();
                connect = neighbour instanceof PipeBlock || neighbour instanceof LiquidPipeBlock
                    || neighbour instanceof AdapterBlock;
            }
            state = state.setValue(CONNECTIONS.get(direction), connect);
        }
        return state;
    }

    /** Refresca el Adaptador en una posicion cargada (usado al cargar chunks). */
    public static void refreshConnectionsAt(Level level, BlockPos pos) {
        if (!level.isLoaded(pos)) {
            return;
        }
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof AdapterBlock)) {
            return;
        }
        BlockState updated = computeConnections(level, pos, state);
        if (updated != state) {
            level.setBlock(pos, updated, Block.UPDATE_ALL);
        }
    }

    @Override
    public InteractionResult use(BlockState state, Level level, BlockPos pos, Player player,
                                 net.minecraft.world.InteractionHand hand, BlockHitResult hit) {
        // El Adaptador no abre GUI ni tiene buffer propio.
        return InteractionResult.PASS;
    }
}
