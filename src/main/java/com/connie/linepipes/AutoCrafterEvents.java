package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import net.minecraft.core.BlockPos;
import net.minecraft.core.GlobalPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraftforge.event.TickEvent;

/**
 * Event wake-up + slow backup poll for resting autocrafters (H10-F9).
 *
 * <p>When a batch finishes or nothing is needed, the autocrafter sets its
 * blockstate {@code active=false}; the block then has NO ticker at all. It
 * wakes immediately on block/neighbor events, promise fulfilled/invalidated
 * notifications and gate/cable changes; a slow backup poll (config
 * {@code autocrafterIdlePollTicks}, default 100 ticks = 5 s) re-checks resting
 * autocrafters to catch external destination inventory edits (chests have no
 * content-change callback in vanilla).
 */
final class AutoCrafterEvents {
    private static final Set<GlobalPos> SLEEPING = ConcurrentHashMap.newKeySet();
    private static final ConcurrentLinkedQueue<GlobalPos> PENDING_WAKE = new ConcurrentLinkedQueue<>();
    private static final Set<GlobalPos> PENDING_CONTROLLER_REFRESH = ConcurrentHashMap.newKeySet();
    private static volatile boolean promisesChanged;

    private AutoCrafterEvents() {
    }

    static void registerSleeping(ServerLevel level, BlockPos pos) {
        SLEEPING.add(GlobalPos.of(level.dimension(), pos.immutable()));
    }

    static void unregister(ServerLevel level, BlockPos pos) {
        SLEEPING.remove(GlobalPos.of(level.dimension(), pos.immutable()));
    }

    static void requestWake(ServerLevel level, BlockPos pos) {
        PENDING_WAKE.add(GlobalPos.of(level.dimension(), pos.immutable()));
    }

    static void requestControllerRefresh(ServerLevel level, BlockPos pos) {
        PENDING_CONTROLLER_REFRESH.add(GlobalPos.of(level.dimension(), pos.immutable()));
    }

    static void signalPromiseChanged() {
        promisesChanged = true;
    }

    static void signalGateChanged(MinecraftServer server) {
        if (server != null) {
            promisesChanged = true;
        }
    }

    static int sleepingCount() {
        return SLEEPING.size();
    }

    static void clear() {
        SLEEPING.clear();
        PENDING_WAKE.clear();
        PENDING_CONTROLLER_REFRESH.clear();
        promisesChanged = false;
    }

    static void onServerTick(TickEvent.ServerTickEvent event) {
        if (event.phase != TickEvent.Phase.END) {
            return;
        }
        MinecraftServer server = event.getServer();
        if (server == null) {
            return;
        }
        if (!PENDING_CONTROLLER_REFRESH.isEmpty()) {
            List<GlobalPos> refresh = new ArrayList<>(PENDING_CONTROLLER_REFRESH);
            PENDING_CONTROLLER_REFRESH.clear();
            for (GlobalPos key : refresh) {
                ServerLevel level = server.getLevel(key.dimension());
                if (level == null || !level.isLoaded(key.pos())) {
                    continue;
                }
                if (level.getBlockEntity(key.pos()) instanceof RecipeControllerBlockEntity controller) {
                    controller.refreshDetection();
                }
            }
        }
        GlobalPos pending;
        while ((pending = PENDING_WAKE.poll()) != null) {
            ServerLevel level = server.getLevel(pending.dimension());
            if (level == null || !level.isLoaded(pending.pos())) {
                continue;
            }
            if (level.getBlockEntity(pending.pos()) instanceof AutoCrafterPipeBlockEntity be) {
                be.wake(level, "event");
            }
        }
        if (promisesChanged) {
            promisesChanged = false;
            wakeSleeping(server, true);
        }
        int poll = LinePipesConfig.autoCrafterIdlePollTicks();
        if (poll > 0 && server.getTickCount() % poll == 0) {
            wakeSleeping(server, false);
        }
    }

    private static void wakeSleeping(MinecraftServer server, boolean promiseEvent) {
        if (SLEEPING.isEmpty()) {
            return;
        }
        List<GlobalPos> snapshot = new ArrayList<>(SLEEPING);
        for (GlobalPos key : snapshot) {
            ServerLevel level = server.getLevel(key.dimension());
            if (level == null || !level.isLoaded(key.pos())) {
                continue;
            }
            if (!(level.getBlockEntity(key.pos()) instanceof AutoCrafterPipeBlockEntity be)) {
                SLEEPING.remove(key);
                continue;
            }
            if (be.activeBatch() != null
                || AutoCrafterEngine.pollNeedsWake(level, key.pos(), be)) {
                be.wake(level, promiseEvent ? "promise" : "poll");
            }
        }
    }
}
