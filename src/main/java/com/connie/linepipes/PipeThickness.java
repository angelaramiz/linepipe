package com.connie.linepipes;

import java.util.List;
import java.util.Locale;
import net.minecraft.util.StringRepresentable;

/**
 * Grosor exponencial de una tubería: 1x Normal, 2x Ancha, 4x Enorme, 8x
 * Colosal (ítems y líquidos) y 16x Titánica (solo líquidos, Tier 5). Cada
 * grosor tiene su propio bloque e item por metal, de modo que las tuberías de
 * v0.9.0 (ids originales) cargan como 1x sin migración.
 *
 * <p>El grosor multiplica la capacidad de la red y del puerto, el tamaño del
 * buffer interno tipo tolva (4 ítems por bloque en 1x: 4, 8, 16 y 32) y el
 * ancho 3D del tubo. El tope de Cobre de 32 ítems/s se respeta siempre. Las
 * tuberías de ítems conservan sus cuatro grosores ({@link #ITEM_VALUES}); el
 * 16x solo existe para líquidos y cada grosor define sus canales de líquido
 * (1, 2, 4, 6 y 9).
 */
public enum PipeThickness implements StringRepresentable {
    NORMAL("1x", 1, 4, 5.45F, 10.55F, 1),
    WIDE("2x", 2, 8, 4.40F, 11.60F, 2),
    HUGE("4x", 4, 16, 3.20F, 12.80F, 4),
    COLOSSAL("8x", 8, 32, 1.70F, 14.30F, 6),
    TITANIC("16x", 16, 64, 1.00F, 15.00F, 9);

    /** Grosores disponibles para tuberías de ítems (1x, 2x, 4x y 8x). */
    public static final List<PipeThickness> ITEM_VALUES = List.of(NORMAL, WIDE, HUGE, COLOSSAL);
    /** Grosores disponibles para tuberías de líquidos (1x..16x). */
    public static final List<PipeThickness> LIQUID_VALUES = List.of(NORMAL, WIDE, HUGE, COLOSSAL, TITANIC);

    /** Ancho de referencia (1x) para escalar collares, bandas y bocas. */
    public static final float BASE_LOW = 5.45F;
    public static final float BASE_HIGH = 10.55F;
    public static final float BASE_HALF = (BASE_HIGH - BASE_LOW) / 2.0F;

    private final String id;
    private final int multiplier;
    private final int bufferCapacity;
    private final float low;
    private final float high;
    private final int liquidChannels;

    PipeThickness(String id, int multiplier, int bufferCapacity, float low, float high,
                  int liquidChannels) {
        this.id = id;
        this.multiplier = multiplier;
        this.bufferCapacity = bufferCapacity;
        this.low = low;
        this.high = high;
        this.liquidChannels = liquidChannels;
    }

    /** Id oficial del grosor: "1x", "2x", "4x", "8x" o "16x". */
    public String id() {
        return id;
    }

    /** Factor de capacidad y material: 1, 2, 4, 8 u 16 (16x solo líquidos). */
    public int multiplier() {
        return multiplier;
    }

    /** Número de tier visible en el nombre: 1..5 (16x es Tier 5). */
    public int tierNumber() {
        return ordinal() + 1;
    }

    /** Canales independientes de líquido de este grosor: 1, 2, 4, 6 o 9. */
    public int liquidChannels() {
        return liquidChannels;
    }

    /** True si este grosor se usa en tuberías de ítems (1x..8x). */
    public boolean itemPipe() {
        return this != TITANIC;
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
            case "titanica", "titánica", "titanic", "gigante", "16" -> TITANIC;
            default -> null;
        };
    }
}
