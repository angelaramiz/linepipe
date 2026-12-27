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
        this.titleLabelY = 6;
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

        int size = PortMenu.CONTROL_BUTTON_SIZE;
        Component minus = Component.translatable("linepipes.port.minus");
        Component plus = Component.translatable("linepipes.port.plus");
        addRenderableWidget(Button.builder(minus, b -> press(PortMenu.BUTTON_PRIORITY_MINUS))
            .bounds(leftPos + PortMenu.CONTROL_MINUS_X, topPos + PortMenu.CONTROL_PRIORITY_Y,
                size, size).build());
        addRenderableWidget(Button.builder(plus, b -> press(PortMenu.BUTTON_PRIORITY_PLUS))
            .bounds(leftPos + PortMenu.CONTROL_PLUS_X, topPos + PortMenu.CONTROL_PRIORITY_Y,
                size, size).build());
        addRenderableWidget(Button.builder(minus, b -> press(PortMenu.BUTTON_ORDER_MINUS))
            .bounds(leftPos + PortMenu.CONTROL_MINUS_X, topPos + PortMenu.CONTROL_ORDER_Y,
                size, size).build());
        addRenderableWidget(Button.builder(plus, b -> press(PortMenu.BUTTON_ORDER_PLUS))
            .bounds(leftPos + PortMenu.CONTROL_PLUS_X, topPos + PortMenu.CONTROL_ORDER_Y,
                size, size).build());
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

    private void drawValue(GuiGraphics graphics, int x, int y, int rowY, int value) {
        int boxX = x + PortMenu.CONTROL_VALUE_X;
        int boxY = y + rowY;
        int width = PortMenu.CONTROL_VALUE_W;
        int height = PortMenu.CONTROL_BUTTON_SIZE;
        graphics.fill(boxX - 1, boxY - 1, boxX + width + 1, boxY + height + 1, 0xFF373737);
        graphics.fill(boxX, boxY, boxX + width, boxY + height, 0xFF8B8B8B);
        graphics.drawCenteredString(font, Component.literal(Integer.toString(value)),
            boxX + width / 2, boxY + 5, TEXT_COLOR);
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

        Component context = Component.translatable("linepipes.port.header",
            Component.translatable("linepipes.face." + menu.face().getName()),
            menu.inventoryName());
        if (font.width(context) > imageWidth - 12) {
            context = Component.literal(font.plainSubstrByWidth(context.getString(), imageWidth - 18));
        }
        graphics.drawCenteredString(font, context, x + imageWidth / 2, y + PortMenu.CONTEXT_Y, TEXT_COLOR);

        graphics.drawString(this.font, Component.translatable("linepipes.port.extract"),
            x + PortMenu.LEFT_BUTTON_X, y + 28, TEXT_COLOR, false);
        graphics.drawString(this.font, Component.translatable("linepipes.port.insert"),
            x + PortMenu.RIGHT_BUTTON_X, y + 28, TEXT_COLOR, false);
        graphics.fill(x + 100, y + 24, x + 101, y + 164, 0xFF8B8B8B);

        graphics.drawString(this.font, Component.translatable("linepipes.port.filter"),
            x + PortMenu.LEFT_BUTTON_X, y + 98, TEXT_COLOR, false);
        graphics.drawString(this.font, Component.translatable("linepipes.port.filter"),
            x + PortMenu.RIGHT_BUTTON_X, y + 98, TEXT_COLOR, false);

        graphics.drawString(this.font, Component.translatable("linepipes.port.priority"),
            x + PortMenu.LEFT_BUTTON_X, y + PortMenu.CONTROL_PRIORITY_Y + 5, TEXT_COLOR, false);
        graphics.drawString(this.font, Component.translatable("linepipes.port.order"),
            x + PortMenu.LEFT_BUTTON_X, y + PortMenu.CONTROL_ORDER_Y + 5, TEXT_COLOR, false);
        drawValue(graphics, x, y, PortMenu.CONTROL_PRIORITY_Y, menu.priority());
        drawValue(graphics, x, y, PortMenu.CONTROL_ORDER_Y, menu.order());

        for (Slot slot : this.menu.slots) {
            int slotX = x + slot.x;
            int slotY = y + slot.y;
            graphics.fill(slotX - 1, slotY - 1, slotX + 17, slotY + 17, 0xFF373737);
            graphics.fill(slotX, slotY, slotX + 16, slotY + 16, 0xFF8B8B8B);
        }
    }
}
