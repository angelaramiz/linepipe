package com.connie.linepipes;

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
 * <p>It is a tiny 9-slot container: the item placed in a slot is the filter
 * entry. An empty list means no restriction. With a whitelist only matching
 * items pass; with a blacklist matching items are blocked. The metadata flag
 * chooses between matching only the item id or also its NBT data.
 */
public class PortFilter implements Container {
    public static final int SIZE = 9;

    private final NonNullList<ItemStack> items = NonNullList.withSize(SIZE, ItemStack.EMPTY);
    private boolean whitelist = true;
    private boolean matchNbt;
    private final Runnable changed;

    public PortFilter(Runnable changed) {
        this.changed = changed;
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

    /** True when the stack may pass this filter. Empty filter allows everything. */
    public boolean allows(ItemStack stack) {
        if (stack.isEmpty()) {
            return false;
        }
        boolean hasEntries = false;
        boolean matched = false;
        for (ItemStack entry : items) {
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

    /** Adds a filter entry; false when it is a duplicate or the list is full. */
    public boolean addEntry(ItemStack stack) {
        if (stack.isEmpty()) {
            return false;
        }
        for (int slot = 0; slot < SIZE; slot++) {
            ItemStack entry = items.get(slot);
            if (entry.isEmpty()) {
                continue;
            }
            if (ItemStack.isSameItemSameTags(entry, stack)) {
                return false;
            }
        }
        for (int slot = 0; slot < SIZE; slot++) {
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

    public int entryCount() {
        int count = 0;
        for (ItemStack entry : items) {
            if (!entry.isEmpty()) {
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
        return tag;
    }

    public void load(CompoundTag tag) {
        for (int slot = 0; slot < SIZE; slot++) {
            items.set(slot, ItemStack.EMPTY);
        }
        ListTag list = tag.getList("Items", Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size() && i < SIZE; i++) {
            ItemStack stack = ItemStack.of(list.getCompound(i));
            if (!stack.isEmpty()) {
                stack.setCount(1);
            }
            items.set(i, stack);
        }
        whitelist = !tag.contains("Whitelist") || tag.getBoolean("Whitelist");
        matchNbt = tag.getBoolean("MatchNbt");
        changed.run();
    }

    // --- Container used by the port screen slots ---

    @Override
    public int getContainerSize() {
        return SIZE;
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
        return items.get(slot);
    }

    @Override
    public ItemStack removeItem(int slot, int amount) {
        ItemStack removed = ContainerHelper.removeItem(items, slot, amount);
        if (!removed.isEmpty()) {
            changed.run();
        }
        return removed;
    }

    @Override
    public ItemStack removeItemNoUpdate(int slot) {
        return ContainerHelper.takeItem(items, slot);
    }

    @Override
    public void setItem(int slot, ItemStack stack) {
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
        for (int slot = 0; slot < SIZE; slot++) {
            items.set(slot, ItemStack.EMPTY);
        }
        changed.run();
    }
}
