package com.connie.linepipes;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicLong;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Containers;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelAccessor;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.ChestBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.ChestType;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.event.level.ChunkEvent;
import net.minecraftforge.event.level.LevelEvent;
import net.minecraftforge.items.IItemHandler;

/**
 * Routing brain of the mod.
 *
 * <p>A network is every pipe connected to another pipe. Each pipe face with
 * an installed connection port next to an inventory is a port. The arrow drawn
 * on each arm fixes the flow:
 * an arrow pointing into the junction (in) is an inlet and an arrow pointing
 * away from it (out) is an outlet. Items only cross between two pipes when
 * both facing arrows continue the same direction, so turning arms with the
 * wrench steers the line. On an active port face the arrow also sets its
 * mode: in extracts from the inventory (pull), out inserts into it (push);
 * a paused face (off) or a port marker can still block that direction.
 *
 * <p>Each item is sent to the best reachable outlet by: priority, existing
 * stock (fills one station before moving to the next), free space, line order
 * and pipe distance measured from the source pipe following the arrows. That
 * is what turns a bundle of pipes into a dispatcher for a multi-purpose line.
 *
 * <p>Only loaded chunks take part: every block or block entity lookup checks
 * {@code level.isLoaded(pos)} first, so a pipe in an unloaded chunk never
 * forces a chunk load and never blocks the loaded part of the network. The
 * effective controller is the lowest-coordinate pipe of the connected
 * component that is loaded right now. Component lookups are cached for one
 * dispatch cycle and invalidated immediately on any relevant change.
 */
public final class LineNetwork {
    /** Safety cap for one connected component; larger networks are not dispatched. */
    public static final int MAX_NETWORK_PIPES = 4096;
    /** Version global de topologia: cambia con cada invalidacion de red. */
    private static final AtomicLong TOPOLOGY_EPOCH = new AtomicLong();
    /** Ticks a cached component stays valid without an explicit invalidation. */
    private static final int CACHE_TTL = LinePipes.TRANSFER_INTERVAL;

    /**
     * Cache por nodo de la componente cargada (incluye redes mixtas directas
     * H8-F8, acopladas y enlaces inalambricos entre dimensiones). Una entrada
     * por nodo, sin duplicar despachos.
     */
    private static final Map<Node, Component> COUPLED_CACHE = new ConcurrentHashMap<>();
    private static final Queue<PendingChunk> PENDING_CHUNKS = new ConcurrentLinkedQueue<>();
    private static final Comparator<Node> NODE_ORDER = Comparator
        .comparing((Node node) -> node.level().dimension().location().toString())
        .thenComparing(Node::pos);

    /** Chunk whose pipe connections must be refreshed on the next server tick. */
    private record PendingChunk(ServerLevel level, ChunkPos pos) {
    }

    private LineNetwork() {
    }

    /** Nodo de red: una posicion dentro de su dimension (un nivel del servidor). */
    record Node(ServerLevel level, BlockPos pos) {
        Node {
            pos = pos.immutable();
        }
    }

    /** One inventory connected to one pipe face. */
    static final class Port {
        final Node node;
        final ServerLevel level;
        final BlockPos pipe;
        final Direction face;
        final BlockPos inventoryPos;
        /**
         * Canonical position (dimension + block) of the inventory: both halves
         * of a double chest are separate blocks but map to the same key, so
         * they count as one single inventory for deduplication and
         * self-transfer checks.
         */
        final Node inventoryKey;
        final IItemHandler handler;
        final PortMode mode;
        /** Role stamped on the inventory, or null when unmarked. */
        @Nullable
        final PortRole mark;
        final int priority;
        final int order;
        /** Distance to the controller pipe, for /linepipes info. */
        final int distance;
        final PipeBlockEntity owner;
        /** Arrow of this arm: in points into the junction, out away from it. */
        final FlowArrow arrow;
        /** Material tier of the installed port. */
        final PipeTier portTier;
        /** Position of this port in the cycle port list (indexes the cycle budgets). */
        final int index;

        Port(Node pipeNode, Direction face, BlockPos inventoryPos, Node inventoryKey,
             IItemHandler handler, PortMode mode, @Nullable PortRole mark, int priority,
             int order, int distance, PipeBlockEntity owner, FlowArrow arrow,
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

        /** True when the arrow points from the inventory into the pipe. */
        boolean canSource() {
            return arrow == FlowArrow.IN && mode.canPull();
        }

        /** True when the arrow points from the pipe into the inventory. */
        boolean canSink() {
            return arrow == FlowArrow.OUT && mode.canPush();
        }

        boolean allows(ItemStack stack) {
            return owner.allows(face, stack);
        }

        boolean holds(ItemStack stack) {
            for (int slot = 0; slot < handler.getSlots(); slot++) {
                ItemStack current = handler.getStackInSlot(slot);
                if (!current.isEmpty() && ItemStack.isSameItemSameTags(current, stack)) {
                    return true;
                }
            }
            return false;
        }

        double fillRatio() {
            long used = 0;
            long total = 0;
            for (int slot = 0; slot < handler.getSlots(); slot++) {
                int limit = handler.getSlotLimit(slot);
                total += limit;
                used += Math.min(handler.getStackInSlot(slot).getCount(), limit);
            }
            return total <= 0 ? 0.0 : (double) used / (double) total;
        }

        /**
         * Usable room for this stack: only counts slots that really accept it.
         * A slot must pass isItemValid (so furnace output slots or restricted
         * machine slots are skipped) and a simulated insertion tells how much
         * of the stack that slot would take.
         */
        int freeSpaceFor(ItemStack stack) {
            if (stack.isEmpty()) {
                return 0;
            }
            int free = 0;
            // Sin tope fijo de 64: se respeta el maximo real del stack (mods
            // como Bigger Stacks) y el limite de cada slot del handler.
            int stackLimit = stack.getMaxStackSize();
            for (int slot = 0; slot < handler.getSlots(); slot++) {
                ItemStack current = handler.getStackInSlot(slot);
                int limit = Math.min(handler.getSlotLimit(slot), stackLimit);
                int room = current.isEmpty()
                    ? limit
                    : ItemStack.isSameItemSameTags(current, stack) ? limit - current.getCount() : 0;
                if (room <= 0 || !handler.isItemValid(slot, stack)) {
                    continue;
                }
                ItemStack probe = stack.copy();
                probe.setCount(room);
                ItemStack rejected = handler.insertItem(slot, probe, true);
                free += Math.max(0, room - (rejected == null ? room : rejected.getCount()));
            }
            return free;
        }
    }

    /** Cached connected component of loaded pipes and its effective controller. */
    private static final class Component {
        /** Lowest-coordinate pipe of the loaded component (reported by /linepipes info). */
        final Node controller;
        /**
         * Lowest-coordinate pipe that actually ticks blocks in the loaded
         * component; it runs the cycle. Falls back to the controller when no
         * pipe of the component is in a block-ticking chunk.
         */
        final Node dispatcher;
        final List<Node> pipes;
        final boolean tooLarge;
        final long builtTick;
        /** Material tier of the network (metal representativo en redes acopladas). */
        final PipeTier tier;
        /** Tier de contexto usado para atravesar conexiones Ender sin acople. */
        final PipeTier traversalTier;
        /** Etapa máxima de oxidación entre los tubos de Cobre de la red. */
        final int oxidationStage;
        /** Grosor de la red (el mínimo = tramo más lento / cuello de botella). */
        final PipeThickness thickness;
        /** True si la red cruza al menos un acople de items. */
        final boolean coupled;
        /** Ticks entre despachos naturales: maximo de los intervalos de sus tubos. */
        final int intervalTicks;
        /** Velocidad efectiva real de la red en items/s (minimo por lado). */
        final double effectivePerSecond;
        /** Presupuesto de red por ciclo de despacho (items), en unidades enteras. */
        final int effectivePerCycle;
        /** Round-Robin de Hierro: activo si la red contiene algun tubo de Hierro. */
        final boolean ironRoundRobin;
        /** True si la red mezcla metales/familias (conexion directa H8-F8 o Ender). */
        final boolean mixed;

