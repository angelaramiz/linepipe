package com.connie.linepipes;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelAccessor;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.material.Fluid;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.event.level.ChunkEvent;
import net.minecraftforge.event.level.LevelEvent;
import net.minecraftforge.fluids.FluidStack;
import net.minecraftforge.fluids.capability.IFluidHandler;

/**
 * Red de tuberias de liquidos multi-canal (H6-F1).
 *
 * <p>Usa la misma arquitectura que la red de items: tuberias de liquidos del
 * mismo grosor y canales conectan directamente aunque sean de otro metal
 * (H8-F8); el acople de liquidos une metales y/o grosores distintos y el
 * Adaptador universal une grosores distintos del mismo metal. El caudal
 * efectivo queda limitado por el tramo mas lento (cuello de botella de metal,
 * grosor, oxidacion/intervalo). Las flechas dirigen el flujo (salir
 * OUT de una tuberia y entrar IN en la siguiente); un puerto instalado en la
 * cara que toca un tanque con {@code IFluidHandler} lo convierte en fuente
 * (flecha IN / modo pull) o destino (flecha OUT / modo push). Sin puerto no
 * hay conexion con tanques.
 *
 * <p>Canales: cada bloque tiene canales independientes segun su grosor
 * (1, 2, 4, 6 o 9 para 1x, 2x, 4x, 8x y 16x) y cada canal guarda un solo
 * fluido. Cada fluido tiene su propio presupuesto por ciclo, de modo que agua y
 * lava (o cualquier otro par de fluidos) avanzan a la vez por la misma linea
 * sin compartir ni mezclar canales. En una red con Adaptador, el caudal y el
 * numero efectivo de canales transferibles quedan limitados al minimo de los
 * grosores conectados (el tramo mas estrecho). Los filtros de fluido de
 * extraccion e insercion deciden que fluidos entran o salen por cada puerto.
 */
public final class LiquidNetwork {
    public static final int MAX_NETWORK_PIPES = 4096;
    private static final int CACHE_TTL = LinePipes.TRANSFER_INTERVAL;

    private static final Map<Node, Component> CACHE = new ConcurrentHashMap<>();
    private static final Queue<PendingChunk> PENDING_CHUNKS = new ConcurrentLinkedQueue<>();
    private static final Comparator<Node> NODE_ORDER = Comparator
        .comparing((Node node) -> node.level().dimension().location().toString())
        .thenComparing(Node::pos);

    private record PendingChunk(ServerLevel level, ChunkPos pos) {
    }

    private LiquidNetwork() {
    }

    record Node(ServerLevel level, BlockPos pos) {
        Node {
            pos = pos.immutable();
        }
    }

    private record AdapterExit(BlockPos pipe, Direction face) {
    }

    /** Un tanque o contenedor conectado a una cara con puerto. */
    static final class Port {
        final Node node;
        final ServerLevel level;
        final BlockPos pipe;
        final Direction face;
        final BlockPos inventoryPos;
        final Node inventoryKey;
        final IFluidHandler handler;
        final PortMode mode;
        @Nullable
        final PortRole mark;
        final int priority;
        final int order;
        final int distance;
        final LiquidPipeBlockEntity owner;
        final FlowArrow arrow;
        final PipeTier portTier;
        final int index;

        Port(Node pipeNode, Direction face, BlockPos inventoryPos, Node inventoryKey,
             IFluidHandler handler, PortMode mode, @Nullable PortRole mark, int priority,
             int order, int distance, LiquidPipeBlockEntity owner, FlowArrow arrow,
             PipeTier portTier, int index) {
            this.node = pipeNode;
            this.level = pipeNode.level();
            this.pipe = pipeNode.pos();
            this.face = face;
            this.inventoryPos = inventoryPos;
            this.inventoryKey = inventoryKey;
            this.handler = handler;
            this.mode = mode;
            this.mark = mark;
            this.priority = priority;
            this.order = order;
            this.distance = distance;
            this.owner = owner;
            this.arrow = arrow;
            this.portTier = portTier;
            this.index = index;
        }

