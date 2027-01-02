package com.connie.linepipes;

import net.minecraft.core.Direction;

/**
 * Logic gate evaluation engine (H10-F2..F4). Filled in progressively per
 * phase; F1 only keeps the removal hook so no state is left behind.
 */
final class GateEngine {
    private GateEngine() {
    }

    static void onGateRemoved(PipeBlockEntity pipe, Direction face, GateState removed) {
        removed.setActive(false);
        removed.setOutput(0);
        if (pipe.getLevel() instanceof net.minecraft.server.level.ServerLevel server) {
            server.updateNeighborsAt(pipe.getBlockPos(), pipe.getBlockState().getBlock());
        }
    }

    static void evaluateNow(PipeBlockEntity pipe, Direction face) {
        // F2 fills in condition/action evaluation.
    }
}
