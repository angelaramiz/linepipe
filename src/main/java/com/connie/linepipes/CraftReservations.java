package com.connie.linepipes;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.world.item.ItemStack;

/**
 * Global reservations of destination result slots made by active autocrafter
 * batches (H10-F9). They are exposed to PipeTransit through
 * {@link TransitPromises#collectComponent} so no pipe or other autocrafter
 * can fill the space already reserved for a batch result. Reservations are
 * persisted inside each CraftBatch and restored on load.
 */
final class CraftReservations {
    private static final Map<TransitPromises.PortKey, Map<UUID, List<ItemStack>>> BY_PORT = new HashMap<>();

    private CraftReservations() {
    }

    static synchronized void put(TransitPromises.PortKey key, UUID batchId, ItemStack stack) {
        if (key == null || stack == null || stack.isEmpty()) {
            return;
        }
        List<ItemStack> chunks = splitStack(stack);
        if (!chunks.isEmpty()) {
            BY_PORT.computeIfAbsent(key, ignored -> new HashMap<>()).put(batchId, chunks);
            TransitPromises.bump();
        }
    }

    static synchronized void remove(UUID batchId) {
        boolean changed = false;
        for (Map.Entry<TransitPromises.PortKey, Map<UUID, List<ItemStack>>> entry : new ArrayList<>(BY_PORT.entrySet())) {
            if (entry.getValue().remove(batchId) != null) {
                changed = true;
            }
            if (entry.getValue().isEmpty()) {
                BY_PORT.remove(entry.getKey());
            }
        }
        if (changed) {
            TransitPromises.bump();
        }
    }

    /** Appends active craft reservations to a component reservation map. */
    static synchronized void appendTo(Map<TransitPromises.PortKey,
                                          List<TransitPromises.Reservation>> out) {
        for (Map.Entry<TransitPromises.PortKey, Map<UUID, List<ItemStack>>> entry : BY_PORT.entrySet()) {
            List<TransitPromises.Reservation> list = out.computeIfAbsent(entry.getKey(),
                ignored -> new ArrayList<>());
            for (Map.Entry<UUID, List<ItemStack>> reservation : entry.getValue().entrySet()) {
                for (ItemStack chunk : reservation.getValue()) {
                    list.add(new TransitPromises.Reservation(reservation.getKey(), chunk.copy()));
                }
            }
        }
    }

    private static List<ItemStack> splitStack(ItemStack stack) {
        List<ItemStack> chunks = new ArrayList<>();
        int remaining = stack.getCount();
        int limit = Math.max(1, stack.getMaxStackSize());
        while (remaining > 0) {
            int take = Math.min(limit, remaining);
            chunks.add(stack.copyWithCount(take));
            remaining -= take;
        }
        return chunks;
    }

    static synchronized void clearAll() {
        if (!BY_PORT.isEmpty()) {
            BY_PORT.clear();
            TransitPromises.bump();
        }
    }
}