        boolean canSource() {
            return arrow == FlowArrow.IN && mode.canPull();
        }

        boolean canSink() {
            return arrow == FlowArrow.OUT && mode.canPush();
        }

        double fillRatio() {
            long used = 0;
            long total = 0;
            for (int tank = 0; tank < handler.getTanks(); tank++) {
                int capacity = Math.max(0, handler.getTankCapacity(tank));
                total += capacity;
                FluidStack fluid = handler.getFluidInTank(tank);
                if (fluid != null && !fluid.isEmpty()) {
                    used += Math.min(fluid.getAmount(), capacity);
                }
            }
            return total <= 0 ? 0.0 : (double) used / (double) total;
        }
    }

    private static final class Component {
        final Node controller;
        final Node dispatcher;
        final List<Node> pipes;
        final boolean tooLarge;
        final long builtTick;
        final PipeTier tier;
        final PipeTier traversalTier;
        final PipeThickness thickness;
        final boolean coupled;
        final double intervalTicks;
        final double effectivePerSecond;
        final int effectiveFluidPerCycle;
        /** True si la red mezcla metales (conexion directa H8-F8 o acople). */
        final boolean mixed;

        Component(Node controller, Node dispatcher, List<Node> pipes, boolean tooLarge,
                  long builtTick, PipeTier tier, PipeThickness thickness) {
            this(controller, dispatcher, pipes, tooLarge, builtTick, tier, tier, thickness, false,
                (tier == null ? PipeTier.COPPER : tier).naturalIntervalTicks(),
                (tier == null ? PipeTier.COPPER : tier).fluidPerSecondAtThickness(
                    thickness == null ? 1 : thickness.multiplier()),
                (tier == null ? PipeTier.COPPER : tier).fluidPerCycleAtThickness(
                    thickness == null ? 1 : thickness.multiplier()), false);
        }

        Component(Node controller, Node dispatcher, List<Node> pipes, boolean tooLarge,
                  long builtTick, PipeTier tier, PipeTier traversalTier, PipeThickness thickness,
                  boolean coupled, double intervalTicks, double effectivePerSecond,
                  int effectiveFluidPerCycle, boolean mixed) {
            this.controller = controller;
            this.dispatcher = dispatcher;
            this.pipes = pipes;
            this.tooLarge = tooLarge;
            this.builtTick = builtTick;
            this.tier = tier == null ? PipeTier.COPPER : tier;
            this.traversalTier = traversalTier == null ? this.tier : traversalTier;
            this.thickness = thickness == null ? PipeThickness.NORMAL : thickness;
            this.coupled = coupled;
            this.intervalTicks = Math.max(1.0D, intervalTicks);
            this.effectivePerSecond = effectivePerSecond;
            this.effectiveFluidPerCycle = Math.max(1, effectiveFluidPerCycle);
            this.mixed = mixed;
        }

        double naturalIntervalTicks() {
            return intervalTicks;
        }
    }
    // --- Ciclo natural y forzado ---------------------------------------------

    /**
     * Pulso manual (/linepipes run): delega en el flujo local de secciones.
     * Se conserva este punto de entrada para comandos y pruebas existentes.
     */
    public static int force(ServerLevel level, BlockPos origin) {
        return LiquidTransit.force(level, origin);
    }

    /** Contexto de solo lectura para que LiquidTransit.force recorra la red. */
    record ForceContext(List<Node> pipes, int networkLimit, int thicknessMult, int maxChannels,
                        double intervalTicks, boolean coupledOrMixed,
                        @Nullable LiquidPipeBlockEntity dispatcher) {
    }

    @Nullable
    static ForceContext forceContext(ServerLevel level, BlockPos origin) {
        Component component = componentAt(new Node(level, origin));
        if (component.tooLarge || component.pipes.isEmpty()) {
            return null;
        }
        List<Node> pipes = loadedPipes(component.pipes);
        if (pipes.isEmpty()) {
            return null;
        }
        LiquidPipeBlockEntity dispatcher = component.dispatcher.level().isLoaded(
            component.dispatcher.pos())
            && component.dispatcher.level().getBlockEntity(component.dispatcher.pos())
                instanceof LiquidPipeBlockEntity be ? be : null;
        return new ForceContext(List.copyOf(pipes), component.effectiveFluidPerCycle,
            component.thickness.multiplier(), component.thickness.liquidChannels(),
            component.naturalIntervalTicks(), component.coupled || component.mixed, dispatcher);
    }

