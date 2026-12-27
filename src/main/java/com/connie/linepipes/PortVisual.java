package com.connie.linepipes;

import net.minecraft.util.StringRepresentable;

/**
 * Visual state of one pipe face for the installed-port models.
 *
 * <p>NONE means no port is installed. The other values name what the port
 * does in the network: extract (pull), insert (push), both (auto) or off.
 * They match the blockstate values used by the generated arm models.
 */
public enum PortVisual implements StringRepresentable {
    NONE("none"),
    EXTRACT("extract"),
    INSERT("insert"),
    BOTH("both"),
    OFF("off");

    private final String name;

    PortVisual(String name) {
        this.name = name;
    }

    @Override
    public String getSerializedName() {
        return name;
    }

    /** Visual state for an installed port with the given effective mode. */
    public static PortVisual from(PortMode mode) {
        return switch (mode) {
            case AUTO -> BOTH;
            case PULL -> EXTRACT;
            case PUSH -> INSERT;
            case OFF -> OFF;
        };
    }

    public static PortVisual of(boolean installed, PortMode effectiveMode) {
        return installed ? from(effectiveMode) : NONE;
    }

    /** True when the face has an installed connection port. */
    public boolean hasPort() {
        return this != NONE;
    }

    public static PortVisual byName(String raw) {
        if (raw == null) {
            return null;
        }
        for (PortVisual value : values()) {
            if (value.name.equalsIgnoreCase(raw)) {
                return value;
            }
        }
        return null;
    }
}
