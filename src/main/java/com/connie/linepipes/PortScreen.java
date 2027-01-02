package com.connie.linepipes;

import java.util.function.ToIntFunction;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;

/**
 * Screen of the connection port. It shows a single view for the active mode of
 * the face: extraction (arrow in) or insertion (arrow out), never both. The
 * subtitle shows the installed port tier and effective speed, and the filter
 * grid has the exact tier shape: 1x3, 2x3, 3x3 or 3x5.
 */
public class PortScreen extends AbstractContainerScreen<PortMenu> {
    private static final int TEXT_COLOR = 0x404040;
    private static final int TIER_COLOR = 0x1F4E8C;
    private static final int MODE_EXTRACT_COLOR = 0x7A4A00;
    private static final int MODE_INSERT_COLOR = 0x1F4E8C;
    /** Free margin kept at both sides of the header lines. */
    public static final int HEADER_MARGIN = 8;
    private static final String ELLIPSIS = "...";

    private Button toggleButton;
    private Button listButton;
    private Button metaButton;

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
        int x = leftPos + PortMenu.BUTTON_X;
        int width = PortMenu.BUTTON_WIDTH;
        boolean extracting = menu.isExtracting();
        int toggleId = extracting ? PortMenu.DATA_EXTRACT_ON : PortMenu.DATA_INSERT_ON;
        int listId = extracting ? PortMenu.DATA_EXTRACT_WHITELIST : PortMenu.DATA_INSERT_WHITELIST;
        int metaId = extracting ? PortMenu.DATA_EXTRACT_META : PortMenu.DATA_INSERT_META;
        toggleButton = addRenderableWidget(Button.builder(Component.empty(), b -> press(toggleId))
            .bounds(x, topPos + PortMenu.ROW1_Y, width, PortMenu.BUTTON_HEIGHT).build());
        listButton = addRenderableWidget(Button.builder(Component.empty(), b -> press(listId))
            .bounds(x, topPos + PortMenu.ROW2_Y, width, PortMenu.BUTTON_HEIGHT).build());
        metaButton = addRenderableWidget(Button.builder(Component.empty(), b -> press(metaId))
            .bounds(x, topPos + PortMenu.ROW3_Y, width, PortMenu.BUTTON_HEIGHT).build());