    // --- Grafo de la red -----------------------------------------------------

    private static void collectAdapterExits(ServerLevel level, BlockPos adapterPos, PipeTier tier,
                                            Set<BlockPos> visitedAdapters, List<AdapterExit> exits) {
        if (!level.isLoaded(adapterPos) || !visitedAdapters.add(adapterPos)) {
            return;
        }
        BlockState state = level.getBlockState(adapterPos);
        if (!(state.getBlock() instanceof AdapterBlock)) {
            return;
        }
        for (Direction direction : Direction.values()) {
            if (!state.getValue(AdapterBlock.CONNECTIONS.get(direction))) {
                continue;
            }
            BlockPos next = adapterPos.relative(direction);
            if (!level.isLoaded(next)) {
                continue;
            }
            BlockState nextState = level.getBlockState(next);
            Block nextBlock = nextState.getBlock();
            if (nextBlock instanceof AdapterBlock) {
                collectAdapterExits(level, next, tier, visitedAdapters, exits);
            } else if (nextBlock instanceof LiquidPipeBlock pipe && pipe.tier() == tier) {
                Direction pipeFace = direction.getOpposite();
                if (nextState.getValue(LiquidPipeBlock.ARMS.get(pipeFace)).connected()) {
                    exits.add(new AdapterExit(next, pipeFace));
                }
            }
        }
    }

    private static List<AdapterExit> adapterExits(ServerLevel level, BlockPos adapterPos, PipeTier tier) {
        List<AdapterExit> exits = new ArrayList<>();
        collectAdapterExits(level, adapterPos, tier, new HashSet<>(), exits);
        return exits;
    }

    private static void addNode(List<Node> list, Node node) {
        if (!list.contains(node)) {
            list.add(node);
        }
    }

    /**
     * H8-F8: mismo grosor/canales conectan directo entre cualquier metal; el
     * acople de liquidos cubre metales y/o grosores distintos.
     */
    private static boolean liquidEdgeAllowed(Node pipeNode, BlockState state, LiquidPipeBlock pipeBlock,
                                             Direction direction, BlockState nextState,
                                             LiquidPipeBlock other) {
        if (PipeCouplings.liquidCoupled(pipeNode.level(), pipeNode.pos(), direction)) {
            return true;
        }
        return other.thickness() == pipeBlock.thickness();
    }

    private static List<Node> undirectedNeighbors(Node pipeNode, BlockState state, PipeTier tier) {
        List<Node> result = new ArrayList<>();
        if (!(state.getBlock() instanceof LiquidPipeBlock pipeBlock)) {
            return result;
        }
        ServerLevel level = pipeNode.level();
        BlockPos pipePos = pipeNode.pos();
        for (Direction direction : Direction.values()) {
            if (!state.getValue(LiquidPipeBlock.ARMS.get(direction)).connected()) {
                continue;
            }
            BlockPos next = pipePos.relative(direction);
            if (!level.isLoaded(next)) {
                continue;
            }
            BlockState nextState = level.getBlockState(next);
            Block nextBlock = nextState.getBlock();
            if (nextBlock instanceof LiquidPipeBlock other) {
                if (!liquidEdgeAllowed(pipeNode, state, pipeBlock, direction, nextState, other)) {
                    continue;
                }
                if (nextState.getValue(LiquidPipeBlock.ARMS.get(direction.getOpposite())).connected()) {
                    addNode(result, new Node(level, next));
                }
            } else if (nextBlock instanceof AdapterBlock) {
                for (AdapterExit exit : adapterExits(level, next, pipeBlock.tier())) {
                    if (!exit.pipe().equals(pipePos)) {
                        addNode(result, new Node(level, exit.pipe()));
                    }
                }
            }
        }
        return result;
    }
    private static Map<Node, Integer> directedDistances(Node start, Map<Node, List<Node>> edges) {
        Map<Node, Integer> distances = new HashMap<>();
        ArrayDeque<Node> queue = new ArrayDeque<>();
        distances.put(start, 0);
        queue.add(start);
        while (!queue.isEmpty()) {
            Node current = queue.poll();
            int nextDistance = distances.get(current) + 1;
            for (Node next : edges.getOrDefault(current, List.of())) {
                if (!distances.containsKey(next)) {
                    distances.put(next, nextDistance);
                    queue.add(next);
                }
            }
        }
        return distances;
    }

