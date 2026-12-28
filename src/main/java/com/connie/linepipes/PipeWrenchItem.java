package com.connie.linepipes;

import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.phys.Vec3;

/**
 * Copper wrench: right-click a pipe arm to turn its arrow by hand.
 *
 * <p>The clicked arm flips between pointing away from the junction (out:
 * items leave the junction through it) and pointing towards it (in: items
 * enter the junction through it). Items follow the arrows, so the wrench
 * steers where the line sends things.
 */
public class PipeWrenchItem extends Item {
    public PipeWrenchItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos pos = context.getClickedPos();
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock)) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        if (!level.isClientSide) {
            // Sneak + wrench removes the installed port and returns its tier item.
            if (player != null && player.isShiftKeyDown()) {
                if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
                    return InteractionResult.CONSUME;
                }
                Direction port = PipeBlock.installedPortFor(pipe, context.getClickedFace(),
                    context.getClickLocation());
                if (port == null) {
                    player.displayClientMessage(
                        Component.translatable("linepipes.message.no_port"), true);
                    return InteractionResult.CONSUME;
                }
                pipe.uninstallPort(level, port, player);
                level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                    SoundSource.BLOCKS, 0.7F, 1.0F);
                player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                    Component.translatable("linepipes.face." + port.getName())), true);
                return InteractionResult.CONSUME;
            }
            Direction arm = targetArm(state, Vec3.atCenterOf(pos),
                context.getClickLocation(), context.getClickedFace());
            if (arm == null) {
                if (player != null) {
                    player.displayClientMessage(
                        Component.translatable("linepipes.message.wrench_no_arm"), true);
                }
                return InteractionResult.CONSUME;
            }
            EnumProperty<FlowArrow> property = PipeBlock.ARROWS.get(arm);
            FlowArrow next = state.getValue(property).next();
            PipeBlock.setArrow(level, pos, arm, next);
            level.playSound(null, pos, SoundEvents.SPYGLASS_USE,
                SoundSource.BLOCKS, 0.6F, 1.35F);
            if (player != null) {
                Component message = Component.translatable("linepipes.message.arrow",
                    Component.translatable("linepipes.face." + arm.getName()),
                    next.label());
                if (level.getBlockEntity(pos) instanceof PipeBlockEntity pipe && pipe.hasPort(arm)) {
                    Component mode = Component.translatable(next == FlowArrow.IN
                        ? "linepipes.mode.pull" : "linepipes.mode.push");
                    message = Component.translatable("linepipes.message.arrow_mode",
                        Component.translatable("linepipes.face." + arm.getName()),
                        next.label(), mode);
                }
                player.displayClientMessage(message, true);
            }
        }
        return InteractionResult.sidedSuccess(level.isClientSide);
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.pipe_wrench")
            .withStyle(ChatFormatting.GRAY));
    }

    /**
     * Arm the wrench should turn: the clicked face when it is a connected arm,
     * otherwise the connected arm closest to the point that was clicked.
     */
    @Nullable
    private static Direction targetArm(BlockState state, Vec3 center, Vec3 hit, Direction clickedFace) {
        if (state.getValue(PipeBlock.CONNECTIONS.get(clickedFace))) {
            return clickedFace;
        }
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        for (Direction direction : Direction.values()) {
            if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                continue;
            }
            Vec3 axis = Vec3.atLowerCornerOf(direction.getNormal());
            double along = Math.max(0.0, Math.min(0.5, hit.subtract(center).dot(axis)));
            double distance = hit.distanceToSqr(center.add(axis.scale(along)));
            if (distance < bestDistance) {
                bestDistance = distance;
                best = direction;
            }
        }
        return best;
    }
}
