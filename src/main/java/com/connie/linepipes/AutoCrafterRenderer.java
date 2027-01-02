package com.connie.linepipes;

import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.blockentity.BlockEntityRenderer;
import net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider;
import net.minecraft.client.renderer.entity.ItemRenderer;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.world.item.ItemDisplayContext;
import net.minecraft.world.item.ItemStack;

/**
 * Draws the selected recipe icon inside the glass core of an autocrafter
 * pipe (H10-F8). The frame, glass and front/back arrows are in the model.
 */
public class AutoCrafterRenderer implements BlockEntityRenderer<AutoCrafterPipeBlockEntity> {
    private final ItemRenderer itemRenderer;

    public AutoCrafterRenderer(BlockEntityRendererProvider.Context context) {
        this.itemRenderer = context.getItemRenderer();
    }

    @Override
    public void render(AutoCrafterPipeBlockEntity be, float partialTick, PoseStack pose,
                       MultiBufferSource buffer, int packedLight, int packedOverlay) {
        ItemStack stack = be.displayRecipeStack();
        if (stack.isEmpty()) {
            return;
        }
        pose.pushPose();
        pose.translate(0.5D, 0.50D, 0.5D);
        pose.mulPose(Axis.YP.rotationDegrees(-be.facing().toYRot()));
        pose.scale(0.34F, 0.34F, 0.34F);
        itemRenderer.renderStatic(stack, ItemDisplayContext.FIXED, packedLight,
            OverlayTexture.NO_OVERLAY, pose, buffer, be.getLevel(), 0);
        pose.popPose();
    }
}
