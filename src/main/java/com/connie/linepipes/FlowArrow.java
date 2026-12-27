package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.network.chat.Component;
import net.minecraft.util.StringRepresentable;

/** Direction of the arrow painted on a pipe arm; it also sets the flow way. */
public enum FlowArrow implements StringRepresentable {
    /** Points away from the junction: items leave the junction along the arm. */
    OUT,
    /** Points towards the junction: items enter the junction from the arm. */
    IN;

    @Override
    public String getSerializedName() {
        return name().toLowerCase(Locale.ROOT);
    }

    public FlowArrow next() {
        return this == OUT ? IN : OUT;
    }

    public Component label() {
        return Component.translatable("linepipes.arrow." + getSerializedName());
    }

    /** Accepts the English ids and the Spanish aliases; null when unknown. */
    public static FlowArrow byName(String raw) {
        for (FlowArrow value : values()) {
            if (value.getSerializedName().equalsIgnoreCase(raw)) {
                return value;
            }
        }
        if (raw.equalsIgnoreCase("fuera")) {
            return OUT;
        }
        if (raw.equalsIgnoreCase("dentro")) {
            return IN;
        }
        return null;
    }
}
