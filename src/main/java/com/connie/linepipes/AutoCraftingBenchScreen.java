package com.connie.linepipes;

import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;

/** Pantalla de la banca automática (H9-F1). */
public class AutoCraftingBenchScreen extends AbstractContainerScreen<AutoCraftingBenchMenu> {
    private static final int TEXT_COLOR = 0x404040;
    private static final int TITLE_COLOR = 0x1F4E8C;
    private static final int LABEL_COLOR = 0x3A3A3A;
    private static final int STATUS_OK = 0x1B6E20;
    private static final int STATUS_WARN = 0x8A4B00;
    private static final int STATUS_BAD = 0x9E1B1B;

    public AutoCraftingBenchScreen(AutoCraftingBenchMenu menu, Inventory inventory, Component title) {
        super(menu, inventory, title);
        this.imageWidth = AutoCraftingBenchMenu.PANEL_W;
        this.imageHeight = AutoCraftingBenchMenu.PANEL_H;
        this.titleLabelY = 6;
        this.inventoryLabelY = AutoCraftingBenchMenu.INV_Y - 11;
    }

    private Button continuousButton;
    private Button redstoneButton;
    private EditBox targetEdit;
    private int pendingTarget = -1;
    private long pendingSince;

    private void press(int id) {
        pendingTarget = -1;
        if (this.minecraft != null && this.minecraft.gameMode != null) {
            this.minecraft.gameMode.handleInventoryButtonClick(this.menu.containerId, id);
        }
    }

    @Override
    protected void init() {
        super.init();
        int x = leftPos;
        int y = topPos;
        addRenderableWidget(Button.builder(Component.literal("-10"),
                b -> press(AutoCraftingBenchMenu.BUTTON_TARGET_MINUS_10))
            .bounds(x + 24, y + 166, 24, 16).build());
        addRenderableWidget(Button.builder(Component.literal("-1"),
                b -> press(AutoCraftingBenchMenu.BUTTON_TARGET_MINUS))
            .bounds(x + 50, y + 166, 16, 16).build());
        addRenderableWidget(Button.builder(Component.literal("+1"),
                b -> press(AutoCraftingBenchMenu.BUTTON_TARGET_PLUS))
            .bounds(x + 120, y + 166, 16, 16).build());
        addRenderableWidget(Button.builder(Component.literal("+10"),
                b -> press(AutoCraftingBenchMenu.BUTTON_TARGET_PLUS_10))
            .bounds(x + 138, y + 166, 24, 16).build());
        redstoneButton = addRenderableWidget(Button.builder(Component.empty(),
                b -> press(AutoCraftingBenchMenu.BUTTON_REDSTONE))
            .bounds(x + 24, y + 186, 104, 16).build());
        continuousButton = addRenderableWidget(Button.builder(Component.empty(),
                b -> press(AutoCraftingBenchMenu.BUTTON_CONTINUOUS))
            .bounds(x + 132, y + 186, 94, 16).build());
        targetEdit = new EditBox(this.font, x + 68, y + 167, 40, 14,
            Component.translatable("linepipes.bench.target"));
        targetEdit.setBordered(false);
        targetEdit.setTextColor(TITLE_COLOR);
        targetEdit.setTextColorUneditable(TITLE_COLOR);
        targetEdit.setMaxLength(10);
        targetEdit.setFilter(text -> text.isEmpty() || text.matches("\\d{1,10}"));
        targetEdit.setValue(Integer.toString(menu.target()));
        targetEdit.setResponder(text -> centerTargetEdit());
        addRenderableWidget(targetEdit);
        centerTargetEdit();
    }

    /** Centra el numero del objetivo dentro de la caja entre los botones -10/-1/+1/+10. */
    private void centerTargetEdit() {
        if (targetEdit == null) {
            return;
        }
        int center = leftPos + 92;
        String value = targetEdit.getValue();
        int width = Math.max(10, font.width(value) + 2);
        targetEdit.setX(center - width / 2);
        targetEdit.setY(topPos + 167);
        targetEdit.setWidth(width);
    }

    private void focusTargetEdit() {
        if (targetEdit == null) {
            return;
        }
        pendingTarget = -1;
        setFocused(targetEdit);
        targetEdit.setFocused(true);
        targetEdit.moveCursorToEnd();
    }

    private int clampTargetText(String raw) {
        long parsed;
        try {
            parsed = Long.parseLong(raw.trim());
        } catch (NumberFormatException overflow) {
            return AutoCraftingBenchBlockEntity.TARGET_MAX;
        }
        if (parsed < AutoCraftingBenchBlockEntity.TARGET_MIN) {
            return AutoCraftingBenchBlockEntity.TARGET_MIN;
        }
        if (parsed > AutoCraftingBenchBlockEntity.TARGET_MAX) {
            return AutoCraftingBenchBlockEntity.TARGET_MAX;
        }
        return (int) parsed;
    }

