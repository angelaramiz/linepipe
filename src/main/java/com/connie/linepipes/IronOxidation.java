package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.util.StringRepresentable;

/**
 * Etapas de herrumbre del Hierro (v1.2.9): nueva -> oxidada -> corroida.
 *
 * <p>Solo aplica al tier Hierro de las tuberias de items; Oro y Netherite
 * nunca se oxidan. La herrumbre es mas lenta que el Cobre: 24000 ticks de
 * juego cargados por etapa (20 minutos a 20 ticks/s), configurables en el
 * servidor con {@code ironOxidationTicksPerStage}. La penalizacion es mas
 * suave que la del Cobre: el ciclo de despacho se alarga x1 -> x1.5 -> x2
 * (10 / 15 / 20 ticks). El reparto de Hierro no cambia: la herrumbre solo
 * afecta a la velocidad, nunca al anillo del Round-Robin local.
 */
public enum IronOxidation implements StringRepresentable {
    NEW("new", 0),
    OXIDIZED("oxidized", 1),
    CORRODED("corroded", 2);

    /** Ticks de juego cargados (20/s) que tarda una etapa en avanzar por defecto. */
    public static final int TICKS_PER_STAGE = 24_000;

    private final String id;
    private final int stage;

    IronOxidation(String id, int stage) {
        this.id = id;
        this.stage = stage;
    }

    public String id() {
        return id;
    }

    public int stage() {
        return stage;
    }

    /** Ticks entre ciclos de despacho de una red de Hierro en esta etapa: 10 / 15 / 20. */
    public int cycleTicks() {
        return switch (this) {
            case NEW -> LinePipes.TRANSFER_INTERVAL;
            case OXIDIZED -> (LinePipes.TRANSFER_INTERVAL * 3) / 2;
            case CORRODED -> LinePipes.TRANSFER_INTERVAL * 2;
        };
    }

    /** Siguiente etapa de herrumbre, o esta misma si ya esta corroida. */
    public IronOxidation next() {
        return switch (this) {
            case NEW -> OXIDIZED;
            case OXIDIZED, CORRODED -> CORRODED;
        };
    }

    /** Etapa anterior (para raspar con hacha); NEW se queda en NEW. */
    public IronOxidation previous() {
        return switch (this) {
            case OXIDIZED -> NEW;
            case CORRODED -> OXIDIZED;
            case NEW -> NEW;
        };
    }

    public static IronOxidation byStage(int stage) {
        for (IronOxidation value : values()) {
            if (value.stage == stage) {
                return value;
            }
        }
        return NEW;
    }

    public static IronOxidation byName(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        for (IronOxidation oxidation : values()) {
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
