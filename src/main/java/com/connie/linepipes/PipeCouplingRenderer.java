package com.connie.linepipes;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.LinkedHashMap;
import java.util.Map;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.inventory.InventoryMenu;
import net.minecraft.world.level.Level;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;
import org.joml.Quaternionf;

/**
 * Renderiza los acoples de items y liquidos con los modelos 3D aprobados:
 * manga con hueco rehundido y flechas laterales (coupling_{item|liquid}_3d)
 * cuando el acople esta suelto o la tuberia propia es igual o mas gruesa que
 * la vecina, y reductor escalonado (coupling_*_reducer_t*) cuando la propia es
 * mas delgada. Las sueltas (LooseAttachmentBlock) comparten el mismo camino.
 */
@OnlyIn(Dist.CLIENT)
public final class PipeCouplingRenderer {
    private PipeCouplingRenderer() {
    }

    /** Llamado desde PipePortRenderer para la entidad de tuberias de items/Ender. */
    public static void renderItem(PipeBlockEntity pipe, PoseStack pose, MultiBufferSource buffer,
                                  int light, int packedOverlay) {
        Level level = pipe.getLevel();
        if (level == null) {
            return;
        }
        BlockPos pos = pipe.getBlockPos();
        VertexConsumer consumer = null;
        for (Direction direction : Direction.values()) {
            int tier = PipeCouplings.activeItemTier(level, pos, direction);
            if (tier <= 0) {
                continue;
            }
            if (consumer == null) {
                consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS));
            }
            PipeThickness neighbor = PipeCouplings.neighborItemThickness(level, pos, direction);
            renderAttachment(consumer, pose, direction, false, tier, pipe.thickness(), neighbor,
                light, packedOverlay);
        }
    }

    /** Dibuja un acople (item o liquido) en una cara, incluido el de bloque suelto. */
    static void renderAttachment(VertexConsumer consumer, PoseStack pose, Direction direction,
                                 boolean liquid, int tier, PipeThickness own, PipeThickness neighbor,
                                 int light, int packedOverlay) {
        boolean reducer = neighbor != null && own.ordinal() < neighbor.ordinal();
        String family = liquid ? "liquid" : "item";
        Map<String, String> overrides = couplingOverrides(liquid, tier);
        pose.pushPose();
        if (reducer) {
            String model = "coupling_" + family + "_reducer_t" + Math.max(1, tier);
            orientFromDown(pose, direction);
            PipeGeoModels.render(consumer, pose, model, overrides, light, packedOverlay);
        } else {
            String model = "coupling_" + family + "_3d_" + direction.getName();
            PipeGeoModels.scaleToThickness(pose, direction, own, PipeGeoModels.width(model));
            PipeGeoModels.render(consumer, pose, model, overrides, light, packedOverlay);
        }
        pose.popPose();
    }

    private static Map<String, String> couplingOverrides(boolean liquid, int tier) {
        String family = liquid ? "liquid" : "item";
        String base = PipeModelBindings.couplingTexture(family, tier);
        Map<String, String> out = new LinkedHashMap<>();
        out.put(liquid ? "plate" : "metal", base);
        out.put("floor", base);
        out.put("particle", base);
        out.put("inner", PipeModelBindings.couplingSlotTexture(family, tier, "inner"));
        out.put("band", PipeModelBindings.couplingSlotTexture(family, tier, "band"));
        out.put("rim", PipeModelBindings.couplingSlotTexture(family, tier, "rim"));
        return out;
    }

    /** Orienta el reductor canonico (cara DOWN) hacia la cara indicada. */
    private static void orientFromDown(PoseStack pose, Direction direction) {
        Quaternionf rotation = new Quaternionf();
        switch (direction) {
            case DOWN -> {
                return;
            }
            case UP -> rotation.rotationX((float) Math.PI);
            case NORTH -> rotation.rotationX((float) (Math.PI / 2.0));
            case SOUTH -> rotation.rotationX((float) (-Math.PI / 2.0));
            case EAST -> rotation.rotationZ((float) (Math.PI / 2.0));
            case WEST -> rotation.rotationZ((float) (-Math.PI / 2.0));
        }
        pose.translate(0.5D, 0.5D, 0.5D);
        pose.mulPose(rotation);
        pose.translate(-0.5D, -0.5D, -0.5D);
    }

    /** Renderizador de acoples de liquidos. */
    public static final class Liquid implements BlockEntityRenderer<LiquidPipeBlockEntity> {
        public Liquid(BlockEntityRendererProvider.Context context) {
        }

        @Override
        public void render(LiquidPipeBlockEntity pipe, float partialTick, PoseStack pose,
                           MultiBufferSource buffer, int packedLight, int packedOverlay) {
            Level level = pipe.getLevel();
            if (level == null) {
                return;
            }
            BlockPos pos = pipe.getBlockPos();
            int light = LevelRenderer.getLightColor(level, pos);
            VertexConsumer consumer = null;
            for (Direction direction : Direction.values()) {
                int tier = PipeCouplings.activeLiquidTier(level, pos, direction);
                if (tier <= 0) {
                    continue;
                }
                if (consumer == null) {
                    consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS));
                }
                PipeThickness neighbor = PipeCouplings.neighborLiquidThickness(level, pos, direction);
                renderAttachment(consumer, pose, direction, true, tier, pipe.thickness(), neighbor,
                    light, packedOverlay);
            }
        }
    }
}
