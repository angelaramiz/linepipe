package com.connie.linepipes;

import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;

/**
 * Tuberia de items de Hierro: anade la propiedad {@code rust}
 * ({@link IronOxidation}: new/oxidized/corroded) que solo existe en este tier.
 * Las tuberias de Oro, Netherita y Cobre conservan su tabla de estados; el
 * Hierro viejo sin la propiedad carga como NEW por defecto.
 */
public class IronPipeBlock extends PipeBlock {
    public IronPipeBlock(Properties properties, PipeTier tier, PipeThickness thickness) {
        super(properties, tier, thickness);
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        super.createBlockStateDefinition(builder);
        builder.add(RUST);
        builder.add(WAXED);
    }
}
