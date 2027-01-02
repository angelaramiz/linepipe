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
    public static final int DEFAULT_PROMISE_TIMEOUT_TICKS = 24000;
    public static final int DEFAULT_IRON_OXIDATION_TICKS = IronOxidation.TICKS_PER_STAGE;
    public static final int DEFAULT_GOLD_ITEMS_PER_STAGE = 100_000;
    public static final int DEFAULT_GOLD_FLUID_PER_STAGE = 1_000_000;
    public static final int HOT_FLUID_TEMPERATURE_K = 1_000;
    public static final int HOT_FLUID_WEAR_MULTIPLIER = 4;
    public static final int MAX_HOPS = 16384;
    public static final int MAX_NODES = 131072;
    public static final int DEFAULT_AUTOCRAFTER_IDLE_POLL_TICKS = 100;
    public static final int DEFAULT_AUTOCRAFTER_FURNACE_SPEED = 40;

    public static final ForgeConfigSpec SPEC;
    public static final ForgeConfigSpec.IntValue MAX_TRANSIT_HOPS;
    public static final ForgeConfigSpec.IntValue MAX_SINK_SCAN_HOPS;
    public static final ForgeConfigSpec.IntValue MAX_SINK_SCAN_NODES;
    public static final ForgeConfigSpec.IntValue PROMISE_TIMEOUT_TICKS;
    public static final ForgeConfigSpec.IntValue IRON_OXIDATION_TICKS;
    public static final ForgeConfigSpec.IntValue GOLD_ITEMS_PER_STAGE;
    public static final ForgeConfigSpec.IntValue GOLD_FLUID_PER_STAGE;
    public static final ForgeConfigSpec.IntValue AUTOCRAFTER_IDLE_POLL_TICKS;
    public static final ForgeConfigSpec.IntValue AUTOCRAFTER_FURNACE_SPEED;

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
        PROMISE_TIMEOUT_TICKS = builder
            .comment("Ticks maximos que una promesa de entrega huerfana puede seguir retenida",
                "antes de cancelarse y soltar la carga junto a la tuberia. Por defecto 24000 (20 min).")
            .defineInRange("promiseTimeoutTicks", DEFAULT_PROMISE_TIMEOUT_TICKS, 20, 1_000_000);
        builder.pop();
        builder.comment("Oxidacion del hierro (herrumbre) y raspado. Solo afecta al tier Hierro.")
            .push("oxidation");
        IRON_OXIDATION_TICKS = builder
            .comment("Ticks de juego cargados por etapa de herrumbre del Hierro (por defecto 24000 = 20 min).",
                "Util para acelerar pruebas en el mundo de prueba; en juego normal se deja en 24000.")
            .defineInRange("ironOxidationTicksPerStage", DEFAULT_IRON_OXIDATION_TICKS, 20, 1_000_000);
        builder.pop();
        builder.comment("Desgaste abrasivo del Oro (solo tier Oro; la Netherite nunca se degrada).")
            .push("goldWear");
        GOLD_ITEMS_PER_STAGE = builder
            .comment("Items transportados por etapa base (se multiplica por 1/2/4/8 segun grosor).",
                "Por defecto 100000. La lava/fluidos >= 1000 K cuentan x4 en liquidos.")
            .defineInRange("itemsPerStage", DEFAULT_GOLD_ITEMS_PER_STAGE, 1, Integer.MAX_VALUE);
        GOLD_FLUID_PER_STAGE = builder
            .comment("mB transportados por etapa base (se multiplica por 1/2/4/8/16 segun grosor).",
                "Por defecto 1000000. Los fluidos calientes (>= 1000 K) cuentan x4.")
            .defineInRange("fluidMbPerStage", DEFAULT_GOLD_FLUID_PER_STAGE, 1, Integer.MAX_VALUE);
        builder.pop();
        builder.comment("Autocrafter H10: sondeo lento de respaldo y velocidad de horno asistido.")
            .push("autocrafter");
        AUTOCRAFTER_IDLE_POLL_TICKS = builder
            .comment("Ticks entre el sondeo lento de respaldo de autocrafters en reposo (0 desactiva).",
                "Por defecto 100 ticks (5 s). En reposo el bloque no tiene ticker; solo este sondeo lo revisa.")
            .defineInRange("idlePollTicks", DEFAULT_AUTOCRAFTER_IDLE_POLL_TICKS, 0, 12000);
        AUTOCRAFTER_FURNACE_SPEED = builder
            .comment("Llamadas extra de tick de horno por tick de servidor cuando un horno lo asiste una tuberia autocrafter.",
                "Por defecto 40 (cocina ~40x mas rapido que el horno vanilla); 1 = velocidad vanilla.")
            .defineInRange("furnaceSpeed", DEFAULT_AUTOCRAFTER_FURNACE_SPEED, 1, 200);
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

    /** Tiempo maximo de una promesa huerfana antes de soltar la carga (ticks). */
    public static int promiseTimeoutTicks() {
        try {
            return Math.max(20, PROMISE_TIMEOUT_TICKS.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_PROMISE_TIMEOUT_TICKS;
        }
    }

    /** Ticks por etapa de herrumbre del Hierro (20 min por defecto). */
    public static int ironOxidationTicksPerStage() {
        try {
            return Math.max(1, IRON_OXIDATION_TICKS.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_IRON_OXIDATION_TICKS;
        }
    }

    /** Items base por etapa de desgaste del Oro (antes del factor de grosor). */
    public static long goldItemsPerStage() {
        try {
            return Math.max(1L, GOLD_ITEMS_PER_STAGE.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_GOLD_ITEMS_PER_STAGE;
        }
    }

    /** mB base por etapa de desgaste de liquidos de Oro (antes del factor de grosor). */
    public static long goldFluidMbPerStage() {
        try {
            return Math.max(1L, GOLD_FLUID_PER_STAGE.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_GOLD_FLUID_PER_STAGE;
        }
    }

    /** Ticks del sondeo lento de respaldo de autocrafters en reposo. */
    public static int autoCrafterIdlePollTicks() {
        try {
            return Math.max(0, AUTOCRAFTER_IDLE_POLL_TICKS.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_AUTOCRAFTER_IDLE_POLL_TICKS;
        }
    }

    /** Multiplicador de ticks de horno asistido por autocrafter. */
    public static int autoCrafterFurnaceSpeed() {
        try {
            return Math.max(1, AUTOCRAFTER_FURNACE_SPEED.get());
        } catch (RuntimeException ignored) {
            return DEFAULT_AUTOCRAFTER_FURNACE_SPEED;
        }
    }

}
