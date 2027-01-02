package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.nbt.CompoundTag;

/**
 * One condition of a logic gate (H10-F2 / H9-F2, F3 and F4 add more kinds).
 */
public final class GateCondition {
    public enum Type {
        INVENTORY_FULL("inventory_full", 0, "linepipes.gate.condition.inventory_full"),
        INVENTORY_EMPTY("inventory_empty", 0, "linepipes.gate.condition.inventory_empty"),
        TANK_PERCENT_ABOVE("tank_above", 50, "linepipes.gate.condition.tank_above"),
        TANK_PERCENT_BELOW("tank_below", 50, "linepipes.gate.condition.tank_below"),
        REDSTONE_IN("redstone_in", 1, "linepipes.gate.condition.redstone_in"),
        ITEMS_PASSING("items_passing", 1, "linepipes.gate.condition.items_passing"),
        ITEM_ABOVE("item_above", 64, "linepipes.gate.condition.item_above"),
        ITEM_BELOW("item_below", 1, "linepipes.gate.condition.item_below"),
        CABLE_SIGNAL("cable_signal", 1, "linepipes.gate.condition.cable_signal");

        private final String id;
        private final int defaultThreshold;
        private final String translation;

        Type(String id, int defaultThreshold, String translation) {
            this.id = id;
            this.defaultThreshold = defaultThreshold;
            this.translation = translation;
        }

        public String id() {
            return id;
        }

        public int defaultThreshold() {
            return defaultThreshold;
        }

        public String translation() {
            return translation;
        }

        public static Type byName(String raw) {
            if (raw == null) {
                return null;
            }
            String normalized = raw.trim().toLowerCase(Locale.ROOT);
            for (Type type : values()) {
                if (type.id.equals(normalized) || type.name().equalsIgnoreCase(normalized)) {
                    return type;
                }
            }
            return switch (normalized) {
                case "full", "lleno" -> INVENTORY_FULL;
                case "empty", "vacio" -> INVENTORY_EMPTY;
                case "tank", "tank_above", "tanque" -> TANK_PERCENT_ABOVE;
                case "tank_below", "tanque_menos" -> TANK_PERCENT_BELOW;
                case "redstone", "redstone_in", "senal" -> REDSTONE_IN;
                case "passing", "items", "pasando" -> ITEMS_PASSING;
                case "item", "item_above", "level", "nivel" -> ITEM_ABOVE;
                case "item_below", "level_below", "nivel_menos" -> ITEM_BELOW;
                case "cable", "signal", "cable_signal" -> CABLE_SIGNAL;
                default -> null;
            };
        }
    }

    private Type type;
    private int threshold;
    private boolean negate;
    private boolean enabled;

    public GateCondition() {
        this(Type.REDSTONE_IN, Type.REDSTONE_IN.defaultThreshold, false, false);
    }

    public GateCondition(Type type, int threshold, boolean negate, boolean enabled) {
        this.type = type == null ? Type.REDSTONE_IN : type;
        this.threshold = Math.max(0, threshold);
        this.negate = negate;
        this.enabled = enabled;
    }

    public Type type() {
        return type;
    }

    public void setType(Type type, boolean resetThreshold) {
        this.type = type == null ? Type.REDSTONE_IN : type;
        if (resetThreshold) {
            this.threshold = this.type.defaultThreshold();
        }
    }

    public int threshold() {
        return threshold;
    }

    public void setThreshold(int threshold) {
        this.threshold = Math.max(0, Math.min(1_000_000, threshold));
    }

    public boolean negate() {
        return negate;
    }

    public void setNegate(boolean negate) {
        this.negate = negate;
    }

    public boolean enabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }

    public String describe() {
        return (enabled ? "" : "(off)") + (negate ? "NOT " : "") + type.id + ":" + threshold;
    }

    public CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        tag.putString("Type", type.id);
        tag.putInt("Threshold", threshold);
        tag.putBoolean("Negate", negate);
        tag.putBoolean("Enabled", enabled);
        return tag;
    }

    public void load(CompoundTag tag) {
        Type loaded = Type.byName(tag.getString("Type"));
        this.type = loaded == null ? Type.REDSTONE_IN : loaded;
        this.threshold = Math.max(0, tag.getInt("Threshold"));
        this.negate = tag.getBoolean("Negate");
        this.enabled = tag.getBoolean("Enabled");
    }

    public GateCondition copy() {
        return new GateCondition(type, threshold, negate, enabled);
    }
}
