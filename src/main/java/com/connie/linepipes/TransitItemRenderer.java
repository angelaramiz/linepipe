package com.connie.linepipes;

import com.mojang.blaze3d.vertex.PoseStack;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.ItemRenderer;
import net.minecraft.core.Direction;
import net.minecraft.world.item.ItemDisplayContext;
import net.minecraft.world.level.Level;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;

/**
 * Dibuja los items en transito dentro del vidrio de la tuberia en el cliente
 * (v1.2.8 paso 11). La posicion se interpola con el tick del mundo y los
 * tiempos servidor guardados en cada carga (borde -> centro -> salida).
 */
@OnlyIn(Dist.CLIENT)
final class TransitItemRenderer {
    private TransitItemRenderer() {
    }

    /**
     * Tamano que ocupa un item en ItemDisplayContext.FIXED a escala 1 (0.5 bloque
     * para modelos de bloque y para planos generados). */
    static final float FIXED_ITEM_SIZE = 0.5F;
    /** Margen de seguridad: el item ocupa como maximo el 70% de la abertura interior. */
    static final float INNER_MARGIN = 0.70F;
    /** Desplazamiento estable maximo por eje para separar cargas superpuestas (bloques). */
    static final float JITTER = 0.045F;

    /**
     * Abertura interior libre (px) de cada grosor: minimo real entre el hueco del
     * modelo de tuberia (item_{tag}_arm_*.json e0), el hueco del puerto 3D escalado
     * por PipeGeoModels.scaleToThickness (4.2 px * 7.4/7.4..15.1) y el de los
     * acoples de item/liquido escalados igual (4.2 px sobre 7.2/7.6 px de ancho).
     * Valores 1x..8x: 4.000, 5.360, 6.687 y 8.345 px.
     */
    static float innerClearWidthPx(PipeThickness thickness) {
        return switch (thickness) {
            case NORMAL -> 4.000F;
            case WIDE -> 5.360F;
            case HUGE -> 6.687F;
            case COLOSSAL -> 8.345F;
            default -> 0.0F;
        };
    }

    /** Escala del item para que quepa dentro de la abertura interior con margen. */
    static float itemScale(PipeThickness thickness) {
        float innerPx = innerClearWidthPx(thickness);
        if (innerPx <= 0.0F) {
            return 0.0F;
        }
        float sizeBlocks = innerPx / 16.0F * INNER_MARGIN;
        return sizeBlocks / FIXED_ITEM_SIZE;
    }

    static void render(PipeBlockEntity pipe, Level level, float partialTick, PoseStack pose,
                       MultiBufferSource buffer, int light, int overlay) {
        List<TransitCargo> cargos = pipe.transitSnapshot();
        if (cargos.isEmpty()) {
            return;
        }
        ItemRenderer itemRenderer = Minecraft.getInstance().getItemRenderer();
        double now = level.getGameTime() + partialTick;
        float scale = itemScale(pipe.thickness());
        for (TransitCargo cargo : cargos) {
            if (cargo.stack.isEmpty()) {
                continue;
            }
            double x = 0.5D;
            double y = 0.5D;
            double z = 0.5D;
            if (cargo.state != TransitCargo.State.HELD && cargo.face != null) {
                Direction face = cargo.face;
                double span = Math.max(1.0D, (double) (cargo.endTick - cargo.startTick));
                double progress = Math.max(0.0D, Math.min(1.0D,
                    (now - (double) cargo.startTick) / span));
                double edge = 0.5D;
                double offset = cargo.state == TransitCargo.State.TO_CENTER
                    ? edge * (1.0D - progress)
                    : cargo.state == TransitCargo.State.TO_EXIT ? edge * progress : 0.0D;
                x += face.getStepX() * offset;
                y += face.getStepY() * offset;
                z += face.getStepZ() * offset;
            }
            // Pequeño desplazamiento estable por carga para no superponer varias.
            int hash = cargo.id == null ? 0 : cargo.id.hashCode();
            double jitter = 0.045D;
            x += ((hash & 0xFF) / 255.0D - 0.5D) * jitter;
            y += (((hash >> 8) & 0xFF) / 255.0D - 0.5D) * jitter;
            z += (((hash >> 16) & 0xFF) / 255.0D - 0.5D) * jitter;
            float angle = (float) ((now * 4.0D + (hash & 0x3F)) % 360.0D);
            pose.pushPose();
            pose.translate(x, y, z);
            pose.mulPose(com.mojang.math.Axis.YP.rotationDegrees(angle));
            pose.scale(scale, scale, scale);
            itemRenderer.renderStatic(cargo.stack, ItemDisplayContext.FIXED, light, overlay,
                pose, buffer, level, hash);
            pose.popPose();
        }
    }
}
