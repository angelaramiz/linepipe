package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.util.StringRepresentable;

/**
 * Etapas de oxidación del Cobre (H3-F3).
 *
 * <p>La oxidación es visual (se elige el modelo y la textura de la etapa en el
 * blockstate) y funcional: cuanto más oxidada está la red de Cobre, más crece
 * su ciclo de despacho. La progresión elegida es clara y documentada:
 * 10 → 20 → 40 → 80 ticks por ciclo (2 → 1 → 0.5 → 0.25 ítems/s en grosor 1x).
 *
 * <p>Cada etapa tarda {@link #TICKS_PER_STAGE} = 12000 ticks (10 minutos a 20
 * ticks/s) en una tubería cargada y sin encerar; encerar con panal de abeja
 * detiene el contador y conserva la etapa actual.
 */
public enum CopperOxidation implements StringRepresentable {
    NONE("none", 0),
    EXPOSED("exposed", 1),
    WEATHERED("weathered", 2),
    OXIDIZED("oxidized", 3);

    /** Ticks de juego (20/s) que tarda una etapa en avanzar estando cargada y sin encerar. */
    public static final int TICKS_PER_STAGE = 12_000;

    private final String id;
    private final int stage;

    CopperOxidation(String id, int stage) {
        this.id = id;
        this.stage = stage;
    }

    public String id() {
        return id;
    }

    public int stage() {
        return stage;
    }

    /** Ticks entre ciclos de despacho de una red de Cobre en esta etapa. */
    public int cycleTicks() {
        return LinePipes.TRANSFER_INTERVAL << stage;
    }

    /** Siguiente etapa de oxidación, o esta misma si ya está totalmente oxidada. */
    public CopperOxidation next() {
        return switch (this) {
            case NONE -> EXPOSED;
            case EXPOSED -> WEATHERED;
            case WEATHERED, OXIDIZED -> OXIDIZED;
        };
    }

    /** Etapa anterior (para raspar con hacha); NONE se queda en NONE. */
    public CopperOxidation previous() {
        return switch (this) {
            case NONE -> NONE;
            case EXPOSED -> NONE;
            case WEATHERED -> EXPOSED;
            case OXIDIZED -> WEATHERED;
        };
    }

    public static CopperOxidation byStage(int stage) {
        for (CopperOxidation value : values()) {
            if (value.stage == stage) {
                return value;
            }
        }
        return NONE;
    }

    public static CopperOxidation byName(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        for (CopperOxidation oxidation : values()) {
            if (oxidation.id.equals(value) || oxidation.name().equalsIgnoreCase(value)) {
                return oxidation;
            }
        }
        return null;
    }

    @Override
    public String getSerializedName() {
        return id;
    }
}