    private static Map<Node, Integer> distances(Node start, List<Node> pipes, Component component) {
        Set<Node> allowed = new HashSet<>(pipes);
        Map<Node, Integer> distances = new HashMap<>();
        if (!start.level().isLoaded(start.pos())) {
            return distances;
        }
        ArrayDeque<Node> queue = new ArrayDeque<>();
        queue.add(start);
        distances.put(start, 0);
        while (!queue.isEmpty()) {
            Node current = queue.poll();
            int nextDistance = distances.get(current) + 1;
            ServerLevel level = current.level();
            if (!level.isLoaded(current.pos())) {
                continue;
            }
            BlockState state = level.getBlockState(current.pos());
            if (!(state.getBlock() instanceof LiquidPipeBlock pipeBlock)) {
                continue;
            }
            for (Node next : undirectedNeighbors(current, state, pipeBlock.tier())) {
                if (!allowed.contains(next) || distances.containsKey(next)
                    || !next.level().isLoaded(next.pos())) {
                    continue;
                }
                BlockState nextState = next.level().getBlockState(next.pos());
                if (!(nextState.getBlock() instanceof LiquidPipeBlock)) {
                    continue;
                }
                distances.put(next, nextDistance);
                queue.add(next);
            }
        }
        return distances;
    }
    private static List<Port> collectPorts(List<Node> pipes, Map<Node, Integer> distances) {
        List<Port> ports = new ArrayList<>();
        for (Node node : pipes) {
            ServerLevel level = node.level();
            BlockPos pipePos = node.pos();
            if (!level.isLoaded(pipePos)) {
                continue;
            }
            BlockState state = level.getBlockState(pipePos);
            if (!(state.getBlock() instanceof LiquidPipeBlock)) {
                continue;
            }
            if (!(level.getBlockEntity(pipePos) instanceof LiquidPipeBlockEntity owner)) {
                continue;
            }
            PortMarks marks = PortMarks.get(level);
            for (Direction direction : Direction.values()) {
                if (!owner.hasPort(direction)) {
                    continue;
                }
                if (!state.getValue(LiquidPipeBlock.ARMS.get(direction)).connected()) {
                    continue;
                }
                BlockPos neighbourPos = pipePos.relative(direction);
                if (!level.isLoaded(neighbourPos)) {
                    continue;
                }
                BlockState neighbourState = level.getBlockState(neighbourPos);
                if (neighbourState.getBlock() instanceof LiquidPipeBlock) {
                    continue;
                }
                BlockEntity neighbour = level.getBlockEntity(neighbourPos);
                if (neighbour == null) {
                    continue;
                }
                IFluidHandler handler = neighbour
                    .getCapability(ForgeCapabilities.FLUID_HANDLER, direction.getOpposite())
                    .orElse(null);
                if (handler == null) {
                    continue;
                }
                if (owner.mode(direction) == PortMode.OFF) {
                    continue;
                }
                PortRole mark = marks.roleAt(neighbourPos);
                PortMode effective = mark == null ? owner.arrowMode(direction) : mark.asMode();
                FlowArrow arrow = state.getValue(LiquidPipeBlock.ARMS.get(direction)).arrow();
                ports.add(new Port(node, direction, neighbourPos, new Node(level, neighbourPos),
                    handler, effective, mark, owner.priority(direction), owner.order(direction),
                    distances.getOrDefault(node, 0), owner, arrow,
                    owner.portTier(direction), ports.size()));
            }
        }
        return ports;
    }

