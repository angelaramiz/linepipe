package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;

/**
 * Netherite signal cables between gates (H10-F3). Filled in F3; this class
 * already centralises the cycle-safe signal lookup used by CABLE_SIGNAL.
 */
final class SignalCables {
    private SignalCables() {
    }

    static int receivesSignal(ServerLevel level, BlockPos gatePos, Direction face) {
        return SignalCablesImpl.receivesSignal(level, gatePos, face);
    }

    static void onCableChanged(ServerLevel level, BlockPos cablePos) {
        SignalCablesImpl.onCableChanged(level, cablePos);
    }
}
