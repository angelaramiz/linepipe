package com.connie.linepipes;

import net.minecraftforge.common.ForgeConfigSpec;

/**
 * Configuracion del servidor de LinePipes (archivo
 * {@code <mundo>/serverconfig/linepipes-server.toml}).
 *
 * <p>Los dos limites de alcance de las lineas rectas largas son
 * configurables y coherentes entre si:
 * <ul>
 *   <li>{@code maxTransitHops}: saltos maximos que puede recorrer una carga
 *       entre tuberias (por defecto 1024; antes 256).</li>
 *   <li>{@code maxSinkScanHops}: profundidad maxima del rastreo de sumideros
 *       (capacidad alcanzable, mejor destino y comprobacion previa). Por
 *       defecto 1024; el valor efectivo nunca es menor que
 *       {@code maxTransitHops} para que el rastreo no corte antes que el
 *       transito.</li>
 *   <li>{@code maxSinkScanNodes}: tope de nodos visitados por rastreo, para
 *       acotar el trabajo y evitar lag en redes densas (por defecto 16384).</li>
 * </ul>
 */
public final class LinePipesConfig {
    public static final int DEFAULT_MAX_TRANSIT_HOPS = 1024;
    public static final int DEFAULT_MAX_SINK_SCAN_HOPS = 1024;
    public static final int DEFAULT_MAX_SINK_SCAN_NODES = 16384;
    public static final int MAX_HOPS = 16384;
    public static final int MAX_NODES = 131072;

    public static final ForgeConfigSpec SPEC;
    public static final ForgeConfigSpec.IntValue MAX_TRANSIT_HOPS;
    public static final ForgeConfigSpec.IntValue MAX_SINK_SCAN_HOPS;
    public static final ForgeConfigSpec.IntValue MAX_SINK_SCAN_NODES;

    static {
        ForgeConfigSpec.Builder builder = new ForgeConfigSpec.Builder();
        builder.comment("Limites de transito y rastreo de lineas largas de LinePipes.")
            .push("transit");
        MAX_TRANSIT_HOPS = builder
            .comment("Saltos maximos entre tuberias que puede recorrer una carga antes de retenerse",
                "bloqueada hasta que cambie la topologia. Por defecto 1024 (soporta rectas de 600+).")
            .defineInRange("maxTransitHops", DEFAULT_MAX_TRANSIT_HOPS, 64, MAX_HOPS);
        MAX_SINK_SCAN_HOPS = builder
            .comment("Profundidad maxima (saltos) del BFS de sumideros alcanzables y del ruteo al mejor destino.",
                "El valor efectivo es al menos maxTransitHops para ser coherente con el transito. Por defecto 1024.")
            .defineInRange("maxSinkScanHops", DEFAULT_MAX_SINK_SCAN_HOPS, 64, MAX_HOPS);
        MAX_SINK_SCAN_NODES = builder
            .comment("Tope de nodos visitados por cada rastreo de sumideros/ruta (evita lag en redes densas).",
                "Por defecto 16384.")
            .defineInRange("maxSinkScanNodes", DEFAULT_MAX_SINK_SCAN_NODES, 256, MAX_NODES);
        builder.pop();
        SPEC = builder.build();
    }

    private LinePipesConfig() {
    }

    /** Saltos maximos de transito configurados (nunca menor que el minimo seguro). */
    public static int maxTransitHops() {
        try {
            return Math.max(1, MAX_TRANSIT_HOPS.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_MAX_TRANSIT_HOPS;
        }
    }

    /**
     * Profundidad efectiva del rastreo de sumideros: el valor configurado,
     * pero nunca por debajo de {@link #maxTransitHops()} para que el rastreo
     * y el transito sean coherentes.
     */
    public static int sinkScanHops() {
        int configured;
        try {
            configured = MAX_SINK_SCAN_HOPS.get();
        } catch (RuntimeException ignored) {
            configured = DEFAULT_MAX_SINK_SCAN_HOPS;
        }
        return Math.max(1, Math.max(configured, maxTransitHops()));
    }

    /** Tope de nodos visitados por rastreo (limita el costo en redes densas). */
    public static int sinkScanNodes() {
        try {
            return Math.max(1, MAX_SINK_SCAN_NODES.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_MAX_SINK_SCAN_NODES;
        }
    }
}
