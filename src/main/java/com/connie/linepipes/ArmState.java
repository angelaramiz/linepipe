package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.util.StringRepresentable;

/**
 * Estado de un brazo de tuberia de liquidos (H6-F1): desconectado (sin brazo)
 * o conectado con flecha hacia fuera (OUT, insertar) o hacia dentro (IN,
 * extraer). Combina conexion y flecha en un solo valor de blockstate: 3^6 = 729
 * estados por bloque en vez de 4096, para que las 16 tuberias de liquidos no
 * agoten el heap de un servidor de 2 GB.
 */
public enum ArmState implements StringRepresentable {
    NONE("none"),
    OUT("out"),
    IN("in");

    private final String id;

    ArmState(String id) {
        this.id = id;
    }

    @Override
    public String getSerializedName() {
        return id;
    }

    public boolean connected() {
        return this != NONE;
    }

    public FlowArrow arrow() {
        return this == IN ? FlowArrow.IN : FlowArrow.OUT;
    }

    public static ArmState of(FlowArrow arrow) {
        return arrow == FlowArrow.IN ? IN : OUT;
    }

    public static ArmState byName(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        for (ArmState state : values()) {
            if (state.id.equals(value) || state.name().equalsIgnoreCase(value)) {
                return state;
            }
        }
        return null;
    }
}
