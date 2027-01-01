package com.connie.linepipes;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.Map;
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
import net.minecraft.world.level.block.state.BlockState;
import org.joml.Matrix4f;

/**
 * Dibuja los puertos instalados sobre la boca 3D aprobada (plantillas
 * port_3d_{dir} con hueco rehundido, paredes internas y flechas laterales del
 * modo) y la boca oscura de las caras conectadas a un inventario sin puerto.
 * Las plantillas se cargan de models/block/geo y se retexturizan por tier y
 * modo; las seis direcciones van keyed por {@link Direction}.
 */
public class PipePortRenderer implements BlockEntityRenderer<PipeBlockEntity> {
    /** Boca oscura de las caras conectadas a un inventario sin puerto (px 0..16). */
    static final Map<Direction, float[][]> SOCKETS = new EnumMap<>(Direction.class);

    static {
        SOCKETS.put(Direction.DOWN, new float[][] {{5.10F, -0.02F, 5.10F}, {10.90F, 0.8F, 10.90F}});
        SOCKETS.put(Direction.UP, new float[][] {{5.10F, 16.02F, 5.10F}, {10.90F, 15.2F, 10.90F}});
        SOCKETS.put(Direction.NORTH, new float[][] {{5.10F, 5.10F, -0.02F}, {10.90F, 10.90F, 0.8F}});
        SOCKETS.put(Direction.SOUTH, new float[][] {{5.10F, 5.10F, 16.02F}, {10.90F, 10.90F, 15.2F}});
        SOCKETS.put(Direction.WEST, new float[][] {{-0.02F, 5.10F, 5.10F}, {0.8F, 10.90F, 10.90F}});
        SOCKETS.put(Direction.EAST, new float[][] {{16.02F, 5.10F, 5.10F}, {15.2F, 10.90F, 10.90F}});
    }

    public PipePortRenderer(BlockEntityRendererProvider.Context context) {
    }

