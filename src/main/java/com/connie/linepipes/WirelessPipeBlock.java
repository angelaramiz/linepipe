package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;

/**
 * Tuberia inalambrica (H5-F1): es una tuberia LinePipes normal de grosor 1x
 * (con puertos, flechas, filtros, buffer, oxidacion del Cobre y conexiones
 * fisicas del mismo metal) que ademas puede enlazarse a otra tuberia
 * inalambrica del mismo metal para transportar items sin tuberia fisica entre
 * ambas. El tier de alcance T1..T5 vive en el bloque; no cambia el grosor
 * lineal.
 *
 * <p>Emparejamiento: clic derecho con Perla de Ender sobre A y luego sobre B;
 * agachado + clic derecho con perla desenlaza. Sin puerto instalado en una
 * cara la tuberia sigue sin conectarse a contenedores.
 */
public class WirelessPipeBlock extends PipeBlock {
    private final WirelessRange range;

    public WirelessPipeBlock(Properties properties, PipeTier tier, WirelessRange range) {
        super(properties, tier, PipeThickness.NORMAL);
        this.range = range == null ? WirelessRange.T1 : range;
    }

    public WirelessRange range() {
        return range;
    }

    /**
     * Las tuberias inalambricas solo guardan conexiones y flechas (4096
     * estados por bloque): no oxidan ni se enceran. Asi 20 bloques nuevos no
     * disparan el consumo de memoria del servidor (el Cobre fisico conserva
     * su oxidacion y encerado intactos).
     */
    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        CONNECTIONS.values().forEach(builder::add);
        ARROWS.values().forEach(builder::add);
    }

    @Override
    public InteractionResult use(BlockState state, Level level, BlockPos pos, Player player,
                                 InteractionHand hand, BlockHitResult hit) {
        ItemStack held = player.getItemInHand(hand);
        if (WirelessLinks.isPearl(held)) {
            if (!level.isClientSide && level instanceof ServerLevel server
                && player instanceof ServerPlayer serverPlayer) {
                if (player.isShiftKeyDown()) {
                    if (server.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
                        boolean removed = WirelessLinks.unlink(server, pos, pipe);
                        player.displayClientMessage(Component.translatable(removed
                            ? "linepipes.message.wireless_unlinked"
                            : "linepipes.message.wireless_no_link"), true);
                    }
                } else {
                    WirelessLinks.selectOrLink(serverPlayer, server, pos);
                }
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        if (held.isEmpty() && !player.isShiftKeyDown() && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            // Si hay un puerto instalado, la mano vacia sigue abriendo su GUI;
            // si no lo hay, muestra el estado del enlace inalambrico.
            Direction port = installedPortFor(pipe, hit.getDirection(), hit.getLocation());
            if (port == null) {
                if (!level.isClientSide && level instanceof ServerLevel server) {
                    player.displayClientMessage(WirelessLinks.describe(server, pos, pipe), true);
                }
                return InteractionResult.sidedSuccess(level.isClientSide);
            }
        }
        return super.use(state, level, pos, player, hand, hit);
    }

    @Override
    public void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState,
                         boolean isMoving) {
        if (!level.isClientSide && level instanceof ServerLevel server
            && !state.is(newState.getBlock())
            && server.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            WirelessLinks.onRemoved(server, pos, pipe);
        }
        super.onRemove(state, level, pos, newState, isMoving);
    }
}
