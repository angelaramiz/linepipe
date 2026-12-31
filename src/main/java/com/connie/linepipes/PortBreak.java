package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.event.entity.player.PlayerInteractEvent;
import net.minecraftforge.fml.DistExecutor;

/**
 * H8 v1.2.8: el puerto es independiente de la tuberia al romperlo. Un clic
 * izquierdo sobre el collar del puerto lo desinstala (y suelta su item) sin
 * romper la tuberia; el resto de la tuberia se rompe con normalidad.
 * En cliente se cancela el minado si el rayo apunta al puerto; en servidor se
 * valida con el pick del jugador y se desinstala una sola vez.
 */
public final class PortBreak {
    /** Tras quitar el puerto por red, ignora el block_dig vanilla de ese clic. */
    private static final Map<UUID, Suppression> SUPPRESS = new ConcurrentHashMap<>();

    private record Suppression(BlockPos pos, long untilTick) {
    }

    private PortBreak() {
    }

    public static void onLeftClick(PlayerInteractEvent.LeftClickBlock event) {
        if (event.getLevel().isClientSide()) {
            DistExecutor.unsafeRunWhenOn(Dist.CLIENT, () -> () -> PortBreakClient.cancelIfPort(event));
            return;
        }
        if (event.getAction() != PlayerInteractEvent.LeftClickBlock.Action.START) {
            return;
        }
        Player player = event.getEntity();
        Level level = event.getLevel();
        BlockPos pos = event.getPos();
        BlockState state = level.getBlockState(pos);
        boolean itemPipe = state.getBlock() instanceof PipeBlock;
        boolean liquidPipe = state.getBlock() instanceof LiquidPipeBlock;
        if (!itemPipe && !liquidPipe) {
            SUPPRESS.remove(player.getUUID());
            return;
        }
        Suppression suppression = SUPPRESS.get(player.getUUID());
        if (suppression != null) {
            if (suppression.pos.equals(pos) && level.getGameTime() <= suppression.untilTick) {
                // El cliente Forge cancela el evento pero igualmente manda su
                // block_dig START del clic: ya quitamos el puerto por red, asi
                // que este paquete no debe romper la tuberia.
                event.setCanceled(true);
                event.setUseBlock(net.minecraftforge.eventbus.api.Event.Result.DENY);
                event.setUseItem(net.minecraftforge.eventbus.api.Event.Result.DENY);
                return;
            }
            if (level.getGameTime() > suppression.untilTick) {
                SUPPRESS.remove(player.getUUID(), suppression);
            }
        }
        HitResult pick = player.pick(6.0D, 1.0F, false);
        if (!(pick instanceof BlockHitResult blockHit) || !blockHit.getBlockPos().equals(pos)) {
            return;
        }
        PipeHitTest.Hit hit = PipeHitTest.test(state, level, pos, blockHit.getLocation(),
            blockHit.getDirection());
        if (!hit.isPort() || hit.direction() == null) {
            return;
        }
        event.setCanceled(true);
        uninstallAt(level, pos, hit.direction());
    }

    /** Peticion del cliente Forge (cancela el minado y manda este paquete). */
    public static void handleClientRequest(ServerPlayer player, BlockPos pos, Direction face) {
        Level level = player.level();
        if (player.isSpectator() || face == null || !level.isLoaded(pos)) {
            return;
        }
        if (player.distanceToSqr(pos.getX() + 0.5D, pos.getY() + 0.5D, pos.getZ() + 0.5D) > 36.0D) {
            return;
        }
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock) && !(state.getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        if (state.getBlock() instanceof PipeBlock
            && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe
            && pipe.hasPort(face)) {
            SUPPRESS.put(player.getUUID(), new Suppression(pos.immutable(), level.getGameTime() + 5));
            uninstallAt(level, pos, face);
        } else if (state.getBlock() instanceof LiquidPipeBlock
            && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity liquid
            && liquid.hasPort(face)) {
            SUPPRESS.put(player.getUUID(), new Suppression(pos.immutable(), level.getGameTime() + 5));
            uninstallAt(level, pos, face);
        }
    }

    private static void uninstallAt(Level level, BlockPos pos, Direction face) {
        boolean removed = false;
        if (level.getBlockEntity(pos) instanceof PipeBlockEntity pipe && pipe.hasPort(face)) {
            pipe.uninstallPort(level, face, null);
            removed = true;
        } else if (level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity liquid
            && liquid.hasPort(face)) {
            liquid.uninstallPort(level, face, null);
            removed = true;
        }
        if (removed) {
            level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM, SoundSource.BLOCKS, 0.7F, 1.0F);
        }
    }
}
