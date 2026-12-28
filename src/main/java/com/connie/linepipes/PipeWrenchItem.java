package com.connie.linepipes;

import java.util.List;
import java.util.function.Predicate;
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
 * steers where the line sends things. On liquid pipes (H6-F1) the same wrench
 * turns the arrow, which switches the port between extraction (in) and
 * insertion (out); Shift + right-click removes the port or disconnects the face.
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
        boolean liquid = state.getBlock() instanceof LiquidPipeBlock;
        if (!(state.getBlock() instanceof PipeBlock) && !liquid) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        if (!level.isClientSide) {
            if (liquid) {
                if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
                    return InteractionResult.CONSUME;
                }
                return useOnLiquid(level, pos, state, context, player, pipe);
            }
            if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
                return InteractionResult.CONSUME;
            }
            Direction clickedFace = context.getClickedFace();
            Vec3 center = Vec3.atCenterOf(pos);
            Vec3 hit = context.getClickLocation();
            Direction arm = targetArm(state,
                dir -> state.getValue(PipeBlock.CONNECTIONS.get(dir)),
                pipe::isDisconnected, center, hit, clickedFace);
            if (player != null && player.isShiftKeyDown()) {
                // Sneak + wrench: an installed port on the target face still comes
                // off first (legacy behaviour and item return); without a port it
                // toggles the manual disconnection of that face.
                Direction port = portTarget(pipe::hasPort, pos, clickedFace, arm, hit);
                if (port != null) {
                    pipe.uninstallPort(level, port, player);
                    level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                        SoundSource.BLOCKS, 0.7F, 1.0F);
                    player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                        Component.translatable("linepipes.face." + port.getName())), true);
                    return InteractionResult.CONSUME;
                }
                if (arm == null) {
                    player.displayClientMessage(
                        Component.translatable("linepipes.message.wrench_no_arm"), true);
                    return InteractionResult.CONSUME;
                }
                boolean disconnected = PipeBlock.toggleManualConnection(level, pos, arm);
                level.playSound(null, pos, SoundEvents.LEVER_CLICK, SoundSource.BLOCKS,
                    0.6F, disconnected ? 0.8F : 1.1F);
                player.displayClientMessage(Component.translatable(
                    disconnected ? "linepipes.message.face_disconnected"
                        : "linepipes.message.face_reconnected",
                    Component.translatable("linepipes.face." + arm.getName())), true);
                return InteractionResult.CONSUME;
            }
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
                if (pipe.hasPort(arm)) {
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

    private InteractionResult useOnLiquid(Level level, BlockPos pos, BlockState state,
                                          UseOnContext context, @Nullable Player player,
                                          LiquidPipeBlockEntity pipe) {
        Direction clickedFace = context.getClickedFace();
        Vec3 center = Vec3.atCenterOf(pos);
        Vec3 hit = context.getClickLocation();
        Direction arm = targetArm(state,
            dir -> state.getValue(LiquidPipeBlock.ARMS.get(dir)).connected(),
            pipe::isDisconnected, center, hit, clickedFace);
        if (player != null && player.isShiftKeyDown()) {
            Direction port = portTarget(pipe::hasPort, pos, clickedFace, arm, hit);
            if (port != null) {
                pipe.uninstallPort(level, port, player);
                level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                    SoundSource.BLOCKS, 0.7F, 1.0F);
                player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                    Component.translatable("linepipes.face." + port.getName())), true);
                return InteractionResult.CONSUME;
            }
            if (arm == null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.wrench_no_arm"), true);
                return InteractionResult.CONSUME;
            }
            boolean disconnected = LiquidPipeBlock.toggleManualConnection(level, pos, arm);
            level.playSound(null, pos, SoundEvents.LEVER_CLICK, SoundSource.BLOCKS,
                0.6F, disconnected ? 0.8F : 1.1F);
            player.displayClientMessage(Component.translatable(
                disconnected ? "linepipes.message.face_disconnected"
                    : "linepipes.message.face_reconnected",
                Component.translatable("linepipes.face." + arm.getName())), true);
            return InteractionResult.CONSUME;
        }
        if (arm == null) {
            if (player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.wrench_no_arm"), true);
            }
            return InteractionResult.CONSUME;
        }
        ArmState current = state.getValue(LiquidPipeBlock.ARMS.get(arm));
        FlowArrow next = current.arrow().next();
        LiquidPipeBlock.setArrow(level, pos, arm, next);
        level.playSound(null, pos, SoundEvents.SPYGLASS_USE,
            SoundSource.BLOCKS, 0.6F, 1.35F);
        if (player != null) {
            Component message = Component.translatable("linepipes.message.arrow",
                Component.translatable("linepipes.face." + arm.getName()), next.label());
            if (pipe.hasPort(arm)) {
                Component mode = Component.translatable(next == FlowArrow.IN
                    ? "linepipes.mode.pull" : "linepipes.mode.push");
                message = Component.translatable("linepipes.message.arrow_mode",
                    Component.translatable("linepipes.face." + arm.getName()),
                    next.label(), mode);
            }
            player.displayClientMessage(message, true);
        }
        return InteractionResult.CONSUME;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.pipe_wrench")
            .withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.pipe_wrench_liquid")
            .withStyle(ChatFormatting.DARK_AQUA));
    }

    /**
     * Installed port a sneak click should remove: the clicked face when it has
     * a port, otherwise the target arm's port. Only when no arm can be targeted
     * (orphaned port on a pipe without arms) it falls back to the nearest port.
     */
    @Nullable
    private static Direction portTarget(Predicate<Direction> hasPort, BlockPos pos,
                                        Direction clickedFace, @Nullable Direction arm, Vec3 hit) {
        if (hasPort.test(clickedFace)) {
            return clickedFace;
        }
        if (arm != null) {
            return hasPort.test(arm) ? arm : null;
        }
        // Sin brazo apuntable: el puerto instalado mas cercano al punto de clic.
        return nearestPort(hasPort, pos, hit);
    }

    @Nullable
    private static Direction nearestPort(Predicate<Direction> hasPort, BlockPos pos, Vec3 hit) {
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        Vec3 center = Vec3.atCenterOf(pos);
        for (Direction direction : Direction.values()) {
            if (!hasPort.test(direction)) {
                continue;
            }
            Vec3 face = center.add(direction.getStepX() * 0.5, direction.getStepY() * 0.5,
                direction.getStepZ() * 0.5);
            double distance = hit.distanceToSqr(face);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = direction;
            }
        }
        return best;
    }

    /**
     * Arm the wrench should act on: the clicked face when it is a connected arm
     * or a face manually disconnected with the wrench, otherwise the closest of
     * those arms to the point that was clicked. Including manually disconnected
     * faces lets a second Shift + click find and reconnect them.
     */
    @Nullable
    private static Direction targetArm(BlockState state, Predicate<Direction> connected,
                                       Predicate<Direction> disconnected,
                                       Vec3 center, Vec3 hit, Direction clickedFace) {
        if (isArm(connected, disconnected, clickedFace)) {
            return clickedFace;
        }
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        for (Direction direction : Direction.values()) {
            if (!isArm(connected, disconnected, direction)) {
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

    private static boolean isArm(Predicate<Direction> connected, Predicate<Direction> disconnected,
                                 Direction direction) {
        return connected.test(direction) || disconnected.test(direction);
    }
}
