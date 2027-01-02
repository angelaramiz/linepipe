package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.fluids.FluidStack;
import net.minecraftforge.fluids.capability.IFluidHandler;
import net.minecraftforge.items.IItemHandler;

/**
 * Logic gate condition/action engine (H10-F2, H9-F2).
 *
 * <p>Supported conditions: full/empty adjacent inventory, tank percentage,
 * redstone input, items passing through the pipe and (F4) item count above a
 * threshold using the gate's ghost filter. Supported actions: disable/enable
 * the pipe, change the port mode of the gate face and emit redstone.
 *
 * <p>The server enforces each tier's condition limit and feature flags
 * (AND/OR, timer, latch, NOT, cables). Timer and latch state live in
 * {@link GateState} and persist in NBT.
 */
final class GateEngine {
    private static final int IDLE_EVAL_INTERVAL = 2;

    private GateEngine() {
    }

    static void tick(ServerLevel level, BlockPos pos, PipeBlockEntity pipe) {
        if (!pipe.hasGates()) {
            return;
        }
        long now = level.getGameTime();
        for (Direction face : Direction.values()) {
            GateState gate = pipe.gate(face);
            if (gate != null) {
                maybeEvaluate(level, pos, pipe, face, gate, now, false);
            }
        }
    }

    static void onNeighborChanged(ServerLevel level, BlockPos pos, PipeBlockEntity pipe) {
        if (!pipe.hasGates()) {
            return;
        }
        long now = level.getGameTime();
        for (Direction face : Direction.values()) {
            GateState gate = pipe.gate(face);
            if (gate != null) {
                maybeEvaluate(level, pos, pipe, face, gate, now, false);
            }
        }
    }

    static void evaluateNow(PipeBlockEntity pipe, Direction face) {
        GateState gate = pipe.gate(face);
        if (gate == null || !(pipe.getLevel() instanceof ServerLevel level)) {
            return;
        }
        evaluateInternal(level, pipe.getBlockPos(), pipe, face, gate, level.getGameTime());
    }

    /** Re-evaluates every gate of the pipe (config changes, commands). */
    static void evaluateAll(PipeBlockEntity pipe) {
        if (!(pipe.getLevel() instanceof ServerLevel level)) {
            return;
        }
        long now = level.getGameTime();
        for (Direction face : Direction.values()) {
            GateState gate = pipe.gate(face);
            if (gate != null) {
                evaluateInternal(level, pipe.getBlockPos(), pipe, face, gate, now);
            }
        }
        recomputeBlocked(pipe, true);
    }

    private static void maybeEvaluate(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                      Direction face, GateState gate, long now, boolean force) {
        long interval = gate.timerEnabled() ? Math.max(1, gate.timerTicks()) : IDLE_EVAL_INTERVAL;
        long last = gate.lastEvalTick();
        if (!force && last != Long.MIN_VALUE && now - last < interval) {
            return;
        }
        evaluateInternal(level, pos, pipe, face, gate, now);
    }

