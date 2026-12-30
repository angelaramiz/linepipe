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
        final int intervalTicks;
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
                  boolean coupled, int intervalTicks, double effectivePerSecond,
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
            this.intervalTicks = Math.max(1, intervalTicks);
            this.effectivePerSecond = effectivePerSecond;
            this.effectiveFluidPerCycle = Math.max(1, effectiveFluidPerCycle);
            this.mixed = mixed;
        }

        int naturalIntervalTicks() {
            return intervalTicks;
        }
    }

    /** Presupuesto por fluido: red y cada puerto tienen su propio tope por ciclo. */
    private static final class FluidBudget {
        final int networkLimit;
        final int[] portLimit;
        final int maxFluids;
        final Set<Fluid> admittedFluids;
        final Map<Fluid, Integer> networkLeft = new HashMap<>();
        final List<Map<Fluid, Integer>> sourceLeft = new ArrayList<>();
        final List<Map<Fluid, Integer>> sinkLeft = new ArrayList<>();

        FluidBudget(int networkLimit, int[] portLimit, int portCount,
                    int maxFluids, Set<Fluid> admittedFluids) {
            this.networkLimit = networkLimit;
            this.portLimit = portLimit;
            this.maxFluids = Math.max(1, maxFluids);
            this.admittedFluids = admittedFluids;
            for (int i = 0; i < portCount; i++) {
                sourceLeft.add(new HashMap<>());
                sinkLeft.add(new HashMap<>());
            }
        }

        /** True si este fluido puede circular en el ciclo (tope de canales efectivos). */
        boolean admits(Fluid fluid) {
            if (admittedFluids.contains(fluid)) {
                return true;
            }
            if (admittedFluids.size() >= maxFluids) {
                return false;
            }
            admittedFluids.add(fluid);
            return true;
        }

        int networkRemaining(Fluid fluid) {
            return networkLeft.computeIfAbsent(fluid, key -> networkLimit);
        }

        int sourceRemaining(int index, Fluid fluid) {
            return sourceLeft.get(index).computeIfAbsent(fluid, key -> portLimit[index]);
        }

        int sinkRemaining(int index, Fluid fluid) {
            return sinkLeft.get(index).computeIfAbsent(fluid, key -> portLimit[index]);
        }

        void consumeSource(int index, Fluid fluid, int amount) {
            sourceLeft.get(index).merge(fluid, -amount, Integer::sum);
        }

        void consumeNetwork(Fluid fluid, int amount) {
            networkLeft.merge(fluid, -amount, Integer::sum);
        }

        void consumeSink(int index, Fluid fluid, int amount) {
            sinkLeft.get(index).merge(fluid, -amount, Integer::sum);
        }
    }

    // --- Ciclo natural y forzado ---------------------------------------------

    static void serve(ServerLevel level, BlockPos start, LiquidPipeBlockEntity self) {
        if (!level.isLoaded(start)) {
            return;
        }
        Node startNode = new Node(level, start);
        Component component = componentAt(startNode);
        if (component.tooLarge || component.pipes.isEmpty()) {
            return;
        }
        if (!component.dispatcher.equals(startNode)) {
            return;
        }
        long now = level.getGameTime();
        long last = self.lastNaturalDispatchTick();
        int interval = component.naturalIntervalTicks();
        if (last != Long.MIN_VALUE && now - last < interval) {
            return;
        }
        self.setLastNaturalDispatchTick(now);
        List<Node> pipes = loadedPipes(component.pipes);
        if (pipes.isEmpty()) {
            return;
        }
        runCycle(component, pipes, self, false);
    }

    /** Fuerza un ciclo completo y entrega en el acto lo recien bombeado. */
    public static int force(ServerLevel level, BlockPos origin) {
        if (!level.isLoaded(origin)) {
            return 0;
        }
        Node originNode = new Node(level, origin);
        Component component = componentAt(originNode);
        if (component.tooLarge || component.pipes.isEmpty()) {
            return 0;
        }
        Node runner = component.dispatcher;
        if (!runner.level().isLoaded(runner.pos())
            || !(runner.level().getBlockEntity(runner.pos()) instanceof LiquidPipeBlockEntity be)) {
            return 0;
        }
        List<Node> pipes = loadedPipes(component.pipes);
        if (pipes.isEmpty()) {
            return 0;
        }
        if (component.coupled || component.mixed) {
            // Un ciclo manual en una red acoplada/mixta no debe disparar justo despues
            // un ciclo natural pendiente y duplicar el caudal medido.
            be.setLastNaturalDispatchTick(level.getGameTime());
        }
        return runCycle(component, pipes, be, true);
    }

    /**
     * Un ciclo: primero vacia los canales de las tuberias hacia destinos
     * validos; luego bombea de las fuentes a los canales de su tuberia. En
     * modo forzado hace un vaciado extra con presupuesto nuevo para entregar
     * en el mismo comando; en modo natural el lote bombeado queda en los
     * canales hasta el siguiente ciclo (asi Jade muestra los fluidos cargados).
     */
    private static int runCycle(Component component, List<Node> pipes, LiquidPipeBlockEntity be,
                                boolean deliverNew) {
        be.setLastMoved(0);
        int multiplier = component.thickness.multiplier();
        int networkLimit = component.effectiveFluidPerCycle;
        Map<Node, Integer> distances = distances(component.controller, pipes, component);
        List<Port> ports = collectPorts(pipes, distances);
        if (ports.isEmpty()) {
            be.setLastMoved(0);
            return 0;
        }
        int[] portLimit = new int[ports.size()];
        for (Port port : ports) {
            portLimit[port.index] = port.portTier.fluidPerCycleAtThickness(multiplier);
        }
        Map<Node, List<Node>> edges = directedEdges(pipes, component);
        Map<Node, Map<Node, Integer>> distancesByPipe = new HashMap<>();
        int effectiveChannels = component.thickness.liquidChannels();
        Set<Fluid> admittedFluids = new HashSet<>();
        FluidBudget budget = new FluidBudget(networkLimit, portLimit, ports.size(),
            effectiveChannels, admittedFluids);
        int moved = flushAllBuffers(pipes, ports, edges, budget, distancesByPipe, effectiveChannels);
        pumpSources(ports, edges, budget, effectiveChannels);
        if (deliverNew) {
            FluidBudget delivery = new FluidBudget(networkLimit, portLimit, ports.size(),
                effectiveChannels, admittedFluids);
            moved += flushAllBuffers(pipes, ports, edges, delivery, distancesByPipe, effectiveChannels);
        }
        be.setLastMoved(moved);
        return moved;
    }

    private static int flushAllBuffers(List<Node> pipes, List<Port> ports,
                                       Map<Node, List<Node>> edges, FluidBudget budget,
                                       Map<Node, Map<Node, Integer>> distancesByPipe,
                                       int maxChannels) {
        int moved = 0;
        for (Node pipeNode : pipes) {
            if (!pipeNode.level().isLoaded(pipeNode.pos())
                || !(pipeNode.level().getBlockEntity(pipeNode.pos()) instanceof LiquidPipeBlockEntity owner)
                || !owner.hasFluids()) {
                continue;
            }
            Map<Node, Integer> fromPipe = distancesByPipe.computeIfAbsent(
                pipeNode, start -> directedDistances(start, edges));
            moved += flushPipe(owner, ports, fromPipe, budget, maxChannels);
        }
        return moved;
    }

    private static int flushPipe(LiquidPipeBlockEntity owner, List<Port> ports,
                                 Map<Node, Integer> distancesFromPipe, FluidBudget budget,
                                 int maxChannels) {
        int moved = 0;
        boolean progressed = true;
        while (progressed) {
            progressed = false;
            int activeChannels = Math.min(owner.channelCount(), Math.max(1, maxChannels));
            for (int channel = 0; channel < activeChannels; channel++) {
                FluidStack content = owner.channel(channel);
                if (content.isEmpty()) {
                    continue;
                }
                FluidStack probe = new FluidStack(content, 1);
                List<Port> destinations = validDestinations(ports, null, probe,
                    distancesFromPipe, budget);
                if (destinations.isEmpty() || !budget.admits(probe.getFluid())) {
                    continue;
                }
                for (Port destination : destinations) {
                    FluidStack current = owner.channel(channel);
                    if (current.isEmpty() || !current.isFluidEqual(probe)) {
                        break;
                    }
                    int allow = Math.min(current.getAmount(), Math.min(
                        budget.networkRemaining(probe.getFluid()),
                        budget.sinkRemaining(destination.index, probe.getFluid())));
                    if (allow <= 0) {
                        continue;
                    }
                    FluidStack request = new FluidStack(current, allow);
                    int accepted = destination.handler.fill(request.copy(), IFluidHandler.FluidAction.SIMULATE);
                    if (accepted <= 0) {
                        continue;
                    }
                    int amount = Math.min(allow, accepted);
                    FluidStack taken = owner.extractFluid(channel, amount, false);
                    if (taken.isEmpty()) {
                        continue;
                    }
                    int filled = destination.handler.fill(taken.copy(), IFluidHandler.FluidAction.EXECUTE);
                    if (filled < taken.getAmount()) {
                        owner.insertFluid(new FluidStack(taken, taken.getAmount() - filled), false);
                    }
                    if (filled > 0) {
                        budget.consumeNetwork(taken.getFluid(), filled);
                        budget.consumeSink(destination.index, taken.getFluid(), filled);
                        moved += filled;
                        progressed = true;
                    }
                }
            }
        }
        return moved;
    }

    private static int pumpSources(List<Port> ports, Map<Node, List<Node>> edges,
                                   FluidBudget budget, int maxChannels) {
        int pumped = 0;
        for (Port source : ports) {
            if (!source.canSource()) {
                continue;
            }
            Map<Node, Integer> distancesFromSource = null;
            for (Fluid fluid : fluidsInHandler(source.handler)) {
                FluidStack probe = new FluidStack(fluid, 1);
                if (!source.owner.extractFilter(source.face).allows(probe)) {
                    continue;
                }
                if (budget.sourceRemaining(source.index, fluid) <= 0) {
                    continue;
                }
                int room = source.owner.roomForFluid(probe, maxChannels);
                if (room <= 0 || !budget.admits(fluid)) {
                    continue;
                }
                if (distancesFromSource == null) {
                    distancesFromSource = directedDistances(source.node, edges);
                }
                List<Port> destinations = validDestinations(ports, source, probe,
                    distancesFromSource, null);
                if (destinations.isEmpty()) {
                    continue;
                }
                while (budget.sourceRemaining(source.index, fluid) > 0
                    && budget.networkRemaining(fluid) > 0) {
                    room = source.owner.roomForFluid(probe, maxChannels);
                    if (room <= 0) {
                        break;
                    }
                    int allow = Math.min(Math.min(budget.sourceRemaining(source.index, fluid),
                        budget.networkRemaining(fluid)), room);
                    FluidStack simulated = source.handler.drain(
                        new FluidStack(fluid, allow), IFluidHandler.FluidAction.SIMULATE);
                    if (simulated.isEmpty()) {
                        break;
                    }
                    int take = Math.min(allow, simulated.getAmount());
                    if (take <= 0) {
                        break;
                    }
                    FluidStack drained = source.handler.drain(
                        new FluidStack(fluid, take), IFluidHandler.FluidAction.EXECUTE);
                    if (drained.isEmpty()) {
                        break;
                    }
                    int inserted = source.owner.insertFluid(drained.copy(), false, maxChannels);
                    if (inserted < drained.getAmount()) {
                        FluidStack rest = new FluidStack(drained, drained.getAmount() - inserted);
                        source.handler.fill(rest, IFluidHandler.FluidAction.EXECUTE);
                    }
                    if (inserted <= 0) {
                        break;
                    }
                    budget.consumeSource(source.index, fluid, inserted);
                    pumped += inserted;
                    break;
                }
            }
        }
        return pumped;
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

    private static Map<Node, List<Node>> directedEdges(List<Node> pipes, Component component) {
        Set<Node> allowed = new HashSet<>(pipes);
        Map<Node, List<Node>> edges = new HashMap<>();
        for (Node node : pipes) {
            List<Node> next = new ArrayList<>();
            ServerLevel level = node.level();
            BlockPos pipePos = node.pos();
            if (!level.isLoaded(pipePos)) {
                edges.put(node, next);
                continue;
            }
            BlockState state = level.getBlockState(pipePos);
            if (state.getBlock() instanceof LiquidPipeBlock pipeBlock) {
                for (Direction direction : Direction.values()) {
                    if (!state.getValue(LiquidPipeBlock.ARMS.get(direction)).connected()) {
                        continue;
                    }
                    FlowArrow leaving = state.getValue(LiquidPipeBlock.ARMS.get(direction)).arrow();
                    BlockPos neighbourPos = pipePos.relative(direction);
                    if (!level.isLoaded(neighbourPos)) {
                        continue;
                    }
                    BlockState neighbourState = level.getBlockState(neighbourPos);
                    Block neighbourBlock = neighbourState.getBlock();
                    Node neighbourNode = new Node(level, neighbourPos);
                    if (neighbourBlock instanceof LiquidPipeBlock otherPipe) {
                        if (!allowed.contains(neighbourNode)
                            || !liquidEdgeAllowed(node, state, pipeBlock, direction, neighbourState, otherPipe)
                            || !neighbourState.getValue(
                                LiquidPipeBlock.ARMS.get(direction.getOpposite())).connected()) {
                            continue;
                        }
                        FlowArrow entering = neighbourState.getValue(
                            LiquidPipeBlock.ARMS.get(direction.getOpposite())).arrow();
                        if (leaving == FlowArrow.OUT && entering == FlowArrow.IN) {
                            addNode(next, neighbourNode);
                        }
                    } else if (neighbourBlock instanceof AdapterBlock) {
                        if (leaving != FlowArrow.OUT) {
                            continue;
                        }
                        for (AdapterExit exit : adapterExits(level, neighbourPos, pipeBlock.tier())) {
                            Node exitNode = new Node(level, exit.pipe());
                            if (exit.pipe().equals(pipePos) || !allowed.contains(exitNode)) {
                                continue;
                            }
                            BlockState exitState = level.getBlockState(exit.pipe());
                            if (!(exitState.getBlock() instanceof LiquidPipeBlock)) {
                                continue;
                            }
                            FlowArrow entering = exitState.getValue(
                                LiquidPipeBlock.ARMS.get(exit.face())).arrow();
                            if (entering == FlowArrow.IN) {
                                addNode(next, exitNode);
                            }
                        }
                    }
                }
            }
            edges.put(node, next);
        }
        return edges;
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

    // --- Puertos y destinos --------------------------------------------------

    private static List<Fluid> fluidsInHandler(IFluidHandler handler) {
        Set<Fluid> fluids = new LinkedHashSet<>();
        for (int tank = 0; tank < handler.getTanks(); tank++) {
            FluidStack stack = handler.getFluidInTank(tank);
            if (stack != null && !stack.isEmpty() && stack.getAmount() > 0) {
                fluids.add(stack.getFluid());
            }
        }
        return new ArrayList<>(fluids);
    }

    private static long score(Port port, int distance) {
        return (long) port.priority * 1_000_000L
            + (long) ((1.0 - port.fillRatio()) * 10_000.0)
            - (long) port.order * 1_000L
            - (long) distance * 10L;
    }

    private static List<Port> validDestinations(List<Port> ports, @Nullable Port source,
                                                FluidStack fluid,
                                                Map<Node, Integer> distancesFromSource,
                                                @Nullable FluidBudget budget) {
        List<Port> candidates = new ArrayList<>();
        if (fluid == null || fluid.isEmpty()) {
            return candidates;
        }
        Fluid probeFluid = fluid.getFluid();
        for (Port port : ports) {
            if (!port.canSink()) {
                continue;
            }
            if (budget != null && budget.sinkRemaining(port.index, probeFluid) <= 0) {
                continue;
            }
            if (!distancesFromSource.containsKey(port.node)) {
                continue;
            }
            if (source != null && port.inventoryKey.equals(source.inventoryKey)) {
                continue;
            }
            if (!port.owner.insertFilter(port.face).allows(fluid)) {
                continue;
            }
            int accepted = port.handler.fill(new FluidStack(probeFluid, Math.max(1, fluid.getAmount())),
                IFluidHandler.FluidAction.SIMULATE);
            if (accepted <= 0) {
                continue;
            }
            candidates.add(port);
        }
        candidates.sort((left, right) -> Long.compare(
            score(right, distancesFromSource.get(right.node)),
            score(left, distancesFromSource.get(left.node))));
        return candidates;
    }

    private static List<Port> collectPorts(List<Node> pipes, Map<Node, Integer> distances) {
        List<Port> ports = new ArrayList<>();
        Set<IFluidHandler> seenHandlers = Collections.newSetFromMap(new IdentityHashMap<>());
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
                if (!seenHandlers.add(handler)) {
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
        int maxInterval = 0;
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
            int nodeInterval = nodeTier == PipeTier.GOLD ? PipeTier.GOLD_IMPULSE_TICKS
                : LinePipes.TRANSFER_INTERVAL;
            maxInterval = Math.max(maxInterval, nodeInterval);
            double nodeRate = PipeCouplings.liquidPipePerSecond(nodeTier, nodeThickness);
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
        if (maxInterval <= 0) {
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
        lines.add("Red de liquidos de " + pipes.size() + " tubos, controlador en "
            + controllerNode.pos().toShortString() + " (tier " + networkTier.id() + ", "
            + perCycle + " mB/ciclo por canal, " + perSecond + " mB/s efectivos por canal) · grosor "
            + thickness.id() + " · canales " + thickness.liquidChannels()
            + " · buffer " + networkTier.fluidBufferAtThickness(multiplier) + " mB/canal"
            + mixedNote);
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
