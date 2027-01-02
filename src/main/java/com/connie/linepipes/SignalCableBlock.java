package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Signal cable between Netherite logic gates (H10-F3 / H9-F3).
 * Cables are physical blocks: placing a chain of adjacent cables links the
 * gates of the pipes touching any cable of the component; breaking one cable
 * cuts the link. Signal lookup is BFS with a visited set and node cap, so
 * cycles never block the server.
 */
public class SignalCableBlock extends Block {
    private static final VoxelShape SHAPE = Block.box(5.5D, 5.5D, 5.5D, 10.5D, 10.5D, 10.5D);

    public SignalCableBlock(Properties properties) {
        super(properties);
    }

    @Override
    public VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        return SHAPE;
    }

    @Override
    public VoxelShape getCollisionShape(BlockState state, BlockGetter level, BlockPos pos,
                                        CollisionContext context) {
        return SHAPE;
    }

    @Override
    public void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState,
                        boolean movedByPiston) {
        super.onPlace(state, level, pos, oldState, movedByPiston);
        if (!level.isClientSide && level instanceof ServerLevel server) {
            SignalCables.onCableChanged(server, pos);
        }
    }

    @Override
    public void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState,
                         boolean isMoving) {
        super.onRemove(state, level, pos, newState, isMoving);
        if (!level.isClientSide && level instanceof ServerLevel server && !state.is(newState.getBlock())) {
            SignalCables.onCableChanged(server, pos);
        }
    }

    @Override
    public void neighborChanged(BlockState state, Level level, BlockPos pos, Block block,
                                BlockPos fromPos, boolean isMoving) {
        super.neighborChanged(state, level, pos, block, fromPos, isMoving);
        if (!level.isClientSide && level instanceof ServerLevel server) {
            SignalCables.onCableChanged(server, pos);
        }
    }

    public static boolean isCable(BlockGetter level, BlockPos pos) {
        return level != null && pos != null && level.getBlockState(pos).getBlock() instanceof SignalCableBlock;
    }

    public static Direction[] directions() {
        return Direction.values();
    }
}