    // --- Componentes y cache -------------------------------------------------

    private static Component collectComponent(Node start) {
        ServerLevel startLevel = start.level();
        long now = startLevel.getGameTime();
        if (!startLevel.isLoaded(start.pos())) {
            return new Component(start, start, List.of(), false, now,
                PipeTier.COPPER, PipeThickness.NORMAL);
        }
        PipeTier startTier = PipeTier.COPPER;
        BlockState startState = startLevel.getBlockState(start.pos());
        if (startState.getBlock() instanceof LiquidPipeBlock startPipe) {
            startTier = startPipe.tier();
        }
        PipeThickness bottleneck = null;
        List<Node> pipes = new ArrayList<>();
        Set<Node> seen = new HashSet<>();
        Set<PipeTier> distinctTiers = new HashSet<>();
        ArrayDeque<Node> queue = new ArrayDeque<>();
        queue.add(start);
        seen.add(start);
        boolean tooLarge = false;
        boolean coupled = false;
        double maxInterval = 0.0D;
        double minRate = Double.MAX_VALUE;
        double slowestRate = Double.MAX_VALUE;
        PipeTier slowestTier = null;
        boolean anyNode = false;
        while (!queue.isEmpty()) {
            Node current = queue.poll();
            ServerLevel level = current.level();
            BlockPos pos = current.pos();
            if (!level.isLoaded(pos)) {
                continue;
            }
            BlockState state = level.getBlockState(pos);
            if (!(state.getBlock() instanceof LiquidPipeBlock pipeBlock)) {
                continue;
            }
            if (pipes.size() >= MAX_NETWORK_PIPES) {
                tooLarge = true;
                break;
            }
            pipes.add(current);
            anyNode = true;
            PipeTier nodeTier = pipeBlock.tier();
            PipeThickness nodeThickness = pipeBlock.thickness();
            distinctTiers.add(nodeTier);
            if (bottleneck == null || nodeThickness.multiplier() < bottleneck.multiplier()) {
                bottleneck = nodeThickness;
            }
            double nodeInterval = PipeCouplings.liquidNaturalIntervalExact(state, nodeTier);
            maxInterval = Math.max(maxInterval, nodeInterval);
            double nodeRate = PipeCouplings.liquidPipePerSecond(state, nodeTier, nodeThickness);
            minRate = Math.min(minRate, nodeRate);
            if (nodeRate < slowestRate - 1e-9
                || (Math.abs(nodeRate - slowestRate) <= 1e-9 && slowestTier != null
                    && nodeTier.ordinal() < slowestTier.ordinal())) {
                slowestRate = nodeRate;
                slowestTier = nodeTier;
            }
            for (Direction direction : Direction.values()) {
                if (state.getValue(LiquidPipeBlock.ARMS.get(direction)).connected()
                    && PipeCouplings.liquidCoupled(level, pos, direction)) {
                    coupled = true;
                    break;
                }
            }
            for (Node next : undirectedNeighbors(current, state, nodeTier)) {
                if (!seen.add(next)) {
                    continue;
                }
                if (next.level().isLoaded(next.pos())) {
                    queue.add(next);
                }
            }
        }
        if (bottleneck == null) {
            bottleneck = PipeThickness.NORMAL;
        }
        if (!anyNode) {
            minRate = PipeTier.COPPER.fluidPerSecondAtThickness(1);
            maxInterval = LinePipes.TRANSFER_INTERVAL;
        }
        if (maxInterval <= 0.0D) {
            maxInterval = LinePipes.TRANSFER_INTERVAL;
        }
        int effectivePerCycle = (int) Math.max(1L, Math.round(minRate * maxInterval / 20.0));
        PipeTier displayTier = slowestTier == null ? startTier : slowestTier;
        boolean mixed = distinctTiers.size() > 1;
        Node controller = pipes.isEmpty() ? start : Collections.min(pipes, NODE_ORDER);
        Node dispatcher = null;
        for (Node pipe : pipes) {
            if (!canTick(pipe.level(), pipe.pos())) {
                continue;
            }
            if (dispatcher == null || NODE_ORDER.compare(pipe, dispatcher) < 0) {
                dispatcher = pipe;
            }
        }
        if (dispatcher == null) {
            dispatcher = controller;
        }
        return new Component(controller, dispatcher, List.copyOf(pipes), tooLarge, now,
            displayTier, startTier, bottleneck, coupled, maxInterval, minRate, effectivePerCycle,
            mixed);
    }

