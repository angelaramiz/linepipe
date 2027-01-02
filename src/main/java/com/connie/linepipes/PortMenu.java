package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ClickType;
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
 * enter it). The screen shows a single view for the active mode with the
 * exact filter grid of the installed port tier: copper 1x3 (3 slots), iron
 * 2x3 (6), gold 3x3 (9) and netherite 3x5 (15). In insertion mode it also shows
 * the priority and line order controls. Both filters stay stored separately
 * in the pipe, so turning the arrow with the wrench never loses either list.
 *
 * <p>Filter slots are reference-only entries (filtros fantasma): clicked()
 * handles every ClickType on a filter index server-side without touching the
 * player's cursor or inventory; PICKUP stores a copy of the carried item (or
 * clears with an empty cursor), QUICK_MOVE clears the filter slot, and SWAP,
 * CLONE, THROW, PICKUP_ALL and QUICK_CRAFT are ignored. quickMoveStack() only
 * moves stacks between the player's main inventory and hotbar; it never moves
 * items into or out of filters. The header shows the face and neighbour
 * inventory, and the subtitle shows the port tier and effective speed
 * (minimum of pipe tier and port tier).
 */
public class PortMenu extends AbstractContainerMenu {
    public static final int PANEL_W = 200;
    public static final int PANEL_H = 319;

    /** Base filter grid geometry; each PipeTier sets its own rows x columns. */
    public static final int FILTER_SLOT_STEP = 18;
    public static final int FILTER_Y = 122;
    public static final int INV_X = 20;
    public static final int INV_Y = 237;
    public static final int HOTBAR_Y = 295;

    /** Full-width buttons of the single visible view. */
    public static final int BUTTON_X = 12;
    public static final int BUTTON_WIDTH = 176;
    public static final int BUTTON_HEIGHT = 18;
    public static final int ROW1_Y = 50;
    public static final int ROW2_Y = 70;
    public static final int ROW3_Y = 90;
    /** Mode indicator heading, centered above the buttons. */
    public static final int MODE_Y = 39;
    /** Filter caption, centered above the tier grid. */
    public static final int FILTER_LABEL_Y = 111;

    /** Header context line (face + connected inventory) and tier subtitle. */
    public static final int TIER_Y = 19;
    public static final int CONTEXT_Y = 29;

    /** Priority (both views) and line order (insertion view only) controls. */
    public static final int CONTROL_PRIORITY_Y = 183;
    public static final int CONTROL_ORDER_Y = 203;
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
    public static final int DATA_PORT_TIER = 8;
    public static final int DATA_EFFECTIVE_SPEED = 9;
    public static final int DATA_EXTRACT_PRIORITY = 10;
    public static final int DATA_COUNT = 11;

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
    private final PipeTier portTier;
    private final ContainerData data;

