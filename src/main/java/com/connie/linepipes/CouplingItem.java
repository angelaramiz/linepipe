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
import net.minecraft.world.level.block.state.BlockState;

/**
 * Modulo de acople de items o de liquidos (H8-F1/F2). Se instala con clic
 * derecho en la cara de una tuberia de su familia que toca una tuberia vecina
 * de la misma familia (items/Ender o liquidos); tambien se puede apuntar desde
 * el otro lado de la union. El tier limita el grosor maximo de ambos lados y
 * todos los tiers unen metales distintos. Un modulo por union; rechaza sin
 * consumir familia incorrecta, tier insuficiente, duplicado o cara con puerto.
 */
public class CouplingItem extends Item {
    private final boolean liquid;
    private final int tier;

    public CouplingItem(Properties properties, boolean liquid, int tier) {
        super(properties);
        this.liquid = liquid;
        this.tier = Math.max(1, Math.min(liquid ? PipeCouplings.MAX_LIQUID_TIER
            : PipeCouplings.MAX_ITEM_TIER, tier));
    }

    public boolean liquid() {
        return liquid;
    }

    public int tier() {
        return tier;
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos pos = context.getClickedPos();
        BlockState state = level.getBlockState(pos);
        boolean matches = liquid ? state.getBlock() instanceof LiquidPipeBlock
            : state.getBlock() instanceof PipeBlock;
        if (!matches) {
            // Familia equivocada: no consume ni instala.
            return InteractionResult.PASS;
        }
        if (level.isClientSide) {
            return InteractionResult.sidedSuccess(true);
        }
        Player player = context.getPlayer();
        PipeHitTest.Hit pointed = PipeHitTest.test(state, context);
        Direction face = pointed.direction();
        if (face == null) {
            return InteractionResult.PASS;
        }
        BlockPos neighborPos = pos.relative(face);
        BlockState neighborState = level.getBlockState(neighborPos);
        boolean neighborMatches = liquid ? neighborState.getBlock() instanceof LiquidPipeBlock
            : neighborState.getBlock() instanceof PipeBlock;
        if (!neighborMatches) {
            message(player, "linepipes.message.coupling_needs_neighbor");
            return InteractionResult.CONSUME;
        }
        int ownTier = liquid ? PipeCouplings.activeLiquidTier(level, pos, face)
            : PipeCouplings.activeItemTier(level, pos, face);
        // activeX incluye el acople de la vecina en la cara opuesta.
        if (ownTier > 0 || ownCoupling(level, pos, face) || ownCoupling(level, neighborPos, face.getOpposite())) {
            message(player, "linepipes.message.coupling_duplicate");
            return InteractionResult.CONSUME;
        }
        boolean hasPort = liquid
            ? hasPortLiquid(level, pos, face) || hasPortLiquid(level, neighborPos, face.getOpposite())
            : hasPortItem(level, pos, face) || hasPortItem(level, neighborPos, face.getOpposite());
        if (hasPort) {
            message(player, "linepipes.message.coupling_face_has_port");
            return InteractionResult.CONSUME;
        }
        PipeThickness ownThickness = liquid ? ((LiquidPipeBlock) state.getBlock()).thickness()
            : ((PipeBlock) state.getBlock()).thickness();
        PipeThickness otherThickness = liquid ? ((LiquidPipeBlock) neighborState.getBlock()).thickness()
            : ((PipeBlock) neighborState.getBlock()).thickness();
        if (!(liquid ? PipeCouplings.tierFitsLiquid(tier, ownThickness) && PipeCouplings.tierFitsLiquid(tier, otherThickness)
            : PipeCouplings.tierFits(tier, ownThickness) && PipeCouplings.tierFits(tier, otherThickness))) {
            message(player, "linepipes.message.coupling_tier_too_small");
            return InteractionResult.CONSUME;
        }
        boolean installed;
        if (liquid) {
            if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
                return InteractionResult.PASS;
            }
            installed = pipe.installCoupling(face, tier);
        } else {
            if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
                return InteractionResult.PASS;
            }
            installed = pipe.installCoupling(face, tier);
        }
        if (!installed) {
            message(player, "linepipes.message.coupling_duplicate");
            return InteractionResult.CONSUME;
        }
        if (player != null && !player.getAbilities().instabuild) {
            context.getItemInHand().shrink(1);
        }
        level.playSound(null, pos, SoundEvents.ITEM_FRAME_ADD_ITEM,
            SoundSource.BLOCKS, 0.7F, 1.15F);
        if (player != null) {
            player.displayClientMessage(Component.translatable(
                liquid ? "linepipes.message.liquid_coupling_installed"
                    : "linepipes.message.item_coupling_installed",
                Component.translatable("linepipes.face." + face.getName()),
                Component.translatable("linepipes.coupling.tier", tier)), true);
        }
        return InteractionResult.CONSUME;
    }

    private static boolean ownCoupling(Level level, BlockPos pos, Direction face) {
        if (level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            return pipe.couplingTier(face) > 0;
        }
        if (level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe) {
            return pipe.couplingTier(face) > 0;
        }
        return false;
    }

    private static boolean hasPortItem(Level level, BlockPos pos, Direction face) {
        return level.getBlockEntity(pos) instanceof PipeBlockEntity pipe && pipe.hasPort(face);
    }

    private static boolean hasPortLiquid(Level level, BlockPos pos, Direction face) {
        return level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe && pipe.hasPort(face);
    }

    private static void message(@Nullable Player player, String key) {
        if (player != null) {
            player.displayClientMessage(Component.translatable(key), true);
        }
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable(liquid ? "linepipes.tooltip.liquid_coupling"
            : "linepipes.tooltip.item_coupling").withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.coupling_stats",
            tier, PipeThickness.values()[Math.min(PipeCouplings.maxThicknessOrdinal(tier),
                PipeThickness.values().length - 1)].id()).withStyle(ChatFormatting.DARK_GRAY));
    }
}
