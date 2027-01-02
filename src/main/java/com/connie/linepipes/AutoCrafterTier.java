package com.connie.linepipes;

import net.minecraft.network.chat.Component;
import net.minecraft.world.item.Item;

/**
 * Tiers of the autocrafter pipe (H10-F8). The tier sets both item traffic
 * (throughput per cycle) and how many recipes the block stores/works on,
 * following the approved H10 tier decisions (1/3/6/9 recipes for copper,
 * iron, gold and netherite).
 */
public enum AutoCrafterTier {
    COPPER("copper", 1, 1, 1, 1),
    IRON("iron", 4, 2, 3, 3),
    GOLD("gold", 16, 3, 6, 4),
    NETHERITE("netherite", 32, 4, 9, 4);

    private final String id;
    private final int throughputPerCycle;
    private final int parallelBatches;
    private final int recipeLimit;
    private final int conditionLimit;

    AutoCrafterTier(String id, int throughputPerCycle, int parallelBatches, int recipeLimit,
                    int conditionLimit) {
        this.id = id;
        this.throughputPerCycle = throughputPerCycle;
        this.parallelBatches = parallelBatches;
        this.recipeLimit = recipeLimit;
        this.conditionLimit = conditionLimit;
    }

    public String id() {
        return id;
    }

    /** Items moved per 10-tick dispatch cycle (also caps recipe traffic). */
    public int throughputPerCycle() {
        return throughputPerCycle;
    }

    public int itemsPerSecond() {
        return throughputPerCycle * 2;
    }

    public int parallelBatches() {
        return parallelBatches;
    }

    /** Number of recipe slots stored/usable by this tier. */
    public int recipeLimit() {
        return recipeLimit;
    }

    /** Number of recipe conditions available (F10: gold/netherite controls). */
    public int conditionLimit() {
        return conditionLimit;
    }

    public String blockId() {
        return id + "_autocrafter_pipe";
    }

    public Item item() {
        return LinePipes.autoCrafterItemFor(this);
    }

    public Component label() {
        return Component.translatable("linepipes.autocrafter_tier." + id);
    }

    public static AutoCrafterTier byName(String raw) {
        if (raw == null) {
            return null;
        }
        String normalized = raw.trim().toLowerCase(java.util.Locale.ROOT);
        if (normalized.equals("cobre")) {
            return COPPER;
        }
        if (normalized.equals("hierro")) {
            return IRON;
        }
        if (normalized.equals("oro")) {
            return GOLD;
        }
        if (normalized.equals("netherita")) {
            return NETHERITE;
        }
        for (AutoCrafterTier tier : values()) {
            if (tier.id.equals(normalized)) {
                return tier;
            }
        }
        return null;
    }

    public static AutoCrafterTier fromOrdinal(int ordinal) {
        AutoCrafterTier[] all = values();
        return ordinal >= 0 && ordinal < all.length ? all[ordinal] : COPPER;
    }
}
