package com.connie.linepipes;

import java.util.ArrayDeque;
import java.util.HashSet;
import java.util.Set;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Cycle-safe Netherite signal cable propagation (H10-F3 / H9-F3).
 * The lookup is an iterative BFS over adjacent cable blocks with a visited
 * set and a hard node cap (4096). Every connected Netherite gate output is
 * collected, excluding the querying gate's own pipe to avoid self-feedback.
 * Cycles between gates therefore terminate and never block the server.
 */
final class SignalCablesImpl {
    static final int MAX_CABLE_NODES = 4096;

    private SignalCablesImpl() {
    }

    static int receivesSignal(ServerLevel level, BlockPos gatePos, Direction face) {
        ArrayDeque<BlockPos> queue = new ArrayDeque<>();
        Set<BlockPos> seen = new HashSet<>();
        for (Direction dir : Direction.values()) {
            BlockPos neighbor = gatePos.relative(dir);
            if (SignalCableBlock.isCable(level, neighbor)) {
                queue.add(neighbor.immutable());
            }
        }
        if (queue.isEmpty()) {
            return 0;
        }
        int best = 0;
        Set<Long> pipes = new HashSet<>();
        while (!queue.isEmpty() && seen.size() < MAX_CABLE_NODES) {
            BlockPos cable = queue.poll();
            if (!seen.add(cable)) {
                continue;
            }
            if (!level.isLoaded(cable)) {
                continue;
            }
            for (Direction dir : Direction.values()) {
                BlockPos next = cable.relative(dir);
                if (!level.isLoaded(next)) {
                    continue;
                }
                if (SignalCableBlock.isCable(level, next)) {
                    if (!seen.contains(next)) {
                        queue.add(next.immutable());
                    }
                    continue;
                }
                if (next.equals(gatePos) || !pipes.add(next.asLong())) {
                    continue;
                }
                if (level.getBlockEntity(next) instanceof PipeBlockEntity pipe) {
                    best = Math.max(best, SignalCablesImpl.outgoingSignal(pipe));
                }
            }
        }
        return best;
    }

    /** Maximum outgoing signal of Netherite gates installed on a pipe. */
    static int outgoingSignal(PipeBlockEntity pipe) {
        int best = 0;
        for (Direction dir : Direction.values()) {
            GateState gate = pipe.gate(dir);
            if (gate != null && gate.tier().supportsCables() && gate.output() > best) {
                best = gate.output();
            }
        }
        return best;
    }

    static void onCableChanged(ServerLevel level, BlockPos cablePos) {
        Set<Long> evaluated = new HashSet<>();
        notifyPipe(level, cablePos, evaluated);
        ArrayDeque<BlockPos> queue = new ArrayDeque<>();
        Set<BlockPos> seen = new HashSet<>();
        seen.add(cablePos);
        for (Direction dir : Direction.values()) {
            BlockPos neighbor = cablePos.relative(dir);
            if (SignalCableBlock.isCable(level, neighbor)) {
                queue.add(neighbor.immutable());
            } else {
                notifyPipe(level, neighbor, evaluated);
            }
        }
        while (!queue.isEmpty() && seen.size() < MAX_CABLE_NODES) {
            BlockPos cable = queue.poll();
            if (!seen.add(cable)) {
                continue;
            }
            for (Direction dir : Direction.values()) {
                BlockPos next = cable.relative(dir);
                if (SignalCableBlock.isCable(level, next)) {
                    if (!seen.contains(next)) {
                        queue.add(next.immutable());
                    }
                } else {
                    notifyPipe(level, next, evaluated);
                }
            }
        }
    }

    private static void notifyPipe(ServerLevel level, BlockPos pos, Set<Long> evaluated) {
        if (!level.isLoaded(pos)) {
            return;
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) || !pipe.hasGates()) {
            return;
        }
        if (!evaluated.add(pos.asLong())) {
            return;
        }
        GateEngine.evaluateAll(pipe);
    }
}
