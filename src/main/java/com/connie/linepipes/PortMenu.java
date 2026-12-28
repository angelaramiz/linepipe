package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.SimpleContainer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerData;
import net.minecraft.world.inventory.SimpleContainerData;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Interface of a pipe connection port.
 *
 * <p>The arm arrow chooses the face mode: {@code in} is an extraction port
 * (items leave the inventory) and {@code out} is an insertion port (items
 * enter it). The screen only shows the view of the active mode: one 3x3 filter
 * grid, an active/paused switch, whitelist/blacklist and metadata switches. In
 * insertion mode it also shows the priority and line order controls. Both
 * filters (extraction and insertion) stay stored separately in the pipe, so
 * turning the arrow with the wrench never loses either list.
 *
 * <p>Filter slots are real slots of the pipe block entity: the item placed is
 * the filter entry and is returned when taken out. The header shows which face
 * and which neighbour inventory are being edited.
 */
public class PortMenu extends AbstractContainerMenu {
    public static final int PANEL_W = 200;
    public static final int PANEL_H = 304;

    /** One visible filter column, centered in the panel: 3x3 slots. */
    public static final int FILTER_COLS = 3;
    public static final int FILTER_X = 73;
    public static final int FILTER_Y = 109;
    public static final int FILTER_SLOTS = PortFilter.SIZE;
    /** Slot index where the player inventory starts (after the 9 filter slots). */
    public static final int PLAYER_START = FILTER_SLOTS;
    public static final int INV_X = 20;
    public static final int INV_Y = 220;
    public static final int HOTBAR_Y = 278;

    /** Full-width buttons of the single visible view. */
    public static final int BUTTON_X = 12;
    public static final int BUTTON_WIDTH = 176;
    public static final int BUTTON_HEIGHT = 18;
    public static final int ROW1_Y = 38;
    public static final int ROW2_Y = 58;
    public static final int ROW3_Y = 78;
    /** Mode indicator heading, centered above the buttons. */
    public static final int MODE_Y = 28;
    /** Filter caption, centered above the 3x3 grid. */
    public static final int FILTER_LABEL_Y = 98;

    /** Header context line (face + connected inventory). */
    public static final int CONTEXT_Y = 18;

    /** Priority and line order controls (insertion view only). */
    public static final int CONTROL_PRIORITY_Y = 168;
    public static final int CONTROL_ORDER_Y = 188;
    public static final int CONTROL_BUTTON_SIZE = 18;
    public static final int CONTROL_MINUS_X = 104;
    public static final int CONTROL_VALUE_X = 124;
    public static final int CONTROL_VALUE_W = 32;
    public static final int CONTROL_PLUS_X = 158;

    public static final int DATA_EXTRACT_ON = 0;
    public static final int DATA_INSERT_ON = 1;
    public static final int DATA_EXTRACT_WHITELIST = 2;
    public static final int DATA_EXTRACT_META = 3;
    public static final int DATA_INSERT_WHITELIST = 4;
    public static final int DATA_INSERT_META = 5;
    public static final int DATA_PRIORITY = 6;
    public static final int DATA_ORDER = 7;
    public static final int DATA_COUNT = 8;

    public static final int BUTTON_PRIORITY_MINUS = 8;
    public static final int BUTTON_PRIORITY_PLUS = 9;
    public static final int BUTTON_ORDER_MINUS = 10;
    public static final int BUTTON_ORDER_PLUS = 11;

    private static final int VALUE_MIN = 0;
    private static final int VALUE_MAX = 99;

    private final BlockPos pipePos;
    private final Direction face;
    private final Component inventoryName;
    private final boolean extracting;
    private final ContainerData data;

