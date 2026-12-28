package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.world.item.ItemStack;

/**
 * Buffer interno tipo tolva de una tubería (H4-F1), sin GUI.
 *
 * <p>La capacidad se mide en ítems y depende del grosor: 4 en 1x, 8 en 2x,
 * 16 en 4x y 32 en 8x. Los stacks se guardan respetando siempre
 * {@link ItemStack#getMaxStackSize()} (no hay tope fijo de 64) y se persisten
 * en NBT como lista de stacks. Al romper la tubería su contenido cae al suelo.
 */
final class PipeBuffer {
    private final List<ItemStack> stacks = new ArrayList<>();

    int count() {
        int total = 0;
        for (ItemStack stack : stacks) {
            total += stack.getCount();
        }
        return total;
    }

    boolean isEmpty() {
        return count() <= 0;
    }

    /** Copia del primer stack no vacío, o vacío si el buffer está vacío. */
    ItemStack firstStack() {
        for (ItemStack stack : stacks) {
            if (!stack.isEmpty()) {
                return stack.copy();
            }
        }
        return ItemStack.EMPTY;
    }

    /**
     * Inserta hasta {@code capacity} ítems totales. Devuelve la cantidad
     * realmente insertada (o que se insertaría en modo simulado).
     */
    int insert(ItemStack input, int capacity, boolean simulate) {
        if (input == null || input.isEmpty() || capacity <= 0) {
            return 0;
        }
        int room = capacity - count();
        if (room <= 0) {
            return 0;
        }
        boolean mutable = !simulate;
        ItemStack remaining = input.copy();
        int inserted = 0;
        if (mutable) {
            for (ItemStack existing : stacks) {
                if (remaining.isEmpty() || inserted >= room) {
                    break;
                }
                if (existing.isEmpty() || !ItemStack.isSameItemSameTags(existing, remaining)) {
                    continue;
                }
                int limit = Math.min(existing.getMaxStackSize(), remaining.getMaxStackSize());
                int canMove = Math.min(room - inserted, limit - existing.getCount());
                canMove = Math.min(canMove, remaining.getCount());
                if (canMove > 0) {
                    existing.grow(canMove);
                    remaining.shrink(canMove);
                    inserted += canMove;
                }
            }
        } else {
            // Simulación: contar huecos en stacks existentes compatibles.
            int simulatedCount = count();
            for (ItemStack existing : stacks) {
                if (remaining.isEmpty() || inserted >= room) {
                    break;
                }
                if (existing.isEmpty() || !ItemStack.isSameItemSameTags(existing, remaining)) {
                    continue;
                }
                int limit = Math.min(existing.getMaxStackSize(), remaining.getMaxStackSize());
                int canMove = Math.min(Math.min(room - inserted, capacity - simulatedCount),
                    Math.min(limit - existing.getCount(), remaining.getCount()));
                if (canMove > 0) {
                    remaining.shrink(canMove);
                    simulatedCount += canMove;
                    inserted += canMove;
                }
            }
            while (!remaining.isEmpty() && inserted < room) {
                int limit = Math.min(remaining.getMaxStackSize(), capacity - count() - inserted);
                if (limit <= 0) {
                    break;
                }
                int take = Math.min(limit, remaining.getCount());
                remaining.shrink(take);
                inserted += take;
            }
            return inserted;
        }
        while (!remaining.isEmpty() && inserted < room) {
            int limit = Math.min(remaining.getMaxStackSize(), capacity - count());
            if (limit <= 0) {
                break;
            }
            int take = Math.min(limit, remaining.getCount());
            ItemStack piece = remaining.split(take);
            stacks.add(piece);
            inserted += take;
        }
        return inserted;
    }

    /**
     * Extrae hasta {@code max} ítems empezando por el primer stack (los stacks
     * del mismo objeto se fusionan al insertar). Devuelve una copia extraída.
     */
    ItemStack extractFirst(int max, boolean simulate) {
        if (max <= 0) {
            return ItemStack.EMPTY;
        }
        int remaining = max;
        ItemStack result = ItemStack.EMPTY;
        for (int index = 0; index < stacks.size() && remaining > 0; index++) {
            ItemStack stack = stacks.get(index);
            if (stack.isEmpty()) {
                continue;
            }
            int take = Math.min(stack.getCount(), remaining);
            if (take <= 0) {
                continue;
            }
            if (!simulate) {
                ItemStack piece = stack.split(take);
                if (result.isEmpty()) {
                    result = piece;
                } else {
                    result.grow(piece.getCount());
                }
            } else {
                if (result.isEmpty()) {
                    result = stack.copyWithCount(take);
                } else {
                    result.grow(take);
                }
            }
            remaining -= take;
        }
        if (!simulate) {
            stacks.removeIf(ItemStack::isEmpty);
        }
        return result;
    }

    List<ItemStack> snapshot() {
        List<ItemStack> copies = new ArrayList<>(stacks.size());
        for (ItemStack stack : stacks) {
            if (!stack.isEmpty()) {
                copies.add(stack.copy());
            }
        }
        return copies;
    }

    void clear() {
        stacks.clear();
    }

    ListTag save() {
        ListTag list = new ListTag();
        for (ItemStack stack : stacks) {
            if (stack.isEmpty()) {
                continue;
            }
            CompoundTag entry = new CompoundTag();
            stack.save(entry);
            list.add(entry);
        }
        return list;
    }

    void load(ListTag list, int capacity) {
        stacks.clear();
        if (list == null) {
            return;
        }
        for (int index = 0; index < list.size(); index++) {
            CompoundTag entry = list.getCompound(index);
            if (entry.isEmpty()) {
                continue;
            }
            ItemStack stack = ItemStack.of(entry);
            if (!stack.isEmpty()) {
                insert(stack, capacity, false);
            }
        }
    }

    /** Etiqueta NBT de un stack para depuración y pruebas. */
    static Tag describeStack(ItemStack stack) {
        CompoundTag tag = new CompoundTag();
        stack.save(tag);
        return tag;
    }
}