    private static boolean canTick(ServerLevel level, BlockPos pos) {
        return level.shouldTickBlocksAt(ChunkPos.asLong(pos.getX() >> 4, pos.getZ() >> 4));
    }

    private static Component componentAt(Node start) {
        if (!start.level().isLoaded(start.pos())) {
            return new Component(start, start, List.of(), false, start.level().getGameTime(),
                PipeTier.COPPER, PipeThickness.NORMAL);
        }
        long now = start.level().getGameTime();
        Component cached = CACHE.get(start);
        if (cached != null) {
            boolean fresh = now >= cached.builtTick && now - cached.builtTick < CACHE_TTL;
            boolean runnable = cached.tooLarge
                || (cached.controller.level().isLoaded(cached.controller.pos())
                    && cached.dispatcher.level().isLoaded(cached.dispatcher.pos())
                    && (!canTick(start.level(), start.pos())
                        || canTick(cached.dispatcher.level(), cached.dispatcher.pos())));
            if (fresh && runnable) {
                return cached;
            }
            forget(cached);
        }
        Component built = collectComponent(start);
        for (Node node : built.pipes) {
            CACHE.put(node, built);
        }
        return built;
    }

    private static List<Node> loadedPipes(List<Node> pipes) {
        List<Node> loaded = new ArrayList<>(pipes.size());
        for (Node node : pipes) {
            if (node.level().isLoaded(node.pos())) {
                loaded.add(node);
            }
        }
        return loaded;
    }

    private static void forget(Component component) {
        for (Node node : component.pipes) {
            CACHE.remove(node, component);
        }
    }

    public static void invalidate(@Nullable LevelAccessor level) {
        CACHE.clear();
    }

    public static void onChunkLoad(ChunkEvent.Load event) {
        if (!(event.getLevel() instanceof ServerLevel server)) {
            return;
        }
        invalidate(server);
        PENDING_CHUNKS.add(new PendingChunk(server, event.getChunk().getPos()));
    }

    public static void onChunkUnload(ChunkEvent.Unload event) {
        invalidate(event.getLevel());
    }

    public static void onLevelUnload(LevelEvent.Unload event) {
        invalidate(event.getLevel());
        if (event.getLevel() instanceof ServerLevel server) {
            PENDING_CHUNKS.removeIf(pending -> pending.level() == server);
        }
    }

    public static void onServerTick(TickEvent.ServerTickEvent event) {
        if (event.phase != TickEvent.Phase.END) {
            return;
        }
        PendingChunk pending;
        while ((pending = PENDING_CHUNKS.poll()) != null) {
            refreshConnectionsInChunk(pending.level(), pending.pos());
        }
    }

    private static void refreshConnectionsInChunk(ServerLevel level, ChunkPos chunkPos) {
        LevelChunk chunk = level.getChunkSource().getChunkNow(chunkPos.x, chunkPos.z);
        if (chunk == null) {
            return;
        }
        for (BlockPos pipePos : new ArrayList<>(chunk.getBlockEntities().keySet())) {
            if (!level.isLoaded(pipePos)
                || !(level.getBlockEntity(pipePos) instanceof LiquidPipeBlockEntity)) {
                continue;
            }
            LiquidPipeBlock.refreshConnectionsAround(level, pipePos);
        }
        invalidate(level);
    }

    // --- Diagnostico ---------------------------------------------------------

    private static int usedChannels(LiquidPipeBlockEntity owner) {
        int used = 0;
        for (int i = 0; i < owner.channelCount(); i++) {
            if (!owner.channel(i).isEmpty()) {
                used++;
            }
        }
        return used;
    }

