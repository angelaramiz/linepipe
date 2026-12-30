package com.connie.linepipes;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.util.List;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.inventory.InventoryMenu;
import net.minecraft.world.level.Level;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;

/** Renderiza por codigo los puertos y acoples guardados en LooseAttachmentBlock. */
@OnlyIn(Dist.CLIENT)
public final class LooseAttachmentRenderer implements BlockEntityRenderer<LooseAttachmentBlockEntity> {
    public LooseAttachmentRenderer(BlockEntityRendererProvider.Context context) {
    }

    @Override
    public void render(LooseAttachmentBlockEntity loose, float partialTick, PoseStack pose,
                       MultiBufferSource buffer, int packedLight, int packedOverlay) {
        Level level = loose.getLevel();
        if (level == null) {
            return;
        }
        BlockPos pos = loose.getBlockPos();
        int light = LevelRenderer.getLightColor(level, pos);
        VertexConsumer consumer = buffer.getBuffer(RenderType.entityCutoutNoCull(InventoryMenu.BLOCK_ATLAS));
        float scale = loose.thickness().widthFactor();
        for (Direction direction : Direction.values()) {
            if (loose.hasPort(direction)) {
                PortVisual visual = PortVisual.from(loose.mode(direction));
                pose.pushPose();
                PipePortRenderer.scalePerpendicular(pose, direction, scale);
                PoseStack.Pose last = pose.last();
                TextureAtlasSprite collar = PipePortRenderer.sprite(
                    loose.portTier(direction).collarTexture());
                PipePortRenderer.drawBox(consumer, last.pose(), last,
                    PipePortRenderer.COLLARS.get(direction), collar, light, packedOverlay);
                TextureAtlasSprite band = PipePortRenderer.sprite(
                    "block/port_indicator_" + visual.getSerializedName());
                PipePortRenderer.drawBandBox(consumer, last.pose(), last,
                    PipePortRenderer.BANDS.get(direction), band, light, packedOverlay, direction);
                pose.popPose();
            }
            if (loose.hasCoupling(direction)) {
                PipeThickness neighbor = neighborThickness(level, pos, direction, loose.thickness());
                List<float[]> boxes = loose.liquid()
                    ? PipeCouplingShapes.liquidBoxes(loose.thickness(), neighbor, direction)
                    : PipeCouplingShapes.itemBoxes(loose.thickness(), neighbor, direction);
                TextureAtlasSprite sprite = PipeCouplingRenderer.sprite(
                    PipeModelBindings.couplingTexture(loose.liquid() ? "liquid" : "item",
                        loose.couplingTier(direction)));
                PipeCouplingRenderer.drawBoxes(consumer, pose.last(), boxes, sprite, light, packedOverlay);
            }
        }
    }

    private static PipeThickness neighborThickness(Level level, BlockPos pos, Direction direction,
                                                   PipeThickness fallback) {
        var neighborPos = pos.relative(direction);
        if (!level.isLoaded(neighborPos)) {
            return fallback;
        }
        var state = level.getBlockState(neighborPos);
        if (state.getBlock() instanceof PipeBlock pipe) {
            return pipe.thickness();
        }
        if (state.getBlock() instanceof LiquidPipeBlock pipe) {
            return pipe.thickness();
        }
        return fallback;
    }
}
