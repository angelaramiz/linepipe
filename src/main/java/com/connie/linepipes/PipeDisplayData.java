package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.core.GlobalPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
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
    // H5-F1: datos de la tuberia inalambrica.
    public static final String WIRELESS = "Wireless";
    public static final String RANGE = "Range";
    public static final String EFFECTIVE_RANGE = "EffectiveRange";
    public static final String PEER = "Peer";
    public static final String PEER_DIM = "PeerDim";
    public static final String PEER_X = "PeerX";
    public static final String PEER_Y = "PeerY";
    public static final String PEER_Z = "PeerZ";
    public static final String LINK_STATUS = "LinkStatus";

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
        if (state.getBlock() instanceof WirelessPipeBlock wireless) {
            data.putBoolean(WIRELESS, true);
            WirelessRange range = wireless.range();
            data.putString(RANGE, range.id());
            WirelessRange effective = WirelessLinks.effectiveRange(wireless, pipe);
            data.putString(EFFECTIVE_RANGE, effective.id());
            WirelessLinks.LinkStatus status = pipe.getLevel() instanceof ServerLevel server
                ? WirelessLinks.status(server, pipe.getBlockPos(), pipe)
                : (pipe.hasWirelessPeer() ? WirelessLinks.LinkStatus.CHUNK_UNLOADED
                    : WirelessLinks.LinkStatus.NO_PEER);
            data.putString(LINK_STATUS, status.id());
            if (pipe.hasWirelessPeer()) {
                GlobalPos peer = pipe.wirelessPeer();
                data.putString(PEER_DIM, peer.dimension().location().toString());
                data.putInt(PEER_X, peer.pos().getX());
                data.putInt(PEER_Y, peer.pos().getY());
                data.putInt(PEER_Z, peer.pos().getZ());
                data.putString(PEER, WirelessLinks.formatPos(peer));
            } else {
                data.putString(PEER, "");
            }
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
        boolean wireless = data.getBoolean(WIRELESS);
        out.append("Jade cargado: ").append(jadeLoaded ? "si" : "no").append('\n');
        out.append("Metal: ").append(data.getString(TIER)).append('\n');
        if (wireless) {
            out.append("Inalambrica: ").append(data.getString(RANGE)).append('\n');
        }
        out.append("Grosor: ").append(data.getString(THICKNESS)).append('\n');
        out.append("Capacidad: ").append(data.getInt(PER_CYCLE)).append(" items/ciclo, ")
            .append(formatSpeed(data.getDouble(PER_SECOND))).append(" items/s\n");
        if (PipeTier.COPPER.id().equals(data.getString(TIER))) {
            out.append("Estado: oxidacion ").append(data.getString(OXIDATION))
                .append(data.getBoolean(WAXED) ? ", encerada" : ", sin encerar").append('\n');
        } else {
            out.append("Estado: activa\n");
        }
        if (wireless) {
            WirelessRange range = WirelessRange.byId(data.getString(RANGE));
            out.append("Alcance: ").append(data.getString(RANGE));
            if (range != null) {
                out.append(" (").append(range.rangeTextEs()).append(')');
            }
            out.append('\n');
            out.append("Alcance efectivo: ").append(data.getString(EFFECTIVE_RANGE)).append('\n');
            String peer = data.getString(PEER);
            out.append("Enlace: ").append(peer.isEmpty() ? "sin pareja" : peer).append('\n');
            out.append("Estado del enlace: ").append(data.getString(LINK_STATUS)).append('\n');
        }
        out.append("Buffer: ").append(data.getInt(BUFFER_COUNT)).append('/')
            .append(data.getInt(BUFFER_CAPACITY)).append('\n');
        out.append("Puertos: ").append(data.getInt(PORTS));
        return out.toString();
    }
}
