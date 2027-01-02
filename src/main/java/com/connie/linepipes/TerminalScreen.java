package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;

/**
 * Searchable read-only terminal screen (H10-F6 / H9-F6). Draws the snapshot
 * sent by the server; there are no item slots to click.
 */
public class TerminalScreen extends AbstractContainerScreen<TerminalMenu> {
    private static final int TEXT_COLOR = 0x404040;
    private static final int TITLE_COLOR = 0x1F4E8C;
    private static final int ROW_HEIGHT = 16;
    private static final int MAX_ROWS = 12;
    private static final int LIST_Y = 44;
    private static final int SEARCH_Y = 22;
    private static final int MUTED = 0x666666;

    private EditBox searchBox;
    private int scroll;

    public TerminalScreen(TerminalMenu menu, Inventory inventory, Component title) {
        super(menu, inventory, title);
        this.imageWidth = 280;
        this.imageHeight = 252;
        this.titleLabelY = -1000;
        this.inventoryLabelY = -1000;
    }

    @Override
    protected void init() {
        super.init();
        searchBox = new EditBox(this.font, leftPos + 10, topPos + SEARCH_Y, imageWidth - 20, 14,
            Component.translatable("linepipes.terminal.search"));
        searchBox.setMaxLength(64);
        searchBox.setBordered(true);
        searchBox.setTextColor(TEXT_COLOR);
        searchBox.setHint(Component.translatable("linepipes.terminal.search"));
        searchBox.setResponder(text -> scroll = 0);
        addRenderableWidget(searchBox);
        setFocused(searchBox);
        searchBox.setFocused(true);
    }

    private List<TerminalScanner.Entry> filtered() {
        String query = searchBox == null ? "" : searchBox.getValue().trim().toLowerCase(Locale.ROOT);
        List<TerminalScanner.Entry> out = new ArrayList<>();
        for (TerminalScanner.Entry entry : menu.entries()) {
            String id = BuiltInRegistries.ITEM.getKey(entry.stack().getItem()).toString();
            String name = entry.stack().getHoverName().getString();
            if (query.isEmpty() || name.toLowerCase(Locale.ROOT).contains(query)
                || id.toLowerCase(Locale.ROOT).contains(query)) {
                out.add(entry);
            }
        }
        return out;
    }

    @Override
    public boolean mouseClicked(double mouseX, double mouseY, int button) {
        if (searchBox != null && searchBox.isMouseOver(mouseX, mouseY)) {
            setFocused(searchBox);
            searchBox.setFocused(true);
            return searchBox.mouseClicked(mouseX, mouseY, button);
        }
        return super.mouseClicked(mouseX, mouseY, button);
    }

    @Override
    public boolean keyPressed(int keyCode, int scanCode, int modifiers) {
        if (keyCode != 256 && searchBox != null && searchBox.isFocused()) {
            if (searchBox.keyPressed(keyCode, scanCode, modifiers)) {
                return true;
            }
            if (keyCode == 257 || keyCode == 335) {
                return true;
            }
        }
        return super.keyPressed(keyCode, scanCode, modifiers);
    }

    @Override
    public boolean mouseScrolled(double mouseX, double mouseY, double delta) {
        List<TerminalScanner.Entry> list = filtered();
        int maxScroll = Math.max(0, list.size() - MAX_ROWS);
        scroll = Math.max(0, Math.min(maxScroll, scroll - (int) Math.signum(delta)));
        return true;
    }

    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        this.renderBackground(graphics);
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

        graphics.drawString(font, Component.translatable("linepipes.terminal.title"),
            x + 8, y + 7, TITLE_COLOR, false);
        Component readonly = Component.translatable("linepipes.terminal.readonly");
        graphics.drawString(font, readonly, x + imageWidth - 8 - font.width(readonly), y + 7,
            MUTED, false);

        int listTop = y + LIST_Y;
        int listBottom = listTop + MAX_ROWS * ROW_HEIGHT;
        graphics.fill(x + 8, listTop - 2, x + imageWidth - 8, listBottom, 0xFF8B8B8B);
        graphics.fill(x + 9, listTop - 1, x + imageWidth - 9, listBottom - 1, 0xFF9E9E9E);

        List<TerminalScanner.Entry> list = filtered();
        if (menu.entries().isEmpty()) {
            graphics.drawCenteredString(font, Component.translatable("linepipes.terminal.empty"),
                x + imageWidth / 2, listTop + 44, MUTED);
            return;
        }
        if (list.isEmpty()) {
            graphics.drawCenteredString(font, Component.translatable("linepipes.terminal.no_results"),
                x + imageWidth / 2, listTop + 44, MUTED);
            return;
        }
        int maxScroll = Math.max(0, list.size() - MAX_ROWS);
        scroll = Math.max(0, Math.min(maxScroll, scroll));
        for (int row = 0; row < MAX_ROWS && scroll + row < list.size(); row++) {
            TerminalScanner.Entry entry = list.get(scroll + row);
            int rowY = listTop + row * ROW_HEIGHT;
            graphics.renderItem(entry.stack(), x + 12, rowY);
            String name = entry.stack().getHoverName().getString();
            graphics.drawString(font, name, x + 32, rowY + 4, TEXT_COLOR, false);
            String count = "x" + entry.count();
            graphics.drawString(font, count, x + imageWidth - 14 - font.width(count),
                rowY + 4, TITLE_COLOR, false);
        }
    }

    @Override
    protected void renderLabels(GuiGraphics graphics, int mouseX, int mouseY) {
        // Title/labels are drawn in renderBg; no player inventory is shown.
    }

    @Override
    protected void containerTick() {
        if (searchBox != null) {
            searchBox.tick();
        }
    }
}
