package com.connie.linepipes;

import net.minecraft.world.item.Item;

/**
 * Tiers of the installable logic gates (H10-F1 / H9-F1).
 *
 * <ul>
 *   <li>Copper: 1 condition.</li>
 *   <li>Iron: 2 conditions with AND / OR.</li>
 *   <li>Gold: 4 conditions plus timer and latch.</li>
 *   <li>Netherite: 8 conditions plus NOT and signal cables.</li>
 * </ul>
 */
public enum GateTier {
    COPPER("copper", 1, false, false, false, false, 0xAC6943),
    IRON("iron", 2, true, false, false, false, 0xB4BDC9),
    GOLD("gold", 4, true, true, true, false, 0xE0B23E),
    NETHERITE("netherite", 8, true, true, true, true, 0x7A627A);

    private final String id;
    private final int maxConditions;
    private final boolean andOr;
    private final boolean timerLatch;
    private final boolean not;
    private final boolean cables;
    private final int color;

    GateTier(String id, int maxConditions, boolean andOr, boolean timerLatch, boolean not,
             boolean cables, int color) {
        this.id = id;
        this.maxConditions = maxConditions;
        this.andOr = andOr;
        this.timerLatch = timerLatch;
        this.not = not;
        this.cables = cables;
        this.color = color;
    }

    public String id() {
        return id;
    }

    public int maxConditions() {
        return maxConditions;
    }

    public boolean supportsAndOr() {
        return andOr;
    }

    public boolean supportsTimerLatch() {
        return timerLatch;
    }

    public boolean supportsNot() {
        return not;
    }

    public boolean supportsCables() {
        return cables;
    }

    public int color() {
        return color;
    }

    public net.minecraft.network.chat.Component label() {
        return net.minecraft.network.chat.Component.translatable("linepipes.gate_tier." + id);
    }

    /** Registry path of the gate item for this tier. */
    public String itemId() {
        return id + "_gate";
    }

    public static GateTier byName(String raw) {
        if (raw == null) {
            return null;
        }
        String normalized = raw.trim().toLowerCase(java.util.Locale.ROOT);
        if (normalized.equals("cobre") || normalized.equals("copper")) {
            return COPPER;
        }
        if (normalized.equals("hierro") || normalized.equals("iron")) {
            return IRON;
        }
        if (normalized.equals("oro") || normalized.equals("gold")) {
            return GOLD;
        }
        if (normalized.equals("netherita") || normalized.equals("netherite")) {
            return NETHERITE;
        }
        for (GateTier tier : values()) {
            if (tier.id.equals(normalized)) {
                return tier;
            }
        }
        return null;
    }

    public static GateTier fromOrdinal(int ordinal) {
        GateTier[] all = values();
        return ordinal >= 0 && ordinal < all.length ? all[ordinal] : COPPER;
    }

    public Item item() {
        return LinePipes.gateItemFor(this);
    }
}
