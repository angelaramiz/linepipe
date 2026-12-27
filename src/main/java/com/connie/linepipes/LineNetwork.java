package com.connie.linepipes;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Containers;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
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
 * wrench steers the line. The face mode and the port marker still decide
 * whether a port may pull, push or is off.
 *
 * <p>Each item is sent to the best reachable outlet by: priority, existing
 * stock (fills one station before moving to the next), free space, line order
 * and pipe distance. That is what turns a bundle of pipes into a dispatcher
 * for a multi-purpose line.
 */
public final class LineNetwork {
    private LineNetwork() {
    }

    /** One inventory connected to one pipe face. */
    static final class Port {
        final BlockPos pipe;
        final Direction face;
        final BlockPos inventoryPos;
        final IItemHandler handler;
        final PortMode mode;
        /** Role stamped on the inventory, or null when unmarked. */
        @Nullable
        final PortRole mark;
        final int priority;
        final int order;
        final int distance;
        final PipeBlockEntity owner;
        /** Arrow of this arm: in points into the junction, out away from it. */
        final FlowArrow arrow;

        Port(BlockPos pipe, Direction face, BlockPos inventoryPos, IItemHandler handler,
             PortMode mode, @Nullable PortRole mark, int priority, int order, int distance,
             PipeBlockEntity owner, FlowArrow arrow) {
            this.pipe = pipe;
            this.face = face;
            this.inventoryPos = inventoryPos;
            this.handler = handler;
            this.mode = mode;
            this.mark = mark;
            this.priority = priority;
            this.order = order;
            this.distance = distance;
            this.owner = owner;
            this.arrow = arrow;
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
            int stackLimit = Math.min(stack.getMaxStackSize(), 64);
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

    /** Ticked every cycle by the lowest pipe of a network. */
    static void serve(ServerLevel level, BlockPos start, PipeBlockEntity self) {
        List<BlockPos> pipes = collectPipes(level, start);
        if (pipes.isEmpty()) {
            return;
        }
        BlockPos controller = Collections.min(pipes);
        if (!controller.equals(start)) {
            return;
        }
        run(level, controller, self, pipes);
    }

    /** Forces one dispatch cycle. Used by /linepipes run. */
    public static int force(ServerLevel level, BlockPos origin) {
        List<BlockPos> pipes = collectPipes(level, origin);
        if (pipes.isEmpty()) {
            return 0;
        }
        BlockPos controller = Collections.min(pipes);
        if (!(level.getBlockEntity(controller) instanceof PipeBlockEntity be)) {
            return 0;
        }
        return run(level, controller, be, pipes);
    }

    private static int run(ServerLevel level, BlockPos controller, PipeBlockEntity be, List<BlockPos> pipes) {
        Map<BlockPos, Integer> distances = distances(level, controller, pipes);
        List<Port> ports = collectPorts(level, pipes, distances);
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
        if (sources.isEmpty()) {
            return 0;
        }
        // Items only reach outlets whose pipes can be reached following arrows.
        Map<BlockPos, List<BlockPos>> edges = directedEdges(level, pipes);
        Map<BlockPos, Set<BlockPos>> reachableByPipe = new HashMap<>();
        int cursor = Math.floorMod(be.cursor(), sources.size());
        for (int index = 0; index < sources.size() && moved < LinePipes.MAX_MOVES_PER_CYCLE; index++) {
            Port source = sources.get((cursor + index) % sources.size());
            Set<BlockPos> reachable = reachableByPipe.computeIfAbsent(
                source.pipe, start -> reachableFrom(start, edges));
            moved += transferFrom(level, source, ports, reachable);
        }
        be.setCursor(be.cursor() + 1);
        be.setLastMoved(moved);
        return moved;
    }

    /**
     * Pipes each pipe can deliver to following the arrows. The joint between
     * two pipes is open only when the arrow of the first arm leaves its
     * junction (out) and the facing arrow of the second enters its own (in).
     */
    private static Map<BlockPos, List<BlockPos>> directedEdges(ServerLevel level, List<BlockPos> pipes) {
        Set<BlockPos> allowed = new HashSet<>(pipes);
        Map<BlockPos, List<BlockPos>> edges = new HashMap<>();
        for (BlockPos pipePos : pipes) {
            List<BlockPos> next = new ArrayList<>();
            BlockState state = level.getBlockState(pipePos);
            if (state.getBlock() instanceof PipeBlock) {
                for (Direction direction : Direction.values()) {
                    if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                        continue;
                    }
                    BlockPos neighbourPos = pipePos.relative(direction);
                    if (!allowed.contains(neighbourPos)) {
                        continue;
                    }
                    BlockState neighbourState = level.getBlockState(neighbourPos);
                    if (!(neighbourState.getBlock() instanceof PipeBlock)) {
                        continue;
                    }
                    FlowArrow leaving = state.getValue(PipeBlock.ARROWS.get(direction));
                    FlowArrow entering = neighbourState.getValue(
                        PipeBlock.ARROWS.get(direction.getOpposite()));
                    if (leaving == FlowArrow.OUT && entering == FlowArrow.IN) {
                        next.add(neighbourPos);
                    }
                }
            }
            edges.put(pipePos, next);
        }
        return edges;
    }

