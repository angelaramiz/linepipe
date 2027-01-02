package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;

/** Screen of an installed logic gate (H10-F1/F2/F4). */
public class GateScreen extends AbstractContainerScreen<GateMenu> {
    private static final int TEXT_COLOR = 0x404040;
    private static final int TITLE_COLOR = 0x1F4E8C;
    private static final int STATUS_ON = 0x1B6E20;
    private static final int STATUS_OFF = 0x9E1B1B;

    private final List<Button> typeButtons = new ArrayList<>();
    private final List<Button> onButtons = new ArrayList<>();
    private Button logicButton;
    private Button actionButton;
    private Button timerButton;
    private Button latchButton;

    public GateScreen(GateMenu menu, Inventory inventory, Component title) {
        super(menu, inventory, title);
        this.imageWidth = GateMenu.PANEL_W;
        this.imageHeight = GateMenu.PANEL_H;
        this.titleLabelY = 7;
        this.inventoryLabelY = GateMenu.INV_Y - 12;
    }

    private void press(int id) {
        if (this.minecraft != null && this.minecraft.gameMode != null) {
            this.minecraft.gameMode.handleInventoryButtonClick(this.menu.containerId, id);
        }
    }

    @Override
    protected void init() {
        super.init();
        int x = leftPos;
        int y = topPos;
        for (int i = 0; i < menu.tier().maxConditions(); i++) {
            int rowY = y + GateMenu.ROW_Y0 + i * GateMenu.ROW_STEP;
            int base = GateMenu.BUTTON_CONDITION_BASE + i * GateMenu.CONDITION_OPS;
            Button type = addRenderableWidget(Button.builder(Component.empty(), b -> press(base))
                .bounds(x + 8, rowY, 92, 16).build());
            typeButtons.add(type);
            addRenderableWidget(Button.builder(Component.literal("-"), b -> press(base + 1))
                .bounds(x + 102, rowY, 14, 16).build());
            addRenderableWidget(Button.builder(Component.literal("+"), b -> press(base + 2))
                .bounds(x + 148, rowY, 14, 16).build());
            if (menu.tier().supportsNot()) {
                addRenderableWidget(Button.builder(Component.literal("NOT"), b -> press(base + 4))
                    .bounds(x + 164, rowY, 26, 16).build());
            }
            Button on = addRenderableWidget(Button.builder(Component.empty(), b -> press(base + 3))
                .bounds(x + 192, rowY, 36, 16).build());
            onButtons.add(on);
        }
        int controlY = y + GateMenu.ROW_Y0 + 8 * GateMenu.ROW_STEP + 2;
        if (menu.tier().supportsAndOr()) {
            logicButton = addRenderableWidget(Button.builder(Component.empty(),
                    b -> press(GateMenu.BUTTON_LOGIC))
                .bounds(x + 8, controlY, 96, 16).build());
        }
        actionButton = addRenderableWidget(Button.builder(Component.empty(),
                b -> press(GateMenu.BUTTON_ACTION_CYCLE))
            .bounds(x + 108, controlY, 120, 16).build());
        addRenderableWidget(Button.builder(Component.literal("-"), b -> press(GateMenu.BUTTON_ACTION_MINUS))
            .bounds(x + 8, controlY + 18, 16, 16).build());
        addRenderableWidget(Button.builder(Component.literal("+"), b -> press(GateMenu.BUTTON_ACTION_PLUS))
            .bounds(x + 100, controlY + 18, 16, 16).build());
        if (menu.tier().supportsTimerLatch()) {
            timerButton = addRenderableWidget(Button.builder(Component.empty(),
                    b -> press(GateMenu.BUTTON_TIMER_TOGGLE))
                .bounds(x + 8, controlY + 38, 120, 16).build());
            addRenderableWidget(Button.builder(Component.literal("-"),
                    b -> press(GateMenu.BUTTON_TIMER_MINUS))
                .bounds(x + 132, controlY + 38, 16, 16).build());
            addRenderableWidget(Button.builder(Component.literal("+"),
                    b -> press(GateMenu.BUTTON_TIMER_PLUS))
                .bounds(x + 180, controlY + 38, 16, 16).build());
            latchButton = addRenderableWidget(Button.builder(Component.empty(),
                    b -> press(GateMenu.BUTTON_LATCH_TOGGLE))
                .bounds(x + 8, controlY + 56, 120, 16).build());
            addRenderableWidget(Button.builder(Component.translatable("linepipes.gate.reset"),
                    b -> press(GateMenu.BUTTON_LATCH_RESET))
                .bounds(x + 132, controlY + 56, 64, 16).build());
        }
    }

