package com.connie.linepipes;

import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.DyeColor;

/**
 * GUI de la tuberia Ender: frecuencia de color, publica/privada por dueno,
 * tier y alcance, y estado del enlace (parejas en la frecuencia y motivo si
 * alguna queda fuera de alcance). Los botones llegan al servidor por
 * {@link EnderMenu#clickMenuButton}.
 */
public class EnderScreen extends AbstractContainerScreen<EnderMenu> {
    private static final int PANEL_W = 380;
    private static final int PANEL_H = 190;
    private static final int TEXT = 0x404040;
    private static final int ACCENT = 0x1F4E8C;
    private static final int OK_COLOR = 0x1B6E2D;
    private static final int WARN_COLOR = 0x8A4B00;

    private Button scopeButton;
    private Button clearButton;

    public EnderScreen(EnderMenu menu, Inventory inventory, Component title) {
        super(menu, inventory, title);
        this.imageWidth = PANEL_W;
        this.imageHeight = PANEL_H;
    }

    @Override
    protected void init() {
        super.init();
        addRenderableWidget(Button.builder(Component.literal("<"), b -> press(EnderMenu.BUTTON_CHANNEL_PREV))
            .bounds(leftPos + 300, topPos + 22, 30, 18).build());
        addRenderableWidget(Button.builder(Component.literal(">"), b -> press(EnderMenu.BUTTON_CHANNEL_NEXT))
            .bounds(leftPos + 334, topPos + 22, 30, 18).build());
        scopeButton = addRenderableWidget(Button.builder(Component.empty(), b -> press(EnderMenu.BUTTON_TOGGLE_PUBLIC))
            .bounds(leftPos + 14, topPos + 48, 352, 18).build());
        clearButton = addRenderableWidget(Button.builder(
                Component.translatable("linepipes.ender.gui.clear_manual"), b -> press(EnderMenu.BUTTON_CLEAR_MANUAL))
            .bounds(leftPos + 14, topPos + 158, 352, 18).build());
    }

    private void press(int id) {
        if (minecraft != null && minecraft.gameMode != null) {
            minecraft.gameMode.handleInventoryButtonClick(menu.containerId, id);
        }
    }

    @Override
    protected void renderBg(GuiGraphics graphics, float partialTick, int mouseX, int mouseY) {
        int x = leftPos;
        int y = topPos;
        graphics.fill(x - 1, y - 1, x + PANEL_W + 1, y + PANEL_H + 1, 0xFF373737);
        graphics.fill(x, y, x + PANEL_W, y + PANEL_H, 0xFFC6C6C6);
        graphics.fill(x, y, x + PANEL_W - 1, y + 1, 0xFFFFFFFF);
        graphics.fill(x, y, x + 1, y + PANEL_H - 1, 0xFFFFFFFF);
        graphics.fill(x + 1, y + PANEL_H - 1, x + PANEL_W, y + PANEL_H, 0xFF555555);
        graphics.fill(x + PANEL_W - 1, y + 1, x + PANEL_W, y + PANEL_H - 1, 0xFF555555);

        graphics.drawCenteredString(font, title, x + PANEL_W / 2, y + 8, ACCENT);

        DyeColor channel = menu.channel();
        int swatch = 0xFF000000 | (channel.getFireworkColor() & 0xFFFFFF);
        graphics.fill(x + 14, y + 26, x + 26, y + 38, 0xFF373737);
        graphics.fill(x + 15, y + 27, x + 25, y + 37, swatch);
        graphics.drawString(font, Component.translatable("linepipes.ender.gui.channel",
            Component.translatable("color.minecraft." + channel.getName())),
            x + 32, y + 27, TEXT, false);

        boolean selfPublic = menu.isPublic();
        if (scopeButton != null) {
            scopeButton.setMessage(Component.translatable("linepipes.ender.gui.scope",
                Component.translatable(selfPublic ? "linepipes.wireless.scope.public"
                    : "linepipes.wireless.scope.private")));
        }
        graphics.drawString(font, Component.translatable("linepipes.ender.gui.channel_help"),
            x + 14, y + 70, 0x606060, false);

        graphics.drawString(font, Component.translatable("linepipes.ender.gui.tier", menu.range().label()),
            x + 14, y + 84, TEXT, false);
        graphics.drawString(font, Component.translatable("linepipes.ender.gui.effective",
            menu.effectiveRange().label()), x + 14, y + 96, TEXT, false);

        boolean linked = menu.linked() > 0;
        graphics.drawString(font, Component.translatable("linepipes.ender.gui.status",
                Component.translatable("linepipes.wireless.status." + menu.status().id())),
            x + 14, y + 108, linked ? OK_COLOR : WARN_COLOR, false);

        Component peerLine = linked
            ? Component.translatable("linepipes.jade.wireless_linked_yes", menu.linked())
            : Component.translatable("linepipes.jade.wireless_linked_no");
        graphics.drawString(font, peerLine, x + 14, y + 120, linked ? OK_COLOR : WARN_COLOR, false);

        int reasonCode = menu.reasonCode();
        if (reasonCode != WirelessLinks.REASON_NONE) {
            Component reason = WirelessLinks.reasonComponent(reasonCode, menu.reasonRange());
            Component reasonLine = Component.translatable("linepipes.jade.wireless_reason_prefix", reason);
            graphics.drawString(font, reasonLine, x + 14, y + 134, WARN_COLOR, false);
        } else {
            graphics.drawString(font, Component.translatable("linepipes.ender.gui.peers",
                menu.linked(), menu.outOfRange()), x + 14, y + 134, TEXT, false);
        }

        if (clearButton != null) {
            clearButton.visible = menu.manual();
            clearButton.active = menu.manual();
        }
    }

    @Override
    protected void renderLabels(GuiGraphics graphics, int mouseX, int mouseY) {
        // El titulo y las lineas se dibujan en renderBg para controlar el color.
    }

    @Override
    public boolean isPauseScreen() {
        return false;
    }
}
