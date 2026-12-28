package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.util.StringRepresentable;

/**
 * Grosor exponencial de una tubería (H4-F1): 1x Normal, 2x Ancha, 4x Enorme
 * y 8x Colosal. Cada grosor tiene su propio bloque e item por metal, de modo
 * que las tuberías de v0.9.0 (ids originales) cargan como 1x sin migración.
 *
 * <p>El grosor multiplica la capacidad de la red y del puerto, el tamaño del
 * buffer interno tipo tolva (4 ítems por bloque en 1x: 4, 8, 16 y 32) y el
 * ancho 3D del tubo. El tope de Cobre de 32 ítems/s se respeta siempre.
 */
public enum PipeThickness implements StringRepresentable {
    NORMAL("1x", 1, 4, 5.45F, 10.55F),
    WIDE("2x", 2, 8, 4.40F, 11.60F),
    HUGE("4x", 4, 16, 3.20F, 12.80F),
    COLOSSAL("8x", 8, 32, 1.70F, 14.30F);

    /** Ancho de referencia (1x) para escalar collares, bandas y bocas. */
    public static final float BASE_LOW = 5.45F;
    public static final float BASE_HIGH = 10.55F;
    public static final float BASE_HALF = (BASE_HIGH - BASE_LOW) / 2.0F;

    private final String id;
    private final int multiplier;
    private final int bufferCapacity;
    private final float low;
    private final float high;

    PipeThickness(String id, int multiplier, int bufferCapacity, float low, float high) {
        this.id = id;
        this.multiplier = multiplier;
        this.bufferCapacity = bufferCapacity;
        this.low = low;
        this.high = high;
    }

    /** Id oficial del grosor: "1x", "2x", "4x" u "8x". */
    public String id() {
        return id;
    }

    /** Factor de capacidad y material: 1, 2, 4 u 8. */
    public int multiplier() {
        return multiplier;
    }

    /** Ítems que retiene el buffer interno de cada bloque/cola: 4, 8, 16 o 32. */
    public int bufferCapacity() {
        return bufferCapacity;
    }

    /** Coordenada mínima perpendicular del tubo en píxeles de modelo (0..16). */
    public float low() {
        return low;
    }

    /** Coordenada máxima perpendicular del tubo en píxeles de modelo (0..16). */
    public float high() {
        return high;
    }

    /** Factor de escala del ancho respecto a 1x (usado por el renderizador). */
    public float widthFactor() {
        return (high - low) / (BASE_HIGH - BASE_LOW);
    }

    /** Clave de traducción del nombre del grosor. */
    public String translationKey() {
        return "linepipes.thickness." + id;
    }

    @Override
    public String getSerializedName() {
        return id;
    }

    public static PipeThickness byId(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        for (PipeThickness thickness : values()) {
            if (thickness.id.equals(value) || thickness.name().equalsIgnoreCase(value)) {
                return thickness;
            }
        }
        return switch (value) {
            case "normal", "1", "estrecha" -> NORMAL;
            case "ancha", "wide", "2" -> WIDE;
            case "enorme", "huge", "4" -> HUGE;
            case "colosal", "colossal", "8" -> COLOSSAL;
            default -> null;
        };
    }
}