    public PortMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        this(id, inventory, buffer.readBlockPos(), buffer.readEnum(Direction.class),
            buffer.readComponent(), buffer.readBoolean(), buffer.readEnum(PipeTier.class));
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face) {
        this(id, inventory, pipePos, face,
            connectedInventoryName(inventory.player.level(), pipePos, face),
            arrowExtracts(inventory.player.level(), pipePos, face),
            tierAt(inventory.player.level(), pipePos, face));
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face,
                    Component inventoryName) {
        this(id, inventory, pipePos, face, inventoryName,
            arrowExtracts(inventory.player.level(), pipePos, face),
            tierAt(inventory.player.level(), pipePos, face));
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face,
                    Component inventoryName, boolean extracting) {
        this(id, inventory, pipePos, face, inventoryName, extracting,
            tierAt(inventory.player.level(), pipePos, face));
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face,
                    Component inventoryName, boolean extracting, PipeTier portTier) {
        super(LinePipes.PORT_MENU.get(), id);
        this.pipePos = pipePos;
        this.face = face;
        this.inventoryName = inventoryName;
        this.extracting = extracting;
        this.portTier = portTier == null ? PipeTier.COPPER : portTier;
        this.data = new SimpleContainerData(DATA_COUNT);

        BlockEntity entity = inventory.player.level().getBlockEntity(pipePos);
        PortFilter extract;
        PortFilter insert;
        if (entity instanceof PipeBlockEntity pipe) {
            extract = pipe.extractFilter(face);
            insert = pipe.insertFilter(face);
        } else {
            extract = new PortFilter(() -> { }, PortFilter.MAX_SIZE);
            insert = new PortFilter(() -> { }, PortFilter.MAX_SIZE);
        }
        PortFilter active = extracting ? extract : insert;

        int filterSlots = filterSlots();
        int cols = portTier.filterCols();
        int gridX = filterGridX();
        for (int i = 0; i < filterSlots; i++) {
            int row = i / cols;
            int col = i % cols;
            addSlot(new ReferenceFilterSlot(active, i, gridX + col * FILTER_SLOT_STEP,
                FILTER_Y + row * FILTER_SLOT_STEP));
        }
        int playerStart = filterSlots;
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

    private static PipeTier tierAt(Level level, BlockPos pos, Direction face) {
        return level.getBlockEntity(pos) instanceof PipeBlockEntity pipe
            ? pipe.portTier(face) : PipeTier.COPPER;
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
        data.set(DATA_EXTRACT_PRIORITY, pipe.extractionPriority(face));
        data.set(DATA_ORDER, pipe.order(face));
        PipeTier installed = pipe.portTier(face);
        PipeBlock pipeBlock = pipe.getBlockState().getBlock() instanceof PipeBlock block
            ? block : null;
        PipeTier pipeTier = pipeBlock == null ? PipeTier.COPPER : pipeBlock.tier();
        PipeThickness thickness = pipeBlock == null ? PipeThickness.NORMAL : pipeBlock.thickness();
        int effectivePerCycle = Math.min(
            installed.itemsPerCycleAtThickness(thickness.multiplier()),
            pipeTier.itemsPerCycleAtThickness(thickness.multiplier()));
        data.set(DATA_PORT_TIER, installed.ordinal());
        data.set(DATA_EFFECTIVE_SPEED, effectivePerCycle * (20 / LinePipes.TRANSFER_INTERVAL));
    }

    public boolean flag(int dataIndex) {
        return data.get(dataIndex) != 0;
    }

    public int priority() {
        return data.get(DATA_PRIORITY);
    }

    /** Prioridad de extraccion de la cara (vista Extraccion). */
    public int extractionPriority() {
        return data.get(DATA_EXTRACT_PRIORITY);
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

    /** Installed port tier used by this screen. */
    public PipeTier portTier() {
        return portTier;
    }

    /** Number of active/visible filter slots of the installed port tier. */
    public int filterSlots() {
        return portTier.filterSlots();
    }

    public int filterCols() {
        return portTier.filterCols();
    }

    public int filterRows() {
        return portTier.filterRows();
    }

    /** Left pixel of the centered filter grid for this tier. */
    public int filterGridX() {
        int gridWidth = portTier.filterCols() * FILTER_SLOT_STEP - 2;
        return (PANEL_W - gridWidth) / 2;
    }

    /** Effectively reachable items per second (minimum of pipe tier and port tier). */
    public int effectiveSpeed() {
        int speed = data.get(DATA_EFFECTIVE_SPEED);
        return speed > 0 ? speed : portTier.itemsPerSecond();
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
            case BUTTON_PRIORITY_MINUS -> {
                if (extracting) {
                    pipe.setExtractionPriority(face, clamp(pipe.extractionPriority(face) - 1));
                } else {
                    pipe.setPriority(face, clamp(pipe.priority(face) - 1));
                }
            }
            case BUTTON_PRIORITY_PLUS -> {
                if (extracting) {
                    pipe.setExtractionPriority(face, clamp(pipe.extractionPriority(face) + 1));
                } else {
                    pipe.setPriority(face, clamp(pipe.priority(face) + 1));
                }
            }
            case BUTTON_ORDER_MINUS -> pipe.setOrder(face, clamp(pipe.order(face) - 1));
            case BUTTON_ORDER_PLUS -> pipe.setOrder(face, clamp(pipe.order(face) + 1));
            default -> {
                return false;
            }
        }
        refreshData(level, pipe);
        return true;
    }

    /**
     * Filtros fantasma: todo clic sobre un indice de filtro se resuelve solo
     * en el servidor sin pasar por {@code AbstractContainerMenu.doClick}.
     * El inventario/cursor del jugador nunca se modifica; el filtro guarda
     * como maximo una copia de referencia de 1 item.
     */
    @Override
    public void clicked(int slotId, int button, ClickType clickType, Player player) {
        if (!isFilterSlot(slotId)) {
            super.clicked(slotId, button, clickType, player);
            return;
        }
        // Validacion de servidor: el cliente no altera slots por su cuenta y
        // el puerto/tuberia deben seguir existiendo y al alcance.
        if (!(player.level() instanceof ServerLevel level)
            || !stillValid(player)
            || !(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)
            || !pipe.hasPort(face)) {
            return;
        }
        switch (clickType) {
            case PICKUP -> {
                ItemStack carried = this.getCarried();
                writeFilterSlot(slotId, carried.isEmpty() ? ItemStack.EMPTY : carried);
            }
            case QUICK_MOVE -> {
                // Shift-clic sobre un filtro: lo borra sin mover nada al jugador.
                writeFilterSlot(slotId, ItemStack.EMPTY);
            }
            case SWAP -> {
                // Teclas 1-9 / F: no-op sobre filtros.
            }
            case CLONE -> {
                // Clic central en creativo: no-op sobre filtros.
            }
            case THROW -> {
                // Tecla Q: no-op sobre filtros.
            }
            case PICKUP_ALL -> {
                // Doble clic: no-op sobre filtros.
            }
            case QUICK_CRAFT -> {
                // Arrastre: no-op sobre filtros.
            }
            default -> {
                // Cualquier otro clic sobre un filtro se ignora.
            }
        }
    }

    private boolean isFilterSlot(int slotId) {
        return slotId >= 0 && slotId < filterSlots() && slotId < slots.size()
            && slots.get(slotId) instanceof ReferenceFilterSlot;
    }

    /** Escribe una copia de 1 item (o vacia) en el filtro sin tocar al jugador. */
    private void writeFilterSlot(int slotId, ItemStack source) {
        if (!isFilterSlot(slotId)) {
            return;
        }
        ReferenceFilterSlot slot = (ReferenceFilterSlot) slots.get(slotId);
        ItemStack single = ItemStack.EMPTY;
        if (source != null && !source.isEmpty()) {
            single = source.copy();
            single.setCount(1);
        }
        slot.filter().setItem(slot.getSlotIndex(), single);
        slot.setChanged();
        broadcastChanges();
    }

    /**
     * Shift-clic (QUICK_MOVE) solo mueve stacks entre el inventario principal
     * (27 casillas) y la hotbar (9 casillas) del jugador. Los indices de
     * filtro se interceptan antes en {@link #clicked(int, int, ClickType, Player)}
     * y aqui tambien se rechazan: nunca entra ni sale nada de un filtro de
     * referencia, sin perdida ni duplicado.
     */
    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        if (index < 0 || index >= slots.size()) {
            return ItemStack.EMPTY;
        }
        Slot slot = slots.get(index);
        if (slot == null || !slot.hasItem() || slot instanceof ReferenceFilterSlot) {
            return ItemStack.EMPTY;
        }
        int playerStart = filterSlots();
        int hotbarStart = playerStart + 27;
        int playerEnd = hotbarStart + 9;
        if (index < playerStart || index >= playerEnd) {
            // Los filtros de referencia nunca participan en QUICK_MOVE.
            return ItemStack.EMPTY;
        }
        ItemStack stack = slot.getItem();
        ItemStack original = stack.copy();
        if (index < hotbarStart) {
            // Inventario principal -> hotbar.
            if (!moveItemStackTo(stack, hotbarStart, playerEnd, false)) {
                return ItemStack.EMPTY;
            }
        } else {
            // Hotbar -> inventario principal.
            if (!moveItemStackTo(stack, playerStart, hotbarStart, false)) {
                return ItemStack.EMPTY;
            }
        }
        if (stack.isEmpty()) {
            slot.setByPlayer(ItemStack.EMPTY);
        } else {
            slot.setChanged();
        }
        if (stack.getCount() == original.getCount()) {
            return ItemStack.EMPTY;
        }
        slot.onTake(player, stack);
        return original;
    }

    /**
     * Slot de filtro solo de referencia: no se puede recoger con mayPickup y
     * su getItem solo sirve para dibujar la entrada; los clics reales pasan
     * por {@link #clicked(int, int, ClickType, Player)}.
     */
    private static final class ReferenceFilterSlot extends Slot {
        private final PortFilter filter;

        ReferenceFilterSlot(PortFilter container, int slot, int x, int y) {
            super(container, slot, x, y);
            this.filter = container;
        }

        PortFilter filter() {
            return filter;
        }

        @Override
        public boolean mayPlace(ItemStack stack) {
            return false;
        }

        @Override
        public boolean mayPickup(Player player) {
            return false;
        }

        @Override
        public int getMaxStackSize() {
            return 1;
        }

        @Override
        public ItemStack remove(int amount) {
            if (amount <= 0) {
                return ItemStack.EMPTY;
            }
            // Borra la entrada sin ponerla en el cursor.
            container.removeItem(getSlotIndex(), amount);
            return ItemStack.EMPTY;
        }

        @Override
        public void setByPlayer(ItemStack stack) {
            if (stack.isEmpty()) {
                container.setItem(getSlotIndex(), ItemStack.EMPTY);
                return;
            }
            ItemStack single = stack.copy();
            single.setCount(1);
            container.setItem(getSlotIndex(), single);
        }
    }

    @Override
    public boolean stillValid(Player player) {
        BlockEntity entity = player.level().getBlockEntity(pipePos);
        return entity instanceof PipeBlockEntity pipe && !pipe.isRemoved() && pipe.hasPort(face)
            && player.distanceToSqr(pipePos.getX() + 0.5, pipePos.getY() + 0.5,
                pipePos.getZ() + 0.5) <= 64.0;
    }
}
