package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.NonNullList;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.world.Container;
import net.minecraft.world.ContainerHelper;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;

/**
 * Item filter of one side of a connection port (extraction or insertion).
 *
 * <p>It stores up to {@link #MAX_SIZE} (15) entries, enough for a netherite
 * port, but only the first {@link #activeSlots()} entries are active: 3 for
 * copper, 6 for iron, 9 for gold and 15 for netherite. An empty active list
 * means no restriction. With a whitelist only matching items pass; with a
 * blacklist matching items are blocked. The metadata flag chooses between
 * matching only the item id or also its NBT data.
 */
public class PortFilter implements Container {
    public static final int MAX_SIZE = 15;
    /** Legacy alias kept for older code/tests; the real capacity is MAX_SIZE. */
    public static final int SIZE = MAX_SIZE;
    public static final int DEFAULT_ACTIVE_SLOTS = PipeTier.COPPER.filterSlots();

    private final NonNullList<ItemStack> items = NonNullList.withSize(MAX_SIZE, ItemStack.EMPTY);
    /** Items reales de filtros antiguos (sin marca Reference) pendientes de devolver una vez. */
    private final List<ItemStack> legacyItems = new ArrayList<>();
    private boolean whitelist = true;
    private boolean matchNbt;
    private int activeSlots;
    private final Runnable changed;

    public PortFilter(Runnable changed) {
        this(changed, DEFAULT_ACTIVE_SLOTS);
    }

    public PortFilter(Runnable changed, int activeSlots) {
        this.changed = changed;
        this.activeSlots = clampActive(activeSlots);
    }

    private static int clampActive(int slots) {
        return Math.max(1, Math.min(MAX_SIZE, slots));
    }

    /** Number of visible/effective filter slots for the installed port tier. */
    public int activeSlots() {
        return activeSlots;
    }

    /** Sets how many leading slots are active (3, 6, 9 or 15). */
    public void setActiveSlots(int slots) {
        this.activeSlots = clampActive(slots);
    }

    public boolean isWhitelist() {
        return whitelist;
    }

    public void setWhitelist(boolean whitelist) {
        this.whitelist = whitelist;
        changed.run();
    }

    public boolean isMatchNbt() {
        return matchNbt;
    }

    public void setMatchNbt(boolean matchNbt) {
        this.matchNbt = matchNbt;
        changed.run();
    }

    /** True when the stack may pass this filter. Empty active filter allows everything. */
    public boolean allows(ItemStack stack) {
        if (stack.isEmpty()) {
            return false;
        }
        boolean hasEntries = false;
        boolean matched = false;
        for (int slot = 0; slot < activeSlots; slot++) {
            ItemStack entry = items.get(slot);
            if (entry.isEmpty()) {
                continue;
            }
            hasEntries = true;
            if (matchNbt ? ItemStack.isSameItemSameTags(entry, stack) : ItemStack.isSameItem(entry, stack)) {
                matched = true;
                break;
            }
        }
        if (!hasEntries) {
            return true;
        }
        return whitelist == matched;
    }

    /** Adds a filter entry in the active range; false when duplicate or full. */
    public boolean addEntry(ItemStack stack) {
        if (stack.isEmpty()) {
            return false;
        }
        for (int slot = 0; slot < activeSlots; slot++) {
            ItemStack entry = items.get(slot);
            if (entry.isEmpty()) {
                continue;
            }
            if (ItemStack.isSameItemSameTags(entry, stack)) {
                return false;
            }
        }
        for (int slot = 0; slot < activeSlots; slot++) {
            if (items.get(slot).isEmpty()) {
                ItemStack single = stack.copy();
                single.setCount(1);
                items.set(slot, single);
                changed.run();
                return true;
            }
        }
        return false;
    }

    /** Number of entries in the active range. */
    public int entryCount() {
        int count = 0;
        for (int slot = 0; slot < activeSlots; slot++) {
            if (!items.get(slot).isEmpty()) {
                count++;
            }
        }
        return count;
    }

