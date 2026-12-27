package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.network.chat.Component;

/** What a pipe face does on the network. */
public enum PortMode {
    /** Pull or push depending on what the neighbour inventory allows. */
    AUTO,
    /** Only take items out of the neighbour inventory. */
    PULL,
    /** Only put items into the neighbour inventory. */
    PUSH,
    /** Ignore the neighbour inventory completely. */
    OFF;

    public String id() {
        return name().toLowerCase(Locale.ROOT);
    }

    public Component label() {
        return Component.translatable("linepipes.mode." + id());
    }

    public static PortMode next(PortMode current) {
        return switch (current) {
            case AUTO -> PULL;
            case PULL -> PUSH;
            case PUSH -> OFF;
            case OFF -> AUTO;
        };
    }

    /** Mode that matches whether a port may pull and/or push. */
    public static PortMode fromFlags(boolean pull, boolean push) {
        if (pull && push) {
            return AUTO;
        }
        if (pull) {
            return PULL;
        }
        return push ? PUSH : OFF;
    }

    public static PortMode byName(String name) {
        for (PortMode mode : values()) {
            if (mode.id().equalsIgnoreCase(name)) {
                return mode;
            }
        }
        return null;
    }

    public boolean canPull() {
        return this == AUTO || this == PULL;
    }

    public boolean canPush() {
        return this == AUTO || this == PUSH;
    }
}