    /** Manda el objetivo por el mismo paquete de boton que -10/-1/+1/+10. */
    private void sendTargetValue(int value) {
        if (this.minecraft == null || this.minecraft.gameMode == null) {
            return;
        }
        int container = this.menu.containerId;
        if (value <= AutoCraftingBenchMenu.BUTTON_TARGET_DIRECT_MAX) {
            this.minecraft.gameMode.handleInventoryButtonClick(container, -value);
            return;
        }
        this.minecraft.gameMode.handleInventoryButtonClick(container,
            AutoCraftingBenchMenu.BUTTON_TARGET_TEXT_BEGIN);
        for (char digit : Integer.toString(value).toCharArray()) {
            this.minecraft.gameMode.handleInventoryButtonClick(container,
                AutoCraftingBenchMenu.BUTTON_TARGET_TEXT_DIGIT_BASE + (digit - '0'));
        }
        this.minecraft.gameMode.handleInventoryButtonClick(container,
            AutoCraftingBenchMenu.BUTTON_TARGET_TEXT_COMMIT);
    }

    private void confirmTargetText() {
        if (targetEdit == null) {
            return;
        }
        String raw = targetEdit.getValue().trim();
        int value = raw.isEmpty() ? menu.target() : clampTargetText(raw);
        if (!raw.isEmpty()) {
            sendTargetValue(value);
            pendingTarget = value;
            pendingSince = System.currentTimeMillis();
        }
        targetEdit.setValue(Integer.toString(value));
        setFocused(null);
        targetEdit.setFocused(false);
        centerTargetEdit();
    }

    private void cancelTargetText() {
        if (targetEdit == null) {
            return;
        }
        targetEdit.setValue(Integer.toString(menu.target()));
        setFocused(null);
        targetEdit.setFocused(false);
        centerTargetEdit();
    }

    @Override
    public boolean keyPressed(int keyCode, int scanCode, int modifiers) {
        if (targetEdit != null && targetEdit.isFocused()) {
            if (keyCode == 256) { // Esc cancela y restaura
                cancelTargetText();
                return true;
            }
            if (keyCode == 257 || keyCode == 335) { // Enter confirma
                confirmTargetText();
                return true;
            }
            // Mientras el campo tiene foco ninguna tecla cierra la GUI (E), mueve al
            // jugador, cambia la hotbar ni suelta el item bajo el cursor.
            targetEdit.keyPressed(keyCode, scanCode, modifiers);
            return true;
        }
        return super.keyPressed(keyCode, scanCode, modifiers);
    }

    @Override
    public boolean charTyped(char codePoint, int modifiers) {
        if (targetEdit != null && targetEdit.isFocused()) {
            targetEdit.charTyped(codePoint, modifiers);
            return true;
        }
        return super.charTyped(codePoint, modifiers);
    }

    @Override
    public boolean mouseClicked(double mouseX, double mouseY, int button) {
        if (targetEdit != null) {
            boolean inside = mouseX >= leftPos + 65 && mouseX <= leftPos + 120
                && mouseY >= topPos + 164 && mouseY <= topPos + 184;
            if (inside) {
                focusTargetEdit();
                return true;
            }
            if (targetEdit.isFocused()) {
                confirmTargetText();
            }
        }
        return super.mouseClicked(mouseX, mouseY, button);
    }

    private void updateButtons() {
        if (continuousButton != null) {
            continuousButton.setMessage(Component.translatable(this.menu.continuous()
                ? "linepipes.bench.continuous.on" : "linepipes.bench.continuous.off"));
        }
        if (redstoneButton != null) {
            redstoneButton.setMessage(this.menu.redstoneMode().label());
        }
        if (targetEdit != null && !targetEdit.isFocused()) {
            int shown = menu.target();
            if (pendingTarget >= 0) {
                if (shown == pendingTarget) {
                    pendingTarget = -1;
                } else if (System.currentTimeMillis() - pendingSince > 1500L) {
                    pendingTarget = -1;
                } else {
                    shown = pendingTarget;
                }
            }
            String wanted = Integer.toString(shown);
            if (!wanted.equals(targetEdit.getValue())) {
                targetEdit.setValue(wanted);
            }
            centerTargetEdit();
        }
    }

