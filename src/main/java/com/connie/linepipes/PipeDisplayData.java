package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Datos de presentación de una tubería (H4-F2), sin dependencias de Jade.
 *
 * <p>Los usa el proveedor de Jade en el servidor para enviar al cliente el
 * metal, grosor, capacidad, estado (oxidación y encerado del Cobre), puertos
 * instalados y ocupación del buffer interno. También los usa el comando
 * {@code /linepipes jade <pos>} de diagnóstico, de modo que el mismo contrato
 * se puede probar con o sin Jade instalado.
 */
public final class PipeDisplayData {
    public static final String TIER = "Tier";
    public static final String THICKNESS = "Thickness";
    public static final String PER_CYCLE = "PerCycle";
    public static final String PER_SECOND = "PerSecond";
    public static final String OXIDATION = "Oxidation";
    public static final String WAXED = "Waxed";
    public static final String BUFFER_COUNT = "BufferCount";
    public static final String BUFFER_CAPACITY = "BufferCapacity";
    public static final String PORTS = "Ports";

    private PipeDisplayData() {
    }

    /** Construye el NBT que Jade sincroniza del servidor al cliente. */
    public static CompoundTag build(PipeBlockEntity pipe, BlockState state) {
        CompoundTag data = new CompoundTag();
        if (!(state.getBlock() instanceof PipeBlock block)) {
            return data;
        }
        PipeTier tier = block.tier();
        PipeThickness thickness = block.thickness();
        int perCycle = tier.itemsPerCycleAtThickness(thickness.multiplier());
        double perSecond = effectivePerSecond(tier, perCycle, state);
        data.putString(TIER, tier.id());
        data.putString(THICKNESS, thickness.id());
        data.putInt(PER_CYCLE, perCycle);
        data.putDouble(PER_SECOND, perSecond);
        data.putInt(BUFFER_COUNT, pipe.bufferCount());
        data.putInt(BUFFER_CAPACITY, pipe.bufferCapacity());
        int portCount = 0;
        for (net.minecraft.core.Direction direction : net.minecraft.core.Direction.values()) {
            if (pipe.hasPort(direction)) {
                portCount++;
            }
        }
        data.putInt(PORTS, portCount);
        if (tier == PipeTier.COPPER) {
            CopperOxidation oxidation = state.hasProperty(PipeBlock.OXIDATION)
                ? state.getValue(PipeBlock.OXIDATION) : CopperOxidation.NONE;
            data.putString(OXIDATION, oxidation.id());
            data.putBoolean(WAXED, state.hasProperty(PipeBlock.WAXED)
                && state.getValue(PipeBlock.WAXED));
        } else {
            data.putString(OXIDATION, CopperOxidation.NONE.id());
            data.putBoolean(WAXED, false);
        }
        return data;
    }

    /** Rendimiento efectivo en régimen natural según metal y oxidación. */
    public static double effectivePerSecond(PipeTier tier, int perCycle, BlockState state) {
        int interval;
        if (tier == PipeTier.COPPER) {
            CopperOxidation oxidation = state.hasProperty(PipeBlock.OXIDATION)
                ? state.getValue(PipeBlock.OXIDATION) : CopperOxidation.NONE;
            interval = oxidation.cycleTicks();
        } else if (tier == PipeTier.GOLD) {
            interval = PipeTier.GOLD_IMPULSE_TICKS;
        } else {
            interval = LinePipes.TRANSFER_INTERVAL;
        }
        return (double) perCycle * 20.0 / interval;
    }

    public static String formatSpeed(double value) {
        if (Math.abs(value - Math.rint(value)) < 0.0001) {
            return Long.toString(Math.round(value));
        }
        return String.format(Locale.ROOT, "%.2f", value);
    }

    /** Resumen de texto para /linepipes jade y pruebas automatizadas. */
    public static String summary(PipeBlockEntity pipe, BlockState state, boolean jadeLoaded) {
        CompoundTag data = build(pipe, state);
        StringBuilder out = new StringBuilder();
        out.append("Jade cargado: ").append(jadeLoaded ? "si" : "no").append('\n');
        out.append("Metal: ").append(data.getString(TIER)).append('\n');
        out.append("Grosor: ").append(data.getString(THICKNESS)).append('\n');
        out.append("Capacidad: ").append(data.getInt(PER_CYCLE)).append(" items/ciclo, ")
            .append(formatSpeed(data.getDouble(PER_SECOND))).append(" items/s\n");
        if (PipeTier.COPPER.id().equals(data.getString(TIER))) {
            out.append("Estado: oxidacion ").append(data.getString(OXIDATION))
                .append(data.getBoolean(WAXED) ? ", encerada" : ", sin encerar").append('\n');
        } else {
            out.append("Estado: activa\n");
        }
        out.append("Buffer: ").append(data.getInt(BUFFER_COUNT)).append('/')
            .append(data.getInt(BUFFER_CAPACITY)).append('\n');
        out.append("Puertos: ").append(data.getInt(PORTS));
        return out.toString();
    }
}
