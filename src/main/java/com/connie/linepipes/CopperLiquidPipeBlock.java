package com.connie.linepipes;

import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;

/** Tuberia de liquidos de Cobre: oxidacion (4 etapas) y encerado con panal. */
public class CopperLiquidPipeBlock extends LiquidPipeBlock {
    public CopperLiquidPipeBlock(Properties properties, PipeTier tier, PipeThickness thickness) {
        super(properties, tier, thickness);
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        super.createBlockStateDefinition(builder);
        builder.add(OXIDATION);
        builder.add(WAXED);
    }
}
