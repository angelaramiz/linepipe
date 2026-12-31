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
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;

/**
 * Tuberia Ender (H7-F1): una sola familia sin metal de grosor 1x (con puertos,
 * flechas, filtros y buffer) que puede enlazarse a otra tuberia Ender para
 * transportar items sin tuberia fisica entre ambas. El tier de alcance T1..T5
 * vive en el bloque; no cambia el grosor lineal. Las conexiones fisicas con
 * tuberias de cualquier metal se conservan (sin mezclar metales en una misma
 * red); una red solo Ender usa la velocidad Ender documentada en
 * {@link #ENDER_TIER}.
 *
 * <p>Emparejamiento: clic derecho con Perla de Ender sobre A y luego sobre B;
 * agachado + clic derecho con perla desenlaza. Sin puerto instalado en una
 * cara la tuberia sigue sin conectarse a contenedores.
 */
public class WirelessPipeBlock extends PipeBlock {
    /**
     * Velocidad de una red formada solo por tuberias Ender: el throughput
     * Netherite (32 items/ciclo, 64 items/s a ciclo de 10 ticks), con filtros
     * y reglas de LineNetwork intactos. Cuando una tuberia Ender esta unida
     * fisicamente a una linea de metal, la red conserva la velocidad y reglas
     * del metal de esa linea (Cobre con su oxidacion, Hierro con Round-Robin,
     * Oro con impulso de 5 ticks o Netherita), sin mezclar metales distintos.
     */
    public static final PipeTier ENDER_TIER = PipeTier.NETHERITE;

    private final WirelessRange range;

    public WirelessPipeBlock(Properties properties, WirelessRange range) {
        super(properties, ENDER_TIER, PipeThickness.NORMAL);
        this.range = range == null ? WirelessRange.T1 : range;
    }

    /** Constructor legado H5-F1: el metal se ignora, la familia Ender no tiene metal. */
    public WirelessPipeBlock(Properties properties, PipeTier tier, WirelessRange range) {
        this(properties, range);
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
        if (held.isEmpty() && !player.isShiftKeyDown()
            && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            // Clic derecho en el puerto -> GUI del puerto (super.use).
            // Clic derecho en el cuerpo/brazos de la Ender -> GUI de la Ender.
            PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit);
            if (!pointed.isPort()) {
                if (level.isClientSide) {
                    return InteractionResult.SUCCESS;
                }
                if (player instanceof ServerPlayer serverPlayer) {
                    openEnderScreen(serverPlayer, pos);
                }
                return InteractionResult.CONSUME;
            }
        }
        return super.use(state, level, pos, player, hand, hit);
    }

    @Override
    public void setPlacedBy(Level level, BlockPos pos, BlockState state, @Nullable LivingEntity placer,
                            ItemStack stack) {
        super.setPlacedBy(level, pos, state, placer, stack);
        if (!level.isClientSide && placer instanceof Player player
            && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            pipe.setWirelessOwner(player.getUUID());
            if (level instanceof ServerLevel server) {
                WirelessLinks.registerEndpoint(server, pos);
            }
        }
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
