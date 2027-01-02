package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.Style;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.StringTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;

import net.minecraft.world.level.material.Fluid;
import net.minecraftforge.fluids.FluidStack;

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
    public static final String TRANSIT_COUNT = "TransitCount";
    public static final String TRANSIT_HELD = "TransitHeld";
    public static final String TRANSIT_BLOCKED = "TransitBlocked";
    public static final String TRANSIT_HELD_ITEM = "TransitHeldItem";
    public static final String TRANSIT_HELD_ITEM_COUNT = "TransitHeldItemCount";
    public static final String PORT_WAITING = "PortWaiting";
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
    public static final String WIRELESS_CHANNEL = "WirelessChannel";
    public static final String WIRELESS_PUBLIC = "WirelessPublic";
    public static final String PEERS_LINKED = "PeersLinked";
    public static final String PEERS_OUT = "PeersOutOfRange";
    public static final String PEERS_TOTAL = "PeersTotal";
    public static final String REASON_CODE = "ReasonCode";
    public static final String REASON_RANGE = "ReasonRange";
    public static final String WIRELESS_MANUAL = "WirelessManual";
    // H6-F1: datos de la tuberia de liquidos multi-canal.
    public static final String LIQUID = "Liquid";
    public static final String CHANNEL_COUNT = "ChannelCount";
    public static final String USED_CHANNELS = "UsedChannels";
    public static final String CHANNEL_CAPACITY = "ChannelCapacity";
    public static final String FLUID_PER_CYCLE = "FluidPerCycle";
    public static final String FLUID_PER_SECOND = "FluidPerSecond";
    public static final String CHANNELS = "Channels";
    // H8-F4: acoples instalados en las caras de la tuberia para Jade.
    public static final String COUPLINGS = "Couplings";
    // H8-F8: red mixta (metales distintos mismo grosor / Ender) y cuello de botella.
    public static final String MIXED_NETWORK = "MixedNetwork";
    public static final String EFFECTIVE_PER_CYCLE = "EffectivePerCycle";
    public static final String EFFECTIVE_PER_SECOND = "EffectivePerSecond";
    public static final String EFFECTIVE_TIER = "EffectiveTier";
    public static final String EFFECTIVE_THICKNESS = "EffectiveThickness";
    public static final String IRON_ROUND_ROBIN = "IronRoundRobin";
    public static final String GOLD_WEAR = "GoldWear";
    public static final String GOLD_WEAR_PROGRESS = "GoldWearProgress";

    private PipeDisplayData() {
    }
    // H7/v1.2.5: datos del puerto apuntado por el jugador para Jade.
    public static final String PORT_POINTED = "PortPointed";
    public static final String PORT_TIER = "PortTier";
    public static final String PORT_FACE = "PortFace";
    public static final String PORT_MODE = "PortMode";
    public static final String PORT_BLOCK = "PortBlock";
    public static final String PORT_SLOTS_USED = "PortSlotsUsed";
    public static final String PORT_SLOTS_TOTAL = "PortSlotsTotal";
    public static final String PORT_FILTER_SIDE = "PortFilterSide";
    public static final String PORT_FILTER_WHITELIST = "PortFilterWhitelist";
    public static final String PORT_FILTER_MATCH_NBT = "PortFilterMatchNbt";
    public static final String PORT_FILTER_ENTRIES = "PortFilterEntries";
    public static final String PORT_LIMIT_PER_CYCLE = "PortLimitPerCycle";
    public static final String PORT_PRIORITY = "PortPriority";
    public static final String PORT_EXTRACT_PRIORITY = "PortExtractPriority";
    public static final String PORT_CHANNEL = "PortChannel";
    public static final String PORT_PIPE_KIND = "PortPipeKind";
    public static final String PORT_PIPE_TIER = "PortPipeTier";
    public static final String PORT_PIPE_THICKNESS = "PortPipeThickness";
    public static final String PORT_LOOSE = "PortLoose";
    public static final String LOOSE_COUPLING = "LooseCouplingInfo";
    public static final String LOOSE_COUPLING_TIER = "LooseCouplingTier";
    public static final String LOOSE_COUPLING_LIQUID = "LooseCouplingLiquid";
    public static final String PORT_KIND_ITEM = "item";
    public static final String PORT_KIND_ENDER = "ender";
    public static final String PORT_KIND_LIQUID = "liquid";

    public static final String GATE_PRESENT = "GatePresent";
    public static final String GATE_TIER = "GateTier";
    public static final String GATE_FACE = "GateFace";
    public static final String GATE_ACTIVE = "GateActive";
    public static final String GATE_OUTPUT = "GateOutput";
    public static final String GATE_DESCRIPTION = "GateDescription";
    public static final String AUTOCRAFTER_PRESENT = "AutoCrafterPresent";
    public static final String AUTOCRAFTER_TIER = "AutoCrafterTier";
    public static final String AUTOCRAFTER_STATUS = "AutoCrafterStatus";
    public static final String AUTOCRAFTER_DETAIL = "AutoCrafterDetail";
    public static final String AUTOCRAFTER_PROGRESS_A = "AutoCrafterProgressA";
    public static final String AUTOCRAFTER_PROGRESS_B = "AutoCrafterProgressB";
    public static final String AUTOCRAFTER_WAITING = "AutoCrafterWaiting";
    public static final String AUTOCRAFTER_RECIPES = "AutoCrafterRecipes";
    public static final String AUTOCRAFTER_LIMIT = "AutoCrafterLimit";
    public static final String AUTOCRAFTER_FACING = "AutoCrafterFacing";

    public static final String PORT_REQUESTER_ITEM = "PortRequesterItem";
    public static final String PORT_REQUESTER_COUNT = "PortRequesterCount";



    /** Construye el NBT de presentacion de una tuberia de liquidos (H6-F1). */
    public static CompoundTag build(LiquidPipeBlockEntity pipe, BlockState state) {
        CompoundTag data = new CompoundTag();
        if (!(state.getBlock() instanceof LiquidPipeBlock block)) {
            return data;
        }
        PipeTier tier = block.tier();
        PipeThickness thickness = block.thickness();
        int multiplier = thickness.multiplier();
        data.putBoolean(LIQUID, true);
        data.putString(TIER, tier.id());
        data.putString(THICKNESS, thickness.id());
        data.putInt(CHANNEL_COUNT, pipe.channelCount());
        data.putInt(CHANNEL_CAPACITY, pipe.channelCapacity());
        data.putInt(FLUID_PER_CYCLE, tier.fluidPerCycleAtThickness(multiplier));
        data.putDouble(FLUID_PER_SECOND, PipeCouplings.liquidPipePerSecond(state, tier, thickness));
        int portCount = 0;
        for (net.minecraft.core.Direction direction : net.minecraft.core.Direction.values()) {
            if (pipe.hasPort(direction)) {
                portCount++;
            }
        }
        data.putInt(PORTS, portCount);
        ListTag channelList = new ListTag();
        int used = 0;
        for (int i = 0; i < pipe.channelCount(); i++) {
            FluidStack fluid = pipe.channel(i);
            CompoundTag entry = new CompoundTag();
            entry.putInt("Index", i);
            if (fluid.isEmpty()) {
                entry.putString("Fluid", "");
                entry.putInt("Amount", 0);
            } else {
                entry.putString("Fluid", FluidFilter.fluidId(fluid));
                entry.putInt("Amount", fluid.getAmount());
                used++;
            }
            channelList.add(entry);
        }
        data.putInt(USED_CHANNELS, used);
        data.put("Channels", channelList);
        if (tier == PipeTier.GOLD && state.hasProperty(LiquidPipeBlock.GOLD_WEAR)) {
            data.putString(GOLD_WEAR, state.getValue(LiquidPipeBlock.GOLD_WEAR).id());
            data.putDouble(GOLD_WEAR_PROGRESS, pipe.goldWearProgress());
        }
        if (pipe.getLevel() instanceof ServerLevel server && server.isLoaded(pipe.getBlockPos())) {
            LiquidNetwork.NetworkSnapshot snap = LiquidNetwork.snapshot(server, pipe.getBlockPos());
            if (snap != null && snap.mixed()) {
                data.putBoolean(MIXED_NETWORK, true);
                data.putInt(EFFECTIVE_PER_CYCLE, snap.perCycle());
                data.putDouble(EFFECTIVE_PER_SECOND, snap.perSecond());
                data.putString(EFFECTIVE_TIER, snap.tier().id());
                data.putString(EFFECTIVE_THICKNESS, snap.thickness().id());
            }
        }
        appendCouplings(data, pipe.getLevel(), pipe.getBlockPos(), block);
        return data;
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
        int held = pipe.heldCount();
        int blocked = 0;
        String heldItem = "";
        int heldItemCount = 0;
        for (TransitCargo cargo : pipe.transitSnapshot()) {
            if (cargo.state == TransitCargo.State.HELD
                && (cargo.hops >= PipeBlockEntity.maxTransitHops()
                    || cargo.blockedEpoch != Long.MIN_VALUE
                    && cargo.blockedEpoch == LineNetwork.topologyEpoch())) {
                blocked++;
            }
            if (cargo.state == TransitCargo.State.HELD && !cargo.stack.isEmpty()) {
                String id = BuiltInRegistries.ITEM.getKey(cargo.stack.getItem()).toString();
                if (heldItem.isEmpty()) {
                    heldItem = id;
                    heldItemCount = cargo.stack.getCount();
                } else if (heldItem.equals(id)) {
                    heldItemCount += cargo.stack.getCount();
                }
            }
        }
        data.putInt(TRANSIT_COUNT, pipe.transitCount());
        data.putInt(TRANSIT_HELD, held);
        data.putInt(TRANSIT_BLOCKED, blocked);
        data.putString(TRANSIT_HELD_ITEM, heldItem);
        data.putInt(TRANSIT_HELD_ITEM_COUNT, heldItemCount);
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
        } else if (tier == PipeTier.IRON) {
            IronOxidation rust = state.hasProperty(PipeBlock.RUST)
                ? state.getValue(PipeBlock.RUST) : IronOxidation.NEW;
            data.putString(OXIDATION, rust.id());
            data.putBoolean(WAXED, state.hasProperty(PipeBlock.WAXED)
                && state.getValue(PipeBlock.WAXED));
        } else {
            data.putString(OXIDATION, CopperOxidation.NONE.id());
            data.putBoolean(WAXED, false);
        }
        if (tier == PipeTier.GOLD) {
            GoldWear wear = state.hasProperty(PipeBlock.GOLD_WEAR)
                ? state.getValue(PipeBlock.GOLD_WEAR) : GoldWear.POLISHED;
            data.putString(GOLD_WEAR, wear.id());
            data.putDouble(GOLD_WEAR_PROGRESS, pipe.goldWearProgress());
        }
        if (state.getBlock() instanceof WirelessPipeBlock wireless) {
            data.putBoolean(WIRELESS, true);
            WirelessRange range = wireless.range();
            data.putString(RANGE, range.id());
            WirelessRange effective = WirelessLinks.effectiveRange(wireless, pipe);
            data.putString(EFFECTIVE_RANGE, effective.id());
            data.putString(WIRELESS_CHANNEL, pipe.wirelessChannel());
            data.putBoolean(WIRELESS_PUBLIC, pipe.wirelessPublic());
            WirelessLinks.LinkReport report = null;
            if (pipe.getLevel() instanceof ServerLevel server) {
                report = WirelessLinks.report(server, pipe.getBlockPos(), pipe);
            }
            WirelessLinks.LinkStatus status = report != null ? report.status()
                : (pipe.hasWirelessPeer() ? WirelessLinks.LinkStatus.CHUNK_UNLOADED
                    : WirelessLinks.LinkStatus.NO_PEER);
            data.putString(LINK_STATUS, status.id());
            if (report != null) {
                data.putInt(PEERS_LINKED, report.linked());
                data.putInt(PEERS_OUT, report.outOfRange());
                data.putInt(PEERS_TOTAL, report.total());
                data.putInt(REASON_CODE, report.reasonCode());
                data.putString(REASON_RANGE, report.reasonRange() == null ? ""
                    : report.reasonRange().id());
                data.putBoolean(WIRELESS_MANUAL, report.manual());
            } else {
                data.putInt(PEERS_LINKED, 0);
                data.putInt(PEERS_OUT, 0);
                data.putInt(PEERS_TOTAL, 0);
                data.putInt(REASON_CODE, WirelessLinks.REASON_NO_PARTNER);
                data.putString(REASON_RANGE, "");
                data.putBoolean(WIRELESS_MANUAL, pipe.hasWirelessPeer());
            }
            GlobalPos peer = pipe.hasWirelessPeer() ? pipe.wirelessPeer()
                : (report != null ? report.firstPeer() : null);
            if (peer != null) {
                data.putString(PEER_DIM, peer.dimension().location().toString());
                data.putInt(PEER_X, peer.pos().getX());
                data.putInt(PEER_Y, peer.pos().getY());
                data.putInt(PEER_Z, peer.pos().getZ());
                data.putString(PEER, WirelessLinks.formatPos(peer));
            } else {
                data.putString(PEER, "");
            }
        }
        if (pipe.getLevel() instanceof ServerLevel server && server.isLoaded(pipe.getBlockPos())) {
            LineNetwork.NetworkSnapshot snap = LineNetwork.snapshot(server, pipe.getBlockPos());
            if (snap != null && snap.mixed()) {
                data.putBoolean(MIXED_NETWORK, true);
                data.putInt(EFFECTIVE_PER_CYCLE, snap.perCycle());
                data.putDouble(EFFECTIVE_PER_SECOND, snap.perSecond());
                data.putString(EFFECTIVE_TIER, snap.tier().id());
                data.putString(EFFECTIVE_THICKNESS, snap.thickness().id());
                BlockState pipeState = pipe.getBlockState();
                data.putBoolean(IRON_ROUND_ROBIN, pipeState.getBlock() instanceof PipeBlock pipeBlock
                    && pipeBlock.tier() == PipeTier.IRON);
            }
        }
        appendCouplings(data, pipe.getLevel(), pipe.getBlockPos(), block, false);
        return data;
    }

    /** Variante liquida de {@link #appendCouplings} (H8-F4). */
    private static void appendCouplings(CompoundTag data, @Nullable Level level, BlockPos pos,
                                        LiquidPipeBlock block) {
        if (level == null) {
            return;
        }
        ListTag list = new ListTag();
        for (Direction face : Direction.values()) {
            int tier = PipeCouplings.activeLiquidTier(level, pos, face);
            if (tier <= 0) {
                continue;
            }
            CompoundTag entry = new CompoundTag();
            entry.putString("Face", face.getName());
            entry.putInt("Tier", tier);
            BlockState neighborState = level.getBlockState(pos.relative(face));
            double rateA = PipeCouplings.liquidPipePerSecond(block.tier(), block.thickness());
            String metalB = "";
            String thicknessB = "";
            double limit = rateA;
            int openChannels = 0;
            int maxChannels = 0;
            if (neighborState.getBlock() instanceof LiquidPipeBlock other) {
                metalB = pipeMetal(other);
                thicknessB = other.thickness().id();
                limit = Math.min(rateA, PipeCouplings.liquidPipePerSecond(other.tier(), other.thickness()));
                int ca = block.thickness().liquidChannels();
                int cb = other.thickness().liquidChannels();
                openChannels = Math.min(ca, cb);
                maxChannels = Math.max(ca, cb);
            }
            entry.putString("SideAMetal", pipeMetal(block));
            entry.putString("SideAThickness", block.thickness().id());
            entry.putString("SideBMetal", metalB);
            entry.putString("SideBThickness", thicknessB);
            entry.putDouble("EffectiveLimit", limit);
            entry.putBoolean("Liquid", true);
            entry.putInt("OpenChannels", openChannels);
            entry.putInt("MaxChannels", maxChannels);
            list.add(entry);
        }
        if (!list.isEmpty()) {
            data.put(COUPLINGS, list);
        }
    }

    /** Anade la lista de acoples activos por cara (H8-F4) al NBT de Jade. */
    private static void appendCouplings(CompoundTag data, @Nullable Level level, BlockPos pos,
                                        PipeBlock block, boolean liquid) {
        if (level == null) {
            return;
        }
        ListTag list = new ListTag();
        for (Direction face : Direction.values()) {
            int tier = liquid ? PipeCouplings.activeLiquidTier(level, pos, face)
                : PipeCouplings.activeItemTier(level, pos, face);
            if (tier <= 0) {
                continue;
            }
            CompoundTag entry = new CompoundTag();
            entry.putString("Face", face.getName());
            entry.putInt("Tier", tier);
            BlockPos neighborPos = pos.relative(face);
            BlockState neighborState = level.getBlockState(neighborPos);
            String metalA = pipeMetal(block);
            String metalB = "";
            String thicknessB = "";
            double limit;
            int openChannels = 0;
            int maxChannels = 0;
            if (liquid) {
                double rateA = PipeCouplings.liquidPipePerSecond(block.tier(), block.thickness());
                if (neighborState.getBlock() instanceof LiquidPipeBlock other) {
                    metalB = pipeMetal(other);
                    thicknessB = other.thickness().id();
                    limit = Math.min(rateA, PipeCouplings.liquidPipePerSecond(other.tier(), other.thickness()));
                    int ca = block.thickness().liquidChannels();
                    int cb = other.thickness().liquidChannels();
                    openChannels = Math.min(ca, cb);
                    maxChannels = Math.max(ca, cb);
                } else {
                    limit = rateA;
                }
            } else {
                double rateA = PipeCouplings.itemPipePerSecond(level.getBlockState(pos),
                    block.tier(), block.thickness());
                if (neighborState.getBlock() instanceof PipeBlock other) {
                    metalB = pipeMetal(other);
                    thicknessB = other.thickness().id();
                    limit = Math.min(rateA, PipeCouplings.itemPipePerSecond(neighborState,
                        other.tier(), other.thickness()));
                } else {
                    limit = rateA;
                }
            }
            entry.putString("SideAMetal", metalA);
            entry.putString("SideAThickness", block.thickness().id());
            entry.putString("SideBMetal", metalB);
            entry.putString("SideBThickness", thicknessB);
            entry.putDouble("EffectiveLimit", limit);
            entry.putBoolean("Liquid", liquid);
            if (liquid) {
                entry.putInt("OpenChannels", openChannels);
                entry.putInt("MaxChannels", maxChannels);
            }
            list.add(entry);
        }
        if (!list.isEmpty()) {
            data.put(COUPLINGS, list);
        }
    }

    private static String pipeMetal(PipeBlock block) {
        if (block instanceof WirelessPipeBlock) {
            return "ender";
        }
        return block.tier().id();
    }

    private static String pipeMetal(LiquidPipeBlock block) {
        return block.tier().id();
    }

    private static Component metalLabel(String metal) {
        if ("ender".equals(metal)) {
            return Component.translatable("linepipes.jade.ender_name");
        }
        PipeTier tier = PipeTier.byName(metal);
        return tier == null ? Component.literal(metal) : tier.label();
    }

    /** Lado de un acople en Jade: metal y grosor, o "sin tuberia" si ese extremo esta libre. */
    private static Component couplingSide(String metal, String thickness) {
        if (metal == null || metal.isEmpty() || "unknown".equals(metal)
            || thickness == null || thickness.isEmpty() || "?".equals(thickness)) {
            return Component.translatable("linepipes.jade.coupling.no_pipe");
        }
        return Component.translatable("linepipes.jade.coupling.side",
            metalLabel(metal), thickness);
    }

    /** Lineas de Jade para cada acople: dos lados, tier, limite efectivo y canales abiertos. */
    public static List<Component> couplingLines(CompoundTag data) {
        List<Component> lines = new ArrayList<>();
        ListTag list = data.getList(COUPLINGS, Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size(); i++) {
            CompoundTag entry = list.getCompound(i);
            int tier = entry.getInt("Tier");
            boolean liquid = entry.getBoolean("Liquid");
            double limit = entry.getDouble("EffectiveLimit");
            Component line = Component.translatable("linepipes.jade.coupling",
                tier,
                couplingSide(entry.getString("SideAMetal"), entry.getString("SideAThickness")),
                couplingSide(entry.getString("SideBMetal"), entry.getString("SideBThickness")),
                formatSpeed(limit), Component.translatable(liquid
                    ? "linepipes.jade.coupling.unit.fluid"
                    : "linepipes.jade.coupling.unit.items")).withStyle(ChatFormatting.GOLD);
            lines.add(line);
            if (liquid && entry.getInt("MaxChannels") > 0) {
                lines.add(Component.translatable("linepipes.jade.coupling_liquid_channels",
                    entry.getInt("OpenChannels"), entry.getInt("MaxChannels"))
                    .withStyle(ChatFormatting.DARK_AQUA));
            }
        }
        return lines;
    }

    /** Rendimiento efectivo en régimen natural según metal y oxidación. */
    public static double effectivePerSecond(PipeTier tier, int perCycle, BlockState state) {
        double interval = PipeCouplings.naturalIntervalExact(state, tier);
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
        if (wireless) {
            out.append("Ender: tuberia inalambrica sin metal\n");
            out.append("Inalambrica: ").append(data.getString(RANGE)).append('\n');
        } else {
            out.append("Metal: ").append(data.getString(TIER)).append('\n');
        }
        out.append("Grosor: ").append(data.getString(THICKNESS)).append('\n');
        out.append("Capacidad: ").append(data.getInt(PER_CYCLE)).append(" items/ciclo, ")
            .append(formatSpeed(data.getDouble(PER_SECOND))).append(" items/s\n");
        if (data.getBoolean(MIXED_NETWORK)) {
            out.append("Red mixta: limite efectivo ").append(data.getInt(EFFECTIVE_PER_CYCLE))
                .append(" items/ciclo, ").append(formatSpeed(data.getDouble(EFFECTIVE_PER_SECOND)))
                .append(" items/s (cuello de botella ").append(data.getString(EFFECTIVE_TIER))
                .append(' ').append(data.getString(EFFECTIVE_THICKNESS))
                .append("; round-robin Hierro: ")
                .append(data.getBoolean(IRON_ROUND_ROBIN) ? "si" : "no").append(")\n");
        }
        if (PipeTier.COPPER.id().equals(data.getString(TIER))) {
            out.append("Estado: oxidacion ").append(data.getString(OXIDATION))
                .append(data.getBoolean(WAXED) ? ", encerada" : ", sin encerar").append('\n');
        } else if (PipeTier.IRON.id().equals(data.getString(TIER))) {
            out.append("Estado: herrumbre ").append(data.getString(OXIDATION))
                .append(data.getBoolean(WAXED) ? ", encerada" : ", sin encerar").append('\n');
        } else if (PipeTier.GOLD.id().equals(data.getString(TIER))) {
            out.append("Estado: desgaste ").append(data.getString(GOLD_WEAR))
                .append(", progreso ").append(formatSpeed(data.getDouble(GOLD_WEAR_PROGRESS)))
                .append("%\n");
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
            String channel = data.getString(WIRELESS_CHANNEL);
            out.append("Frecuencia: ").append(channel).append(" (")
                .append(data.getBoolean(WIRELESS_PUBLIC) ? "publica" : "privada").append(")\n");
            String peer = data.getString(PEER);
            out.append("Enlace: ").append(peer.isEmpty() ? "sin pareja" : peer).append('\n');
            out.append("Estado del enlace: ").append(data.getString(LINK_STATUS)).append('\n');
            int linkedPeers = data.getInt(PEERS_LINKED);
            out.append("Parejas en la frecuencia: ").append(linkedPeers)
                .append(" enlazadas, ").append(data.getInt(PEERS_OUT))
                .append(" fuera de alcance, ").append(data.getInt(PEERS_TOTAL))
                .append(" en total\n");
            out.append(linkedPeers > 0
                ? "Enlazada: sí (" + linkedPeers + " parejas en la frecuencia)\n"
                : "Enlazada: no\n");
            int reasonCode = data.getInt(REASON_CODE);
            if (reasonCode != WirelessLinks.REASON_NONE) {
                WirelessRange reasonRange = WirelessRange.byId(data.getString(REASON_RANGE));
                out.append("Motivo: ")
                    .append(WirelessLinks.reasonTextEs(reasonCode, reasonRange))
                    .append(" [").append(WirelessLinks.reasonKey(reasonCode)).append("]\n");
            }
        }
        out.append("Transito: ").append(data.getInt(TRANSIT_COUNT)).append(" items\n");
        if (data.getInt(TRANSIT_HELD) > 0) {
            out.append("Retenido: ").append(data.getInt(TRANSIT_HELD_ITEM_COUNT)).append("x ")
                .append(data.getString(TRANSIT_HELD_ITEM)).append(" (destino lleno)\n");
        }
        if (data.getInt(TRANSIT_BLOCKED) > 0) {
            out.append("Bloqueados: ").append(data.getInt(TRANSIT_BLOCKED)).append('\n');
        }
        out.append("Puertos: ").append(data.getInt(PORTS));
        for (Component line : couplingLines(data)) {
            out.append('\n').append(line.getString());
        }
        return out.toString();
    }

    /** Nombre legible de un fluido por su id de registro (para diagnostico). */
    public static String fluidDisplayName(String fluidId) {
        ResourceLocation key = ResourceLocation.tryParse(fluidId == null ? "" : fluidId);
        if (key == null) {
            return fluidId == null ? "" : fluidId;
        }
        Fluid fluid = BuiltInRegistries.FLUID.get(key);
        if (fluid == null) {
            return fluidId;
        }
        return new FluidStack(fluid, 1).getDisplayName().getString();
    }

    /** Resumen de texto de una tuberia de liquidos para /linepipes jade y pruebas. */
    public static String summary(LiquidPipeBlockEntity pipe, BlockState state, boolean jadeLoaded) {
        CompoundTag data = build(pipe, state);
        StringBuilder out = new StringBuilder();
        out.append("Jade cargado: ").append(jadeLoaded ? "si" : "no").append('\n');
        out.append("Metal: ").append(data.getString(TIER)).append('\n');
        out.append("Grosor: ").append(data.getString(THICKNESS)).append('\n');
        out.append("Liquido: tuberia multi-canal\n");
        int capacity = data.getInt(CHANNEL_CAPACITY);
        int channelCount = data.getInt(CHANNEL_COUNT);
        int usedChannels = data.getInt(USED_CHANNELS);
        out.append("Canales: ").append(channelCount).append(" (usados ")
            .append(usedChannels).append(")\n");
        out.append("Canales en uso: ").append(usedChannels).append('/')
            .append(channelCount).append('\n');
        out.append("Capacidad por canal: ").append(capacity).append(" mB\n");
        out.append("Flujo por canal: ").append(data.getInt(FLUID_PER_CYCLE))
            .append(" mB/ciclo, ").append(formatSpeed(data.getDouble(FLUID_PER_SECOND)))
            .append(" mB/s\n");
        if (data.getBoolean(MIXED_NETWORK)) {
            out.append("Red mixta: limite efectivo por canal ")
                .append(data.getInt(EFFECTIVE_PER_CYCLE)).append(" mB/ciclo, ")
                .append(formatSpeed(data.getDouble(EFFECTIVE_PER_SECOND)))
                .append(" mB/s (cuello de botella ").append(data.getString(EFFECTIVE_TIER))
                .append(' ').append(data.getString(EFFECTIVE_THICKNESS)).append(")\n");
        }
        if (data.contains(GOLD_WEAR)) {
            out.append("Estado: desgaste ").append(data.getString(GOLD_WEAR))
                .append(", progreso ").append(formatSpeed(data.getDouble(GOLD_WEAR_PROGRESS)))
                .append("%\n");
        }
        ListTag channels = data.getList(CHANNELS, Tag.TAG_COMPOUND);
        for (int i = 0; i < channels.size(); i++) {
            CompoundTag entry = channels.getCompound(i);
            int index = entry.getInt("Index") + 1;
            String fluidId = entry.getString("Fluid");
            int amount = entry.getInt("Amount");
            if (fluidId.isEmpty() || amount <= 0) {
                out.append("Canal ").append(index).append(": vacio (0/")
                    .append(capacity).append(" mB)\n");
            } else {
                out.append("Canal ").append(index).append(": ").append(fluidId)
                    .append(" (").append(fluidDisplayName(fluidId)).append(") ")
                    .append(amount).append('/').append(capacity).append(" mB\n");
            }
        }
        out.append("Puertos: ").append(data.getInt(PORTS));
        for (Component line : couplingLines(data)) {
            out.append('\n').append(line.getString());
        }
        return out.toString();
    }

    // --- Datos del puerto apuntado (v1.2.5) ---------------------------------

    /** Construye el NBT de presentacion de un puerto de items/Ender apuntado. */
    public static CompoundTag buildPort(PipeBlockEntity pipe, BlockState state, Direction face) {
        CompoundTag data = new CompoundTag();
        if (!(state.getBlock() instanceof PipeBlock block) || !pipe.hasPort(face)) {
            return data;
        }
        PipeTier portTier = pipe.portTier(face);
        PipeTier pipeTier = block.tier();
        PipeThickness thickness = block.thickness();
        data.putBoolean(PORT_POINTED, true);
        data.putString(PORT_TIER, portTier.id());
        data.putString(PORT_FACE, face.getName());
        PortMode mode = pipe.getLevel() instanceof ServerLevel server
            ? pipe.effectiveMode(server, face) : pipe.mode(face);
        data.putString(PORT_MODE, switch (mode) {
            case PULL -> "pull";
            case PUSH -> "push";
            default -> "off";
        });
        String blockId = destinationBlockId(pipe.getLevel(), pipe.getBlockPos(), face);
        data.putString(PORT_BLOCK, blockId);
        data.putInt(PORT_PRIORITY, pipe.priority(face));
        data.putInt(PORT_EXTRACT_PRIORITY, pipe.extractionPriority(face));
        boolean extractSide = mode == PortMode.PULL
            || (mode == PortMode.OFF && pipe.arrow(face) == FlowArrow.IN);
        PortFilter filter = extractSide ? pipe.extractFilter(face) : pipe.insertFilter(face);
        data.putString(PORT_FILTER_SIDE, extractSide ? "extract" : "insert");
        data.putInt(PORT_SLOTS_USED, filter.entryCount());
        data.putInt(PORT_SLOTS_TOTAL, portTier.filterSlots());
        data.putBoolean(PORT_FILTER_WHITELIST, filter.isWhitelist());
        data.putBoolean(PORT_FILTER_MATCH_NBT, filter.isMatchNbt());
        ListTag entries = new ListTag();
        for (int slot = 0; slot < Math.min(filter.activeSlots(), filter.getContainerSize()); slot++) {
            ItemStack stack = filter.getItem(slot);
            if (!stack.isEmpty()) {
                ResourceLocation key = BuiltInRegistries.ITEM.getKey(stack.getItem());
                entries.add(StringTag.valueOf(key.toString()));
            }
        }
        data.put(PORT_FILTER_ENTRIES, entries);
        int multiplier = thickness.multiplier();
        int limit = Math.min(portTier.itemsPerCycleAtThickness(multiplier),
            pipeTier.itemsPerCycleAtThickness(multiplier));
        data.putInt(PORT_LIMIT_PER_CYCLE, limit);
        data.putString(PORT_PIPE_KIND, state.getBlock() instanceof WirelessPipeBlock
            ? PORT_KIND_ENDER : PORT_KIND_ITEM);
        data.putString(PORT_PIPE_TIER, pipeTier.id());
        data.putString(PORT_PIPE_THICKNESS, thickness.id());
        int waiting = 0;
        if (pipe.getLevel() instanceof ServerLevel server) {
            PortMode effective = pipe.effectiveMode(server, face);
            if (pipe.arrow(face) == FlowArrow.IN && effective.canPull()) {
                waiting = TransitPromises.waitingFromOrigin(server, pipe.getBlockPos(),
                    pipe.getBlockPos(), face.ordinal());
            }
        }
        data.putInt(PORT_WAITING, waiting);
        RequesterConfig requester = pipe.requester(face);
        if (requester.enabled()) {
            data.putString(PORT_REQUESTER_ITEM, requester.itemId());
            data.putInt(PORT_REQUESTER_COUNT, requester.target());
        }
        return data;
    }

    /** Construye el NBT Jade de una tuberia autocrafter (H10-F9). */
    public static CompoundTag buildAutoCrafter(AutoCrafterPipeBlockEntity be) {
        CompoundTag data = new CompoundTag();
        data.putBoolean(AUTOCRAFTER_PRESENT, true);
        data.putString(AUTOCRAFTER_TIER, be.tier().id());
        data.putString(AUTOCRAFTER_STATUS, be.statusId());
        data.putString(AUTOCRAFTER_DETAIL, be.statusDetail());
        data.putInt(AUTOCRAFTER_PROGRESS_A, be.progressA());
        data.putInt(AUTOCRAFTER_PROGRESS_B, be.progressB());
        data.putInt(AUTOCRAFTER_WAITING, be.waitingCount());
        data.putInt(AUTOCRAFTER_RECIPES, be.configuredRecipeCount());
        data.putInt(AUTOCRAFTER_LIMIT, be.recipeLimit());
        data.putString(AUTOCRAFTER_FACING, be.facing().getName());
        return data;
    }

    private static Component autoCrafterDetailComponent(String detail) {
        if (detail == null || detail.isEmpty()) {
            return Component.literal("?");
        }
        if (detail.equals("fuel")) {
            return Component.translatable("linepipes.autocrafter.fuel");
        }
        ResourceLocation key = ResourceLocation.tryParse(detail);
        if (key != null) {
            Item item = BuiltInRegistries.ITEM.get(key);
            if (item != null && item != net.minecraft.world.item.Items.AIR) {
                return new ItemStack(item).getHoverName();
            }
        }
        return Component.literal(detail);
    }

    public static List<Component> autoCrafterTooltip(CompoundTag data) {
        List<Component> lines = new ArrayList<>();
        if (!data.getBoolean(AUTOCRAFTER_PRESENT)) {
            return lines;
        }
        AutoCrafterTier tier = AutoCrafterTier.byName(data.getString(AUTOCRAFTER_TIER));
        Component tierLabel = tier == null ? Component.literal(data.getString(AUTOCRAFTER_TIER))
            : tier.label();
        lines.add(Component.translatable("linepipes.autocrafter.title", tierLabel)
            .withStyle(ChatFormatting.GOLD));
        String status = data.getString(AUTOCRAFTER_STATUS);
        if (status == null || status.isEmpty()) {
            status = "idle";
        }
        String detail = data.getString(AUTOCRAFTER_DETAIL);
        Component statusText = switch (status) {
            case "missing_ingredient" -> Component.translatable(
                "linepipes.autocrafter.status.missing_ingredient", autoCrafterDetailComponent(detail));
            case "waiting_delivery" -> Component.translatable(
                "linepipes.autocrafter.status.waiting_delivery", data.getInt(AUTOCRAFTER_WAITING));
            case "crafting" -> Component.translatable("linepipes.autocrafter.status.crafting",
                data.getInt(AUTOCRAFTER_PROGRESS_A), data.getInt(AUTOCRAFTER_PROGRESS_B));
            default -> Component.translatable("linepipes.autocrafter.status." + status);
        };
        ChatFormatting color = switch (status) {
            case "crafting", "idle" -> ChatFormatting.GREEN;
            case "missing_ingredient", "no_space_result", "waiting_delivery",
                 "condition_false", "timer_wait" -> ChatFormatting.YELLOW;
            default -> ChatFormatting.RED;
        };
        lines.add(statusText.copy().withStyle(color));
        lines.add(Component.translatable("linepipes.autocrafter.recipes",
            data.getInt(AUTOCRAFTER_RECIPES), data.getInt(AUTOCRAFTER_LIMIT))
            .withStyle(ChatFormatting.GRAY));
        return lines;
    }

    /** Resumen textual del autocrafter para /linepipes jade. */
    public static String summaryAutoCrafter(AutoCrafterPipeBlockEntity be, boolean jadeLoaded) {
        StringBuilder out = new StringBuilder("Jade cargado: ").append(jadeLoaded ? "si" : "no");
        for (Component line : autoCrafterTooltip(buildAutoCrafter(be))) {
            out.append('\n').append(line.getString());
        }
        return out.toString();
    }

    /** Construye el NBT de presentacion de una compuerta instalada (H10-F1/F2). */
    public static CompoundTag buildGate(PipeBlockEntity pipe, BlockState state, Direction face) {
        CompoundTag data = new CompoundTag();
        GateState gate = pipe.gate(face);
        if (gate == null) {
            return data;
        }
        data.putBoolean(GATE_PRESENT, true);
        data.putString(GATE_TIER, gate.tier().id());
        data.putString(GATE_FACE, face.getName());
        data.putBoolean(GATE_ACTIVE, gate.active());
        data.putInt(GATE_OUTPUT, gate.output());
        data.putString(GATE_DESCRIPTION, gate.describe());
        return data;
    }

    /** Lineas Jade de una compuerta instalada. */
    public static List<Component> gateTooltip(CompoundTag data) {
        List<Component> lines = new ArrayList<>();
        if (!data.getBoolean(GATE_PRESENT)) {
            return lines;
        }
        GateTier tier = GateTier.byName(data.getString(GATE_TIER));
        Direction face = Direction.byName(data.getString(GATE_FACE));
        Component tierLabel = tier == null ? Component.literal(data.getString(GATE_TIER))
            : Component.translatable("linepipes.gate_tier." + tier.id());
        Component faceLabel = face == null ? Component.literal("?")
            : Component.translatable("linepipes.face." + face.getName());
        lines.add(Component.translatable("linepipes.jade.gate.title", tierLabel, faceLabel)
            .withStyle(ChatFormatting.GOLD));
        lines.add(Component.translatable(data.getBoolean(GATE_ACTIVE)
                ? "linepipes.jade.gate.active" : "linepipes.jade.gate.idle")
            .withStyle(data.getBoolean(GATE_ACTIVE) ? ChatFormatting.GREEN : ChatFormatting.GRAY));
        lines.add(Component.translatable("linepipes.jade.gate.output", data.getInt(GATE_OUTPUT))
            .withStyle(ChatFormatting.GRAY));
        String description = data.getString(GATE_DESCRIPTION);
        if (!description.isEmpty()) {
            lines.add(Component.translatable("linepipes.jade.gate.config", description)
                .withStyle(ChatFormatting.DARK_GRAY));
        }
        return lines;
    }

    /** Construye el NBT de presentacion de un puerto de liquidos apuntado. */
    public static CompoundTag buildPort(LiquidPipeBlockEntity pipe, BlockState state, Direction face) {
        CompoundTag data = new CompoundTag();
        if (!(state.getBlock() instanceof LiquidPipeBlock block) || !pipe.hasPort(face)) {
            return data;
        }
        PipeTier portTier = pipe.portTier(face);
        PipeTier pipeTier = block.tier();
        PipeThickness thickness = block.thickness();
        data.putBoolean(PORT_POINTED, true);
        data.putString(PORT_TIER, portTier.id());
        data.putString(PORT_FACE, face.getName());
        PortMode mode = pipe.getLevel() instanceof ServerLevel server
            ? pipe.effectiveMode(server, face) : pipe.mode(face);
        data.putString(PORT_MODE, switch (mode) {
            case PULL -> "pull";
            case PUSH -> "push";
            default -> "off";
        });
        data.putString(PORT_BLOCK, destinationBlockId(pipe.getLevel(), pipe.getBlockPos(), face));
        data.putInt(PORT_PRIORITY, pipe.priority(face));
        boolean extractSide = mode == PortMode.PULL
            || (mode == PortMode.OFF && pipe.arrow(face) == FlowArrow.IN);
        FluidFilter filter = extractSide ? pipe.extractFilter(face) : pipe.insertFilter(face);
        data.putString(PORT_FILTER_SIDE, extractSide ? "extract" : "insert");
        data.putInt(PORT_SLOTS_USED, filter.entryCount());
        data.putInt(PORT_SLOTS_TOTAL, portTier.filterSlots());
        data.putBoolean(PORT_FILTER_WHITELIST, filter.isWhitelist());
        data.putBoolean(PORT_FILTER_MATCH_NBT, false);
        ListTag entries = new ListTag();
        for (String id : filter.entries()) {
            if (!id.isEmpty()) {
                entries.add(StringTag.valueOf(id));
            }
        }
        data.put(PORT_FILTER_ENTRIES, entries);
        int multiplier = thickness.multiplier();
        int limit = Math.min(portTier.fluidPerCycleAtThickness(multiplier),
            pipeTier.fluidPerCycleAtThickness(multiplier));
        data.putInt(PORT_LIMIT_PER_CYCLE, limit);
        int channel = 1;
        for (Direction direction : Direction.values()) {
            if (direction.ordinal() < face.ordinal() && pipe.hasPort(direction)) {
                channel++;
            }
        }
        data.putInt(PORT_CHANNEL, channel);
        data.putString(PORT_PIPE_KIND, PORT_KIND_LIQUID);
        data.putString(PORT_PIPE_TIER, pipeTier.id());
        data.putString(PORT_PIPE_THICKNESS, thickness.id());
        return data;
    }

    /** NBT de presentacion de un puerto que quedo en un bloque suelto (H8-F5/F6). */
    public static CompoundTag buildLoosePort(LooseAttachmentBlockEntity loose, Direction face) {
        CompoundTag data = new CompoundTag();
        if (!loose.hasPort(face)) {
            return data;
        }
        PipeTier portTier = loose.portTier(face);
        PipeTier pipeTier = PipeTier.byName(loose.pipeTier());
        if (pipeTier == null) {
            pipeTier = PipeTier.COPPER;
        }
        PipeThickness thickness = loose.thickness();
        data.putBoolean(PORT_POINTED, true);
        data.putBoolean(PORT_LOOSE, true);
        data.putString(PORT_TIER, portTier.id());
        data.putString(PORT_FACE, face.getName());
        PortMode mode = loose.mode(face);
        if (mode == PortMode.AUTO) {
            mode = loose.arrow(face) == FlowArrow.IN ? PortMode.PULL : PortMode.PUSH;
        }
        data.putString(PORT_MODE, switch (mode) {
            case PULL -> "pull";
            case PUSH -> "push";
            default -> "off";
        });
        data.putString(PORT_BLOCK, destinationBlockId(loose.getLevel(), loose.getBlockPos(), face));
        boolean extractSide = mode == PortMode.PULL
            || (mode == PortMode.OFF && loose.arrow(face) == FlowArrow.IN);
        data.putString(PORT_FILTER_SIDE, extractSide ? "extract" : "insert");
        ListTag entries = new ListTag();
        int multiplier = thickness.multiplier();
        if (loose.liquid()) {
            FluidFilter filter = extractSide ? loose.fluidExtractFilter(face) : loose.fluidInsertFilter(face);
            data.putInt(PORT_SLOTS_USED, filter.entryCount());
            data.putInt(PORT_SLOTS_TOTAL, portTier.filterSlots());
            data.putBoolean(PORT_FILTER_WHITELIST, filter.isWhitelist());
            data.putBoolean(PORT_FILTER_MATCH_NBT, false);
            for (String id : filter.entries()) {
                if (!id.isEmpty()) {
                    entries.add(StringTag.valueOf(id));
                }
            }
            data.putInt(PORT_LIMIT_PER_CYCLE, Math.min(portTier.fluidPerCycleAtThickness(multiplier),
                pipeTier.fluidPerCycleAtThickness(multiplier)));
            int channel = 1;
            for (Direction direction : Direction.values()) {
                if (direction.ordinal() < face.ordinal() && loose.hasPort(direction)) {
                    channel++;
                }
            }
            data.putInt(PORT_CHANNEL, channel);
            data.putString(PORT_PIPE_KIND, PORT_KIND_LIQUID);
        } else {
            PortFilter filter = extractSide ? loose.extractFilter(face) : loose.insertFilter(face);
            data.putInt(PORT_SLOTS_USED, filter.entryCount());
            data.putInt(PORT_SLOTS_TOTAL, portTier.filterSlots());
            data.putBoolean(PORT_FILTER_WHITELIST, filter.isWhitelist());
            data.putBoolean(PORT_FILTER_MATCH_NBT, filter.isMatchNbt());
            for (int slot = 0; slot < Math.min(filter.activeSlots(), filter.getContainerSize()); slot++) {
                ItemStack stack = filter.getItem(slot);
                if (!stack.isEmpty()) {
                    ResourceLocation key = BuiltInRegistries.ITEM.getKey(stack.getItem());
                    entries.add(StringTag.valueOf(key.toString()));
                }
            }
            data.putInt(PORT_LIMIT_PER_CYCLE, Math.min(portTier.itemsPerCycleAtThickness(multiplier),
                pipeTier.itemsPerCycleAtThickness(multiplier)));
            data.putString(PORT_PIPE_KIND,
                PORT_KIND_ENDER.equals(loose.pipeKind()) ? PORT_KIND_ENDER : PORT_KIND_ITEM);
        }
        data.put(PORT_FILTER_ENTRIES, entries);
        data.putString(PORT_PIPE_TIER, pipeTier.id());
        data.putString(PORT_PIPE_THICKNESS, thickness.id());
        return data;
    }

    /** NBT de presentacion de un acople que quedo en un bloque suelto (H8-F6). */
    public static CompoundTag buildLooseCoupling(LooseAttachmentBlockEntity loose, Direction face) {
        CompoundTag data = new CompoundTag();
        int tier = loose.couplingTier(face);
        if (tier <= 0) {
            return data;
        }
        data.putBoolean(LOOSE_COUPLING, true);
        data.putInt(LOOSE_COUPLING_TIER, tier);
        data.putBoolean(LOOSE_COUPLING_LIQUID, loose.liquid());
        PipeTier ownTier = PipeTier.byName(loose.pipeTier());
        if (ownTier == null) {
            ownTier = PipeTier.COPPER;
        }
        PipeThickness ownThickness = loose.thickness();
        double rateA = loose.liquid() ? PipeCouplings.liquidPipePerSecond(ownTier, ownThickness)
            : ownTier.itemsPerSecondAtThickness(ownThickness.multiplier());
        String metalB = "";
        String thicknessB = "";
        double limit = rateA;
        int openChannels = 0;
        int maxChannels = 0;
        if (loose.getLevel() != null) {
            BlockPos neighborPos = loose.getBlockPos().relative(face);
            if (loose.getLevel().isLoaded(neighborPos)) {
                BlockState neighbor = loose.getLevel().getBlockState(neighborPos);
                if (loose.liquid() && neighbor.getBlock() instanceof LiquidPipeBlock other) {
                    metalB = other.tier().id();
                    thicknessB = other.thickness().id();
                    limit = Math.min(rateA,
                        PipeCouplings.liquidPipePerSecond(other.tier(), other.thickness()));
                    int ca = ownThickness.liquidChannels();
                    int cb = other.thickness().liquidChannels();
                    openChannels = Math.min(ca, cb);
                    maxChannels = Math.max(ca, cb);
                } else if (!loose.liquid() && neighbor.getBlock() instanceof PipeBlock other) {
                    metalB = other instanceof WirelessPipeBlock ? "ender" : other.tier().id();
                    thicknessB = other.thickness().id();
                    limit = Math.min(rateA, other.tier().itemsPerSecondAtThickness(
                        other.thickness().multiplier()));
                }
            }
        }
        CompoundTag entry = new CompoundTag();
        entry.putString("Face", face.getName());
        entry.putInt("Tier", tier);
        entry.putString("SideAMetal", loose.liquid() ? ownTier.id() : loose.pipeTier());
        entry.putString("SideAThickness", ownThickness.id());
        entry.putString("SideBMetal", metalB);
        entry.putString("SideBThickness", thicknessB);
        entry.putDouble("EffectiveLimit", limit);
        entry.putBoolean("Liquid", loose.liquid());
        if (loose.liquid()) {
            entry.putInt("OpenChannels", openChannels);
            entry.putInt("MaxChannels", maxChannels);
        }
        ListTag list = new ListTag();
        list.add(entry);
        data.put(COUPLINGS, list);
        return data;
    }

    private static String destinationBlockId(@Nullable Level level, BlockPos pos, Direction face) {
        if (level != null) {
            BlockPos neighbor = pos.relative(face);
            if (level.isLoaded(neighbor)) {
                BlockState state = level.getBlockState(neighbor);
                ResourceLocation key = BuiltInRegistries.BLOCK.getKey(state.getBlock());
                if (key != null) {
                    return key.toString();
                }
            }
        }
        return "minecraft:air";
    }

    /** True si el bloque apuntado por este hit es un puerto instalado. */
    public static boolean pointedPort(PipeBlockEntity ignored, BlockState state, Level level,
                                      BlockPos pos, Vec3 hitLocation, Direction hitFace) {
        return PipeHitTest.test(state, level, pos, hitLocation, hitFace).isPort();
    }

    /** Resumen de la tuberia apuntando en una posicion concreta (comando /jade). */
    public static String summaryAt(PipeBlockEntity pipe, BlockState state, Level level,
                                   BlockPos pos, Vec3 hitLocation, Direction hitFace, boolean jadeLoaded) {
        PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hitLocation, hitFace);
        Direction pointedFace = pointed.direction() != null ? pointed.direction() : hitFace;
        GateState gate = pointedFace == null ? null : pipe.gate(pointedFace);
        if (gate != null) {
            CompoundTag gateData = buildGate(pipe, state, pointedFace);
            List<Component> gateLines = gateTooltip(gateData);
            if (pointed.isPort() && pipe.hasPort(pointedFace)) {
                CompoundTag portData = buildPort(pipe, state, pointedFace);
                if (portData.getBoolean(PORT_POINTED)) {
                    StringBuilder both = new StringBuilder(portSummary(portData, jadeLoaded));
                    for (int i = 1; i < gateLines.size(); i++) {
                        both.append('\n').append(gateLines.get(i).getString());
                    }
                    return both.toString();
                }
            }
            StringBuilder out = new StringBuilder("Jade cargado: ").append(jadeLoaded ? "si" : "no");
            for (Component line : gateLines) {
                out.append('\n').append(line.getString());
            }
            return out.toString();
        }
        if (pointed.isPort()) {
            CompoundTag portData = buildPort(pipe, state, pointed.direction());
            if (portData.getBoolean(PORT_POINTED)) {
                return portSummary(portData, jadeLoaded);
            }
        }
        return summary(pipe, state, jadeLoaded);
    }

    public static String summaryAt(LiquidPipeBlockEntity pipe, BlockState state, Level level,
                                   BlockPos pos, Vec3 hitLocation, Direction hitFace, boolean jadeLoaded) {
        PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hitLocation, hitFace);
        if (pointed.isPort()) {
            CompoundTag portData = buildPort(pipe, state, pointed.direction());
            if (portData.getBoolean(PORT_POINTED)) {
                return portSummary(portData, jadeLoaded);
            }
        }
        return summary(pipe, state, jadeLoaded);
    }

    /** Resumen textual de un bloque suelto para /linepipes jade y pruebas. */
    public static String summaryLoose(LooseAttachmentBlockEntity loose, Vec3 hitLocation,
                                      @Nullable Direction hitFace, boolean jadeLoaded) {
        PipeHitTest.Hit pointed = loose.hitAt(hitLocation, hitFace);
        if (pointed.isPort() && pointed.direction() != null) {
            CompoundTag port = buildLoosePort(loose, pointed.direction());
            if (port.getBoolean(PORT_POINTED)) {
                return portSummary(port, jadeLoaded);
            }
        }
        if (pointed.isCoupling() && pointed.direction() != null) {
            CompoundTag coupling = buildLooseCoupling(loose, pointed.direction());
            StringBuilder out = new StringBuilder("Jade cargado: ").append(jadeLoaded ? "si" : "no");
            for (Component line : couplingLines(coupling)) {
                out.append('\n').append(line.getString());
            }
            return out.toString();
        }
        return "Bloque suelto sin puerto ni acople apuntado";
    }

    /** Lineas del tooltip del puerto (titulo, modo, cara, filtros, limite, canal, pie). */
    public static List<Component> portTooltip(CompoundTag data) {
        List<Component> lines = new ArrayList<>();
        PipeTier portTier = PipeTier.byName(data.getString(PORT_TIER));
        if (portTier == null) {
            return lines;
        }
        String metalKey = "linepipes.jade.port.metal." + portTier.id();
        lines.add(Component.translatable("linepipes.jade.port.title",
            Component.translatable(metalKey), portTier.ordinal() + 1).withStyle(ChatFormatting.GOLD));
        String mode = data.getString(PORT_MODE);
        if ("pull".equals(mode)) {
            lines.add(Component.translatable("linepipes.jade.port.mode.extract")
                .withStyle(ChatFormatting.GOLD));
        } else if ("push".equals(mode)) {
            lines.add(Component.translatable("linepipes.jade.port.mode.insert")
                .withStyle(ChatFormatting.BLUE));
        } else {
            lines.add(Component.translatable("linepipes.jade.port.mode.off")
                .withStyle(ChatFormatting.GRAY));
        }
        Direction face = Direction.byName(data.getString(PORT_FACE));
        Component faceName = face == null ? Component.literal("?")
            : Component.translatable("linepipes.face." + face.getName());
        String blockId = data.getString(PORT_BLOCK);
        Block block = null;
        ResourceLocation blockKey = ResourceLocation.tryParse(blockId);
        if (blockKey != null) {
            block = BuiltInRegistries.BLOCK.get(blockKey);
        }
        Component destination = block == null ? Component.literal(blockId) : block.getName();
        lines.add(Component.translatable("linepipes.jade.port.destination", faceName, destination)
            .withStyle(ChatFormatting.GRAY));
        if (data.contains(PORT_PRIORITY)) {
            lines.add(Component.translatable("linepipes.jade.port.priority",
                data.getInt(PORT_PRIORITY)).withStyle(ChatFormatting.GRAY));
        }
        if (data.contains(PORT_EXTRACT_PRIORITY)) {
            lines.add(Component.translatable("linepipes.jade.port.extract_priority",
                data.getInt(PORT_EXTRACT_PRIORITY)).withStyle(ChatFormatting.GRAY));
        }
        int used = data.getInt(PORT_SLOTS_USED);
        int total = data.getInt(PORT_SLOTS_TOTAL);
        boolean whitelist = data.getBoolean(PORT_FILTER_WHITELIST);
        ListTag entries = data.getList(PORT_FILTER_ENTRIES, Tag.TAG_STRING);
        Component filterText;
        if (entries.isEmpty()) {
            filterText = Component.translatable("linepipes.jade.port.filters.none");
        } else {
            Component joined = Component.empty();
            for (int i = 0; i < entries.size(); i++) {
                if (i > 0) {
                    joined = joined.copy().append(", ");
                }
                String id = entries.getString(i);
                ResourceLocation key = ResourceLocation.tryParse(id);
                Component name = Component.literal(id);
                if (key != null) {
                    if (PORT_KIND_LIQUID.equals(data.getString(PORT_PIPE_KIND))) {
                        Fluid fluid = BuiltInRegistries.FLUID.get(key);
                        name = fluid == null ? Component.literal(id)
                            : new FluidStack(fluid, 1).getDisplayName();
                    } else {
                        Item item = BuiltInRegistries.ITEM.get(key);
                        name = item == null ? Component.literal(id)
                            : new ItemStack(item).getHoverName();
                    }
                }
                joined = joined.copy().append(name);
            }
            filterText = Component.translatable(whitelist
                ? "linepipes.jade.port.filters.whitelist"
                : "linepipes.jade.port.filters.blacklist").copy().append(" · ").append(joined);
        }
        lines.add(Component.translatable("linepipes.jade.port.filters", used, total, filterText)
            .withStyle(ChatFormatting.GRAY));
        int limit = data.getInt(PORT_LIMIT_PER_CYCLE);
        if (PORT_KIND_LIQUID.equals(data.getString(PORT_PIPE_KIND))) {
            lines.add(Component.translatable("linepipes.jade.port.limit.fluid", limit)
                .withStyle(ChatFormatting.GRAY));
            int channel = data.getInt(PORT_CHANNEL);
            if (channel > 0) {
                lines.add(Component.translatable("linepipes.jade.port.channel", channel)
                    .withStyle(ChatFormatting.DARK_AQUA));
            }
        } else {
            lines.add(Component.translatable("linepipes.jade.port.limit.items", limit)
                .withStyle(ChatFormatting.GRAY));
        }
        int waiting = data.getInt(PORT_WAITING);
        if (waiting > 0) {
            lines.add(Component.translatable("linepipes.jade.port.waiting", waiting)
                .withStyle(ChatFormatting.YELLOW));
        }
        if (data.contains(PORT_REQUESTER_ITEM)) {
            ResourceLocation requesterKey = ResourceLocation.tryParse(data.getString(PORT_REQUESTER_ITEM));
            Component requesterName = Component.literal(data.getString(PORT_REQUESTER_ITEM));
            if (requesterKey != null) {
                Item requested = BuiltInRegistries.ITEM.get(requesterKey);
                if (requested != null) {
                    requesterName = new ItemStack(requested).getHoverName();
                }
            }
            lines.add(Component.translatable("linepipes.jade.port.requester",
                requesterName, data.getInt(PORT_REQUESTER_COUNT)).withStyle(ChatFormatting.AQUA));
        }
        String kind = data.getString(PORT_PIPE_KIND);
        PipeTier pipeTier = PipeTier.byName(data.getString(PORT_PIPE_TIER));
        String metal = pipeTier == null ? data.getString(PORT_PIPE_TIER)
            : Component.translatable("linepipes.jade.port.metal."
                + (PORT_KIND_LIQUID.equals(kind) ? "liquid." : "") + pipeTier.id()).getString();
        String thickness = data.getString(PORT_PIPE_THICKNESS);
        Component footer;
        if (PORT_KIND_ENDER.equals(kind)) {
            footer = Component.translatable("linepipes.jade.port.footer.ender", thickness);
        } else if (PORT_KIND_LIQUID.equals(kind)) {
            footer = Component.translatable("linepipes.jade.port.footer.liquid", metal, thickness);
        } else {
            footer = Component.translatable("linepipes.jade.port.footer.item", metal, thickness);
        }
        if (data.getBoolean(PORT_LOOSE)) {
            footer = Component.translatable("linepipes.jade.port.footer.loose");
        }
        lines.add(footer.copy().withStyle(ChatFormatting.GRAY));
        return lines;
    }

    public static Component portFooter(CompoundTag data) {
        List<Component> lines = portTooltip(data);
        return lines.isEmpty() ? Component.empty() : lines.get(lines.size() - 1);
    }

    /** Resumen textual del puerto para /linepipes jade y pruebas. */
    public static String portSummary(CompoundTag data, boolean jadeLoaded) {
        StringBuilder out = new StringBuilder();
        out.append("Jade cargado: ").append(jadeLoaded ? "si" : "no");
        for (Component line : portTooltip(data)) {
            out.append('\n').append(line.getString());
        }
        return out.toString();
    }
}