    private static void evaluateInternal(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                         Direction face, GateState gate, long now) {
        gate.setLastEvalTick(now);
        boolean raw = evaluateConditions(level, pos, pipe, face, gate);

        boolean result = raw;
        if (gate.latchEnabled()) {
            if (raw) {
                gate.setLatched(true);
            }
            result = gate.latched();
        } else {
            gate.setLatched(false);
        }
        gate.setLastConditionResult(raw);
        boolean activeBefore = gate.active();
        gate.setActive(result);

        GateAction action = gate.action();
        int wantedOutput = result && action.type() == GateAction.Type.EMIT_REDSTONE
            ? action.power() : 0;
        boolean outputChanged = gate.output() != wantedOutput;
        gate.setOutput(wantedOutput);

        boolean modeChanged = false;
        if (action.type() == GateAction.Type.SET_PORT_MODE) {
            if (result) {
                if (!gate.modeActionApplied()) {
                    gate.setModeBeforeAction(pipe.mode(face).id());
                    gate.setModeActionApplied(true);
                }
                PortMode target = action.parsedMode();
                if (pipe.mode(face) != target) {
                    pipe.setMode(face, target);
                    modeChanged = true;
                }
            } else if (gate.modeActionApplied()) {
                PortMode previous = PortMode.byName(gate.modeBeforeAction());
                if (previous != null && pipe.mode(face) != previous) {
                    pipe.setMode(face, previous);
                    modeChanged = true;
                }
                gate.setModeActionApplied(false);
            }
        } else if (gate.modeActionApplied()) {
            PortMode previous = PortMode.byName(gate.modeBeforeAction());
            if (previous != null && pipe.mode(face) != previous) {
                pipe.setMode(face, previous);
                modeChanged = true;
            }
            gate.setModeActionApplied(false);
        }

        boolean blockedChanged = recomputeBlocked(pipe, false);
        boolean changed = activeBefore != result || outputChanged || modeChanged || blockedChanged;
        if (changed) {
            pipe.syncGateState();
            BlockState state = level.getBlockState(pos);
            if (state.getBlock() instanceof PipeBlock) {
                level.updateNeighborsAt(pos, state.getBlock());
            }
            for (Direction direction : Direction.values()) {
                BlockState neighbor = level.getBlockState(pos.relative(direction));
                if (!neighbor.isAir()) {
                    level.updateNeighborsAt(pos.relative(direction), neighbor.getBlock());
                }
            }
        }
    }

    private static boolean recomputeBlocked(PipeBlockEntity pipe, boolean notify) {
        boolean disable = false;
        boolean enable = false;
        for (Direction direction : Direction.values()) {
            GateState gate = pipe.gate(direction);
            if (gate == null || !gate.active()) {
                continue;
            }
            if (gate.action().type() == GateAction.Type.DISABLE_PIPE) {
                disable = true;
            } else if (gate.action().type() == GateAction.Type.ENABLE_PIPE) {
                enable = true;
            }
        }
        boolean blocked = disable && !enable;
        boolean changed = pipe.isGateBlocked() != blocked;
        pipe.setGateBlocked(blocked);
        if (changed && notify && pipe.getLevel() instanceof ServerLevel level) {
            pipe.syncGateState();
            BlockState state = level.getBlockState(pipe.getBlockPos());
            if (state.getBlock() instanceof PipeBlock) {
                level.updateNeighborsAt(pipe.getBlockPos(), state.getBlock());
            }
        }
        return changed;
    }

    static boolean evaluateConditions(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                      Direction face, GateState gate) {
        boolean hasAny = false;
        boolean all = true;
        boolean any = false;
        int limit = gate.tier().maxConditions();
        for (int i = 0; i < gate.conditionCount() && i < limit; i++) {
            GateCondition condition = gate.condition(i);
            if (condition == null || !condition.enabled()) {
                continue;
            }
            hasAny = true;
            boolean value = evaluateCondition(level, pos, pipe, face, gate, condition);
            if (condition.negate() && gate.tier().supportsNot()) {
                value = !value;
            }
            all = all && value;
            any = any || value;
        }
        if (!hasAny) {
            return false;
        }
        return gate.useAnd() ? all : any;
    }

