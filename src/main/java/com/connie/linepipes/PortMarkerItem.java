package com.connie.linepipes;

import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraftforge.common.capabilities.ForgeCapabilities;

/**
 * Reusable add-on applied to an inventory block (chest, barrel, machine).
 *
 * <p>Right-click on the block cycles its role: INPUT, OUTPUT, unmarked.
 * While marked, every pipe face touching that inventory obeys the role
 * instead of its own auto/pull/push mode (an off face stays off).
 */
public class PortMarkerItem extends Item {
    public PortMarkerItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResult onItemUseFirst(ItemStack stack, UseOnContext context) {
        Level level = context.getLevel();
        if (level.isClientSide) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        BlockPos pos = context.getClickedPos();
        BlockEntity be = level.getBlockEntity(pos);
        if (!(level instanceof ServerLevel server) || be == null || !hasItemHandler(be)) {
            if (player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.not_inventory"), true);
            }
            return InteractionResult.PASS;
        }
        PortMarks marks = PortMarks.get(server);
        PortRole next = PortRole.next(marks.roleAt(pos));
        marks.setRole(pos, next);
        PipeBlock.refreshVisualsAround(server, pos);
        if (player != null) {
            Component message = switch (next) {
                case INPUT -> Component.translatable("linepipes.message.marked_input");
                case OUTPUT -> Component.translatable("linepipes.message.marked_output");
                default -> Component.translatable("linepipes.message.mark_cleared");
            };
            player.displayClientMessage(message, true);
        }
        return InteractionResult.SUCCESS;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.port_marker")
            .withStyle(ChatFormatting.GRAY));
    }

    /** True when the block stores items on at least one side. */
    public static boolean hasItemHandler(@Nullable BlockEntity be) {
        if (be == null) {
            return false;
        }
        for (Direction direction : Direction.values()) {
            if (be.getCapability(ForgeCapabilities.ITEM_HANDLER, direction).isPresent()) {
                return true;
            }
        }
        return be.getCapability(ForgeCapabilities.ITEM_HANDLER, null).isPresent();
    }
}
