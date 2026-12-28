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

/** Item de bloque de una tuberia inalambrica, con tooltip de alcance y emparejamiento. */
public class WirelessPipeItem extends BlockItem {
    private final WirelessRange range;

    public WirelessPipeItem(Block block, Properties properties, WirelessRange range) {
        super(block, properties);
        this.range = range == null ? WirelessRange.T1 : range;
    }

    public WirelessRange range() {
        return range;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.wireless").withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.wireless_range", range.label())
            .withStyle(ChatFormatting.DARK_GRAY));
    }
}