    static boolean evaluateCondition(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                     Direction face, GateState gate, GateCondition condition) {
        BlockPos neighborPos = pos.relative(face);
        int threshold = condition.threshold();
        switch (condition.type()) {
            case INVENTORY_FULL: {
                IItemHandler handler = itemHandler(level, neighborPos, face);
                return handler != null && inventoryFull(handler);
            }
            case INVENTORY_EMPTY: {
                IItemHandler handler = itemHandler(level, neighborPos, face);
                return handler != null && inventoryEmpty(handler);
            }
            case TANK_PERCENT_ABOVE: {
                int percent = tankPercent(level, neighborPos, face);
                return percent >= 0 && percent > threshold;
            }
            case TANK_PERCENT_BELOW: {
                int percent = tankPercent(level, neighborPos, face);
                return percent >= 0 && percent < threshold;
            }
            case REDSTONE_IN: {
                int signal = level.getBestNeighborSignal(pos);
                return signal >= Math.max(1, threshold);
            }
            case ITEMS_PASSING: {
                return pipe.transitCount() >= Math.max(1, threshold);
            }
            case ITEM_ABOVE:
            case ITEM_BELOW: {
                IItemHandler handler = itemHandler(level, neighborPos, face);
                if (handler == null) {
                    return false;
                }
                ItemStack filter = gate.filterItem();
                if (filter.isEmpty()) {
                    // Mismos filtros fantasma del puerto de esa cara como respaldo.
                    filter = pipe.insertFilter(face).getItem(0);
                    if (filter.isEmpty()) {
                        filter = pipe.extractFilter(face).getItem(0);
                    }
                }
                if (filter.isEmpty()) {
                    return false;
                }
                int count = 0;
                for (int slot = 0; slot < handler.getSlots(); slot++) {
                    ItemStack stack = handler.getStackInSlot(slot);
                    if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, filter)) {
                        count += stack.getCount();
                    }
                }
                return condition.type() == GateCondition.Type.ITEM_ABOVE
                    ? count > threshold : count < threshold;
            }
            case CABLE_SIGNAL: {
                if (!gate.tier().supportsCables()) {
                    return false;
                }
                return SignalCables.receivesSignal(level, pos, face) >= Math.max(1, threshold);
            }
        }
        return false;
    }

    @Nullable
    static IItemHandler itemHandler(ServerLevel level, BlockPos neighborPos, Direction face) {
        if (!level.isLoaded(neighborPos)) {
            return null;
        }
        BlockEntity entity = level.getBlockEntity(neighborPos);
        if (entity == null) {
            return null;
        }
        return entity.getCapability(ForgeCapabilities.ITEM_HANDLER, face.getOpposite()).orElse(null);
    }

    private static boolean inventoryEmpty(IItemHandler handler) {
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            if (!handler.getStackInSlot(slot).isEmpty()) {
                return false;
            }
        }
        return true;
    }

    private static boolean inventoryFull(IItemHandler handler) {
        int slots = handler.getSlots();
        if (slots <= 0) {
            return false;
        }
        for (int slot = 0; slot < slots; slot++) {
            ItemStack stack = handler.getStackInSlot(slot);
            if (stack.isEmpty()) {
                if (handler.getSlotLimit(slot) > 0) {
                    return false;
                }
                continue;
            }
            int limit = Math.min(handler.getSlotLimit(slot), stack.getMaxStackSize());
            if (stack.getCount() < limit) {
                return false;
            }
        }
        return true;
    }

    /** Returns the total tank percentage 0..100, or -1 when there is no fluid handler. */
    static int tankPercent(ServerLevel level, BlockPos neighborPos, Direction face) {
        if (!level.isLoaded(neighborPos)) {
            return -1;
        }
        BlockEntity entity = level.getBlockEntity(neighborPos);
        if (entity == null) {
            return -1;
        }
        IFluidHandler handler = entity.getCapability(ForgeCapabilities.FLUID_HANDLER,
            face.getOpposite()).orElse(null);
        if (handler == null) {
            return -1;
        }
        long amount = 0;
        long capacity = 0;
        for (int i = 0; i < handler.getTanks(); i++) {
            FluidStack fluid = handler.getFluidInTank(i);
            amount += fluid == null ? 0 : fluid.getAmount();
            capacity += Math.max(0, handler.getTankCapacity(i));
        }
        if (capacity <= 0) {
            return -1;
        }
        return (int) Math.round(100.0D * amount / capacity);
    }

    static void onGateRemoved(PipeBlockEntity pipe, Direction face, GateState removed) {
        removed.setActive(false);
        removed.setOutput(0);
        if (removed.modeActionApplied() && pipe.getLevel() instanceof ServerLevel server) {
            PortMode previous = PortMode.byName(removed.modeBeforeAction());
            if (previous != null) {
                pipe.setMode(face, previous);
            }
            removed.setModeActionApplied(false);
        }
        recomputeBlocked(pipe, true);
        if (pipe.getLevel() instanceof ServerLevel server) {
            server.updateNeighborsAt(pipe.getBlockPos(), pipe.getBlockState().getBlock());
        }
    }
}