        Component(Node controller, Node dispatcher, List<Node> pipes,
                  boolean tooLarge, long builtTick, PipeTier tier, int oxidationStage,
                  PipeThickness thickness) {
            this(controller, dispatcher, pipes, tooLarge, builtTick, tier, tier, oxidationStage,
                thickness, false, tier == PipeTier.COPPER
                    ? CopperOxidation.byStage(oxidationStage).cycleTicks()
                    : (tier == null ? LinePipes.TRANSFER_INTERVAL : tier.naturalIntervalTicks()),
                (tier == null ? PipeTier.COPPER : tier).itemsPerSecondAtThickness(
                    thickness == null ? 1 : thickness.multiplier()),
                (tier == null ? PipeTier.COPPER : tier).itemsPerCycleAtThickness(
                    thickness == null ? 1 : thickness.multiplier()),
                tier == PipeTier.IRON, false);
        }

        Component(Node controller, Node dispatcher, List<Node> pipes, boolean tooLarge,
                  long builtTick, PipeTier tier, PipeTier traversalTier, int oxidationStage,
                  PipeThickness thickness, boolean coupled, int intervalTicks,
                  double effectivePerSecond, int effectivePerCycle, boolean ironRoundRobin,
                  boolean mixed) {
            this.controller = controller;
            this.dispatcher = dispatcher;
            this.pipes = pipes;
            this.tooLarge = tooLarge;
            this.builtTick = builtTick;
            this.tier = tier == null ? PipeTier.COPPER : tier;
            this.traversalTier = traversalTier == null ? this.tier : traversalTier;
            this.oxidationStage = oxidationStage;
            this.thickness = thickness == null ? PipeThickness.NORMAL : thickness;
            this.coupled = coupled;
            this.intervalTicks = Math.max(1, intervalTicks);
            this.effectivePerSecond = effectivePerSecond;
            this.effectivePerCycle = Math.max(1, effectivePerCycle);
            this.ironRoundRobin = ironRoundRobin;
            this.mixed = mixed;
        }

        /** Ticks entre despachos naturales de esta red. */
        int naturalIntervalTicks() {
            return intervalTicks;
        }
    }

    /** Plan de red de solo lectura usado por el motor local de transito. */
    static int effectiveBudget(ServerLevel level, BlockPos origin) {
        return componentAt(new Node(level, origin)).effectivePerCycle;
    }

    static PipeThickness effectiveThickness(ServerLevel level, BlockPos origin) {
        return componentAt(new Node(level, origin)).thickness;
    }

    static boolean ironRoundRobin(ServerLevel level, BlockPos origin) {
        return componentAt(new Node(level, origin)).ironRoundRobin;
    }

    static int naturalInterval(ServerLevel level, BlockPos origin) {
        return componentAt(new Node(level, origin)).naturalIntervalTicks();
    }

    static List<BlockPos> pipesInNetwork(ServerLevel level, BlockPos origin) {
        Component component = componentAt(new Node(level, origin));
        List<BlockPos> out = new ArrayList<>();
        for (Node node : loadedPipes(component.pipes)) {
            if (node.level() == level) {
                out.add(node.pos());
            }
        }
        return out;
    }

    static BlockPos controllerPos(ServerLevel level, BlockPos origin) {
        return componentAt(new Node(level, origin)).controller.pos();
    }

    /** Ticked every cycle by every loaded pipe; only the component controller dispatches. */
    static void serve(ServerLevel level, BlockPos start, PipeBlockEntity self) {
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
        run(component, pipes, self);
    }