    @Override
    public void render(PipeBlockEntity pipe, float partialTick, PoseStack pose, MultiBufferSource buffer,
                       int packedLight, int packedOverlay) {
        Level level = pipe.getLevel();
        if (level == null) {
            return;
        }
        BlockPos pos = pipe.getBlockPos();
        BlockState state = pipe.getBlockState();
        PipeThickness thickness = state.getBlock() instanceof PipeBlock pipeBlock
            ? pipeBlock.thickness() : PipeThickness.NORMAL;
        float scale = thickness.widthFactor();
        int light = LevelRenderer.getLightColor(level, pos);
        VertexConsumer consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS));

        for (Direction direction : Direction.values()) {
            PortVisual visual = pipe.portVisual(direction);
            boolean connected = state.getValue(PipeBlock.CONNECTIONS.get(direction));
            boolean socket = connected
                && !(level.getBlockState(pos.relative(direction)).getBlock() instanceof PipeBlock);
            if (!visual.hasPort() && !socket) {
                continue;
            }
            if (visual.hasPort()) {
                PipeTier tier = pipe.portTier(direction);
                Map<String, String> overrides = portOverrides(tier, visual,
                    oxidationSuffix(state, tier));
                String model = "port_3d_" + direction.getName();
                pose.pushPose();
                PipeGeoModels.scaleToThickness(pose, direction, thickness, PipeGeoModels.width(model));
                PipeGeoModels.render(consumer, pose, model, overrides, light, packedOverlay);
                pose.popPose();
            } else {
                // Cara conectada a inventario sin puerto: boca oscura plana.
                pose.pushPose();
                scalePerpendicular(pose, direction, scale);
                PoseStack.Pose last = pose.last();
                String socketPath = state.getBlock() instanceof PipeBlock pipeBlock
                    ? pipeBlock.tier().socketTexture() : "block/pipe_socket";
                drawBox(consumer, last.pose(), last, SOCKETS.get(direction), sprite(socketPath),
                    light, packedOverlay);
                pose.popPose();
            }
        }
        PipeCouplingRenderer.renderItem(pipe, pose, buffer, light, packedOverlay);
        TransitItemRenderer.render(pipe, level, partialTick, pose, buffer, light, packedOverlay);
    }

    /** Sufijo de deterioro del metal (cobre oxidado, hierro con herrumbre, oro desgastado). */
    private static String oxidationSuffix(BlockState state, PipeTier portTier) {
        if (!(state.getBlock() instanceof PipeBlock pipe) || pipe.tier() != portTier) {
            return "";
        }
        if (portTier == PipeTier.COPPER && state.hasProperty(PipeBlock.OXIDATION)) {
            CopperOxidation oxidation = state.getValue(PipeBlock.OXIDATION);
            return oxidation == CopperOxidation.NONE ? "" : "_" + oxidation.getSerializedName();
        }
        if (portTier == PipeTier.IRON && state.hasProperty(PipeBlock.RUST)) {
            IronOxidation rust = state.getValue(PipeBlock.RUST);
            return rust == IronOxidation.NEW ? "" : "_" + rust.getSerializedName();
        }
        if (portTier == PipeTier.GOLD && state.hasProperty(PipeBlock.GOLD_WEAR)) {
            GoldWear wear = state.getValue(PipeBlock.GOLD_WEAR);
            return wear == GoldWear.POLISHED ? "" : "_" + wear.getSerializedName();
        }
        return "";
    }

    /** Reemplazos de textura de la boca 3D para tier, modo y oxidacion. */
    static Map<String, String> portOverrides(PipeTier tier, PortVisual visual, String oxidation) {
        Map<String, String> out = new LinkedHashMap<>();
        String collar;
        String inner;
        if (tier == PipeTier.COPPER) {
            collar = "block/port_collar" + oxidation;
            inner = "block/port_inner_copper" + oxidation;
        } else if (tier == PipeTier.IRON) {
            collar = oxidation.isEmpty() ? tier.collarTexture()
                : "block/iron_port_collar" + oxidation;
            inner = "block/port_inner_iron" + oxidation;
        } else if (tier == PipeTier.GOLD) {
            collar = oxidation.isEmpty() ? tier.collarTexture()
                : "block/gold_port_collar" + oxidation;
            inner = "block/port_inner_gold" + oxidation;
        } else {
            collar = tier.collarTexture();
            inner = "block/port_inner_" + tier.id();
        }
        String mode = visual.getSerializedName();
        out.put("collar", LinePipes.MOD_ID + ":" + collar);
        out.put("floor", LinePipes.MOD_ID + ":" + collar);
        out.put("particle", LinePipes.MOD_ID + ":" + collar);
        out.put("inner", LinePipes.MOD_ID + ":" + inner);
        out.put("band", LinePipes.MOD_ID + ":block/port_band_" + mode);
        out.put("rim", LinePipes.MOD_ID + ":block/port_rim_" + mode);
        return out;
    }

    /** Escala alrededor del centro (0.5,0.5,0.5) solo los ejes perpendiculares a la cara. */
    static void scalePerpendicular(PoseStack pose, Direction direction, float scale) {
        if (Math.abs(scale - 1.0F) < 1e-5F) {
            return;
        }
        float sx = direction.getAxis() == Direction.Axis.X ? 1.0F : scale;
        float sy = direction.getAxis() == Direction.Axis.Y ? 1.0F : scale;
        float sz = direction.getAxis() == Direction.Axis.Z ? 1.0F : scale;
        pose.translate(0.5D, 0.5D, 0.5D);
        pose.scale(sx, sy, sz);
        pose.translate(-0.5D, -0.5D, -0.5D);
    }

    static TextureAtlasSprite sprite(String path) {
        return Minecraft.getInstance().getTextureAtlas(InventoryMenu.BLOCK_ATLAS)
            .apply(new ResourceLocation(LinePipes.MOD_ID, path));
    }

    static void drawBox(VertexConsumer consumer, Matrix4f matrix, PoseStack.Pose pose,
                        float[][] box, TextureAtlasSprite sprite, int light, int overlay) {
        float[] a = box[0];
        float[] b = box[1];
        float x0 = Math.min(a[0], b[0]) / 16F;
        float y0 = Math.min(a[1], b[1]) / 16F;
        float z0 = Math.min(a[2], b[2]) / 16F;
        float x1 = Math.max(a[0], b[0]) / 16F;
        float y1 = Math.max(a[1], b[1]) / 16F;
        float z1 = Math.max(a[2], b[2]) / 16F;
        float u0 = sprite.getU0();
        float u1 = sprite.getU1();
        float v0 = sprite.getV0();
        float v1 = sprite.getV1();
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
                               float x, float y, float z, float u, float v, int light, int overlay,
                               float nx, float ny, float nz) {
        consumer.vertex(matrix, x, y, z)
            .color(255, 255, 255, 255)
            .uv(u, v)
            .overlayCoords(overlay)
            .uv2(light)
            .normal(pose.normal(), nx, ny, nz)
            .endVertex();
    }
}
