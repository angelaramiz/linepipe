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
 * a collar textured for the port tier (copper, iron, gold or netherite) with a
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
        COLLARS.put(Direction.DOWN, new float[][] {{5.15F, 0F, 5.15F}, {10.85F, 2.5F, 10.85F}});
        COLLARS.put(Direction.UP, new float[][] {{5.15F, 13.5F, 5.15F}, {10.85F, 16F, 10.85F}});
        COLLARS.put(Direction.NORTH, new float[][] {{5.15F, 5.15F, 0F}, {10.85F, 10.85F, 2.5F}});
        COLLARS.put(Direction.SOUTH, new float[][] {{5.15F, 5.15F, 13.5F}, {10.85F, 10.85F, 16F}});
        COLLARS.put(Direction.WEST, new float[][] {{0F, 5.15F, 5.15F}, {2.5F, 10.85F, 10.85F}});
        COLLARS.put(Direction.EAST, new float[][] {{13.5F, 5.15F, 5.15F}, {16F, 10.85F, 10.85F}});

        BANDS.put(Direction.DOWN, new float[][] {{4.85F, 1.1F, 4.85F}, {11.15F, 2.9F, 11.15F}});
        BANDS.put(Direction.UP, new float[][] {{4.85F, 13.1F, 4.85F}, {11.15F, 14.9F, 11.15F}});
        BANDS.put(Direction.NORTH, new float[][] {{4.85F, 4.85F, 1.1F}, {11.15F, 11.15F, 2.9F}});
        BANDS.put(Direction.SOUTH, new float[][] {{4.85F, 4.85F, 13.1F}, {11.15F, 11.15F, 14.9F}});
        BANDS.put(Direction.WEST, new float[][] {{1.1F, 4.85F, 4.85F}, {2.9F, 11.15F, 11.15F}});
        BANDS.put(Direction.EAST, new float[][] {{13.1F, 4.85F, 4.85F}, {14.9F, 11.15F, 11.15F}});

        SOCKETS.put(Direction.DOWN, new float[][] {{5.10F, -0.02F, 5.10F}, {10.90F, 0.8F, 10.90F}});
        SOCKETS.put(Direction.UP, new float[][] {{5.10F, 16.02F, 5.10F}, {10.90F, 15.2F, 10.90F}});
        SOCKETS.put(Direction.NORTH, new float[][] {{5.10F, 5.10F, -0.02F}, {10.90F, 10.90F, 0.8F}});
        SOCKETS.put(Direction.SOUTH, new float[][] {{5.10F, 5.10F, 16.02F}, {10.90F, 10.90F, 15.2F}});
        SOCKETS.put(Direction.WEST, new float[][] {{-0.02F, 5.10F, 5.10F}, {0.8F, 10.90F, 10.90F}});
        SOCKETS.put(Direction.EAST, new float[][] {{16.02F, 5.10F, 5.10F}, {15.2F, 10.90F, 10.90F}});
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
            // El collar, la banda y la boca escalan en los ejes perpendiculares
            // a la cara para acompanar el ancho 3D del tubo (1x/2x/4x/8x).
            pose.pushPose();
            scalePerpendicular(pose, direction, scale);
            PoseStack.Pose last = pose.last();
            Matrix4f matrix = last.pose();
            if (visual.hasPort()) {
                // Collar texture and colour follow the installed port tier
                // (copper, iron, gold or netherite), while the mode band keeps
                // the amber/blue/grey-off signal clearly visible on top.
                TextureAtlasSprite collarSprite = sprite(pipe.portTier(direction).collarTexture());
                drawBox(consumer, matrix, last, COLLARS.get(direction), collarSprite, light, packedOverlay);
                TextureAtlasSprite bandSprite = sprite("block/port_indicator_" + visual.getSerializedName());
                drawBandBox(consumer, matrix, last, BANDS.get(direction), bandSprite, light, packedOverlay,
                    direction);
            } else if (socket) {
                // Face touching an inventory without a port: dark open socket.
                String socketPath = state.getBlock() instanceof PipeBlock pipeBlock
                    ? pipeBlock.tier().socketTexture() : "block/pipe_socket";
                TextureAtlasSprite socketSprite = sprite(socketPath);
                drawBox(consumer, matrix, last, SOCKETS.get(direction), socketSprite, light, packedOverlay);
            }
            pose.popPose();
        }
        PipeCouplingRenderer.renderItem(pipe, pose, buffer, light, packedOverlay);
    }

    /** Escala alrededor del centro (0.5,0.5,0.5) solo los ejes perpendiculares a la cara. */
    private static void scalePerpendicular(PoseStack pose, Direction direction, float scale) {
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

    /**
     * Draws the mode band box. Each lateral face rotates its vertex order
     * cyclically by {@link #bandRotation(Direction, Direction)} so that the
     * texture's v1 -> v0 axis follows {@code port.getOpposite()} (extraction
     * arrow, from the inventory into the pipe), while insertion keeps its tip
     * towards {@code port}. The two caps parallel to the port axis keep the
     * standard mapping of {@link #drawBox}.
     */
    private static void drawBandBox(VertexConsumer consumer, Matrix4f matrix, PoseStack.Pose pose,
                                    float[][] box, TextureAtlasSprite sprite, int light, int overlay,
                                    Direction port) {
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

        // Same base vertex order and normals as drawBox, rotated per face.
        rotatedQuad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            bandRotation(port, Direction.NORTH),
            x1, y0, z0, x0, y0, z0, x0, y1, z0, x1, y1, z0, 0, 0, -1);
        rotatedQuad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            bandRotation(port, Direction.SOUTH),
            x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1, 0, 0, 1);
        rotatedQuad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            bandRotation(port, Direction.WEST),
            x0, y0, z0, x0, y0, z1, x0, y1, z1, x0, y1, z0, -1, 0, 0);
        rotatedQuad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            bandRotation(port, Direction.EAST),
            x1, y0, z1, x1, y0, z0, x1, y1, z0, x1, y1, z1, 1, 0, 0);
        rotatedQuad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            bandRotation(port, Direction.DOWN),
            x0, y0, z0, x1, y0, z0, x1, y0, z1, x0, y0, z1, 0, -1, 0);
        rotatedQuad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
            bandRotation(port, Direction.UP),
            x0, y1, z1, x1, y1, z1, x1, y1, z0, x0, y1, z0, 0, 1, 0);
    }

    /**
     * Explicit port-and-face lookup of the cyclic vertex rotation k (0..3) for
     * the mode band. No enum ordinal is used. Caps parallel to the port axis
     * return 0 so they keep the standard mapping.
     */
    private static int bandRotation(Direction port, Direction face) {
        switch (port) {
            case DOWN:
                switch (face) {
                    case NORTH: return 0;
                    case SOUTH: return 0;
                    case WEST: return 0;
                    case EAST: return 0;
                    case DOWN: return 0; // tapa
                    case UP: return 0;   // tapa
                    default: return 0;
                }
            case UP:
                switch (face) {
                    case NORTH: return 2;
                    case SOUTH: return 2;
                    case WEST: return 2;
                    case EAST: return 2;
                    case DOWN: return 0; // tapa
                    case UP: return 0;   // tapa
                    default: return 0;
                }
            case NORTH:
                switch (face) {
                    case DOWN: return 0;
                    case UP: return 2;
                    case WEST: return 3;
                    case EAST: return 1;
                    case NORTH: return 0; // tapa
                    case SOUTH: return 0; // tapa
                    default: return 0;
                }
            case SOUTH:
                switch (face) {
                    case DOWN: return 2;
                    case UP: return 0;
                    case WEST: return 1;
                    case EAST: return 3;
                    case NORTH: return 0; // tapa
                    case SOUTH: return 0; // tapa
                    default: return 0;
                }
            case WEST:
                switch (face) {
                    case DOWN: return 3;
                    case UP: return 3;
                    case NORTH: return 1;
                    case SOUTH: return 3;
                    case WEST: return 0;  // tapa
                    case EAST: return 0;  // tapa
                    default: return 0;
                }
            case EAST:
                switch (face) {
                    case DOWN: return 1;
                    case UP: return 1;
                    case NORTH: return 3;
                    case SOUTH: return 1;
                    case WEST: return 0;  // tapa
                    case EAST: return 0;  // tapa
                    default: return 0;
                }
            default:
                return 0;
        }
    }

    /** Emits q[k], q[k+1], q[k+2], q[k+3] with the fixed UV layout of {@link #quad}. */
    private static void rotatedQuad(VertexConsumer consumer, Matrix4f matrix, PoseStack.Pose pose,
                                    int light, int overlay, float u0, float u1, float v0, float v1,
                                    int k,
                                    float x1, float y1, float z1, float x2, float y2, float z2,
                                    float x3, float y3, float z3, float x4, float y4, float z4,
                                    float nx, float ny, float nz) {
        switch (k) {
            case 1:
                quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
                    x2, y2, z2, x3, y3, z3, x4, y4, z4, x1, y1, z1, nx, ny, nz);
                break;
            case 2:
                quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
                    x3, y3, z3, x4, y4, z4, x1, y1, z1, x2, y2, z2, nx, ny, nz);
                break;
            case 3:
                quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
                    x4, y4, z4, x1, y1, z1, x2, y2, z2, x3, y3, z3, nx, ny, nz);
                break;
            default:
                quad(consumer, matrix, pose, light, overlay, u0, u1, v0, v1,
                    x1, y1, z1, x2, y2, z2, x3, y3, z3, x4, y4, z4, nx, ny, nz);
                break;
        }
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