    /** Forces one dispatch cycle. Used by /linepipes run. */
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
            || !(runner.level().getBlockEntity(runner.pos()) instanceof PipeBlockEntity be)) {
            return 0;
        }
        List<Node> pipes = loadedPipes(component.pipes);
        if (pipes.isEmpty()) {
            return 0;
        }
        if (component.mixed || component.coupled) {
            be.setLastNaturalDispatchTick(level.getGameTime());
        }
        return run(component, pipes, be);
    }

    /** Per-cycle budgets shared by the whole network and by each port. */
    private static final class CycleBudget {
        int networkLeft;
        final int[] sourceLeft;
        final int[] sinkLeft;

        CycleBudget(int networkLeft, int[] sourceLeft, int[] sinkLeft) {
            this.networkLeft = networkLeft;
            this.sourceLeft = sourceLeft;
            this.sinkLeft = sinkLeft;
        }
    }

    private static int run(Component component, List<Node> pipes, PipeBlockEntity be) {
        PipeTier networkTier = component.tier;
        int thickness = component.thickness.multiplier();
        Map<Node, Integer> distances = distances(component.controller, pipes, component);
        List<Port> ports = collectPorts(pipes, distances);
        int moved = 0;
        be.setLastMoved(0);
        if (ports.isEmpty()) {
            return 0;
        }
        List<Port> sources = new ArrayList<>();
        for (Port port : ports) {
            if (port.canSource()) {
                sources.add(port);
            }
        }
        // Whole-network budget for one cycle plus each port's own per-cycle
        // allowance; the lowest between the effective coupled rate (real
        // units/second limited by the smallest side) and each port wins.
        int[] sourceLeft = new int[ports.size()];
        int[] sinkLeft = new int[ports.size()];
        for (Port port : ports) {
            if (port.canSource()) {
                sourceLeft[port.index] = port.portTier.itemsPerCycleAtThickness(thickness);
            }
            if (port.canSink()) {
                sinkLeft[port.index] = port.portTier.itemsPerCycleAtThickness(thickness);
            }
        }
        // H8-F8: toda red usa su ritmo efectivo (minimo entre tramos y
        // oxidacion/intervalo real), tanto si es homogenea como mixta o acoplada.
        int networkPerCycle = component.effectivePerCycle;
        CycleBudget budget = new CycleBudget(networkPerCycle, sourceLeft, sinkLeft);

        // Items only reach outlets whose pipes can be reached following arrows.
        Map<Node, List<Node>> edges = directedEdges(pipes, component);
        Map<Node, Map<Node, Integer>> distancesByPipe = new HashMap<>();
        // Lo que ya estaba retenido en buffers internos sale antes de extraer
        // nueva carga de las fuentes.
        moved += flushAllBuffers(pipes, ports, edges, budget, component.thickness, distancesByPipe);
        int cursor = sources.isEmpty() ? 0 : Math.floorMod(be.cursor(), sources.size());
        // Round-robin over active sources while the shared network budget lasts.
        for (int step = 0; step < sources.size() && budget.networkLeft > 0; step++) {
            Port source = sources.get((cursor + step) % sources.size());
            if (budget.sourceLeft[source.index] <= 0) {
                continue;
            }
            Map<Node, Integer> fromSource = distancesByPipe.computeIfAbsent(
                source.node, start -> directedDistances(start, edges));
            moved += transferFrom(source, ports, fromSource, budget, be,
                component.ironRoundRobin, component.thickness);
        }
        // Store the next index within the current source list, so the rotation
        // never resets and the shared budget is shared fairly across cycles.
        if (!sources.isEmpty()) {
            be.setCursor((cursor + 1) % sources.size());
        }
        be.setLastMoved(moved);
        return moved;
    }

    /**
     * Vacía al inicio de cada ciclo los buffers internos de las tuberías de la
     * red que tengan ítems retenidos, respetando flechas, filtros y presupuesto.
     */
    private static int flushAllBuffers(List<Node> pipes, List<Port> ports,
                                       Map<Node, List<Node>> edges, CycleBudget budget,
                                       PipeThickness thickness,
                                       Map<Node, Map<Node, Integer>> distancesByPipe) {
        int moved = 0;
        for (Node pipeNode : pipes) {
            if (budget.networkLeft <= 0) {
                break;
            }
            if (!pipeNode.level().isLoaded(pipeNode.pos())
                || !(pipeNode.level().getBlockEntity(pipeNode.pos()) instanceof PipeBlockEntity owner)
                || owner.bufferCount() <= 0) {
                continue;
            }
            Map<Node, Integer> fromPipe = distancesByPipe.computeIfAbsent(
                pipeNode, start -> directedDistances(start, edges));
            moved += flushPipeBuffer(owner, ports, fromPipe, budget, thickness, null);
        }
        return moved;
    }

    /**
     * Entrega los stacks retenidos en el buffer interno de una tubería a las
     * salidas válidas alcanzables desde ella, descontando del presupuesto solo
     * lo realmente entregado. Lo que no cabe se queda en el buffer.
     */
    private static int flushPipeBuffer(PipeBlockEntity owner, List<Port> ports,
                                       Map<Node, Integer> distancesFromPipe, CycleBudget budget,
                                       PipeThickness thickness, @Nullable Port origin) {
        int moved = 0;
        while (budget.networkLeft > 0 && owner.bufferCount() > 0) {
            List<ItemStack> retained = owner.bufferStacks();
            if (retained.isEmpty()) {
                break;
            }
            ItemStack head = retained.get(0);
            List<Port> destinations = destinations(ports, origin, head, distancesFromPipe, budget);
            if (destinations.isEmpty()) {
                break;
            }
            boolean delivered = false;
            for (Port destination : destinations) {
                int amount = Math.min(head.getCount(), budget.networkLeft);
                amount = Math.min(amount, budget.sinkLeft[destination.index]);
                amount = Math.min(amount, destination.freeSpaceFor(head));
                if (amount <= 0) {
                    continue;
                }
                ItemStack taken = owner.extractBuffer(amount, false);
                if (taken.isEmpty()) {
                    break;
                }
                ItemStack leftover = insertAll(destination.handler, taken, false);
                if (!leftover.isEmpty()) {
                    owner.insertBuffer(leftover, false);
                }
                int reallyMoved = taken.getCount() - leftover.getCount();
                if (reallyMoved > 0) {
                    budget.networkLeft -= reallyMoved;
                    budget.sinkLeft[destination.index] -= reallyMoved;
                    moved += reallyMoved;
                    delivered = true;
                    break;
                }
            }
            if (!delivered) {
                break;
            }
        }
        return moved;
    }

    /** True si la tuberia pertenece a la red fisica H8-F8 (cualquier metal del mismo grosor). */
    private static boolean belongsToTier(BlockState state, PipeTier tier) {
        return state.getBlock() instanceof PipeBlock;
    }

    /** Tier base con el que una tuberia inicia su recorrido (Ender usa ENDER_TIER). */
    private static PipeTier resolveStartTier(Node start, long now) {
        if (!start.level().isLoaded(start.pos())) {
            return PipeTier.COPPER;
        }
        BlockState state = start.level().getBlockState(start.pos());
        if (state.getBlock() instanceof WirelessPipeBlock) {
            return WirelessPipeBlock.ENDER_TIER;
        }
        if (state.getBlock() instanceof PipeBlock pipe) {
            return pipe.tier();
        }
        return PipeTier.COPPER;
    }

    /** Salida de un Adaptador hacia una tuberia del mismo metal (o Ender). */
    private record AdapterExit(BlockPos pipe, Direction face) {
    }

    /**
     * Recorre un Adaptador (y adaptadores encadenados) y devuelve las tuberias
     * del mismo tier que toca por caras conectadas. No mezcla metales.
     */
    private static void collectAdapterExits(Level level, BlockPos adapterPos, PipeTier tier,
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
            } else if (nextBlock instanceof PipeBlock pipe
                && (pipe.tier() == tier || pipe instanceof WirelessPipeBlock)) {
                Direction pipeFace = direction.getOpposite();
                if (nextState.getValue(PipeBlock.CONNECTIONS.get(pipeFace))) {
                    exits.add(new AdapterExit(next, pipeFace));
                }
            }
        }
    }

    private static List<AdapterExit> adapterExits(Level level, BlockPos adapterPos, PipeTier tier) {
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
     * True si dos tuberias vecinas pueden atravesarse juntas en la red:
     * mismo grosor (cualquier metal/Ender, H8-F8) o acople de items activo.
     */
    private static boolean edgeAllowed(Node pipeNode, BlockState state, PipeBlock pipeBlock,
                                       BlockPos next, BlockState nextState, PipeBlock other,
                                       Direction direction, PipeTier contextTier) {
        if (PipeCouplings.itemCoupled(pipeNode.level(), pipeNode.pos(), direction)) {
            return true;
        }
        return other.thickness() == pipeBlock.thickness();
    }

    private static PipeTier adapterTier(PipeBlock pipeBlock, PipeTier contextTier) {
        return pipeBlock instanceof WirelessPipeBlock ? WirelessPipeBlock.ENDER_TIER : pipeBlock.tier();
    }

    private static void addWirelessNeighbor(List<Node> result, ServerLevel level, @Nullable GlobalPos peer) {
        if (peer == null) {
            return;
        }
        ServerLevel peerLevel = level.getServer().getLevel(peer.dimension());
        if (peerLevel != null && peerLevel.isLoaded(peer.pos())) {
            addNode(result, new Node(peerLevel, peer.pos()));
        }
    }

    /** Vecinos de tuberia (sin flechas), directos, acoplados, via Adaptador o enlace inalambrico activo. */
    private static List<Node> undirectedPipeNeighbors(Node pipeNode, BlockState state, PipeTier contextTier) {
        List<Node> result = new ArrayList<>();
        if (!(state.getBlock() instanceof PipeBlock pipeBlock)) {
            return result;
        }
        ServerLevel level = pipeNode.level();
        BlockPos pipePos = pipeNode.pos();
        for (Direction direction : Direction.values()) {
            if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                continue;
            }
            BlockPos next = pipePos.relative(direction);
            if (!level.isLoaded(next)) {
                continue;
            }
            BlockState nextState = level.getBlockState(next);
            Block nextBlock = nextState.getBlock();
            if (nextBlock instanceof PipeBlock other) {
                if (!edgeAllowed(pipeNode, state, pipeBlock, next, nextState, other,
                    direction, contextTier)) {
                    continue;
                }
                if (nextState.getValue(PipeBlock.CONNECTIONS.get(direction.getOpposite()))) {
                    addNode(result, new Node(level, next));
                }
            } else if (nextBlock instanceof AdapterBlock) {
                for (AdapterExit exit : adapterExits(level, next, adapterTier(pipeBlock, contextTier))) {
                    if (!exit.pipe().equals(pipePos)) {
                        addNode(result, new Node(level, exit.pipe()));
                    }
                }
            }
        }
        if (state.getBlock() instanceof WirelessPipeBlock
            && level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe) {
            if (pipe.hasWirelessPeer()) {
                GlobalPos peer = WirelessLinks.activePeer(level, pipePos, pipe);
                addWirelessNeighbor(result, level, peer);
            } else {
                for (GlobalPos peer : WirelessLinks.activePeers(level, pipePos, pipe)) {
                    addWirelessNeighbor(result, level, peer);
                }
            }
        }
        return result;
    }

    /**
     * Pipes each pipe can deliver to following the arrows. The joint between
     * two pipes is open only when the arrow of the first arm leaves its
     * junction (out) and the facing arrow of the second enters its own (in).
     * Un Adaptador deja pasar del mismo metal entre grosores distintos con la
     * misma regla: sale (out) de la tuberia origen y entra (in) en la destino.
     * Un enlace inalambrico activo anade una arista bidireccional entre sus dos
     * extremos (en dimensiones distintas para T5); el flujo sigue saliendo por
     * puertos/flechas como en cualquier red.
     */
    /** True si la tuberia tiene tres o mas brazos conectados a otras tuberias. */
    private static boolean isBranch(Node node, BlockState state, Map<Node, Boolean> cache) {
        Boolean cached = cache.get(node);
        if (cached != null) {
            return cached;
        }
        int count = 0;
        ServerLevel level = node.level();
        BlockPos pos = node.pos();
        for (Direction direction : Direction.values()) {
            if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                continue;
            }
            BlockPos next = pos.relative(direction);
            if (next.equals(pos)) {
                continue;
            }
            if (level.isLoaded(next) && level.getBlockState(next).getBlock() instanceof PipeBlock) {
                count++;
            }
        }
        boolean result = count >= 3;
        cache.put(node, result);
        return result;
    }

    private static Map<Node, List<Node>> directedEdges(List<Node> pipes, Component component) {
        PipeTier contextTier = component.traversalTier;
        Set<Node> allowed = new HashSet<>(pipes);
        Map<Node, List<Node>> edges = new HashMap<>();
        Map<Node, Boolean> branchCache = new HashMap<>();
        boolean hasBranch = false;
        for (Node node : pipes) {
            if (!node.level().isLoaded(node.pos())) {
                continue;
            }
            BlockState nodeState = node.level().getBlockState(node.pos());
            if (nodeState.getBlock() instanceof PipeBlock && isBranch(node, nodeState, branchCache)) {
                hasBranch = true;
            }
        }
        for (Node node : pipes) {
            List<Node> next = new ArrayList<>();
            ServerLevel level = node.level();
            BlockPos pipePos = node.pos();
            if (!level.isLoaded(pipePos)) {
                edges.put(node, next);
                continue;
            }
            BlockState state = level.getBlockState(pipePos);
            if (state.getBlock() instanceof PipeBlock pipeBlock) {
                for (Direction direction : Direction.values()) {
                    if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                        continue;
                    }
                    FlowArrow leaving = state.getValue(PipeBlock.ARROWS.get(direction));
                    BlockPos neighbourPos = pipePos.relative(direction);
                    if (!level.isLoaded(neighbourPos)) {
                        continue;
                    }
                    BlockState neighbourState = level.getBlockState(neighbourPos);
                    Block neighbourBlock = neighbourState.getBlock();
                    Node neighbourNode = new Node(level, neighbourPos);
                    if (neighbourBlock instanceof PipeBlock otherPipe) {
                        if (!allowed.contains(neighbourNode)
                            || !edgeAllowed(node, state, pipeBlock, neighbourPos, neighbourState,
                                otherPipe, direction, contextTier)
                            || !neighbourState.getValue(
                                PipeBlock.CONNECTIONS.get(direction.getOpposite()))) {
                            continue;
                        }
                        FlowArrow entering = neighbourState.getValue(
                            PipeBlock.ARROWS.get(direction.getOpposite()));
                        // Regla de cruce: una union recta con las dos flechas en
                        // OUT sigue cerrada (test_arrows), pero un cruce con tres
                        // o mas brazos de tuberia se abre solo en OUT/OUT para que
                        // la carga que entra por un brazo pueda salir por otro.
                        if ((leaving == FlowArrow.OUT && entering == FlowArrow.IN)
                            || (leaving == FlowArrow.OUT && entering == FlowArrow.OUT
                                && hasBranch)) {
                            addNode(next, neighbourNode);
                        }
                    } else if (neighbourBlock instanceof AdapterBlock) {
                        if (leaving != FlowArrow.OUT) {
                            continue;
                        }
                        for (AdapterExit exit : adapterExits(level, neighbourPos,
                            adapterTier(pipeBlock, contextTier))) {
                            Node exitNode = new Node(level, exit.pipe());
                            if (exit.pipe().equals(pipePos) || !allowed.contains(exitNode)) {
                                continue;
                            }
                            BlockState exitState = level.getBlockState(exit.pipe());
                            if (!(exitState.getBlock() instanceof PipeBlock)) {
                                continue;
                            }
                            FlowArrow entering = exitState.getValue(
                                PipeBlock.ARROWS.get(exit.face()));
                            if (entering == FlowArrow.IN) {
                                addNode(next, exitNode);
                            }
                        }
                    }
                }
                if (state.getBlock() instanceof WirelessPipeBlock
                    && level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe) {
                    List<GlobalPos> peers = pipe.hasWirelessPeer()
                        ? (WirelessLinks.activePeer(level, pipePos, pipe) == null ? List.of()
                            : List.of(WirelessLinks.activePeer(level, pipePos, pipe)))
                        : WirelessLinks.activePeers(level, pipePos, pipe);
                    for (GlobalPos peer : peers) {
                        ServerLevel peerLevel = level.getServer().getLevel(peer.dimension());
                        if (peerLevel != null && peerLevel.isLoaded(peer.pos())) {
                            Node peerNode = new Node(peerLevel, peer.pos());
                            if (allowed.contains(peerNode)) {
                                addNode(next, peerNode);
                            }
                        }
                    }
                }
            }
            edges.put(node, next);
        }
        return edges;
    }

    /** Shortest pipe distance from one source pipe following the arrows. */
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

    private static int transferFrom(Port source, List<Port> ports,
                                    Map<Node, Integer> distancesFromSource,
                                    CycleBudget budget, PipeBlockEntity dispatcher,
                                    boolean ironRoundRobin, PipeThickness networkThickness) {
        IItemHandler handler = source.handler;
        PortFilter extractFilter = source.owner.extractFilter(source.face);
        int moved = 0;
        // Move items from every source slot while this port and the network
        // still have budget for the current cycle. A single source can split
        // its batch across several stacks and several destinations.
        for (int slot = 0;
             slot < handler.getSlots() && budget.sourceLeft[source.index] > 0 && budget.networkLeft > 0;
             slot++) {
            while (budget.sourceLeft[source.index] > 0 && budget.networkLeft > 0) {
                ItemStack stack = handler.getStackInSlot(slot);
                if (stack.isEmpty() || !extractFilter.allows(stack)) {
                    break;
                }
                int allowance = Math.min(budget.sourceLeft[source.index], budget.networkLeft);
                if (ironRoundRobin) {
                    List<Port> ring = roundRobinDestinations(
                        ports, source, stack, distancesFromSource, budget, slot);
                    if (ring.isEmpty()) {
                        break;
                    }
                    int start = Math.floorMod(dispatcher.roundRobinTurn(), ring.size());
                    boolean delivered = false;
                    for (int step = 0; step < ring.size(); step++) {
                        Port destination = ring.get((start + step) % ring.size());
                        int reallyMoved = attemptTransfer(source, handler, slot, stack,
                            destination, budget, 1);
                        if (reallyMoved > 0) {
                            moved += reallyMoved;
                            dispatcher.advanceRoundRobinTurn();
                            delivered = true;
                            break;
                        }
                    }
                    if (!delivered) {
                        break;
                    }
                    continue;
                }
                List<Port> destinations = destinations(ports, source, stack, distancesFromSource, budget);
                if (destinations.isEmpty()) {
                    break;
                }
                // Extrae un lote al buffer interno de esta tubería y lo entrega
                // al destino; si el destino solo tiene hueco fisico para parte,
                // el resto queda retenido en el buffer para el siguiente ciclo.
                int sinkAllowance = 0;
                for (Port destination : destinations) {
                    sinkAllowance += Math.max(0, budget.sinkLeft[destination.index]);
                }
                int capacityFree = source.owner.bufferCapacity() - source.owner.bufferCount();
                int chunk = Math.min(stack.getCount(),
                    Math.min(Math.min(allowance, sinkAllowance), capacityFree));
                if (chunk <= 0) {
                    break;
                }
                ItemStack simulatedTake = handler.extractItem(slot, chunk, true);
                if (simulatedTake.isEmpty()) {
                    break;
                }
                ItemStack taken = handler.extractItem(slot, simulatedTake.getCount(), false);
                if (taken.isEmpty()) {
                    continue;
                }
                int inserted = source.owner.insertBuffer(taken, false);
                if (inserted < taken.getCount()) {
                    ItemStack rest = taken.copy();
                    rest.setCount(taken.getCount() - inserted);
                    ItemStack back = insertAll(handler, rest, false);
                    if (!back.isEmpty()) {
                        Containers.dropItemStack(source.level, source.inventoryPos.getX() + 0.5,
                            source.inventoryPos.getY() + 1.0, source.inventoryPos.getZ() + 0.5, back);
                    }
                }
                if (inserted <= 0) {
                    break;
                }
                budget.sourceLeft[source.index] -= inserted;
                int delivered = flushPipeBuffer(source.owner, ports, distancesFromSource,
                    budget, networkThickness, source);
                if (delivered <= 0) {
                    break;
                }
                moved += delivered;
            }
        }
        return moved;
    }

    /**
     * Intenta mover hasta {@code maxAmount} objetos del stack fuente al destino
     * indicado, con simulacion previa y devolucion a la fuente si el destino
     * rechaza parte. Devuelve la cantidad realmente movida.
     */
    private static int attemptTransfer(Port source, IItemHandler handler,
                                       int slot, ItemStack stack, Port destination,
                                       CycleBudget budget, int maxAmount) {
        int amount = Math.min(stack.getCount(), maxAmount);
        amount = Math.min(amount, destination.freeSpaceFor(stack));
        if (amount <= 0) {
            return 0;
        }
        ItemStack simulated = handler.extractItem(slot, amount, true);
        if (simulated.isEmpty()) {
            return 0;
        }
        int skipSlot = source != null && destination.inventoryKey.equals(source.inventoryKey)
            && destination.handler == handler ? slot : -1;
        ItemStack rejected = insertAll(destination.handler, simulated, true, skipSlot);
        int accepted = simulated.getCount() - rejected.getCount();
        if (accepted <= 0) {
            return 0;
        }
        ItemStack taken = handler.extractItem(slot, accepted, false);
        if (taken.isEmpty()) {
            return 0;
        }
        ItemStack leftover = insertAll(destination.handler, taken, false, skipSlot);
        if (!leftover.isEmpty()) {
            ItemStack back = insertAll(handler, leftover, false);
            if (!back.isEmpty()) {
                Containers.dropItemStack(source.level, source.inventoryPos.getX() + 0.5,
                    source.inventoryPos.getY() + 1.0, source.inventoryPos.getZ() + 0.5, back);
            }
        }
        int reallyMoved = taken.getCount() - leftover.getCount();
        if (reallyMoved > 0) {
            budget.networkLeft -= reallyMoved;
            budget.sourceLeft[source.index] -= reallyMoved;
            budget.sinkLeft[destination.index] -= reallyMoved;
        }
        return Math.max(0, reallyMoved);
    }

    /**
     * Valid destinations for this stack, best score first. Valid means: it can
     * sink, it is reachable from the source pipe following the arrows, it is
     * not the source itself, the face and port filters allow the item, and it
     * reports usable room. The distance tiebreak uses the pipe distance from
     * the source pipe to the destination pipe, not the distance to the
     * controller.
     */
    private static List<Port> validDestinations(List<Port> ports, @Nullable Port source, ItemStack stack,
                                                 Map<Node, Integer> distancesFromSource,
                                                 CycleBudget budget) {
        return validDestinations(ports, source, stack, distancesFromSource, budget, -1);
    }

    private static List<Port> validDestinations(List<Port> ports, @Nullable Port source, ItemStack stack,
                                                 Map<Node, Integer> distancesFromSource,
                                                 CycleBudget budget, int sourceSlot) {
        List<Port> candidates = new ArrayList<>();
        for (Port port : ports) {
            if (!port.canSink()) {
                continue;
            }
            if (budget.sinkLeft[port.index] <= 0) {
                continue;
            }
            if (!distancesFromSource.containsKey(port.node)) {
                continue;
            }
            if (source != null && port.inventoryKey.equals(source.inventoryKey)) {
                if (port.pipe.equals(source.pipe) && port.face == source.face) {
                    continue;
                }
                // Mismo inventario por otra cara: solo se permite si sale de
                // una salida de maquina (el slot origen no acepta el item, p.ej.
                // la salida del horno) o si el destino tiene slots restringidos.
                // Un barril/cofre aceptaria el item en cualquier slot y seria un
                // lazo de ida y vuelta.
                boolean fromMachineOutput = sourceSlot >= 0
                    && source != null && !source.handler.isItemValid(sourceSlot, stack);
                if (!fromMachineOutput && !hasRestrictedSlot(port.handler, stack)) {
                    continue;
                }
            }
            if (!port.allows(stack)) {
                continue;
            }
            if (!port.owner.insertFilter(port.face).allows(stack)) {
                continue;
            }
            if (port.freeSpaceFor(stack) <= 0) {
                continue;
            }
            candidates.add(port);
        }
        return candidates;
    }

    private static boolean hasRestrictedSlot(IItemHandler handler, ItemStack stack) {
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            if (!handler.isItemValid(slot, stack)) {
                return true;
            }
        }
        return false;
    }

    private static List<Port> destinations(List<Port> ports, @Nullable Port source, ItemStack stack,
                                           Map<Node, Integer> distancesFromSource,
                                           CycleBudget budget) {
        List<Port> candidates = validDestinations(ports, source, stack, distancesFromSource, budget);
        // List.sort is stable: equal scores keep the network order.
        candidates.sort((left, right) -> Long.compare(
            score(right, stack, distancesFromSource.get(right.node)),
            score(left, stack, distancesFromSource.get(left.node))));
        return candidates;
    }

    /**
     * Anillo estable del Round-Robin de Hierro: solo salidas validas para este
     * stack; prioridad descendente, orden ascendente y desempate por posicion
     * de la tuberia y cara del puerto. La prioridad y el orden deciden en que
     * lugar del anillo va cada salida, pero todas las validas reciben el mismo
     * numero de turnos (no hay pesos ni llenado preferente).
     */
    private static List<Port> roundRobinDestinations(List<Port> ports, Port source, ItemStack stack,
                                                      Map<Node, Integer> distancesFromSource,
                                                      CycleBudget budget, int sourceSlot) {
        List<Port> candidates = validDestinations(ports, source, stack, distancesFromSource,
            budget, sourceSlot);
        candidates.sort((left, right) -> {
            int cmp = Integer.compare(right.priority, left.priority);
            if (cmp != 0) {
                return cmp;
            }
            cmp = Integer.compare(left.order, right.order);
            if (cmp != 0) {
                return cmp;
            }
            cmp = left.level.dimension().location().toString()
                .compareTo(right.level.dimension().location().toString());
            if (cmp != 0) {
                return cmp;
            }
            cmp = left.pipe.compareTo(right.pipe);
            if (cmp != 0) {
                return cmp;
            }
            cmp = Integer.compare(left.face.ordinal(), right.face.ordinal());
            if (cmp != 0) {
                return cmp;
            }
            return Integer.compare(left.index, right.index);
        });
        return candidates;
    }

    private static long score(Port port, ItemStack stack, int distance) {
        return (long) port.priority * 1_000_000L
            + (port.holds(stack) ? 100_000L : 0L)
            + (long) ((1.0 - port.fillRatio()) * 10_000.0)
            - (long) port.order * 1_000L
            - (long) distance * 10L;
    }

    private static ItemStack insertAll(IItemHandler handler, ItemStack stack, boolean simulate) {
        return insertAll(handler, stack, simulate, -1);
    }

    private static ItemStack insertAll(IItemHandler handler, ItemStack stack, boolean simulate,
                                       int skipSlot) {
        ItemStack remaining = stack.copy();
        for (int slot = 0; slot < handler.getSlots() && !remaining.isEmpty(); slot++) {
            if (slot == skipSlot) {
                continue;
            }
            remaining = handler.insertItem(slot, remaining, simulate);
        }
        return remaining;
    }

    private static List<Port> collectPorts(List<Node> pipes,
                                           Map<Node, Integer> distances) {
        List<Port> ports = new ArrayList<>();
        Map<IItemHandler, Set<String>> seenPorts = new IdentityHashMap<>();
        for (Node node : pipes) {
            ServerLevel level = node.level();
            BlockPos pipePos = node.pos();
            if (!level.isLoaded(pipePos)) {
                continue;
            }
            BlockState state = level.getBlockState(pipePos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity owner)) {
                continue;
            }
            PortMarks marks = PortMarks.get(level);
            for (Direction direction : Direction.values()) {
                if (!owner.hasPort(direction)) {
                    continue;
                }
                if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                    continue;
                }
                BlockPos neighbourPos = pipePos.relative(direction);
                if (!level.isLoaded(neighbourPos)) {
                    continue;
                }
                BlockState neighbourState = level.getBlockState(neighbourPos);
                if (neighbourState.getBlock() instanceof PipeBlock) {
                    continue;
                }
                BlockEntity neighbour = level.getBlockEntity(neighbourPos);
                if (neighbour == null) {
                    continue;
                }
                IItemHandler handler = neighbour
                    .getCapability(ForgeCapabilities.ITEM_HANDLER, direction.getOpposite())
                    .orElse(null);
                if (handler == null) {
                    continue;
                }
                PortMode mode = owner.mode(direction);
                if (mode == PortMode.OFF) {
                    continue;
                }
                BlockPos inventoryPos = inventoryKey(neighbourPos, neighbourState);
                Node inventoryKey = new Node(level, inventoryPos);
                PortRole mark = marks.roleAt(neighbourPos);
                PortMode effective = mark == null ? owner.arrowMode(direction) : mark.asMode();
                // Un barril (o cualquier inventario) expone el mismo handler en
                // todas sus caras: se conservan los puertos de caras o roles
                // distintos y solo se deduplica el mismo puerto repetido.
                Set<String> keys = seenPorts.computeIfAbsent(handler, ignored -> new HashSet<>());
                if (!keys.add(direction.getName() + "|" + effective.name())) {
                    continue;
                }
                FlowArrow arrow = state.getValue(PipeBlock.ARROWS.get(direction));
                ports.add(new Port(node, direction, neighbourPos, inventoryKey, handler,
                    effective, mark, owner.priority(direction), owner.order(direction),
                    distances.getOrDefault(node, 0), owner, arrow,
                    owner.portTier(direction), ports.size()));
            }
        }
        return ports;
    }

    /**
     * Canonical identity of an inventory block. Both halves of a double chest
     * expose the same combined 54-slot handler, so they map to the lowest
     * coordinate half; every other inventory maps to its own position.
     */
    private static BlockPos inventoryKey(BlockPos pos, BlockState state) {
        if (mergedChest(state)) {
            BlockPos other = pos.relative(ChestBlock.getConnectedDirection(state));
            if (other.compareTo(pos) < 0) {
                return other;
            }
        }
        return pos;
    }

    /** True when the block state is one half of a double chest. */
    private static boolean mergedChest(BlockState state) {
        return state.getBlock() instanceof ChestBlock && state.hasProperty(ChestBlock.TYPE)
            && state.getValue(ChestBlock.TYPE) != ChestType.SINGLE;
    }

    /** Connected loaded pipes from {@code start}, capped at {@link #MAX_NETWORK_PIPES}. */
    static List<BlockPos> collectPipes(ServerLevel level, BlockPos start) {
        List<BlockPos> positions = new ArrayList<>();
        for (Node node : collectComponent(new Node(level, start)).pipes) {
            positions.add(node.pos());
        }
        return positions;
    }

    private static Component collectComponent(Node start) {
        long now = start.level().getGameTime();
        if (!start.level().isLoaded(start.pos())) {
            return new Component(start, start, List.of(), false, now, PipeTier.COPPER, 0,
                PipeThickness.NORMAL);
        }
        PipeTier contextTier = resolveStartTier(start, now);
        PipeThickness bottleneck = null;
        List<Node> pipes = new ArrayList<>();
        Set<Node> seen = new HashSet<>();
        Set<PipeTier> distinctTiers = new HashSet<>();
        int maxOxidation = 0;
        int maxInterval = 0;
        double minRate = Double.MAX_VALUE;
        double slowestRate = Double.MAX_VALUE;
        PipeTier slowestTier = null;
        boolean anyIron = false;
        boolean coupled = false;
        boolean anyNode = false;
        ArrayDeque<Node> queue = new ArrayDeque<>();
        queue.add(start);
        seen.add(start);
        boolean tooLarge = false;
        while (!queue.isEmpty()) {
            Node current = queue.poll();
            ServerLevel level = current.level();
            BlockPos pos = current.pos();
            if (!level.isLoaded(pos)) {
                continue;
            }
            BlockState state = level.getBlockState(pos);
            if (!(state.getBlock() instanceof PipeBlock pipeBlock)) {
                continue;
            }
            if (pipes.size() >= MAX_NETWORK_PIPES) {
                tooLarge = true;
                break;
            }
            pipes.add(current);
            PipeTier nodeTier = pipeBlock.tier();
            PipeThickness nodeThickness = pipeBlock.thickness();
            anyNode = true;
            if (bottleneck == null || nodeThickness.multiplier() < bottleneck.multiplier()) {
                bottleneck = nodeThickness;
            }
            int nodeInterval = PipeCouplings.naturalIntervalTicks(state, nodeTier);
            maxInterval = Math.max(maxInterval, nodeInterval);
            double nodeRate = PipeCouplings.itemPipePerSecond(state, nodeTier, nodeThickness);
            minRate = Math.min(minRate, nodeRate);
            if (nodeRate < slowestRate - 1e-9
                || (Math.abs(nodeRate - slowestRate) <= 1e-9 && slowestTier != null
                    && nodeTier.ordinal() < slowestTier.ordinal())) {
                slowestRate = nodeRate;
                slowestTier = nodeTier;
            }
            distinctTiers.add(nodeTier);
            if (nodeTier == PipeTier.IRON) {
                anyIron = true;
            }
            if (nodeTier == PipeTier.COPPER && state.hasProperty(PipeBlock.OXIDATION)) {
                maxOxidation = Math.max(maxOxidation, state.getValue(PipeBlock.OXIDATION).stage());
            }
            for (Direction direction : Direction.values()) {
                if (state.getValue(PipeBlock.CONNECTIONS.get(direction))
                    && PipeCouplings.itemCoupled(level, pos, direction)) {
                    coupled = true;
                    break;
                }
            }
            for (Node next : undirectedPipeNeighbors(current, state, contextTier)) {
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
            minRate = PipeTier.COPPER.itemsPerSecondAtThickness(1);
            maxInterval = LinePipes.TRANSFER_INTERVAL;
        }
        if (maxInterval <= 0) {
            maxInterval = LinePipes.TRANSFER_INTERVAL;
        }
        int effectivePerCycle = (int) Math.max(1L, Math.round(minRate * maxInterval / 20.0));
        PipeTier displayTier = slowestTier == null ? contextTier : slowestTier;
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
            displayTier, contextTier, maxOxidation, bottleneck, coupled, maxInterval,
            minRate, effectivePerCycle, anyIron, mixed);
    }

    /** True when the pipe is in a chunk whose block entities tick right now. */
    private static boolean canTick(ServerLevel level, BlockPos pos) {
        return level.shouldTickBlocksAt(ChunkPos.asLong(pos.getX() >> 4, pos.getZ() >> 4));
    }

    /**
     * Returns the cached component of {@code start}, building it once for the
     * whole component when needed. Every other pipe of the component resolves
     * its controller with a map lookup instead of another BFS.
     */
    private static Component componentAt(Node start) {
        if (!start.level().isLoaded(start.pos())) {
            return new Component(start, start, List.of(), false, start.level().getGameTime(),
                PipeTier.COPPER, 0, PipeThickness.NORMAL);
        }
        long now = start.level().getGameTime();
        Component coupled = COUPLED_CACHE.get(start);
        if (coupled != null) {
            boolean fresh = now >= coupled.builtTick && now - coupled.builtTick < CACHE_TTL;
            boolean runnable = coupled.tooLarge
                || (coupled.controller.level().isLoaded(coupled.controller.pos())
                    && coupled.dispatcher.level().isLoaded(coupled.dispatcher.pos())
                    && (!canTick(start.level(), start.pos())
                        || canTick(coupled.dispatcher.level(), coupled.dispatcher.pos())));
            if (fresh && runnable) {
                return coupled;
            }
            forget(coupled);
        }
        Component built = collectComponent(start);
        for (Node node : built.pipes) {
            COUPLED_CACHE.put(node, built);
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
            COUPLED_CACHE.remove(node, component);
        }
    }

    /** Drops the cached topology; it is rebuilt on demand. */
    public static void invalidate(@Nullable LevelAccessor level) {
        COUPLED_CACHE.clear();
        TOPOLOGY_EPOCH.incrementAndGet();
    }

    /** Version monotona de la topologia para invalidar caches locales por cara. */
    public static long topologyEpoch() {
        return TOPOLOGY_EPOCH.get();
    }

    /**
     * Forge chunk load hook: invalidate the cache and queue the connection
     * refresh for the end of the next server tick. The chunk is not safe to
     * touch during ChunkEvent.Load (it may still be loading).
     */
    public static void onChunkLoad(ChunkEvent.Load event) {
        if (!(event.getLevel() instanceof ServerLevel server)) {
            return;
        }
        invalidate(server);
        PENDING_CHUNKS.add(new PendingChunk(server, event.getChunk().getPos()));
    }

    /** Forge chunk unload hook: the loaded component changed, drop the cache. */
    public static void onChunkUnload(ChunkEvent.Unload event) {
        invalidate(event.getLevel());
        if (event.getLevel() instanceof ServerLevel server) {
            ChunkPos pos = event.getChunk().getPos();
            PortMarks.get(server).forgetChunk(pos.x, pos.z);
        }
    }

    /** Forge level unload hook: release the cache of that dimension. */
    public static void onLevelUnload(LevelEvent.Unload event) {
        invalidate(event.getLevel());
        if (event.getLevel() instanceof ServerLevel server) {
            PENDING_CHUNKS.removeIf(pending -> pending.level() == server);
        }
    }

    /** Processes queued chunk-load connection refreshes at the end of the server tick. */
    public static void onServerTick(TickEvent.ServerTickEvent event) {
        if (event.phase != TickEvent.Phase.END) {
            return;
        }
        PendingChunk pending;
        while ((pending = PENDING_CHUNKS.poll()) != null) {
            refreshConnectionsInChunk(pending.level(), pending.pos());
        }
        if (event.getServer() != null && event.getServer().getTickCount() % 10 == 0) {
            for (ServerLevel level : event.getServer().getAllLevels()) {
                for (BlockPos cleared : PortMarks.get(level).prune()) {
                    PipeBlock.refreshVisualsAround(level, cleared);
                }
            }
        }
    }

    /**
     * On a freshly loaded chunk, fix pipe connections around its pipes. A pipe
     * placed while the neighbour chunk was unloaded could not see that
     * neighbour and stayed disconnected; this reconnects both sides without
     * ever forcing a chunk load.
     */
    private static void refreshConnectionsInChunk(ServerLevel level, ChunkPos chunkPos) {
        LevelChunk chunk = level.getChunkSource().getChunkNow(chunkPos.x, chunkPos.z);
        if (chunk == null) {
            return;
        }
        for (BlockPos pipePos : new ArrayList<>(chunk.getBlockEntities().keySet())) {
            if (!level.isLoaded(pipePos)
                || !(level.getBlockEntity(pipePos) instanceof PipeBlockEntity)) {
                continue;
            }
            PipeBlock.refreshConnectionsAround(level, pipePos);
        }
        invalidate(level);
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
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            for (Node next : undirectedPipeNeighbors(current, state, component.traversalTier)) {
                if (!allowed.contains(next) || distances.containsKey(next)
                    || !next.level().isLoaded(next.pos())) {
                    continue;
                }
                BlockState nextState = next.level().getBlockState(next.pos());
                if (!(nextState.getBlock() instanceof PipeBlock)) {
                    continue;
                }
                distances.put(next, nextDistance);
                queue.add(next);
            }
        }
        return distances;
    }

    private static int maxOxidation(List<Node> pipes) {
        int max = 0;
        for (Node pipe : pipes) {
            if (!pipe.level().isLoaded(pipe.pos())) {
                continue;
            }
            BlockState state = pipe.level().getBlockState(pipe.pos());
            if (state.getBlock() instanceof PipeBlock block && block.tier() == PipeTier.COPPER
                && state.hasProperty(PipeBlock.OXIDATION)) {
                max = Math.max(max, state.getValue(PipeBlock.OXIDATION).stage());
            }
        }
        return max;
    }

    private static String trimNumber(double value) {
        if (Math.abs(value - Math.rint(value)) < 0.0001) {
            return Long.toString(Math.round(value));
        }
        return String.format(java.util.Locale.ROOT, "%.2f", value);
    }

    /** Resumen ligero de la red para Jade (H8-F8: cuello de botella y red mixta). */
    public record NetworkSnapshot(PipeTier tier, PipeThickness thickness, int perCycle,
                                  double perSecond, boolean mixed, boolean ironRoundRobin,
                                  int pipes) {
    }

    public static NetworkSnapshot snapshot(ServerLevel level, BlockPos origin) {
        Component component = componentAt(new Node(level, origin));
        return new NetworkSnapshot(component.tier, component.thickness, component.effectivePerCycle,
            component.effectivePerSecond, component.mixed, component.ironRoundRobin,
            component.pipes.size());
    }

    /** Human-readable network dump for /linepipes info. */
    public static List<String> describe(ServerLevel level, BlockPos origin) {
        Component component = componentAt(new Node(level, origin));
        List<Node> pipes = component.pipes;
        List<String> lines = new ArrayList<>();
        if (pipes.isEmpty()) {
            lines.add("No hay tuberias en " + origin.toShortString());
            return lines;
        }
        Node controllerNode = component.controller;
        BlockPos controller = controllerNode.pos();
        PipeTier networkTier = component.tier;
        PipeThickness thickness = component.thickness;
        int perCycle = component.effectivePerCycle;
        int perSecondNominal = (component.mixed || component.coupled)
            ? (int) Math.round(component.effectivePerSecond)
            : perCycle * (20 / LinePipes.TRANSFER_INTERVAL);
        Map<Node, Integer> distances = distances(controllerNode, pipes, component);
        List<Port> ports = collectPorts(pipes, distances);
        String extra = "";
        if (networkTier == PipeTier.COPPER) {
            int stage = maxOxidation(pipes);
            CopperOxidation oxidation = CopperOxidation.byStage(stage);
            BlockState originState = level.getBlockState(origin);
            boolean waxed = originState.getBlock() instanceof PipeBlock
                && originState.hasProperty(PipeBlock.WAXED) && originState.getValue(PipeBlock.WAXED);
            int ticks = oxidation.cycleTicks();
            double effective = (double) perCycle * 20.0 / ticks;
            extra = " · oxidacion " + oxidation.id() + (waxed ? " (encerada)" : "")
                + ", ciclo " + ticks + " ticks, " + trimNumber(effective) + " items/s efectivos";
        } else if (networkTier == PipeTier.GOLD) {
            extra = " · impulso x" + (LinePipes.TRANSFER_INTERVAL / PipeTier.GOLD_IMPULSE_TICKS)
                + ": ciclo " + PipeTier.GOLD_IMPULSE_TICKS + " ticks, "
                + networkTier.itemsPerSecondAtThickness(thickness.multiplier()) + " items/s efectivos";
        }
        PipeBlockEntity controllerPipe = controllerNode.level().getBlockEntity(controller) instanceof PipeBlockEntity p
            ? p : null;
        int bufferCount = controllerPipe == null ? 0 : controllerPipe.bufferCount();
        int bufferCapacity = controllerPipe == null ? thickness.bufferCapacity() : controllerPipe.bufferCapacity();
        String mixedNote = component.mixed
            ? " · red mixta (cuello de botella " + networkTier.id() + " " + thickness.id() + ")" : "";
        lines.add("Red de " + pipes.size() + " tubos, controlador en " + controller.toShortString()
            + " (tier " + networkTier.id() + ", " + perCycle + " items/ciclo, "
            + perSecondNominal + " items/s) · grosor " + thickness.id()
            + " · buffer " + bufferCount + "/" + bufferCapacity + extra + mixedNote);
        lines.add("Puertos: " + ports.size());
        if (component.ironRoundRobin
            && component.dispatcher.level().getBlockEntity(component.dispatcher.pos()) instanceof PipeBlockEntity dispatcher) {
            lines.add("Round-Robin Hierro: turno " + dispatcher.roundRobinTurn()
                + " (prioridad/orden fijan el anillo; todas las salidas validas reciben turnos iguales)");
        }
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
                + " prio " + port.priority
                + " orden " + port.order
                + " dist " + port.distance
                + String.format(" lleno %.0f%%", port.fillRatio() * 100.0)
                + " reglas " + port.owner.rules(port.face).size()
                + " filtroExtraer[" + port.owner.extractFilter(port.face).summary() + "]"
                + " filtroMeter[" + port.owner.insertFilter(port.face).summary() + "]"
                + " puerto " + port.portTier.id() + " (" + port.portTier.filterSlots() + " slots)");
        }
        for (Node pipeNode : pipes) {
            if (!pipeNode.level().isLoaded(pipeNode.pos())) {
                continue;
            }
            BlockState pipeState = pipeNode.level().getBlockState(pipeNode.pos());
            if (pipeNode.level().getBlockEntity(pipeNode.pos()) instanceof PipeBlockEntity couponOwner) {
                for (Direction face : Direction.values()) {
                    int ct = couponOwner.couplingTier(face);
                    if (ct <= 0) {
                        continue;
                    }
                    BlockPos otherPos = pipeNode.pos().relative(face);
                    BlockState otherState = pipeNode.level().getBlockState(otherPos);
                    if (pipeState.getBlock() instanceof PipeBlock aPipe
                        && otherState.getBlock() instanceof PipeBlock bPipe) {
                        lines.add("  Acople item T" + ct + " en " + pipeNode.pos().toShortString()
                            + " cara " + face.getName() + ": " + aPipe.tier().id() + " "
                            + aPipe.thickness().id() + " <-> " + bPipe.tier().id() + " "
                            + bPipe.thickness().id());
                    }
                }
            }
            if (pipeState.getBlock() instanceof WirelessPipeBlock wireless
                && pipeNode.level().getBlockEntity(pipeNode.pos()) instanceof PipeBlockEntity pipeEntity) {
                GlobalPos peer = pipeEntity.wirelessPeer();
                String peerText = peer == null ? "sin pareja" : WirelessLinks.formatPos(peer);
                WirelessLinks.LinkStatus linkStatus = WirelessLinks.status(
                    pipeNode.level(), pipeNode.pos(), pipeEntity);
                lines.add("  Inalambrica " + wireless.range().id() + " en " + pipeNode.pos().toShortString()
                    + " (dim " + pipeNode.level().dimension().location() + "): enlace " + peerText
                    + ", estado " + linkStatus.id());
            }
        }
        return lines;
    }
}
