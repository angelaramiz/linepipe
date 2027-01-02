package com.connie.linepipes;

import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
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

import java.util.List;
import javax.annotation.Nullable;

/**
 * Installable logic gate item (H10-F1 / H9-F1). Right-click a pipe face to
 * install it; the gate keeps its configuration on the pipe block entity and is
 * returned as the same tier item when removed (never duplicating items).
 */
public class GateItem extends Item {
    private final GateTier tier;

    public GateItem(Properties properties, GateTier tier) {
        super(properties);
        this.tier = tier == null ? GateTier.COPPER : tier;
    }

    public GateTier tier() {
        return tier;
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos pos = context.getClickedPos();
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock)
            || level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity) {
            return InteractionResult.PASS;
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        Direction face = context.getClickedFace();
        if (level.isClientSide) {
            return InteractionResult.sidedSuccess(true);
        }
        if (pipe.hasGate(face)) {
            if (player instanceof ServerPlayer serverPlayer) {
                PipeBlock.openGateScreen(serverPlayer, pos, face);
            }
            return InteractionResult.CONSUME;
        }
        if (!pipe.installGate(face, tier)) {
            return InteractionResult.CONSUME;
        }
        if (player != null && !player.getAbilities().instabuild) {
            context.getItemInHand().shrink(1);
        }
        level.playSound(null, pos, SoundEvents.ITEM_FRAME_ADD_ITEM, SoundSource.BLOCKS, 0.7F, 1.15F);
        if (player != null) {
            player.displayClientMessage(Component.translatable("linepipes.message.gate_installed",
                Component.translatable("linepipes.face." + face.getName()), tier.label()), true);
        }
        return InteractionResult.CONSUME;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level, List<Component> tooltip,
                                TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.gate.tier", tier.label())
            .withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.gate.capacity", tier.maxConditions())
            .withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.gate.use")
            .withStyle(ChatFormatting.DARK_GRAY));
    }
}
