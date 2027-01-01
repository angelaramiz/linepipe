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
 * Cuadrícula fantasma 3x3 de la banca (H9-F1).
 *
 * <p>Guarda una copia de referencia de 1 ítem por casilla, conservando la
 * posición (la forma importa). Nunca son ítems reales: no salen por el
 * inventario del jugador ni caen al romper la banca.
 */
public final class BenchPattern implements Container {
    public static final int SIZE = 9;

    private final NonNullList<ItemStack> items = NonNullList.withSize(SIZE, ItemStack.EMPTY);
    private final Runnable changed;

    public BenchPattern(Runnable changed) {
        this.changed = changed == null ? () -> { } : changed;
    }

    @Override
    public int getContainerSize() {
        return SIZE;
    }

    @Override
    public boolean isEmpty() {
        for (ItemStack stack : items) {
            if (!stack.isEmpty()) {
                return false;
            }
        }
        return true;
    }

    @Override
    public ItemStack getItem(int slot) {
        if (slot < 0 || slot >= SIZE) {
            return ItemStack.EMPTY;
        }
        return items.get(slot).copy();
    }

    /** Vista directa de solo lectura para recetas (copia de 1). */
    ItemStack recipeItem(int slot) {
        if (slot < 0 || slot >= SIZE) {
            return ItemStack.EMPTY;
        }
        ItemStack stack = items.get(slot);
        return stack.isEmpty() ? ItemStack.EMPTY : stack.copyWithCount(1);
    }

    @Override
    public ItemStack removeItem(int slot, int amount) {
        if (slot < 0 || slot >= SIZE) {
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
        if (slot < 0 || slot >= SIZE) {
            return ItemStack.EMPTY;
        }
        return ContainerHelper.takeItem(items, slot);
    }

    @Override
    public void setItem(int slot, ItemStack stack) {
        if (slot < 0 || slot >= SIZE) {
            return;
        }
        ItemStack single = stack == null || stack.isEmpty() ? ItemStack.EMPTY : stack.copy();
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
        for (int i = 0; i < SIZE; i++) {
            items.set(i, ItemStack.EMPTY);
        }
        changed.run();
    }

    CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        ListTag list = new ListTag();
        for (int i = 0; i < SIZE; i++) {
            ItemStack stack = items.get(i);
            if (stack.isEmpty()) {
                continue;
            }
            CompoundTag entry = stack.copyWithCount(1).save(new CompoundTag());
            entry.putByte("Slot", (byte) i);
            list.add(entry);
        }
        tag.put("Items", list);
        tag.putBoolean("Reference", true);
        return tag;
    }

    void load(CompoundTag tag) {
        for (int i = 0; i < SIZE; i++) {
            items.set(i, ItemStack.EMPTY);
        }
        if (tag == null) {
            changed.run();
            return;
        }
        ListTag list = tag.getList("Items", Tag.TAG_COMPOUND);
        int sequential = 0;
        for (int i = 0; i < list.size(); i++) {
            CompoundTag entry = list.getCompound(i);
            int slot = entry.contains("Slot", Tag.TAG_BYTE)
                ? entry.getByte("Slot") & 0xFF : sequential;
            sequential = slot + 1;
            if (slot < 0 || slot >= SIZE) {
                continue;
            }
            ItemStack stack = ItemStack.of(entry);
            if (stack.isEmpty()) {
                continue;
            }
            stack.setCount(1);
            items.set(slot, stack);
        }
        changed.run();
    }
}
