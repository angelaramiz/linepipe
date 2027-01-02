package com.connie.linepipes;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;

/**
 * Cross-autocrafter ledger of ingredient promises (H10-F9/F10). Before an
 * autocrafter extracts from a source port it reserves the exact amounts for
 * its batch; another autocrafter counting availability subtracts these
 * reservations, so promised ingredients are never taken twice. Chain-bound
 * linked lines share the same ledger.
 */
final class CraftPromises {
    record SourceKey(String dim, long pipePos, int face) {
        static SourceKey of(ServerLevel level, BlockPos pipePos, Direction face) {
            return new SourceKey(level.dimension().location().toString(), pipePos.asLong(),
                face.ordinal());
        }

        static SourceKey of(String dim, long pipePos, int face) {
            return new SourceKey(dim, pipePos, face);
        }
    }

    private static final class Entry {
        final UUID batchId;
        final ItemStack stack;
        int amount;

        Entry(UUID batchId, ItemStack stack, int amount) {
            this.batchId = batchId;
            this.stack = stack.copyWithCount(1);
            this.amount = amount;
        }
    }

    private static final Map<SourceKey, List<Entry>> RESERVATIONS = new HashMap<>();

    private CraftPromises() {
    }

    static synchronized void add(SourceKey source, UUID batchId, ItemStack stack, int amount) {
        if (stack == null || stack.isEmpty() || amount <= 0) {
            return;
        }
        RESERVATIONS.computeIfAbsent(source, ignored -> new ArrayList<>())
            .add(new Entry(batchId, stack, amount));
        TransitPromises.bump();
    }

    static synchronized int reserved(SourceKey source, ItemStack stack) {
        List<Entry> list = RESERVATIONS.get(source);
        if (list == null) {
            return 0;
        }
        int total = 0;
        for (Entry entry : list) {
            if (ItemStack.isSameItemSameTags(entry.stack, stack)) {
                total += entry.amount;
            }
        }
        return total;
    }

    /** Consumes up to {@code amount} from a batch reservation on one source. */
    static synchronized int consume(SourceKey source, UUID batchId, ItemStack stack, int amount) {
        List<Entry> list = RESERVATIONS.get(source);
        if (list == null || amount <= 0) {
            return 0;
        }
        int consumed = 0;
        for (int i = list.size() - 1; i >= 0 && consumed < amount; i--) {
            Entry entry = list.get(i);
            if (!entry.batchId.equals(batchId) || !ItemStack.isSameItemSameTags(entry.stack, stack)) {
                continue;
            }
            int take = Math.min(amount - consumed, entry.amount);
            entry.amount -= take;
            consumed += take;
            if (entry.amount <= 0) {
                list.remove(i);
            }
        }
        if (list.isEmpty()) {
            RESERVATIONS.remove(source);
        }
        if (consumed > 0) {
            TransitPromises.bump();
        }
        return consumed;
    }

    static synchronized void releaseBatch(UUID batchId) {
        boolean changed = false;
        for (Map.Entry<SourceKey, List<Entry>> mapEntry : new ArrayList<>(RESERVATIONS.entrySet())) {
            List<Entry> list = mapEntry.getValue();
            int before = list.size();
            list.removeIf(entry -> entry.batchId.equals(batchId));
            if (list.size() != before) {
                changed = true;
            }
            if (list.isEmpty()) {
                RESERVATIONS.remove(mapEntry.getKey());
            }
        }
        if (changed) {
            TransitPromises.bump();
        }
    }

    static synchronized void clearAll() {
        if (!RESERVATIONS.isEmpty()) {
            RESERVATIONS.clear();
            TransitPromises.bump();
        }
    }
}
