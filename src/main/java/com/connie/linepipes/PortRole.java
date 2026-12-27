package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.network.chat.Component;

/**
 * Role stamped on an inventory block with the port marker add-on.
 *
 * <p>INPUT means the line pulls items out of that block (the source).
 * OUTPUT means the line pushes items into that block (a station).
 */
public enum PortRole {
    INPUT,
    OUTPUT;

    public String id() {
        return name().toLowerCase(Locale.ROOT);
    }

    public Component label() {
        return Component.translatable("linepipes.role." + id());
    }

    /** The pipe face mode this role forces, whatever the face is set to. */
    public PortMode asMode() {
        return this == INPUT ? PortMode.PULL : PortMode.PUSH;
    }

    /** Cycle used by the marker: no mark, INPUT, OUTPUT, no mark again. */
    public static PortRole next(PortRole current) {
        if (current == null) {
            return INPUT;
        }
        return current == INPUT ? OUTPUT : null;
    }

    public static PortRole byName(String name) {
        if (name == null) {
            return null;
        }
        return switch (name.toLowerCase(Locale.ROOT)) {
            case "input", "entrada" -> INPUT;
            case "output", "salida" -> OUTPUT;
            default -> null;
        };
    }
}
