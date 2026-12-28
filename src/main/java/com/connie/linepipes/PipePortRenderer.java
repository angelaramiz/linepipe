package com.connie.linepipes;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.EnumMap;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.inventory.InventoryMenu;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;

/**
 * Draws the installed connection port over the pipe face touching an inventory:
 * a collar textured for the port tier (copper, iron, gold or diamond) with a
 * mode band (extract/insert/both/off). A face touching an inventory without a
 * port shows a dark open socket in the pipe tier material instead, so both
 * states are clearly different in the world.
 *
 * <p>Tables are keyed explicitly by {@link Direction}, so every port is drawn
 * on its own geometric face (down y=0, up y=16, north z=0, south z=16, west x=0,
 * east x=16) without relying on enum ordinal order.
 */
public class PipePortRenderer implements BlockEntityRenderer<PipeBlockEntity> {
    // from/to boxes in model pixels (0..16) for each face, keyed by Direction.
    private static final Map<Direction, float[][]> COLLARS = new EnumMap<>(Direction.class);
    private static final Map<Direction, float[][]> BANDS = new EnumMap<>(Direction.class);
    private static final Map<Direction, float[][]> SOCKETS = new EnumMap<>(Direction.class);

    static {
        COLLARS.put(Direction.DOWN, new float[][] {{4.25F, 0F, 4.25F}, {11.75F, 2.6F, 11.75F}});
        COLLARS.put(Direction.UP, new float[][] {{4.25F, 13.4F, 4.25F}, {11.75F, 16F, 11.75F}});
        COLLARS.put(Direction.NORTH, new float[][] {{4.25F, 4.25F, 0F}, {11.75F, 11.75F, 2.6F}});
        COLLARS.put(Direction.SOUTH, new float[][] {{4.25F, 4.25F, 13.4F}, {11.75F, 11.75F, 16F}});
        COLLARS.put(Direction.WEST, new float[][] {{0F, 4.25F, 4.25F}, {2.6F, 11.75F, 11.75F}});
        COLLARS.put(Direction.EAST, new float[][] {{13.4F, 4.25F, 4.25F}, {16F, 11.75F, 11.75F}});

        BANDS.put(Direction.DOWN, new float[][] {{3.9F, 1.2F, 3.9F}, {12.1F, 3.0F, 12.1F}});
        BANDS.put(Direction.UP, new float[][] {{3.9F, 13.0F, 3.9F}, {12.1F, 14.8F, 12.1F}});
        BANDS.put(Direction.NORTH, new float[][] {{3.9F, 3.9F, 1.2F}, {12.1F, 12.1F, 3.0F}});
        BANDS.put(Direction.SOUTH, new float[][] {{3.9F, 3.9F, 13.0F}, {12.1F, 12.1F, 14.8F}});
        BANDS.put(Direction.WEST, new float[][] {{1.2F, 3.9F, 3.9F}, {3.0F, 12.1F, 12.1F}});
        BANDS.put(Direction.EAST, new float[][] {{13.0F, 3.9F, 3.9F}, {14.8F, 12.1F, 12.1F}});

        SOCKETS.put(Direction.DOWN, new float[][] {{4.2F, -0.02F, 4.2F}, {11.8F, 0.8F, 11.8F}});
        SOCKETS.put(Direction.UP, new float[][] {{4.2F, 16.02F, 4.2F}, {11.8F, 15.2F, 11.8F}});
        SOCKETS.put(Direction.NORTH, new float[][] {{4.2F, 4.2F, -0.02F}, {11.8F, 11.8F, 0.8F}});
        SOCKETS.put(Direction.SOUTH, new float[][] {{4.2F, 4.2F, 16.02F}, {11.8F, 11.8F, 15.2F}});
        SOCKETS.put(Direction.WEST, new float[][] {{-0.02F, 4.2F, 4.2F}, {0.8F, 11.8F, 11.8F}});
        SOCKETS.put(Direction.EAST, new float[][] {{16.02F, 4.2F, 4.2F}, {15.2F, 11.8F, 11.8F}});
    }

    /** One texture per face; reused through the block atlas. */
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
        PoseStack.Pose last = pose.last();
        Matrix4f matrix = last.pose();
        int light = LevelRenderer.getLightColor(level, pos);
        VertexConsumer consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS));

        for (Direction direction : Direction.values()) {
            PortVisual visual = pipe.portVisual(direction);
            boolean connected = state.getValue(PipeBlock.CONNECTIONS.get(direction));
            if (visual.hasPort()) {
                // Collar texture and colour follow the installed port tier
                // (copper, iron, gold or diamond), while the mode band keeps
                // the amber/blue/grey-off signal clearly visible on top.
                TextureAtlasSprite collarSprite = sprite(pipe.portTier(direction).collarTexture());
                drawBox(consumer, matrix, last, COLLARS.get(direction), collarSprite, light, packedOverlay);
                TextureAtlasSprite bandSprite = sprite("block/port_indicator_" + visual.getSerializedName());
                drawBox(consumer, matrix, last, BANDS.get(direction), bandSprite, light, packedOverlay);
            } else if (connected && !(level.getBlockState(pos.relative(direction)).getBlock() instanceof PipeBlock)) {
                // Face touching an inventory without a port: dark open socket.
                String socketPath = state.getBlock() instanceof PipeBlock pipeBlock
                    ? pipeBlock.tier().socketTexture() : "block/pipe_socket";
                TextureAtlasSprite socketSprite = sprite(socketPath);
                drawBox(consumer, matrix, last, SOCKETS.get(direction), socketSprite, light, packedOverlay);
            }
        }
    }

    private static TextureAtlasSprite sprite(String path) {
        return Minecraft.getInstance().getTextureAtlas(InventoryMenu.BLOCK_ATLAS)
            .apply(new ResourceLocation(LinePipes.MOD_ID, path));
    }

    private static void drawBox(VertexConsumer consumer, Matrix4f matrix, PoseStack.Pose pose,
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

        // north (z = z0), south (z = z1), west (x = x0), east (x = x1), down (y = y0), up (y = y1)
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
