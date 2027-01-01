package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.util.StringRepresentable;

/**
 * Desgaste abrasivo del Oro (v1.2.9): pulida -> rayada -> gastada.
 *
 * <p>Solo aplica al tier Oro (items y liquidos); la Netherite nunca se
 * degrada. Avanza por USO real (items transportados en tuberias de items; mB
 * transportados en tuberias de liquidos), nunca por tiempo. Los umbrales por
 * etapa son configurables en el servidor y escalan con el grosor:
 * 100000 items x factor (1/2/4/8) y 1000000 mB x factor (1/2/4/8/16). Los
 * fluidos calientes (temperatura Forge >= 1000 K, p. ej. lava) cuentan x4.
 *
 * <p>Penalizacion suave del ciclo: x1 -> x1.25 -> x1.5 (5 -> 6.25 -> 7.5
 * ticks sobre el impulso x2 del Oro). El reparto y el resto de reglas no
 * cambian; una pepita de oro repara una etapa.
 */
public enum GoldWear implements StringRepresentable {
    POLISHED("polished", 0, 1.0D),
    SCRATCHED("scratched", 1, 1.25D),
    WORN("worn", 2, 1.5D);

    private final String id;
    private final int stage;
    private final double multiplier;

    GoldWear(String id, int stage, double multiplier) {
        this.id = id;
        this.stage = stage;
        this.multiplier = multiplier;
    }

    public String id() {
        return id;
    }

    public int stage() {
        return stage;
    }

    /** Multiplicador del ciclo: 1.0, 1.25 o 1.5. */
    public double multiplier() {
        return multiplier;
    }

    /** Ciclo efectivo del Oro con su impulso base de 5 ticks: 5, 6.25 o 7.5. */
    public double cycleTicks() {
        return PipeTier.GOLD_IMPULSE_TICKS * multiplier;
    }

    public GoldWear next() {
        return switch (this) {
            case POLISHED -> SCRATCHED;
            case SCRATCHED, WORN -> WORN;
        };
    }

    /** Etapa anterior al reparar con pepita; POLISHED se queda igual. */
    public GoldWear previous() {
        return switch (this) {
            case WORN -> SCRATCHED;
            case SCRATCHED, POLISHED -> POLISHED;
        };
    }

    public static GoldWear byStage(int stage) {
        for (GoldWear value : values()) {
            if (value.stage == stage) {
                return value;
            }
        }
        return POLISHED;
    }

    public static GoldWear byName(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        for (GoldWear wear : values()) {
            if (wear.id.equals(value) || wear.name().equalsIgnoreCase(value)) {
                return wear;
            }
        }
        return null;
    }

    @Override
    public String getSerializedName() {
        return id;
    }
}