    private static Set<BlockPos> reachableFrom(BlockPos start, Map<BlockPos, List<BlockPos>> edges) {
        Set<BlockPos> seen = new HashSet<>();
        ArrayDeque<BlockPos> queue = new ArrayDeque<>();
        seen.add(start);
        queue.add(start);
        while (!queue.isEmpty()) {
            BlockPos current = queue.poll();
            for (BlockPos next : edges.getOrDefault(current, List.of())) {
                if (seen.add(next)) {
                    queue.add(next);
                }
            }
        }
        return seen;
    }

    private static int transferFrom(ServerLevel level, Port source, List<Port> ports,
                                    Set<BlockPos> reachable) {
        IItemHandler handler = source.handler;
        int moved = 0;
        for (int slot = 0; slot < handler.getSlots() && moved < LinePipes.MAX_MOVES_PER_CYCLE; slot++) {
            ItemStack stack = handler.getStackInSlot(slot);
            if (stack.isEmpty()) {
                continue;
            }
            if (!source.owner.extractFilter(source.face).allows(stack)) {
                continue;
            }
            // Try every valid destination in score order: if the best one
            // rejects the item when simulated, the next one gets a chance.
            for (Port destination : destinations(ports, source, stack, reachable)) {
                int amount = Math.min(Math.min(stack.getCount(), LinePipes.MAX_BATCH),
                    destination.freeSpaceFor(stack));
                if (amount <= 0) {
                    continue;
                }
                ItemStack simulated = handler.extractItem(slot, amount, true);
                if (simulated.isEmpty()) {
                    break;
                }
                ItemStack rejected = insertAll(destination.handler, simulated, true);
                int accepted = simulated.getCount() - rejected.getCount();
                if (accepted <= 0) {
                    continue;
                }
                ItemStack taken = handler.extractItem(slot, accepted, false);
                if (taken.isEmpty()) {
                    continue;
                }
                ItemStack leftover = insertAll(destination.handler, taken, false);
                if (!leftover.isEmpty()) {
                    ItemStack back = insertAll(handler, leftover, false);
                    if (!back.isEmpty()) {
                        Containers.dropItemStack(level, source.inventoryPos.getX() + 0.5,
                            source.inventoryPos.getY() + 1.0, source.inventoryPos.getZ() + 0.5, back);
                    }
                }
                moved += taken.getCount() - leftover.getCount();
                break;
            }
        }
        return moved;
    }

