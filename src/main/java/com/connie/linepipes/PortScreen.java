package com.connie.linepipes;

import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;

/** Screen of the connection port: extraction on the left, insertion on the right. */
public class PortScreen extends AbstractContainerScreen<PortMenu> {
    private static final int TEXT_COLOR = 0x404040;

    private Button extractToggle;
    private Button extractList;
    private Button extractMeta;
    private Button insertToggle;
    private Button insertList;
    private Button insertMeta;

    public PortScreen(PortMenu menu, Inventory inventory, Component title) {
        super(menu, inventory, title);
        this.imageWidth = PortMenu.PANEL_W;
        this.imageHeight = PortMenu.PANEL_H;
        this.titleLabelY = 8;
        this.inventoryLabelY = PortMenu.INV_Y - 12;
    }

    @Override
    protected void init() {
        super.init();
        int left = leftPos + PortMenu.LEFT_BUTTON_X;
        int right = leftPos + PortMenu.RIGHT_BUTTON_X;
        int width = PortMenu.BUTTON_WIDTH;
        extractToggle = addRenderableWidget(Button.builder(Component.empty(), b -> press(PortMenu.DATA_EXTRACT_ON))
            .bounds(left, topPos + PortMenu.ROW1_Y, width, 18).build());
        insertToggle = addRenderableWidget(Button.builder(Component.empty(), b -> press(PortMenu.DATA_INSERT_ON))
            .bounds(right, topPos + PortMenu.ROW1_Y, width, 18).build());
        extractList = addRenderableWidget(Button.builder(Component.empty(), b -> press(PortMenu.DATA_EXTRACT_WHITELIST))
            .bounds(left, topPos + PortMenu.ROW2_Y, width, 18).build());
        insertList = addRenderableWidget(Button.builder(Component.empty(), b -> press(PortMenu.DATA_INSERT_WHITELIST))
            .bounds(right, topPos + PortMenu.ROW2_Y, width, 18).build());
        extractMeta = addRenderableWidget(Button.builder(Component.empty(), b -> press(PortMenu.DATA_EXTRACT_META))
            .bounds(left, topPos + PortMenu.ROW3_Y, width, 18).build());
        insertMeta = addRenderableWidget(Button.builder(Component.empty(), b -> press(PortMenu.DATA_INSERT_META))
            .bounds(right, topPos + PortMenu.ROW3_Y, width, 18).build());
    }

    private void press(int id) {
        if (this.minecraft != null && this.minecraft.gameMode != null) {
            this.minecraft.gameMode.handleInventoryButtonClick(this.menu.containerId, id);
        }
    }

    private void updateButtons() {
        if (extractToggle == null) {
            return;
        }
        extractToggle.setMessage(Component.translatable(menu.flag(PortMenu.DATA_EXTRACT_ON)
            ? "linepipes.port.extract.on" : "linepipes.port.extract.off"));
        insertToggle.setMessage(Component.translatable(menu.flag(PortMenu.DATA_INSERT_ON)
            ? "linepipes.port.insert.on" : "linepipes.port.insert.off"));
        extractList.setMessage(Component.translatable(menu.flag(PortMenu.DATA_EXTRACT_WHITELIST)
            ? "linepipes.port.whitelist" : "linepipes.port.blacklist"));
        insertList.setMessage(Component.translatable(menu.flag(PortMenu.DATA_INSERT_WHITELIST)
            ? "linepipes.port.whitelist" : "linepipes.port.blacklist"));
        extractMeta.setMessage(Component.translatable(menu.flag(PortMenu.DATA_EXTRACT_META)
            ? "linepipes.port.meta.on" : "linepipes.port.meta.off"));
        insertMeta.setMessage(Component.translatable(menu.flag(PortMenu.DATA_INSERT_META)
            ? "linepipes.port.meta.on" : "linepipes.port.meta.off"));
    }

    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        this.renderBackground(graphics);
        updateButtons();
        super.render(graphics, mouseX, mouseY, partialTick);
    }

    @Override
    protected void renderBg(GuiGraphics graphics, float partialTick, int mouseX, int mouseY) {
        int x = leftPos;
        int y = topPos;

        graphics.fill(x - 1, y - 1, x + imageWidth + 1, y + imageHeight + 1, 0xFF373737);
        graphics.fill(x, y, x + imageWidth, y + imageHeight, 0xFFC6C6C6);
        graphics.fill(x, y, x + imageWidth - 1, y + 1, 0xFFFFFFFF);
        graphics.fill(x, y, x + 1, y + imageHeight - 1, 0xFFFFFFFF);
        graphics.fill(x + 1, y + imageHeight - 1, x + imageWidth, y + imageHeight, 0xFF555555);
        graphics.fill(x + imageWidth - 1, y + 1, x + imageWidth, y + imageHeight - 1, 0xFF555555);

        graphics.drawString(this.font, Component.translatable("linepipes.port.extract"),
            x + PortMenu.LEFT_BUTTON_X, y + 25, TEXT_COLOR, false);
        graphics.drawString(this.font, Component.translatable("linepipes.port.insert"),
            x + PortMenu.RIGHT_BUTTON_X, y + 25, TEXT_COLOR, false);
        graphics.fill(x + 100, y + 24, x + 101, y + 168, 0xFF8B8B8B);

        graphics.drawString(this.font, Component.translatable("linepipes.port.filter"),
            x + PortMenu.LEFT_BUTTON_X, y + 101, TEXT_COLOR, false);
        graphics.drawString(this.font, Component.translatable("linepipes.port.filter"),
            x + PortMenu.RIGHT_BUTTON_X, y + 101, TEXT_COLOR, false);

        for (Slot slot : this.menu.slots) {
            int slotX = x + slot.x;
            int slotY = y + slot.y;
            graphics.fill(slotX - 1, slotY - 1, slotX + 17, slotY + 17, 0xFF373737);
            graphics.fill(slotX, slotY, slotX + 16, slotY + 16, 0xFF8B8B8B);
        }
    }
}