    private void updateButtons() {
        int rows = menu.tier().maxConditions();
        for (int i = 0; i < typeButtons.size() && i < rows; i++) {
            GateCondition.Type[] all = GateCondition.Type.values();
            int ordinal = menu.conditionType(i);
            GateCondition.Type type = ordinal >= 0 && ordinal < all.length
                ? all[ordinal] : GateCondition.Type.REDSTONE_IN;
            String prefix = menu.conditionEnabled(i) ? "" : "(off) ";
            String negate = menu.conditionNegated(i) ? "NOT " : "";
            String label = switch (type) {
                case TANK_PERCENT_ABOVE, TANK_PERCENT_BELOW, ITEM_ABOVE, ITEM_BELOW ->
                    Component.translatable(type.translation(), menu.threshold(i)).getString();
                default -> Component.translatable(type.translation()).getString();
            };
            typeButtons.get(i).setMessage(Component.literal(prefix + negate + label));
            onButtons.get(i).setMessage(Component.translatable(menu.conditionEnabled(i)
                ? "linepipes.gate.on" : "linepipes.gate.off"));
        }
        if (logicButton != null) {
            logicButton.setMessage(Component.translatable(menu.useAnd()
                ? "linepipes.gate.logic.and" : "linepipes.gate.logic.or"));
        }
        GateAction.Type[] actions = GateAction.Type.values();
        int actionOrdinal = menu.actionType();
        GateAction.Type actionType = actionOrdinal >= 0 && actionOrdinal < actions.length
            ? actions[actionOrdinal] : GateAction.Type.EMIT_REDSTONE;
        actionButton.setMessage(Component.translatable(actionType.translation()));
        if (timerButton != null) {
            timerButton.setMessage(Component.translatable(menu.timerEnabled()
                ? "linepipes.gate.timer.on" : "linepipes.gate.timer.off", menu.timerTicks()));
        }
        if (latchButton != null) {
            latchButton.setMessage(Component.translatable(menu.latchEnabled()
                ? (menu.latched() ? "linepipes.gate.latch.on.latched" : "linepipes.gate.latch.on")
                : "linepipes.gate.latch.off"));
        }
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

        String title = Component.translatable("linepipes.gate.title",
            Component.translatable("linepipes.gate_tier." + menu.tier().id()),
            Component.translatable("linepipes.face." + menu.face().getName())).getString();
        graphics.drawString(font, title, x + 8, y + 8, TITLE_COLOR, false);
        String state = Component.translatable(menu.active()
            ? "linepipes.gate.state.active" : "linepipes.gate.state.idle").getString()
            + "  " + Component.translatable("linepipes.gate.output", menu.output()).getString();
        graphics.drawString(font, state, x + imageWidth - 8 - font.width(state), y + 8,
            menu.active() ? STATUS_ON : STATUS_OFF, false);

        int rows = menu.tier().maxConditions();
        for (int i = 0; i < rows; i++) {
            int rowY = y + GateMenu.ROW_Y0 + i * GateMenu.ROW_STEP;
            int boxX = x + 118;
            graphics.fill(boxX - 1, rowY - 1, boxX + 29, rowY + 17, 0xFF373737);
            graphics.fill(boxX, rowY, boxX + 28, rowY + 16, 0xFF8B8B8B);
            graphics.drawCenteredString(font, Component.literal(Integer.toString(menu.threshold(i))),
                boxX + 14, rowY + 4, TEXT_COLOR);
        }
        int controlY = y + GateMenu.ROW_Y0 + 8 * GateMenu.ROW_STEP + 2;
        String actionParam;
        GateAction.Type[] actions = GateAction.Type.values();
        int actionOrdinal = menu.actionType();
        GateAction.Type actionType = actionOrdinal >= 0 && actionOrdinal < actions.length
            ? actions[actionOrdinal] : GateAction.Type.EMIT_REDSTONE;
        if (actionType == GateAction.Type.SET_PORT_MODE) {
            PortMode[] modes = PortMode.values();
            int modeOrdinal = menu.actionMode();
            PortMode mode = modeOrdinal >= 0 && modeOrdinal < modes.length
                ? modes[modeOrdinal] : PortMode.OFF;
            actionParam = Component.translatable("linepipes.gate.action.param.mode",
                mode.label()).getString();
        } else {
            actionParam = Component.translatable("linepipes.gate.action.param.power",
                menu.actionPower()).getString();
        }
        graphics.drawCenteredString(font, Component.literal(actionParam), x + 62, controlY + 22, TEXT_COLOR);
        if (menu.tier().supportsTimerLatch()) {
            String timerValue = Component.translatable("linepipes.gate.timer.value",
                menu.timerTicks()).getString();
            graphics.drawCenteredString(font, Component.literal(timerValue), x + 164, controlY + 42, TEXT_COLOR);
        }
        graphics.drawString(font, Component.translatable("linepipes.gate.filter"),
            x + 8, y + GateMenu.FILTER_Y - 11, TEXT_COLOR, false);
        for (Slot slot : this.menu.slots) {
            int slotX = x + slot.x;
            int slotY = y + slot.y;
            graphics.fill(slotX - 1, slotY - 1, slotX + 17, slotY + 17, 0xFF373737);
            graphics.fill(slotX, slotY, slotX + 16, slotY + 16, 0xFF8B8B8B);
        }
    }
}