    /**
     * Valid destinations for this stack, best score first. Valid means: it can
     * sink, it is reachable following the arrows, it is not the source itself,
     * the face and port filters allow the item, and it reports usable room.
     */
    private static List<Port> destinations(List<Port> ports, Port source, ItemStack stack,
                                           Set<BlockPos> reachable) {
        List<Port> candidates = new ArrayList<>();
        for (Port port : ports) {
            if (!port.canSink()) {
                continue;
            }
            if (!reachable.contains(port.pipe)) {
                continue;
            }
            if (port.inventoryPos.equals(source.inventoryPos)) {
                continue;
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
        // List.sort is stable: equal scores keep the network order.
        candidates.sort((left, right) -> Long.compare(score(right, stack), score(left, stack)));
        return candidates;
    }

    private static long score(Port port, ItemStack stack) {
        return (long) port.priority * 1_000_000L
            + (port.holds(stack) ? 100_000L : 0L)
            + (long) ((1.0 - port.fillRatio()) * 10_000.0)
            - (long) port.order * 1_000L
            - (long) port.distance * 10L;
    }

    private static ItemStack insertAll(IItemHandler handler, ItemStack stack, boolean simulate) {
        ItemStack remaining = stack.copy();
        for (int slot = 0; slot < handler.getSlots() && !remaining.isEmpty(); slot++) {
            remaining = handler.insertItem(slot, remaining, simulate);
        }
        return remaining;
    }

    private static List<Port> collectPorts(ServerLevel level, List<BlockPos> pipes,
                                           Map<BlockPos, Integer> distances) {
        List<Port> ports = new ArrayList<>();
        PortMarks marks = PortMarks.get(level);
        Set<BlockPos> seenInventories = new HashSet<>();
        for (BlockPos pipePos : pipes) {
            BlockState state = level.getBlockState(pipePos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity owner)) {
                continue;
            }
            for (Direction direction : Direction.values()) {
                if (!owner.hasPort(direction)) {
                    continue;
                }
                if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                    continue;
                }
                BlockPos neighbourPos = pipePos.relative(direction);
                if (level.getBlockState(neighbourPos).getBlock() instanceof PipeBlock) {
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
                if (!seenInventories.add(neighbourPos)) {
                    continue;
                }
                // The marker is an add-on on the inventory itself: it stamps the
                // whole block as source or destination, whatever the face says.
                PortRole mark = marks.roleAt(neighbourPos);
                PortMode effective = mark == null ? mode : mark.asMode();
                FlowArrow arrow = state.getValue(PipeBlock.ARROWS.get(direction));
                ports.add(new Port(pipePos, direction, neighbourPos, handler, effective, mark,
                    owner.priority(direction), owner.order(direction),
                    distances.getOrDefault(pipePos, 0), owner, arrow));
            }
        }
        return ports;
    }

    static List<BlockPos> collectPipes(ServerLevel level, BlockPos start) {
        List<BlockPos> pipes = new ArrayList<>();
        Set<BlockPos> seen = new HashSet<>();
        ArrayDeque<BlockPos> queue = new ArrayDeque<>();
        queue.add(start);
        seen.add(start);
        while (!queue.isEmpty()) {
            BlockPos current = queue.poll();
            BlockState state = level.getBlockState(current);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            pipes.add(current);
            for (Direction direction : Direction.values()) {
                if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                    continue;
                }
                BlockPos next = current.relative(direction);
                if (!seen.add(next)) {
                    continue;
                }
                if (level.getBlockState(next).getBlock() instanceof PipeBlock) {
                    queue.add(next);
                }
            }
        }
        return pipes;
    }

    private static Map<BlockPos, Integer> distances(ServerLevel level, BlockPos start, List<BlockPos> pipes) {
        Set<BlockPos> allowed = new HashSet<>(pipes);
        Map<BlockPos, Integer> distances = new HashMap<>();
        ArrayDeque<BlockPos> queue = new ArrayDeque<>();
        queue.add(start);
        distances.put(start, 0);
        while (!queue.isEmpty()) {
            BlockPos current = queue.poll();
            int nextDistance = distances.get(current) + 1;
            BlockState state = level.getBlockState(current);
            for (Direction direction : Direction.values()) {
                if (!state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                    continue;
                }
                BlockPos next = current.relative(direction);
                if (!allowed.contains(next) || distances.containsKey(next)) {
                    continue;
                }
                distances.put(next, nextDistance);
                queue.add(next);
            }
        }
        return distances;
    }

    /** Human-readable network dump for /linepipes info. */
    public static List<String> describe(ServerLevel level, BlockPos origin) {
        List<BlockPos> pipes = collectPipes(level, origin);
        List<String> lines = new ArrayList<>();
        if (pipes.isEmpty()) {
            lines.add("No hay tuberias en " + origin.toShortString());
            return lines;
        }
        BlockPos controller = Collections.min(pipes);
        Map<BlockPos, Integer> distances = distances(level, controller, pipes);
        List<Port> ports = collectPorts(level, pipes, distances);
        lines.add("Red de " + pipes.size() + " tubos, controlador en " + controller.toShortString());
        lines.add("Puertos: " + ports.size());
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
                + " filtroMeter[" + port.owner.insertFilter(port.face).summary() + "]");
        }
        return lines;
    }
}
