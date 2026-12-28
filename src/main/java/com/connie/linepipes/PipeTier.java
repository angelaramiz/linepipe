package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.network.chat.Component;

/**
 * Material tier shared by line pipes and connection ports.
 *
 * <p>Each tier sets the throughput of the network and of a port per dispatch
 * cycle (10 ticks = half a second), the number of active filter slots of a
 * port and the shape of its filter grid (rows x columns). The copper ids keep
 * the original registry names ({@code linepipes:line_pipe} and
 * {@code linepipes:port}) so worlds from older versions keep working.
 */
public enum PipeTier {
    COPPER("copper", "line_pipe", "port", 1, 3, 1, 3, 0xAC6943),
    IRON("iron", "iron_line_pipe", "iron_port", 4, 6, 2, 3, 0xB4BDC9),
    GOLD("gold", "gold_line_pipe", "gold_port", 16, 9, 3, 3, 0xE0B23E),
    NETHERITE("netherite", "netherite_line_pipe", "netherite_port", 32, 15, 3, 5, 0x7A627A);

    /** Ticks del impulso natural del Oro (x2: 5 ticks en vez de 10). */
    public static final int GOLD_IMPULSE_TICKS = 5;
    /** Tope de capacidad del Cobre en grosor 8x (32 ítems/s). */
    public static final int COPPER_CAP_PER_SECOND = 32;
    /** Tope de canales independientes de liquido (16x, Tier 5). */
    public static final int MAX_LIQUID_CHANNELS = 9;

    private final String id;
    private final String pipeId;
    private final String portId;
    private final int itemsPerCycle;
    private final int filterSlots;
    private final int filterRows;
    private final int filterCols;
    private final int color;

    PipeTier(String id, String pipeId, String portId, int itemsPerCycle, int filterSlots,
             int filterRows, int filterCols, int color) {
        this.id = id;
        this.pipeId = pipeId;
        this.portId = portId;
        this.itemsPerCycle = itemsPerCycle;
        this.filterSlots = filterSlots;
        this.filterRows = filterRows;
        this.filterCols = filterCols;
        this.color = color;
    }

    /** Stable lowercase id used in commands, assets and messages. */
    public String id() {
        return id;
    }

    /** Registry path of the pipe block and its block item in 1x. */
    public String pipeId() {
        return pipeId;
    }

    /** Registry path of the pipe block/item for one thickness (1x keeps legacy id). */
    public String pipeIdFor(PipeThickness thickness) {
        if (thickness == null || thickness == PipeThickness.NORMAL) {
            return pipeId;
        }
        return pipeId + "_" + thickness.id();
    }

    /** Registry path of the port item. */
    public String portId() {
        return portId;
    }

    /** Items a source or sink port, and a whole network, may move per cycle. */
    public int itemsPerCycle() {
        return itemsPerCycle;
    }

    /** Items per second at the fixed cycle of 10 ticks (2 cycles per second). */
    public int itemsPerSecond() {
        return itemsPerCycle * (20 / LinePipes.TRANSFER_INTERVAL);
    }

    /** Number of active filter entries of a port: 3, 6, 9 or 15. */
    public int filterSlots() {
        return filterSlots;
    }

    /** Rows of the filter grid shown in the port screen. */
    public int filterRows() {
        return filterRows;
    }

    /** Columns of the filter grid shown in the port screen. */
    public int filterCols() {
        return filterCols;
    }

    /**
     * Normaliza el grosor a los escalones oficiales 1x, 2x, 4x, 8x y 16x.
     * El 16x es el quinto grosor, solo para liquidos: no se aplasta a 8x.
     */
    public static int normalizeThickness(int thickness) {
        if (thickness <= 1) {
            return 1;
        }
        if (thickness <= 2) {
            return 2;
        }
        if (thickness <= 4) {
            return 4;
        }
        if (thickness <= 8) {
            return 8;
        }
        return 16;
    }

    /**
     * Normaliza el grosor de las tuberias de items, que siguen teniendo solo
     * cuatro escalones 1x, 2x, 4x y 8x: cualquier valor mayor se comporta como
     * 8x igual que antes, sin cambiar su escalado.
     */
    public static int normalizeItemThickness(int thickness) {
        if (thickness <= 1) {
            return 1;
        }
        if (thickness <= 2) {
            return 2;
        }
        if (thickness <= 4) {
            return 4;
        }
        return 8;
    }

    /** Canales independientes de una tuberia de liquidos segun su grosor: 1, 2, 4, 6 o 9. */
    public static int liquidChannelsForThickness(int thickness) {
        return switch (normalizeThickness(thickness)) {
            case 1 -> 1;
            case 2 -> 2;
            case 4 -> 4;
            case 8 -> 6;
            default -> 9;
        };
    }

