package com.connie.linepipes;

import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Connection port item. Right-click a pipe face that touches an inventory to
 * install a port there (and open its screen). An inventory only exchanges
 * items with the pipe through an installed port.
 *
 * <p>With an empty hand: right-click an installed port opens its screen;
 * sneak-right-click removes it and returns the port item.
 */
public class PortItem extends Item {
    public PortItem(Properties properties) {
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
        if (level.isClientSide) {
            return InteractionResult.sidedSuccess(true);
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        Direction face = PipeBlock.inventoryFaceFor(level, pos, context.getClickedFace(),
            context.getClickLocation());
        if (face == null) {
            if (player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.port_needs_inventory"), true);
            }
            return InteractionResult.CONSUME;
        }
        if (!pipe.hasPort(face)) {
            pipe.setPort(face, true);
            if (player != null && !player.getAbilities().instabuild) {
                context.getItemInHand().shrink(1);
            }
            level.playSound(null, pos, SoundEvents.ITEM_FRAME_ADD_ITEM,
                SoundSource.BLOCKS, 0.7F, 1.15F);
            if (player != null) {
                Component inventory = level.getBlockState(pos.relative(face)).getBlock().getName();
                player.displayClientMessage(Component.translatable("linepipes.message.port_installed",
                    Component.translatable("linepipes.face." + face.getName()), inventory), true);
            }
        }
        if (player instanceof ServerPlayer serverPlayer) {
            PipeBlock.openPortScreen(serverPlayer, pos, face);
        }
        return InteractionResult.CONSUME;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.port")
            .withStyle(ChatFormatting.GRAY));
    }
}
