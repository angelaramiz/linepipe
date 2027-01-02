package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Item of the recipe controller port (H10-F7). Right-clicking a machine face
 * places the controller directly against that face, facing the machine.
 */
public class RecipeControllerItem extends BlockItem {
    public RecipeControllerItem(Block block, Item.Properties properties) {
        super(block, properties);
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos clickedPos = context.getClickedPos();
        BlockState clickedState = level.getBlockState(clickedPos);
        if (isMachineCandidate(clickedState)) {
            Direction clickedFace = context.getClickedFace();
            BlockPos placePos = clickedPos.relative(clickedFace);
            if (!level.isLoaded(placePos) || !level.getBlockState(placePos).canBeReplaced()) {
                return InteractionResult.CONSUME;
            }
            if (level.isClientSide) {
                return InteractionResult.sidedSuccess(true);
            }
            BlockState placed = LinePipes.RECIPE_CONTROLLER.get().defaultBlockState()
                .setValue(RecipeControllerBlock.FACING, clickedFace.getOpposite());
            level.setBlock(placePos, placed, Block.UPDATE_ALL);
            if (level.getBlockEntity(placePos) instanceof RecipeControllerBlockEntity be) {
                be.refreshDetection();
            }
            if (context.getPlayer() != null && !context.getPlayer().getAbilities().instabuild) {
                context.getItemInHand().shrink(1);
            }
            level.playSound(null, placePos, SoundEvents.ITEM_FRAME_ADD_ITEM, SoundSource.BLOCKS,
                0.7F, 1.1F);
            if (context.getPlayer() != null) {
                context.getPlayer().displayClientMessage(
                    net.minecraft.network.chat.Component.translatable("linepipes.message.controller_placed",
                        clickedState.getBlock().getName()), true);
            }
            return InteractionResult.CONSUME;
        }
        return super.useOn(context);
    }

    private static boolean isMachineCandidate(BlockState state) {
        if (state.isAir() || state.getBlock() instanceof PipeBlock
            || state.getBlock() instanceof RecipeControllerBlock) {
            return false;
        }
        return true;
    }
}
