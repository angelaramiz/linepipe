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
 * Connection port item of one material tier. Right-click a pipe face that
 * touches an inventory to install the port there (and open its screen). Any
 * port tier can be installed on any pipe tier; the lowest of pipe tier, source
 * port tier and sink port tier limits the transfer. An inventory only
 * exchanges items with the pipe through an installed port.
 *
 * <p>Installing on a face that already has a port is rejected with a clear
 * message; the existing port, its tier and its filters stay untouched.
 *
 * <p>With an empty hand: right-click an installed port opens its screen;
 * sneak-right-click removes it and returns the installed port item.
 */
public class PortItem extends Item {
    private final PipeTier tier;

    public PortItem(Properties properties, PipeTier tier) {
        super(properties);
        this.tier = tier == null ? PipeTier.COPPER : tier;
    }

    public PortItem(Properties properties) {
        this(properties, PipeTier.COPPER);
    }

    public PipeTier tier() {
        return tier;
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos pos = context.getClickedPos();
        BlockState state = level.getBlockState(pos);
        if (state.getBlock() instanceof LiquidPipeBlock) {
            return useOnLiquidPipe(context, level, pos);
        }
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
        if (pipe.hasPort(face)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
        if (!pipe.installPort(face, tier)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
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
        if (player instanceof ServerPlayer serverPlayer) {
            PipeBlock.openPortScreen(serverPlayer, pos, face);
        }
        return InteractionResult.CONSUME;
    }

    /** Instala el mismo item de puerto en una tuberia de liquidos junto a un tanque. */
    private InteractionResult useOnLiquidPipe(UseOnContext context, Level level, BlockPos pos) {
        if (level.isClientSide) {
            return InteractionResult.sidedSuccess(true);
        }
        if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        Direction face = LiquidPipeBlock.fluidFaceFor(level, pos, context.getClickedFace(),
            context.getClickLocation());
        if (face == null) {
            if (player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.port_needs_fluid_tank"), true);
            }
            return InteractionResult.CONSUME;
        }
        if (pipe.hasPort(face)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
        if (!pipe.installPort(face, tier)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
        if (player != null && !player.getAbilities().instabuild) {
            context.getItemInHand().shrink(1);
        }
        level.playSound(null, pos, SoundEvents.ITEM_FRAME_ADD_ITEM,
            SoundSource.BLOCKS, 0.7F, 1.15F);
        if (player != null) {
            Component tank = level.getBlockState(pos.relative(face)).getBlock().getName();
            player.displayClientMessage(Component.translatable(
                "linepipes.message.fluid_port_installed",
                Component.translatable("linepipes.face." + face.getName()), tank,
                tier.label()), true);
        }
        return InteractionResult.CONSUME;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.port")
            .withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.port.stats",
                tier.label(), tier.filterSlots(), tier.itemsPerSecond())
            .withStyle(ChatFormatting.DARK_GRAY));
    }
}
