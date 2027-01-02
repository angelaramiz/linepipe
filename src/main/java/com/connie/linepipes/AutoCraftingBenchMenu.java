package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.SimpleContainer;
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

/**
 * GUI de la banca automática (H9-F1): cuadrícula fantasma 3x3, vista previa,
 * entrada real, salida real e indicador de estado. Las casillas fantasma
 * interceptan todos los ClickType en el servidor sin tocar el cursor ni el
 * inventario del jugador, igual que los filtros de puerto.
 */
public class AutoCraftingBenchMenu extends AbstractContainerMenu {
    public static final int PANEL_W = 250;
    public static final int PANEL_H = 308;
    public static final int PATTERN_X = 14;
    public static final int PATTERN_Y = 18;
    public static final int PREVIEW_X = 98;
    public static final int PREVIEW_Y = 36;
    public static final int INPUT_X = 14;
    public static final int INPUT_Y = 96;
    public static final int OUTPUT_X = 14;
    public static final int OUTPUT_Y = 128;
    public static final int INV_X = 44;
    public static final int INV_Y = 226;
    public static final int HOTBAR_Y = 284;

    public static final int PATTERN_START = 0;
    public static final int PATTERN_COUNT = 9;
    public static final int PREVIEW_INDEX = 9;
    public static final int INPUT_START = 10;
    public static final int INPUT_COUNT = 4;
    public static final int OUTPUT_START = 14;
    public static final int OUTPUT_COUNT = 2;
    public static final int PLAYER_START = 16;
    public static final int PLAYER_END = 52;

    public static final int BUTTON_TARGET_MINUS_10 = 0;
    public static final int BUTTON_TARGET_MINUS = 1;
    public static final int BUTTON_TARGET_PLUS = 2;
    public static final int BUTTON_TARGET_PLUS_10 = 3;
    public static final int BUTTON_CONTINUOUS = 4;
    public static final int BUTTON_REDSTONE = 5;
    /** Protocolo del campo de texto del objetivo (mismo paquete que los botones). */
    public static final int BUTTON_TARGET_DIRECT_MAX = 127;
    public static final int BUTTON_TARGET_TEXT_DIGIT_BASE = 96;
    public static final int BUTTON_TARGET_TEXT_BEGIN = 106;
    public static final int BUTTON_TARGET_TEXT_COMMIT = 107;
    private final StringBuilder targetTextBuffer = new StringBuilder();

    private final BlockPos pos;
    @Nullable
    private final AutoCraftingBenchBlockEntity bench;
    private final SimpleContainer previewContainer;
    private final SimpleContainerData data = new SimpleContainerData(AutoCraftingBenchBlockEntity.DATA_COUNT);