    private int statusColor(BenchStatus status) {
        return switch (status) {
            case CRAFTING -> STATUS_OK;
            case NO_RECIPE, INVALID_RECIPE, UNSUPPORTED_RECIPE, REDSTONE_OFF,
                 MISSING_INGREDIENTS, OUTPUT_FULL -> STATUS_BAD;
            case TARGET_REACHED, WAITING_CHUNKS -> STATUS_WARN;
        };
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

        // Fondo de la cuadrícula de patrón y de la vista previa.
        graphics.fill(x + AutoCraftingBenchMenu.PATTERN_X - 3, y + AutoCraftingBenchMenu.PATTERN_Y - 3,
            x + AutoCraftingBenchMenu.PATTERN_X + 3 * 18 + 2,
            y + AutoCraftingBenchMenu.PATTERN_Y + 3 * 18 + 2, 0xFF8B8B8B);
        graphics.fill(x + AutoCraftingBenchMenu.PREVIEW_X - 3, y + AutoCraftingBenchMenu.PREVIEW_Y - 3,
            x + AutoCraftingBenchMenu.PREVIEW_X + 18, y + AutoCraftingBenchMenu.PREVIEW_Y + 18, 0xFF6E6E6E);

        graphics.drawString(font, Component.translatable("linepipes.bench.pattern"),
            x + AutoCraftingBenchMenu.PATTERN_X,
            y + AutoCraftingBenchMenu.PATTERN_Y + 3 * 18 + 4, LABEL_COLOR, false);
        graphics.drawString(font, Component.translatable("linepipes.bench.input"),
            x + AutoCraftingBenchMenu.INPUT_X, y + AutoCraftingBenchMenu.INPUT_Y - 11,
            LABEL_COLOR, false);
        graphics.drawString(font, Component.translatable("linepipes.bench.output"),
            x + AutoCraftingBenchMenu.OUTPUT_X, y + AutoCraftingBenchMenu.OUTPUT_Y - 11,
            LABEL_COLOR, false);

        graphics.drawString(font, Component.literal(">"),
            x + 82, y + 41, TITLE_COLOR, false);

        // Estado y barra de progreso arriba a la derecha, debajo del titulo.
        // La columna empieza en x=136 para no solapar las etiquetas largas de
        // la izquierda (patron/entrada/salida) en ningun idioma.
        int sx = x + 136;
        int sy = y + 30;
        BenchStatus status = menu.status();
        String statusText = status.label().getString();
        int maxWidth = imageWidth - 136 - 8;
        if (font.width(statusText) > maxWidth) {
            statusText = font.plainSubstrByWidth(statusText, maxWidth - 3) + "...";
        }
        graphics.drawString(font, Component.translatable("linepipes.bench.status"), sx, sy - 10,
            LABEL_COLOR, false);
        graphics.drawString(font, Component.literal(statusText), sx, sy, statusColor(status), false);

        int barX = sx;
        int barY = sy + 16;
        int barW = imageWidth - 136 - 12;
        int barH = 7;
        graphics.fill(barX - 1, barY - 1, barX + barW + 1, barY + barH + 1, 0xFF373737);
        graphics.fill(barX, barY, barX + barW, barY + barH, 0xFF5A5A5A);
        int ticks = Math.max(1, menu.craftTicks());
        int filled = Math.max(0, Math.min(barW, barW * menu.progress() / ticks));
        if (filled > 0) {
            graphics.fill(barX, barY, barX + filled, barY + barH, 0xFF2E8B57);
        }
        if (status == BenchStatus.CRAFTING) {
            graphics.fill(barX, barY, barX + Math.max(2, barW / 8), barY + barH, 0xFF6FE39A);
        }

        // Etiqueta de existencias (H9-F2).
        int infoY = barY + 14;
        if (!menu.continuous()) {
            String stockText = Component.translatable("linepipes.bench.stock_line",
                menu.stock(), menu.target()).getString();
            graphics.drawString(font, Component.literal(stockText), sx, infoY, TEXT_COLOR, false);
            graphics.drawString(font, Component.translatable(menu.continuous()
                ? "linepipes.bench.continuous.on" : "linepipes.bench.continuous.off"),
                sx, infoY + 11, TEXT_COLOR, false);
        } else {
            graphics.drawString(font, Component.translatable("linepipes.bench.stock_continuous",
                menu.stock()), sx, infoY, TEXT_COLOR, false);
            graphics.drawString(font, Component.translatable("linepipes.bench.continuous.on"),
                sx, infoY + 11, TEXT_COLOR, false);
        }

        graphics.drawString(font, this.menu.redstoneMode().label(), sx, infoY + 22,
            LABEL_COLOR, false);
        // Caja del objetivo entre los botones -/+ del objetivo (el numero es un EditBox).
        int targetX = x + 68;
        int targetY = y + 166;
        graphics.fill(targetX - 1, targetY - 1, targetX + 49, targetY + 17, 0xFF373737);
        graphics.fill(targetX, targetY, targetX + 48, targetY + 16, 0xFF8B8B8B);

        for (Slot slot : this.menu.slots) {
            int slotX = x + slot.x;
            int slotY = y + slot.y;
            graphics.fill(slotX - 1, slotY - 1, slotX + 17, slotY + 17, 0xFF373737);
            graphics.fill(slotX, slotY, slotX + 16, slotY + 16, 0xFF8B8B8B);
        }
    }

    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        this.renderBackground(graphics);
        updateButtons();
        super.render(graphics, mouseX, mouseY, partialTick);
        this.renderTooltip(graphics, mouseX, mouseY);
    }
}
