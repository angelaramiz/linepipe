package com.connie.linepipes;

import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;

/** Item de una tuberia de liquidos multi-canal (H6-F1). */
public class LiquidPipeItem extends BlockItem {
    public LiquidPipeItem(Block block, Properties properties) {
        super(block, properties);
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.liquid")
            .withStyle(ChatFormatting.GRAY));
        if (getBlock() instanceof LiquidPipeBlock pipe) {
            tooltip.add(Component.translatable("linepipes.tooltip.liquid_stats",
                    pipe.tier().label(), Component.translatable(pipe.thickness().translationKey()),
                    pipe.thickness().liquidChannels(), pipe.tier().fluidPerCycleAtThickness(
                        pipe.thickness().multiplier()),
                    pipe.tier().fluidBufferAtThickness(pipe.thickness().multiplier()))
                .withStyle(ChatFormatting.DARK_AQUA));
        }
    }
}
