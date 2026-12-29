package com.connie.linepipes;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.inventory.InventoryMenu;
import net.minecraft.world.level.Level;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;
import org.joml.Matrix4f;

/**
 * Renderizador por codigo de los modulos de acople (H8-F3): dibuja el reductor
 * escalonado / collar real en la cara de union, en las 6 direcciones, usando
 * las mismas cajas que la seleccion y la colision (PipeCouplingShapes). No
 * anade modelos JSON por combinacion.
 *
 * <p>Los items usan la textura de collar del tier (model_bindings.json,
 * couplings.item.tiers). Los liquidos usan por ahora un placeholder metalico
 * simple y parametrizable (couplings.liquid.tiers, placeholder_metal=true),
 * a la espera del diseno final aprobado; la geometria ya es escalonada y
 * coincide con la carcasa, sin fijar vidrio ni franjas.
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
            PipeThickness own = pipe.thickness();
            PipeThickness neighbor = PipeCouplings.neighborItemThickness(level, pos, direction);
            List<float[]> boxes = PipeCouplingShapes.itemBoxes(own,
                neighbor == null ? own : neighbor, direction);
            if (boxes.isEmpty()) {
                continue;
            }
            if (consumer == null) {
                consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS));
            }
            TextureAtlasSprite sprite = sprite(PipeModelBindings.couplingTexture("item", tier));
            drawBoxes(consumer, pose.last(), boxes, sprite, light, packedOverlay);
        }
    }

    private static TextureAtlasSprite sprite(String textureId) {
        ResourceLocation location = ResourceLocation.tryParse(textureId);
        if (location == null) {
            location = new ResourceLocation(LinePipes.MOD_ID, "block/port_collar");
        }
        return Minecraft.getInstance().getTextureAtlas(InventoryMenu.BLOCK_ATLAS).apply(location);
    }

    private static void drawBoxes(VertexConsumer consumer, PoseStack.Pose poseState,
                                  List<float[]> boxes, TextureAtlasSprite sprite,
                                  int light, int overlay) {
        Matrix4f matrix = poseState.pose();
        float u0 = sprite.getU0();
        float u1 = sprite.getU1();
        float v0 = sprite.getV0();
        float v1 = sprite.getV1();
        for (float[] box : boxes) {
            drawBox(consumer, matrix, poseState, box, u0, u1, v0, v1, light, overlay);
        }
    }

    private static void drawBox(VertexConsumer consumer, Matrix4f matrix, PoseStack.Pose pose,
                                float[] box, float u0, float u1, float v0, float v1,
                                int light, int overlay) {
        float x0 = Math.min(box[0], box[3]) / 16F;
        float y0 = Math.min(box[1], box[4]) / 16F;
        float z0 = Math.min(box[2], box[5]) / 16F;
        float x1 = Math.max(box[0], box[3]) / 16F;
        float y1 = Math.max(box[1], box[4]) / 16F;
        float z1 = Math.max(box[2], box[5]) / 16F;
        quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            x1, y0, z0, x0, y0, z0, x0, y1, z0, x1, y1, z0, 0, 0, -1);
        quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1, 0, 0, 1);
        quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            x0, y0, z0, x0, y0, z1, x0, y1, z1, x0, y1, z0, -1, 0, 0);
        quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            x1, y0, z1, x1, y0, z0, x1, y1, z0, x1, y1, z1, 1, 0, 0);
        quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            x0, y0, z0, x1, y0, z0, x1, y0, z1, x0, y0, z1, 0, -1, 0);
        quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            x0, y1, z1, x1, y1, z1, x1, y1, z0, x0, y1, z0, 0, 1, 0);
    }

    private static void quad(VertexConsumer consumer, Matrix4f matrix, PoseStack.Pose pose,
                             int light, int overlay, float u0, float u1, float v0, float v1,
                             float x1, float y1, float z1, float x2, float y2, float z2,
                             float x3, float y3, float z3, float x4, float y4, float z4,
                             float nx, float ny, float nz) {
        vertex(consumer, matrix, pose, x1, y1, z1, u0, v1, light, overlay, nx, ny, nz);
        vertex(consumer, matrix, pose, x2, y2, z2, u1, v1, light, overlay, nx, ny, nz);
        vertex(consumer, matrix, pose, x3, y3, z3, u1, v0, light, overlay, nx, ny, nz);
        vertex(consumer, matrix, pose, x4, y4, z4, u0, v0, light, overlay, nx, ny, nz);
    }

    private static void vertex(VertexConsumer consumer, Matrix4f matrix, PoseStack.Pose pose,
                               float x, float y, float z, float u, float v,
                               int light, int overlay, float nx, float ny, float nz) {
        consumer.vertex(matrix, x, y, z)
            .color(255, 255, 255, 255)
            .uv(u, v)
            .overlayCoords(overlay)
            .uv2(light)
            .normal(pose.normal(), nx, ny, nz)
            .endVertex();
    }

    /** Renderizador de acoples de liquidos (placeholder metalico parametrizable). */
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
                PipeThickness own = pipe.thickness();
                PipeThickness neighbor = PipeCouplings.neighborLiquidThickness(level, pos, direction);
                List<float[]> boxes = PipeCouplingShapes.liquidBoxes(own,
                    neighbor == null ? own : neighbor, direction);
                if (boxes.isEmpty()) {
                    continue;
                }
                if (consumer == null) {
                    consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS));
                }
                TextureAtlasSprite sprite = sprite(PipeModelBindings.couplingTexture("liquid", tier));
                drawBoxes(consumer, pose.last(), boxes, sprite, light, packedOverlay);
            }
        }
    }
}
