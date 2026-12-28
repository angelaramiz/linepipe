package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;

/**
 * Alcance de una tuberia inalambrica (H5-F1). A diferencia de las tuberias
 * fisicas, el tier de una tuberia inalambrica no aumenta el grosor lineal
 * (todas son 1x), sino el alcance de la senal:
 *
 * <ul>
 *   <li>T1: mismo chunk (1x1).</li>
 *   <li>T2: 3x3 chunks alrededor del extremo.</li>
 *   <li>T3: 5x5 chunks alrededor del extremo.</li>
 *   <li>T4: toda la dimension (sin limite de distancia).</li>
 *   <li>T5: interdimensional (cualquier dimension).</li>
 * </ul>
 *
 * <p>El alcance efectivo de un enlace es el menor de sus dos extremos
 * ({@link #effective(WirelessRange)}), igual que el tramo mas lento de un
 * Adaptador: dos T5 pueden cruzar dimensiones, pero un T5 enlazado a un T3
 * queda limitado a 5x5 chunks en la misma dimension.
 */
public enum WirelessRange {
    T1("t1", 1, "mismo chunk (1x1)"),
    T2("t2", 3, "3x3 chunks"),
    T3("t3", 5, "5x5 chunks"),
    T4("t4", 0, "toda la dimension"),
    T5("t5", -1, "interdimensional");

    private final String id;
    private final int spanChunks;
    private final String rangeTextEs;

    WirelessRange(String id, int spanChunks, String rangeTextEs) {
        this.id = id;
        this.spanChunks = spanChunks;
        this.rangeTextEs = rangeTextEs;
    }

    /** Id estable: "t1".."t5". */
    public String id() {
        return id;
    }

    /** Lado en chunks del alcance (1, 3, 5); 0 = dimension completa; -1 = interdimensional. */
    public int spanChunks() {
        return spanChunks;
    }

    /** Radio en chunks alrededor del extremo (0 para T1, 1 para T2, 2 para T3). */
    public int chunkRadius() {
        return spanChunks > 0 ? spanChunks / 2 : -1;
    }

    /** True cuando el tier alcanza cualquier distancia dentro de la misma dimension. */
    public boolean wholeDimension() {
        return spanChunks <= 0;
    }

    /** True solo para T5: puede cruzar a otra dimension. */
    public boolean interdimensional() {
        return spanChunks < 0;
    }

    public String translationKey() {
        return "linepipes.wireless." + id;
    }

    public Component label() {
        return Component.translatable(translationKey());
    }

    /** Texto corto en espanol para comandos y documentacion. */
    public String rangeTextEs() {
        return rangeTextEs;
    }

    /**
     * True si un extremo en {@code from} alcanza a otro en {@code to}.
     * T1 exige el mismo chunk; T2/T3 usan un cuadrado de 3x3/5x5 chunks
     * centrado en el extremo; T4 cubre toda la misma dimension; T5 cualquier
     * dimension. Nunca consulta ni carga chunks: solo compara coordenadas.
     */
    public boolean within(ResourceKey<Level> fromDim, BlockPos from,
                          ResourceKey<Level> toDim, BlockPos to) {
        if (!fromDim.equals(toDim)) {
            return interdimensional();
        }
        if (wholeDimension()) {
            return true;
        }
        ChunkPos a = new ChunkPos(from);
        ChunkPos b = new ChunkPos(to);
        int radius = chunkRadius();
        return Math.abs(a.x - b.x) <= radius && Math.abs(a.z - b.z) <= radius;
    }

    /** Alcance efectivo de un enlace: el menor de los dos extremos. */
    public WirelessRange effective(WirelessRange other) {
        if (other == null) {
            return this;
        }
        return ordinal() <= other.ordinal() ? this : other;
    }

    public static WirelessRange byId(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        for (WirelessRange range : values()) {
            if (range.id.equals(value) || range.name().equalsIgnoreCase(value)) {
                return range;
            }
        }
        return switch (value) {
            case "1", "t1", "1x1" -> T1;
            case "2", "t2", "3x3" -> T2;
            case "3", "t3", "5x5" -> T3;
            case "4", "t4" -> T4;
            case "5", "t5" -> T5;
            default -> null;
        };
    }
}
