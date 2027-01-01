package com.connie.linepipes;

import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;

/** Tuberia de liquidos de Oro: anade la propiedad de desgaste abrasivo {@code wear}. */
public class GoldLiquidPipeBlock extends LiquidPipeBlock {
    public GoldLiquidPipeBlock(Properties properties, PipeTier tier, PipeThickness thickness) {
        super(properties, tier, thickness);
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        super.createBlockStateDefinition(builder);
        builder.add(GOLD_WEAR);
    }
}