    public AutoCraftingBenchMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        this(id, inventory, buffer.readBlockPos());
    }

    public AutoCraftingBenchMenu(int id, Inventory inventory, BlockPos pos) {
        super(LinePipes.AUTO_CRAFTING_BENCH_MENU.get(), id);
        this.pos = pos;
        BlockEntity entity = inventory.player.level().getBlockEntity(pos);
        AutoCraftingBenchBlockEntity found = (inventory.player.level() instanceof ServerLevel)
            && entity instanceof AutoCraftingBenchBlockEntity b ? b : null;
        this.bench = found;
        this.previewContainer = new SimpleContainer(1);

        ContainerLike patternC;
        ContainerLike inputC;
        ContainerLike outputC;
        if (found != null) {
            patternC = new ContainerLike(found.pattern());
            inputC = new ContainerLike(found.inputContainer());
            outputC = new ContainerLike(found.outputContainer());
        } else {
            patternC = new ContainerLike(new SimpleContainer(PATTERN_COUNT));
            inputC = new ContainerLike(new SimpleContainer(INPUT_COUNT));
            outputC = new ContainerLike(new SimpleContainer(OUTPUT_COUNT));
        }

        for (int row = 0; row < 3; row++) {
            for (int col = 0; col < 3; col++) {
                int index = row * 3 + col;
                addSlot(new GhostSlot(patternC.container, index,
                    PATTERN_X + col * 18, PATTERN_Y + row * 18));
            }
        }
        addSlot(new PreviewSlot(previewContainer, 0, PREVIEW_X, PREVIEW_Y));
        for (int i = 0; i < INPUT_COUNT; i++) {
            addSlot(new InputSlot(inputC.container, i, found, i,
                INPUT_X + i * 18, INPUT_Y));
        }
        for (int i = 0; i < OUTPUT_COUNT; i++) {
            int row = i / 9;
            int col = i % 9;
            addSlot(new OutputSlot(outputC.container, i,
                OUTPUT_X + col * 18, OUTPUT_Y + row * 18));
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
        if (found != null) {
            syncData();
            previewContainer.setItem(0, found.previewResult());
        }
    }

    /** Pequeño envoltorio para unificar Container de servidor y SimpleContainer cliente. */
    private static final class ContainerLike {
        final net.minecraft.world.Container container;

        ContainerLike(net.minecraft.world.Container container) {
            this.container = container;
        }
    }

    private void syncData() {
        if (bench == null) {
            return;
        }
        data.set(AutoCraftingBenchBlockEntity.DATA_STATUS, bench.status().ordinal());
        data.set(AutoCraftingBenchBlockEntity.DATA_PROGRESS, bench.progress());
        data.set(AutoCraftingBenchBlockEntity.DATA_CRAFT_TICKS, bench.definition().craftTicks());
        data.set(AutoCraftingBenchBlockEntity.DATA_TARGET, bench.target());
        data.set(AutoCraftingBenchBlockEntity.DATA_STOCK, Math.min(1_000_000_000, bench.stock()));
        data.set(AutoCraftingBenchBlockEntity.DATA_STOCK_KNOWN, bench.stockKnown() ? 1 : 0);
        data.set(AutoCraftingBenchBlockEntity.DATA_REDSTONE, bench.redstoneMode().ordinal());
        data.set(AutoCraftingBenchBlockEntity.DATA_CONTINUOUS, bench.continuous() ? 1 : 0);
        data.set(AutoCraftingBenchBlockEntity.DATA_REDSTONE_POWERED,
            bench.getLevel() != null && bench.getLevel().getBestNeighborSignal(pos) > 0 ? 1 : 0);
    }

    @Override
    public void broadcastChanges() {
        if (bench != null) {
            syncData();
            ItemStack current = previewContainer.getItem(0);
            ItemStack wanted = bench.previewResult();
            if (!ItemStack.matches(current, wanted)) {
                previewContainer.setItem(0, wanted);
            }
        }
        super.broadcastChanges();
    }

    public BenchStatus status() {
        int ordinal = data.get(AutoCraftingBenchBlockEntity.DATA_STATUS);
        BenchStatus[] values = BenchStatus.values();
        return ordinal >= 0 && ordinal < values.length ? values[ordinal] : BenchStatus.NO_RECIPE;
    }

    public int progress() {
        return data.get(AutoCraftingBenchBlockEntity.DATA_PROGRESS);
    }

    public int craftTicks() {
        int ticks = data.get(AutoCraftingBenchBlockEntity.DATA_CRAFT_TICKS);
        return ticks <= 0 ? AutoCraftingBenchDefinition.BASE.craftTicks() : ticks;
    }

    public int target() {
        int value = data.get(AutoCraftingBenchBlockEntity.DATA_TARGET);
        return value <= 0 ? 64 : value;
    }

    public int stock() {
        return data.get(AutoCraftingBenchBlockEntity.DATA_STOCK);
    }

    public boolean stockKnown() {
        return data.get(AutoCraftingBenchBlockEntity.DATA_STOCK_KNOWN) != 0;
    }

    public BenchRedstoneMode redstoneMode() {
        int ordinal = data.get(AutoCraftingBenchBlockEntity.DATA_REDSTONE);
        BenchRedstoneMode[] values = BenchRedstoneMode.values();
        return ordinal >= 0 && ordinal < values.length ? values[ordinal] : BenchRedstoneMode.REQUIRE_ON;
    }

    public boolean continuous() {
        return data.get(AutoCraftingBenchBlockEntity.DATA_CONTINUOUS) != 0;
    }

    public boolean redstonePowered() {
        return data.get(AutoCraftingBenchBlockEntity.DATA_REDSTONE_POWERED) != 0;
    }

    public BlockPos pos() {
        return pos;
    }

    private static final class GhostSlot extends Slot {
        GhostSlot(net.minecraft.world.Container container, int slot, int x, int y) {
            super(container, slot, x, y);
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
            container.removeItem(getSlotIndex(), amount);
            return ItemStack.EMPTY;
        }
    }

    private static final class PreviewSlot extends Slot {
        PreviewSlot(net.minecraft.world.Container container, int slot, int x, int y) {
            super(container, slot, x, y);
        }

        @Override
        public boolean mayPlace(ItemStack stack) {
            return false;
        }

        @Override
        public boolean mayPickup(Player player) {
            return false;
        }
    }

    private static final class InputSlot extends Slot {
        @Nullable
        private final AutoCraftingBenchBlockEntity bench;
        private final int index;

        InputSlot(net.minecraft.world.Container container, int slot,
                  @Nullable AutoCraftingBenchBlockEntity bench, int index, int x, int y) {
            super(container, slot, x, y);
            this.bench = bench;
            this.index = index;
        }

        @Override
        public boolean mayPlace(ItemStack stack) {
            return bench == null || bench.canGuiPlace(index, stack);
        }

        @Override
        public int getMaxStackSize() {
            return Math.min(64, container.getMaxStackSize());
        }
    }

    private static final class OutputSlot extends Slot {
        OutputSlot(net.minecraft.world.Container container, int slot, int x, int y) {
            super(container, slot, x, y);
        }

        @Override
        public boolean mayPlace(ItemStack stack) {
            return false;
        }
    }

    private boolean isPatternSlot(int slotId) {
        return slotId >= PATTERN_START && slotId < PATTERN_START + PATTERN_COUNT;
    }

    @Override
    public void clicked(int slotId, int button, ClickType clickType, Player player) {
        if (slotId == PREVIEW_INDEX) {
            return;
        }
        if (!isPatternSlot(slotId)) {
            super.clicked(slotId, button, clickType, player);
            return;
        }
        if (bench == null || !(player.level() instanceof ServerLevel)
            || !(player.level().getBlockEntity(pos) instanceof AutoCraftingBenchBlockEntity)) {
            return;
        }
        if (!stillValid(player)) {
            return;
        }
        switch (clickType) {
            case PICKUP -> {
                ItemStack carried = this.getCarried();
                bench.setPatternSlot(slotId, carried.isEmpty() ? ItemStack.EMPTY : carried);
            }
            case QUICK_MOVE -> bench.setPatternSlot(slotId, ItemStack.EMPTY);
            default -> {
                // SWAP, CLONE, THROW, PICKUP_ALL, QUICK_CRAFT: no-op sobre fantasmas.
            }
        }
        broadcastChanges();
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        if (index < 0 || index >= slots.size()) {
            return ItemStack.EMPTY;
        }
        Slot slot = slots.get(index);
        if (slot == null || !slot.hasItem() || slot instanceof GhostSlot
            || slot instanceof PreviewSlot) {
            return ItemStack.EMPTY;
        }
        ItemStack stack = slot.getItem();
        ItemStack original = stack.copy();
        if (index >= PLAYER_START && index < PLAYER_END) {
            if (!moveItemStackTo(stack, INPUT_START, INPUT_START + INPUT_COUNT, false)) {
                return ItemStack.EMPTY;
            }
        } else if ((index >= INPUT_START && index < OUTPUT_START + OUTPUT_COUNT)) {
            if (!moveItemStackTo(stack, PLAYER_START, PLAYER_END, false)) {
                return ItemStack.EMPTY;
            }
        } else {
            return ItemStack.EMPTY;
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

    @Override
    public boolean clickMenuButton(Player player, int id) {
        if (bench == null || !(player instanceof net.minecraft.server.level.ServerPlayer)) {
            return false;
        }
        if (bench.getLevel() == null) {
            return false;
        }
        boolean handled = false;
        if (id < 0) {
            // Valor directo 1..127 en un solo paquete de boton (validado y ajustado al rango).
            if (id != Integer.MIN_VALUE) {
                handled = bench.setTargetClamped(-id);
            }
        } else if (id >= BUTTON_TARGET_TEXT_DIGIT_BASE
                && id < BUTTON_TARGET_TEXT_DIGIT_BASE + 10) {
            if (targetTextBuffer.length() < 10) {
                targetTextBuffer.append((char) ('0' + (id - BUTTON_TARGET_TEXT_DIGIT_BASE)));
            }
            handled = true;
        } else if (id == BUTTON_TARGET_TEXT_BEGIN) {
            targetTextBuffer.setLength(0);
            handled = true;
        } else if (id == BUTTON_TARGET_TEXT_COMMIT) {
            String text = targetTextBuffer.toString();
            targetTextBuffer.setLength(0);
            if (!text.isEmpty()) {
                long parsed;
                try {
                    parsed = Long.parseLong(text);
                } catch (NumberFormatException overflow) {
                    parsed = AutoCraftingBenchBlockEntity.TARGET_MAX;
                }
                int clamped = (int) Math.max(AutoCraftingBenchBlockEntity.TARGET_MIN,
                    Math.min(AutoCraftingBenchBlockEntity.TARGET_MAX, parsed));
                handled = bench.setTargetClamped(clamped);
            } else {
                handled = true; // vacio: no cambia el valor
            }
        } else {
            switch (id) {
                case BUTTON_TARGET_MINUS_10 -> handled = bench.setTargetClamped(bench.target() - 10);
                case BUTTON_TARGET_MINUS -> handled = bench.setTargetClamped(bench.target() - 1);
                case BUTTON_TARGET_PLUS -> handled = bench.setTargetClamped(bench.target() + 1);
                case BUTTON_TARGET_PLUS_10 -> handled = bench.setTargetClamped(bench.target() + 10);
                case BUTTON_CONTINUOUS -> {
                    bench.setContinuous(!bench.continuous());
                    handled = true;
                }
                case BUTTON_REDSTONE -> {
                    bench.cycleRedstoneMode();
                    handled = true;
                }
                default -> handled = false;
            }
        }
        if (handled) {
            syncData();
            broadcastChanges();
        }
        return handled;
    }

    @Override
    public boolean stillValid(Player player) {
        Level level = player.level();
        if (!(level.getBlockState(pos).getBlock() instanceof AutoCraftingBenchBlock)) {
            return false;
        }
        if (bench != null && bench.isRemoved()) {
            return false;
        }
        return player.distanceToSqr(pos.getX() + 0.5, pos.getY() + 0.5, pos.getZ() + 0.5) <= 64.0;
    }
}
