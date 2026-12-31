package com.connie.linepipes;

import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;
import net.minecraftforge.event.entity.player.PlayerInteractEvent;

/** Lado cliente: evita que minar el collar del puerto danne la tuberia. */
@OnlyIn(Dist.CLIENT)
public final class PortBreakClient {
    private PortBreakClient() {
    }

    static void cancelIfPort(PlayerInteractEvent.LeftClickBlock event) {
        Minecraft minecraft = Minecraft.getInstance();
        if (minecraft.level == null || minecraft.player == null) {
            return;
        }
        if (!(minecraft.hitResult instanceof BlockHitResult blockHit)) {
            return;
        }
        BlockPos pos = event.getPos();
        if (!blockHit.getBlockPos().equals(pos)) {
            return;
        }
        BlockState state = event.getLevel().getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock) && !(state.getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        PipeHitTest.Hit hit = PipeHitTest.test(state, event.getLevel(), pos,
            blockHit.getLocation(), blockHit.getDirection());
        if (hit.isPort() && hit.direction() != null) {
            // En Forge, el camino de creativo puede seguir destruyendo el bloque
            // si solo se cancela: DENY en useBlock/useItem corta tanto el
            // minado como la destruccion instantanea. El puerto se quita por
            // nuestro paquete al servidor, no por el paquete vanilla.
            event.setCanceled(true);
            event.setUseBlock(net.minecraftforge.eventbus.api.Event.Result.DENY);
            event.setUseItem(net.minecraftforge.eventbus.api.Event.Result.DENY);
            LinePipesNetwork.sendBreakPort(pos, hit.direction());
        }
    }
}