    private static String channelSummary(LiquidPipeBlockEntity owner) {
        StringBuilder out = new StringBuilder();
        int capacity = owner.channelCapacity();
        for (int i = 0; i < owner.channelCount(); i++) {
            if (i > 0) {
                out.append("; ");
            }
            FluidStack channel = owner.channel(i);
            out.append("Canal ").append(i + 1).append(": ");
            if (channel.isEmpty()) {
                out.append("vacio (0/").append(capacity).append(" mB)");
            } else {
                out.append(FluidFilter.fluidId(channel)).append(' ')
                    .append(channel.getAmount()).append('/').append(capacity).append(" mB");
            }
        }
        return out.toString();
    }

    /** Resumen corto para el clic con mano vacia sobre una tuberia de liquidos. */
    public static List<String> describeStatus(Level level, BlockPos pos,
                                              LiquidPipeBlockEntity pipe) {
        List<String> lines = new ArrayList<>();
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof LiquidPipeBlock block)) {
            lines.add("No hay tuberia de liquidos en " + pos.toShortString());
            return lines;
        }
        int portCount = 0;
        for (Direction direction : Direction.values()) {
            if (pipe.hasPort(direction)) {
                portCount++;
            }
        }
        int used = usedChannels(pipe);
        int max = pipe.channelCount();
        int dormant = pipe.dormantChannelCount();
        lines.add("Tuberia de liquidos: metal " + block.tier().id() + ", grosor "
            + block.thickness().id() + ", " + max + " canales (Tier "
            + block.thickness().tierNumber() + "), buffer " + pipe.channelCapacity()
            + " mB/canal, puertos " + portCount
            + " · Canales en uso: " + used + "/" + max
            + (dormant > 0 ? " · dormidos " + dormant : ""));
        lines.add(channelSummary(pipe));
        return lines;
    }

    /** Resumen ligero de la red de liquidos para Jade (H8-F8). */
    public record NetworkSnapshot(PipeTier tier, PipeThickness thickness, int perCycle,
                                  double perSecond, boolean mixed, int pipes) {
    }

    public static NetworkSnapshot snapshot(ServerLevel level, BlockPos origin) {
        Component component = componentAt(new Node(level, origin));
        return new NetworkSnapshot(component.tier, component.thickness,
            component.effectiveFluidPerCycle, component.effectivePerSecond, component.mixed,
            component.pipes.size());
    }

    /** Volcado legible para /linepipes info sobre una tuberia de liquidos. */
    public static List<String> describe(ServerLevel level, BlockPos origin) {
        Component component = componentAt(new Node(level, origin));
        List<Node> pipes = component.pipes;
        List<String> lines = new ArrayList<>();
        if (pipes.isEmpty()) {
            lines.add("No hay tuberias de liquidos en " + origin.toShortString());
            return lines;
        }
        Node controllerNode = component.controller;
        PipeTier networkTier = component.tier;
        PipeThickness thickness = component.thickness;
        int multiplier = thickness.multiplier();
        int perCycle = component.effectiveFluidPerCycle;
        int perSecond = (int) Math.round(component.effectivePerSecond);
        Map<Node, Integer> distances = distances(controllerNode, pipes, component);
        List<Port> ports = collectPorts(pipes, distances);
        String mixedNote = component.mixed
            ? " · red mixta (cuello de botella " + networkTier.id() + " " + thickness.id() + ")" : "";
        BlockState originState = level.getBlockState(origin);
        String degradeNote = "";
        if (networkTier == PipeTier.GOLD && originState.hasProperty(LiquidPipeBlock.GOLD_WEAR)) {
            GoldWear wear = originState.getValue(LiquidPipeBlock.GOLD_WEAR);
            if (wear != GoldWear.POLISHED) {
                String cycle = String.format(java.util.Locale.ROOT, "%.2f", wear.cycleTicks())
                    .replaceAll("0+$", "").replaceAll("\\.$", "");
                degradeNote = " · desgaste " + wear.id() + ", ciclo " + cycle
                    + " ticks, " + perSecond + " mB/s efectivos por canal";
            }
        }
        lines.add("Red de liquidos de " + pipes.size() + " tubos, controlador en "
            + controllerNode.pos().toShortString() + " (tier " + networkTier.id() + ", "
            + perCycle + " mB/ciclo por canal, " + perSecond + " mB/s efectivos por canal) · grosor "
            + thickness.id() + " · canales " + thickness.liquidChannels()
            + " · buffer " + networkTier.fluidBufferAtThickness(multiplier) + " mB/canal"
            + mixedNote + degradeNote);
        lines.add("Puertos de liquido: " + ports.size());
        if (component.tooLarge) {
            lines.add("Red demasiado grande (mas de " + MAX_NETWORK_PIPES
                + " tubos cargados): no se despacha.");
        }
        for (Port port : ports) {
            String role = port.canSource() ? "fuente" : port.canSink() ? "destino" : "bloqueada";
            lines.add("  " + port.inventoryPos.toShortString() + " cara " + port.face.getName()
                + " modo " + port.mode.id()
                + (port.mark == null ? "" : " marca " + port.mark.id())
                + " flecha " + port.arrow.getSerializedName() + " (" + role + ")"
                + " prio " + port.priority + " orden " + port.order
                + " dist " + port.distance
                + String.format(" lleno %.0f%%", port.fillRatio() * 100.0)
                + " filtroFluidoExtraer[" + port.owner.extractFilter(port.face).summary() + "]"
                + " filtroFluidoMeter[" + port.owner.insertFilter(port.face).summary() + "]"
                + " puerto " + port.portTier.id());
        }
        for (Node pipeNode : pipes) {
            if (!pipeNode.level().isLoaded(pipeNode.pos())) {
                continue;
            }
            if (pipeNode.level().getBlockEntity(pipeNode.pos()) instanceof LiquidPipeBlockEntity couponOwner) {
                BlockState couponState = pipeNode.level().getBlockState(pipeNode.pos());
                for (Direction face : Direction.values()) {
                    int ct = couponOwner.couplingTier(face);
                    if (ct <= 0) {
                        continue;
                    }
                    BlockPos otherPos = pipeNode.pos().relative(face);
                    BlockState otherState = pipeNode.level().getBlockState(otherPos);
                    if (couponState.getBlock() instanceof LiquidPipeBlock aPipe
                        && otherState.getBlock() instanceof LiquidPipeBlock bPipe) {
                        int open = Math.min(aPipe.thickness().liquidChannels(),
                            bPipe.thickness().liquidChannels());
                        int total = Math.max(aPipe.thickness().liquidChannels(),
                            bPipe.thickness().liquidChannels());
                        lines.add("  Acople liquido T" + ct + " en " + pipeNode.pos().toShortString()
                            + " cara " + face.getName() + ": " + aPipe.tier().id() + " "
                            + aPipe.thickness().id() + " <-> " + bPipe.tier().id() + " "
                            + bPipe.thickness().id() + " · canales abiertos " + open + "/" + total);
                    }
                }
            }
            if (pipeNode.level().getBlockEntity(pipeNode.pos()) instanceof LiquidPipeBlockEntity pipe) {
                int used = usedChannels(pipe);
                int max = pipe.channelCount();
                int dormant = pipe.dormantChannelCount();
                lines.add("  " + pipeNode.pos().toShortString() + ": Canales en uso: "
                    + used + "/" + max + " · " + channelSummary(pipe)
                    + (dormant > 0 ? " · dormidos " + dormant + " (conservados en NBT)" : ""));
            }
        }
        return lines;
    }

    /** Nombre legible de un fluido para mensajes y diagnosticos. */
    public static String fluidLabel(Fluid fluid) {
        if (fluid == null) {
            return "desconocido";
        }
        String id = FluidFilter.fluidId(fluid);
        String name = new FluidStack(fluid, 1).getDisplayName().getString();
        return (id.isEmpty() ? "unknown" : id) + " (" + name + ")";
    }
}