    /** Short text for /linepipes info. */
    public String summary() {
        int count = entryCount();
        if (count == 0) {
            return "sin filtro";
        }
        return (whitelist ? "blanca" : "negra") + " " + count + (matchNbt ? " con meta" : " sin meta");
    }

    /** Vacia todas las entradas y restaura lista blanca sin metadatos. */
    public void clear() {
        for (int slot = 0; slot < MAX_SIZE; slot++) {
            items.set(slot, ItemStack.EMPTY);
        }
        whitelist = true;
        matchNbt = false;
        changed.run();
    }

    public CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        ListTag list = new ListTag();
        for (ItemStack entry : items) {
            if (!entry.isEmpty()) {
                list.add(entry.save(new CompoundTag()));
            }
        }
        tag.put("Items", list);
        tag.putBoolean("Whitelist", whitelist);
        tag.putBoolean("MatchNbt", matchNbt);
        tag.putBoolean("Reference", true);
        return tag;
    }

    public void load(CompoundTag tag) {
        for (int slot = 0; slot < MAX_SIZE; slot++) {
            items.set(slot, ItemStack.EMPTY);
        }
        ListTag list = tag.getList("Items", Tag.TAG_COMPOUND);
        boolean reference = tag.contains("Reference") && tag.getBoolean("Reference");
        for (int i = 0; i < list.size() && i < MAX_SIZE; i++) {
            ItemStack stack = ItemStack.of(list.getCompound(i));
            if (stack.isEmpty()) {
                continue;
            }
            if (!reference) {
                // Filtro antiguo: el item era real y se devuelve una sola vez.
                legacyItems.add(stack.copy());
                continue;
            }
            stack.setCount(1);
            items.set(i, stack);
        }
        whitelist = !tag.contains("Whitelist") || tag.getBoolean("Whitelist");
        matchNbt = tag.getBoolean("MatchNbt");
        changed.run();
    }

    /** Devuelve y vacia los items reales migrados de un filtro antiguo. */
    public List<ItemStack> drainLegacyItems() {
        if (legacyItems.isEmpty()) {
            return List.of();
        }
        List<ItemStack> result = new ArrayList<>(legacyItems);
        legacyItems.clear();
        return result;
    }

    // --- Container used by the port screen slots ---

    @Override
    public int getContainerSize() {
        return MAX_SIZE;
    }

    @Override
    public boolean isEmpty() {
        for (ItemStack entry : items) {
            if (!entry.isEmpty()) {
                return false;
            }
        }
        return true;
    }

    @Override
    public ItemStack getItem(int slot) {
        return slot >= 0 && slot < MAX_SIZE ? items.get(slot) : ItemStack.EMPTY;
    }

    @Override
    public ItemStack removeItem(int slot, int amount) {
        if (slot < 0 || slot >= MAX_SIZE) {
            return ItemStack.EMPTY;
        }
        ItemStack removed = ContainerHelper.removeItem(items, slot, amount);
        if (!removed.isEmpty()) {
            changed.run();
        }
        return removed;
    }

    @Override
    public ItemStack removeItemNoUpdate(int slot) {
        if (slot < 0 || slot >= MAX_SIZE) {
            return ItemStack.EMPTY;
        }
        return ContainerHelper.takeItem(items, slot);
    }

    @Override
    public void setItem(int slot, ItemStack stack) {
        if (slot < 0 || slot >= MAX_SIZE) {
            return;
        }
        ItemStack single = stack.isEmpty() ? ItemStack.EMPTY : stack.copy();
        if (!single.isEmpty()) {
            single.setCount(1);
        }
        items.set(slot, single);
        changed.run();
    }

    @Override
    public int getMaxStackSize() {
        return 1;
    }

    @Override
    public void setChanged() {
        changed.run();
    }

    @Override
    public boolean stillValid(Player player) {
        return true;
    }

    @Override
    public void clearContent() {
        for (int slot = 0; slot < MAX_SIZE; slot++) {
            items.set(slot, ItemStack.EMPTY);
        }
        changed.run();
    }
}