        int size = PortMenu.CONTROL_BUTTON_SIZE;
        Component minus = Component.translatable("linepipes.port.minus");
        Component plus = Component.translatable("linepipes.port.plus");
        // La prioridad se configura en ambas vistas: extraccion e insercion.
        addRenderableWidget(Button.builder(minus, b -> press(PortMenu.BUTTON_PRIORITY_MINUS))
            .bounds(leftPos + PortMenu.CONTROL_MINUS_X, topPos + PortMenu.CONTROL_PRIORITY_Y,
                size, size).build());
        addRenderableWidget(Button.builder(plus, b -> press(PortMenu.BUTTON_PRIORITY_PLUS))
            .bounds(leftPos + PortMenu.CONTROL_PLUS_X, topPos + PortMenu.CONTROL_PRIORITY_Y,
                size, size).build());
        if (!extracting) {
            addRenderableWidget(Button.builder(minus, b -> press(PortMenu.BUTTON_ORDER_MINUS))
                .bounds(leftPos + PortMenu.CONTROL_MINUS_X, topPos + PortMenu.CONTROL_ORDER_Y,
                    size, size).build());
            addRenderableWidget(Button.builder(plus, b -> press(PortMenu.BUTTON_ORDER_PLUS))
                .bounds(leftPos + PortMenu.CONTROL_PLUS_X, topPos + PortMenu.CONTROL_ORDER_Y,
                    size, size).build());
        }
    }

    private void press(int id) {
        if (this.minecraft != null && this.minecraft.gameMode != null) {
            this.minecraft.gameMode.handleInventoryButtonClick(this.menu.containerId, id);
        }
    }

    private void updateButtons() {
        if (toggleButton == null) {
            return;
        }
        boolean extracting = menu.isExtracting();
        toggleButton.setMessage(Component.translatable(extracting
            ? line(menu.flag(PortMenu.DATA_EXTRACT_ON), "linepipes.port.extract.on", "linepipes.port.extract.off")
            : line(menu.flag(PortMenu.DATA_INSERT_ON), "linepipes.port.insert.on", "linepipes.port.insert.off")));
        boolean whitelist = extracting
            ? menu.flag(PortMenu.DATA_EXTRACT_WHITELIST) : menu.flag(PortMenu.DATA_INSERT_WHITELIST);
        listButton.setMessage(Component.translatable(whitelist
            ? "linepipes.port.whitelist" : "linepipes.port.blacklist"));
        boolean meta = extracting
            ? menu.flag(PortMenu.DATA_EXTRACT_META) : menu.flag(PortMenu.DATA_INSERT_META);
        metaButton.setMessage(Component.translatable(meta
            ? "linepipes.port.meta.on" : "linepipes.port.meta.off"));
    }

    private static String line(boolean condition, String whenTrue, String whenFalse) {
        return condition ? whenTrue : whenFalse;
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

    /**
     * Fits text into maxWidth pixels. When it does not fit, trims whole
     * characters from the end and appends "..." so the cut is explicit instead
     * of breaking mid-word silently.
     */
    public static String ellipsize(String text, int maxWidth, ToIntFunction<String> width) {
        if (text == null) {
            return "";
        }
        if (width.applyAsInt(text) <= maxWidth) {
            return text;
        }
        if (width.applyAsInt(ELLIPSIS) >= maxWidth) {
            return ELLIPSIS;
        }
        int end = text.length();
        while (end > 0) {
            String prefix = trimRight(text.substring(0, end));
            String candidate = prefix + ELLIPSIS;
            if (width.applyAsInt(candidate) <= maxWidth) {
                return candidate;
            }
            end--;
        }
        return ELLIPSIS;
    }

    private static String trimRight(String value) {
        int end = value.length();
        while (end > 0 && value.charAt(end - 1) == ' ') {
            end--;
        }
        return value.substring(0, end);
    }

    @Override
    protected void renderBg(GuiGraphics graphics, float partialTick, int mouseX, int mouseY) {
        int x = leftPos;
        int y = topPos;
        boolean extracting = menu.isExtracting();

        graphics.fill(x - 1, y - 1, x + imageWidth + 1, y + imageHeight + 1, 0xFF373737);
        graphics.fill(x, y, x + imageWidth, y + imageHeight, 0xFFC6C6C6);
        graphics.fill(x, y, x + imageWidth - 1, y + 1, 0xFFFFFFFF);
        graphics.fill(x, y, x + 1, y + imageHeight - 1, 0xFFFFFFFF);
        graphics.fill(x + 1, y + imageHeight - 1, x + imageWidth, y + imageHeight, 0xFF555555);
        graphics.fill(x + imageWidth - 1, y + 1, x + imageWidth, y + imageHeight - 1, 0xFF555555);

        int maxTextWidth = imageWidth - 2 * HEADER_MARGIN;
        String tierLine = Component.translatable("linepipes.port.tier_line",
            menu.portTier().label(), menu.effectiveSpeed()).getString();
        String fittedTier = ellipsize(tierLine, maxTextWidth, font::width);
        graphics.drawCenteredString(font, Component.literal(fittedTier), x + imageWidth / 2,
            y + PortMenu.TIER_Y, TIER_COLOR);

        String context = Component.translatable("linepipes.port.header",
            Component.translatable("linepipes.face." + menu.face().getName()),
            menu.inventoryName()).getString();
        String fitted = ellipsize(context, maxTextWidth, font::width);
        graphics.drawCenteredString(font, Component.literal(fitted), x + imageWidth / 2,
            y + PortMenu.CONTEXT_Y, TEXT_COLOR);

        Component modeLabel = Component.translatable(extracting
            ? "linepipes.port.mode.extract" : "linepipes.port.mode.insert");
        graphics.drawCenteredString(font, modeLabel, x + imageWidth / 2, y + PortMenu.MODE_Y,
            extracting ? MODE_EXTRACT_COLOR : MODE_INSERT_COLOR);

        Component filterLabel = Component.translatable(extracting
            ? "linepipes.port.filter.extract" : "linepipes.port.filter.insert");
        graphics.drawCenteredString(font, filterLabel, x + imageWidth / 2, y + PortMenu.FILTER_LABEL_Y,
            TEXT_COLOR);

        graphics.drawString(this.font, Component.translatable("linepipes.port.priority"),
            x + PortMenu.BUTTON_X, y + PortMenu.CONTROL_PRIORITY_Y + 5, TEXT_COLOR, false);
        if (!extracting) {
            graphics.drawString(this.font, Component.translatable("linepipes.port.order"),
                x + PortMenu.BUTTON_X, y + PortMenu.CONTROL_ORDER_Y + 5, TEXT_COLOR, false);
        }
        drawValue(graphics, x, y, PortMenu.CONTROL_PRIORITY_Y,
            extracting ? menu.extractionPriority() : menu.priority());
        if (!extracting) {
            drawValue(graphics, x, y, PortMenu.CONTROL_ORDER_Y, menu.order());
        }

        for (Slot slot : this.menu.slots) {
            int slotX = x + slot.x;
            int slotY = y + slot.y;
            graphics.fill(slotX - 1, slotY - 1, slotX + 17, slotY + 17, 0xFF373737);
            graphics.fill(slotX, slotY, slotX + 16, slotY + 16, 0xFF8B8B8B);
        }
    }
}
