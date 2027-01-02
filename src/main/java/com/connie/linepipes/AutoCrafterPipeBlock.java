package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.Containers;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.SimpleMenuProvider;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.block.state.properties.DirectionProperty;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraftforge.network.NetworkHooks;

/**
 * Autocrafter pipe block (H10-F8). The back (opposite of FACING) must touch a
 * recipe controller; the front is the channel of extraction ports. The
 * {@code active} blockstate drives the ticker: when resting the block has no
 * ticker at all.
 */
public class AutoCrafterPipeBlock extends BaseEntityBlock {
    public static final DirectionProperty FACING = BlockStateProperties.HORIZONTAL_FACING;
    public static final BooleanProperty ACTIVE = BooleanProperty.create("active");

    private final AutoCrafterTier tier;

    public AutoCrafterPipeBlock(Properties properties, AutoCrafterTier tier) {
        super(properties);
        this.tier = tier == null ? AutoCrafterTier.COPPER : tier;
        registerDefaultState(stateDefinition.any()
            .setValue(FACING, Direction.NORTH)
            .setValue(ACTIVE, Boolean.FALSE));
    }

    public AutoCrafterTier tier() {
        return tier;
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        builder.add(FACING, ACTIVE);
    }

    @Override
    public RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL;
    }

    /**
     * Placed only against a recipe controller face: the new block is created
     * on the clicked face, with its back touching the controller and FACING
     * (front) pointing away from it. Returns null otherwise.
     */
    @Nullable
    @Override
    public BlockState getStateForPlacement(BlockPlaceContext context) {
        Direction front = context.getClickedFace();
        BlockPos target = context.getClickedPos();
        BlockPos backPos = target.relative(front.getOpposite());
        BlockState backState = context.getLevel().getBlockState(backPos);
        if (!(backState.getBlock() instanceof RecipeControllerBlock)) {
            return null;
        }
        return defaultBlockState().setValue(FACING, front).setValue(ACTIVE, Boolean.FALSE);
    }

    @Override
    public BlockState rotate(BlockState state, Rotation rotation) {
        return state.setValue(FACING, rotation.rotate(state.getValue(FACING)));
    }

    @Override
    public BlockState mirror(BlockState state, Mirror mirror) {
        return state.rotate(mirror.getRotation(state.getValue(FACING)));
    }

    @Nullable
    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new AutoCrafterPipeBlockEntity(pos, state);
    }

    @Nullable
    @Override
    public <T extends BlockEntity> BlockEntityTicker<T> getTicker(Level level, BlockState state,
                                                                 BlockEntityType<T> type) {
        if (level.isClientSide) {
            return null;
        }
        // The ticker is a single cheap guard when resting (ACTIVE=false): it
        // returns immediately without touching inventories or engine state.
        // Keeping the ticker installed also guarantees wake works when the
        // blockstate flips ACTIVE=true after a command/event.
        return (tickLevel, pos, tickState, entity) -> {
            if (entity instanceof AutoCrafterPipeBlockEntity be && tickState.hasProperty(ACTIVE)
                && tickState.getValue(ACTIVE)) {
                AutoCrafterPipeBlockEntity.serverTick(tickLevel, pos, tickState, be);
            }
        };
    }

    @Override
    public void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState,
                        boolean movedByPiston) {
        super.onPlace(state, level, pos, oldState, movedByPiston);
        // Only when the block itself is placed, never on ACTIVE true<->false
        // toggles (otherwise sleep would immediately wake itself every tick).
        if (!level.isClientSide && level instanceof ServerLevel server
            && !oldState.is(state.getBlock())
            && level.getBlockEntity(pos) instanceof AutoCrafterPipeBlockEntity be) {
            RecipeControllerBlockEntity controller = be.controller();
            if (controller != null) {
                controller.refreshDetection();
            }
            // Never call setBlock/wake inside onPlace: LevelChunk overwrites
            // the BlockEntity cached state after onPlace, desyncing it from
            // the world state. Defer to the next server tick instead.
            AutoCrafterEvents.requestWake(server, pos);
        }
    }

    @Override
    public void neighborChanged(BlockState state, Level level, BlockPos pos, Block block,
                                BlockPos fromPos, boolean isMoving) {
        super.neighborChanged(state, level, pos, block, fromPos, isMoving);
        if (!level.isClientSide && level instanceof ServerLevel server
            && level.getBlockEntity(pos) instanceof AutoCrafterPipeBlockEntity be) {
            be.onNeighborChanged(server, fromPos);
        }
    }

    @Override
    public void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState,
                         boolean isMoving) {
        if (!state.is(newState.getBlock()) && level instanceof ServerLevel server
            && level.getBlockEntity(pos) instanceof AutoCrafterPipeBlockEntity be) {
            be.dropContents(server);
        }
        super.onRemove(state, level, pos, newState, isMoving);
    }

    @Override
    public InteractionResult use(BlockState state, Level level, BlockPos pos, Player player,
                                 InteractionHand hand, BlockHitResult hit) {
        if (level.isClientSide) {
            return InteractionResult.SUCCESS;
        }
        if (level instanceof ServerLevel server && player instanceof ServerPlayer serverPlayer
            && level.getBlockEntity(pos) instanceof AutoCrafterPipeBlockEntity be) {
            NetworkHooks.openScreen(serverPlayer,
                new SimpleMenuProvider((id, inventory, p) -> new AutoCrafterMenu(id, inventory, pos),
                    Component.translatable("container.linepipes.autocrafter")),
                buffer -> AutoCrafterMenu.writeSnapshot(server, pos, be, buffer));
            return InteractionResult.CONSUME;
        }
        return InteractionResult.PASS;
    }
}