    /**
     * Capacidad de un ciclo (10 ticks) según el grosor. Netherite escala
     * 32/64/128/256 por ciclo (64/128/256/512 ítems/s en 1x/2x/4x/8x); Cobre
     * escala 1/4/16/16 por ciclo (2/8/32/32 ítems/s) con tope duro de 32
     * ítems/s; Hierro 4/8/16/32 y Oro 16/32/64/128 por ciclo (el Oro despacha
     * cada 5 ticks, x2, así que ambos rinden 64/128/256/512 ítems/s efectivos).
     */
    public int itemsPerCycleAtThickness(int thickness) {
        int factor = normalizeItemThickness(thickness);
        return switch (this) {
            case COPPER -> Math.min((COPPER_CAP_PER_SECOND * LinePipes.TRANSFER_INTERVAL) / 20, factor * factor);
            case IRON -> itemsPerCycle * factor;
            case GOLD -> itemsPerCycle * factor;
            case NETHERITE -> itemsPerCycle * factor;
        };
    }

    /**
     * Ítems/s efectivos en régimen natural: el Oro usa su ciclo de 5 ticks
     * (impulso x2); el resto usa el ciclo base de 10 ticks. El Cobre oxidado
     * aplica además el alargamiento de {@link CopperOxidation#cycleTicks()}.
     */
    public int itemsPerSecondAtThickness(int thickness) {
        int cycleTicks = this == GOLD ? GOLD_IMPULSE_TICKS : LinePipes.TRANSFER_INTERVAL;
        return itemsPerCycleAtThickness(thickness) * 20 / cycleTicks;
    }

    /** Ticks entre despachos naturales de la red (Oro 5; Cobre según oxidación). */
    public int naturalIntervalTicks() {
        return this == GOLD ? GOLD_IMPULSE_TICKS : LinePipes.TRANSFER_INTERVAL;
    }

    /**
     * Caudal base de liquidos por canal en un ciclo (10 ticks) y grosor 1x:
     * Cobre 250 mB, Hierro 500 mB, Oro 1000 mB y Netherita 2000 mB. Con un
     * Adaptador el caudal de la red usa el grosor minimo (cuello de botella).
     */
    public int fluidPerCycle() {
        return switch (this) {
            case COPPER -> 250;
            case IRON -> 500;
            case GOLD -> 1000;
            case NETHERITE -> 2000;
        };
    }

    /** mB por ciclo de UN canal a un grosor dado (1x/2x/4x/8x/16x). */
    public int fluidPerCycleAtThickness(int thickness) {
        return fluidPerCycle() * normalizeThickness(thickness);
    }

    /** mB/s efectivos por canal en regimen natural (Oro despacha cada 5 ticks). */
    public int fluidPerSecondAtThickness(int thickness) {
        int cycleTicks = this == GOLD ? GOLD_IMPULSE_TICKS : LinePipes.TRANSFER_INTERVAL;
        return fluidPerCycleAtThickness(thickness) * 20 / cycleTicks;
    }

    /**
     * Capacidad en mB de UN canal de una tuberia de liquidos: 4 lotes de ciclo
     * a su propio grosor. En 1x: Cobre 1000, Hierro 2000, Oro 4000 y Netherita
     * 8000 mB; en 2x/4x/8x/16x se multiplica por 2/4/8/16. Cada bloque tiene
     * 1, 2, 4, 6 o 9 canales segun su grosor.
     */
    public int fluidBufferPerChannel() {
        return fluidPerCycle() * 4;
    }

    public int fluidBufferAtThickness(int thickness) {
        return fluidBufferPerChannel() * normalizeThickness(thickness);
    }

    /** Base RGB colour of the tier material, used by loaders and previews. */
    public int color() {
        return color;
    }

    public Component label() {
        return Component.translatable("linepipes.tier." + id);
    }

    public String pipeTranslationKey() {
        return "block.linepipes." + pipeId;
    }

    public String portTranslationKey() {
        return "item.linepipes." + portId;
    }

    /** Base name shared by the pipe and port textures of this tier. */
    public String textureName() {
        return this == COPPER ? "" : id + "_";
    }

    public String pipeCoreTexture() {
        return "block/" + textureName() + "pipe_core";
    }

    public String pipeArmTexture() {
        return "block/" + textureName() + "pipe_arm";
    }

    public String pipeCapTexture() {
        return "block/" + textureName() + "pipe_cap";
    }

    public String socketTexture() {
        return "block/" + textureName() + "pipe_socket";
    }

    public String collarTexture() {
        return this == COPPER ? "block/port_collar" : "block/" + id + "_port_collar";
    }

    public String portItemTexture() {
        return "item/" + textureName() + "port";
    }

    /** Model prefix: "" for copper, "iron_", "gold_" or "netherite_". */
    public String modelPrefix() {
        return this == COPPER ? "" : id + "_";
    }

    public static PipeTier fromOrdinal(int ordinal) {
        PipeTier[] all = values();
        return ordinal >= 0 && ordinal < all.length ? all[ordinal] : COPPER;
    }

    /** Accepts enum names, lowercase ids and the Spanish material aliases. */
    public static PipeTier byName(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.trim().toLowerCase(Locale.ROOT);
        for (PipeTier tier : values()) {
            if (tier.id.equals(value) || tier.name().equalsIgnoreCase(value)
                || tier.pipeId.equals(value) || tier.portId.equals(value)) {
                return tier;
            }
        }
        return switch (value) {
            case "cobre" -> COPPER;
            case "hierro" -> IRON;
            case "oro" -> GOLD;
            case "netherita" -> NETHERITE;
            default -> null;
        };
    }
}