    public PortMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        this(id, inventory, buffer.readBlockPos(), buffer.readEnum(Direction.class),
            buffer.readComponent(), buffer.readBoolean());
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face) {
        this(id, inventory, pipePos, face,
            connectedInventoryName(inventory.player.level(), pipePos, face),
            arrowExtracts(inventory.player.level(), pipePos, face));
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face,
                    Component inventoryName) {
        this(id, inventory, pipePos, face, inventoryName,
            arrowExtracts(inventory.player.level(), pipePos, face));
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face,
                    Component inventoryName, boolean extracting) {
        super(LinePipes.PORT_MENU.get(), id);
        this.pipePos = pipePos;
        this.face = face;
        this.inventoryName = inventoryName;
        this.extracting = extracting;
        this.data = new SimpleContainerData(DATA_COUNT);

        BlockEntity entity = inventory.player.level().getBlockEntity(pipePos);
        Container extract;
        Container insert;
        if (entity instanceof PipeBlockEntity pipe) {
            extract = pipe.extractFilter(face);
            insert = pipe.insertFilter(face);
        } else {
            extract = new SimpleContainer(PortFilter.SIZE);
            insert = new SimpleContainer(PortFilter.SIZE);
        }
        Container active = extracting ? extract : insert;

        for (int i = 0; i < FILTER_SLOTS; i++) {
            int row = i / FILTER_COLS;
            int col = i % FILTER_COLS;
            addSlot(new Slot(active, i, FILTER_X + col * 18, FILTER_Y + row * 18));
        }
        for (int row = 0; row < 3; row++) {
            for (int col = 0; col < 9; col++) {
                addSlot(new Slot(inventory, 9 + row * 9 + col,
                    INV_X + col * 18, INV_Y + row * 18));
            }
        }
        for (int col = 0; col < 9; col++) {
            addSlot(new Slot(inventory, col, INV_X + col * 18, HOTBAR_Y));
        }
        addDataSlots(data);

        if (inventory.player.level() instanceof ServerLevel level && entity instanceof PipeBlockEntity pipe) {
            refreshData(level, pipe);
        }
    }

    /** True when the face arrow points into the junction: extraction view. */
    public static boolean arrowExtracts(Level level, BlockPos pos, Direction face) {
        BlockState state = level.getBlockState(pos);
        if (state.getBlock() instanceof PipeBlock) {
            return state.getValue(PipeBlock.ARROWS.get(face)) == FlowArrow.IN;
        }
        return true;
    }

    /** Translated name of the block behind this port face (e.g. Chest, Furnace). */
    public static Component connectedInventoryName(Level level, BlockPos pipePos, Direction face) {
        BlockPos neighbour = pipePos.relative(face);
        if (level.isLoaded(neighbour)) {
            BlockState state = level.getBlockState(neighbour);
            if (!state.isAir()) {
                return state.getBlock().getName();
            }
        }
        return Component.translatable("linepipes.port.no_inventory");
    }

    private void refreshData(ServerLevel level, PipeBlockEntity pipe) {
        PortMode mode = pipe.effectiveMode(level, face);
        data.set(DATA_EXTRACT_ON, mode.canPull() ? 1 : 0);
        data.set(DATA_INSERT_ON, mode.canPush() ? 1 : 0);
        PortFilter extract = pipe.extractFilter(face);
        PortFilter insert = pipe.insertFilter(face);
        data.set(DATA_EXTRACT_WHITELIST, extract.isWhitelist() ? 1 : 0);
        data.set(DATA_EXTRACT_META, extract.isMatchNbt() ? 1 : 0);
        data.set(DATA_INSERT_WHITELIST, insert.isWhitelist() ? 1 : 0);
        data.set(DATA_INSERT_META, insert.isMatchNbt() ? 1 : 0);
        data.set(DATA_PRIORITY, pipe.priority(face));
        data.set(DATA_ORDER, pipe.order(face));
    }

    public boolean flag(int dataIndex) {
        return data.get(dataIndex) != 0;
    }

    public int priority() {
        return data.get(DATA_PRIORITY);
    }

    public int order() {
        return data.get(DATA_ORDER);
    }

    public Direction face() {
        return face;
    }

    public Component inventoryName() {
        return inventoryName;
    }

    /** True when this screen shows the extraction view (arrow in). */
    public boolean isExtracting() {
        return extracting;
    }

    private static int clamp(int value) {
        return Math.max(VALUE_MIN, Math.min(VALUE_MAX, value));
    }

    private static boolean isInsertOnlyControl(int id) {
        return id == DATA_INSERT_ON || id == DATA_INSERT_WHITELIST || id == DATA_INSERT_META
            || id == BUTTON_PRIORITY_MINUS || id == BUTTON_PRIORITY_PLUS
            || id == BUTTON_ORDER_MINUS || id == BUTTON_ORDER_PLUS;
    }

    private static boolean isExtractOnlyControl(int id) {
        return id == DATA_EXTRACT_ON || id == DATA_EXTRACT_WHITELIST || id == DATA_EXTRACT_META;
    }

    @Override
    public boolean clickMenuButton(Player player, int id) {
        if (!(player.level() instanceof ServerLevel level)) {
            return false;
        }
        if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
            return false;
        }
        // The screen only exposes the controls of the active view.
        if (extracting ? isInsertOnlyControl(id) : isExtractOnlyControl(id)) {
            return false;
        }
        PortFilter extract = pipe.extractFilter(face);
        PortFilter insert = pipe.insertFilter(face);
        PortFilter active = extracting ? extract : insert;
        switch (id) {
            case DATA_EXTRACT_ON, DATA_INSERT_ON -> {
                PortMode current = pipe.effectiveMode(level, face);
                boolean activeNow = extracting ? current.canPull() : current.canPush();
                // The interface is the boss: clear any legacy marker on the inventory.
                PortMarks.get(level).setRole(pipePos.relative(face), null);
                pipe.setPortActive(face, !activeNow);
            }
            case DATA_EXTRACT_WHITELIST, DATA_INSERT_WHITELIST ->
                active.setWhitelist(!active.isWhitelist());
            case DATA_EXTRACT_META, DATA_INSERT_META ->
                active.setMatchNbt(!active.isMatchNbt());
            case BUTTON_PRIORITY_MINUS -> pipe.setPriority(face, clamp(pipe.priority(face) - 1));
            case BUTTON_PRIORITY_PLUS -> pipe.setPriority(face, clamp(pipe.priority(face) + 1));
            case BUTTON_ORDER_MINUS -> pipe.setOrder(face, clamp(pipe.order(face) - 1));
            case BUTTON_ORDER_PLUS -> pipe.setOrder(face, clamp(pipe.order(face) + 1));
            default -> {
                return false;
            }
        }
        refreshData(level, pipe);
        return true;
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        if (index < 0 || index >= slots.size()) {
            return ItemStack.EMPTY;
        }
        Slot slot = slots.get(index);
        if (!slot.hasItem()) {
            return ItemStack.EMPTY;
        }
        ItemStack stack = slot.getItem();
        if (index < FILTER_SLOTS) {
            ItemStack copy = stack.copy();
            if (!moveItemStackTo(stack, PLAYER_START, slots.size(), true)) {
                return ItemStack.EMPTY;
            }
            if (stack.isEmpty()) {
                slot.set(ItemStack.EMPTY);
            } else {
                slot.setChanged();
            }
            return copy;
        }
        return moveIntoFilter(player, slot, stack);
    }

    /**
     * Shift-click from the player inventory into the 9 visible filter slots of
     * the active mode. One real item is moved as a filter entry (never the
     * whole stack, never a copy) and an item already present in the visible
     * list is not duplicated. If the visible list is full nothing moves.
     */
    private ItemStack moveIntoFilter(Player player, Slot source, ItemStack stack) {
        if (stack.isEmpty()) {
            return ItemStack.EMPTY;
        }
        PipeBlockEntity pipe = player.level() instanceof ServerLevel level
            && level.getBlockEntity(pipePos) instanceof PipeBlockEntity be ? be : null;
        PortFilter filter = pipe == null ? null
            : (extracting ? pipe.extractFilter(face) : pipe.insertFilter(face));
        if (filter != null) {
            for (int slot = 0; slot < PortFilter.SIZE; slot++) {
                ItemStack entry = filter.getItem(slot);
                if (entry.isEmpty()) {
                    continue;
                }
                boolean same = filter.isMatchNbt()
                    ? ItemStack.isSameItemSameTags(entry, stack)
                    : ItemStack.isSameItem(entry, stack);
                if (same) {
                    return ItemStack.EMPTY;
                }
            }
        } else {
            for (int slot = 0; slot < FILTER_SLOTS; slot++) {
                ItemStack entry = slots.get(slot).getItem();
                if (!entry.isEmpty() && ItemStack.isSameItemSameTags(entry, stack)) {
                    return ItemStack.EMPTY;
                }
            }
        }
        int empty = -1;
        for (int slot = 0; slot < FILTER_SLOTS; slot++) {
            if (!slots.get(slot).hasItem()) {
                empty = slot;
                break;
            }
        }
        if (empty < 0) {
            return ItemStack.EMPTY;
        }
        Slot target = slots.get(empty);
        ItemStack single = stack.copy();
        single.setCount(1);
        target.set(single);
        target.setChanged();
        stack.shrink(1);
        if (stack.isEmpty()) {
            source.set(ItemStack.EMPTY);
        } else {
            source.setChanged();
        }
        return single.copy();
    }

    @Override
    public boolean stillValid(Player player) {
        BlockEntity entity = player.level().getBlockEntity(pipePos);
        return entity instanceof PipeBlockEntity pipe && !pipe.isRemoved() && pipe.hasPort(face)
            && player.distanceToSqr(pipePos.getX() + 0.5, pipePos.getY() + 0.5,
                pipePos.getZ() + 0.5) <= 64.0;
    }
}
