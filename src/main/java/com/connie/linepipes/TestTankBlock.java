package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraftforge.fluids.FluidUtil;

/**
 * Tanque de prueba H6-F1: bloque auxiliar con 4 tanques internos de 16 000 mB
 * cada uno que expone {@code ForgeCapabilities.FLUID_HANDLER}. Sirve para
 * probar las tuberias de liquidos en servidor y en runClient; con un cubo en
 * la mano se llena o vacia como un tanque Forge normal y los comandos
 * {@code /linepipes tank fill|empty|info} permiten prepararlo desde consola.
 */
public class TestTankBlock extends BaseEntityBlock {
    public TestTankBlock(Properties properties) {
        super(properties);
    }

    @Override
    public RenderShape getRenderShape(BlockState state) {
        return RenderShape.MODEL;
    }

    @Nullable
    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new TestTankBlockEntity(pos, state);
    }

    @Override
    public InteractionResult use(BlockState state, Level level, BlockPos pos, Player player,
                                 InteractionHand hand, BlockHitResult hit) {
        if (level.isClientSide) {
            return InteractionResult.SUCCESS;
        }
        if (player == null) {
            return InteractionResult.PASS;
        }
        boolean handled = FluidUtil.interactWithFluidHandler(player, hand, level, pos,
            hit.getDirection());
        return handled ? InteractionResult.CONSUME : InteractionResult.PASS;
    }
}
