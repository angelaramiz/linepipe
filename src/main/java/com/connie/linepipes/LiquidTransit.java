package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.fluids.FluidStack;
import net.minecraftforge.fluids.capability.IFluidHandler;

/**
 * Flujo local de liquidos por secciones (v1.2.8 paso 12, R13).
 *
 * <p>Cada canal tiene 7 secciones: centro + 6 brazos. El fluido madura el
 * retraso de la seccion antes de seguir, los brazos bloquean su sentido 60
 * ticks desde el ultimo movimiento y nunca se mezclan fluidos distintos en un
 * canal. El comando manual conserva el presupuesto por ciclo de la red; los
 * ticks naturales mueven secciones locales por cada tuberia cargada.
 */
final class LiquidTransit {
    private static final long ARM_LOCK_TICKS = 60L;
    private static final int SECTION_DELAY = 10;
    private static final int GOLD_DELAY = 2;

    private LiquidTransit() {
    }

    private static int delayFor(LiquidPipeBlockEntity pipe) {
        return pipe.tier() == PipeTier.GOLD ? GOLD_DELAY : SECTION_DELAY;
    }

    private static int channelTotal(LiquidPipeBlockEntity pipe, int channel) {
        int total = 0;
        for (int sec = 0; sec < 7; sec++) {
            FluidStack s = pipe.sectionFluid(channel, sec);
            if (!s.isEmpty()) {
                total += s.getAmount();
            }
        }
        return total;
    }

    /** Añade fluido a una seccion sin mezclar fluidos distintos en el mismo canal. */
    static int sectionAdd(LiquidPipeBlockEntity pipe, int channel, int section,
                          FluidStack fluid, int amount, long readyAt) {
        if (fluid == null || fluid.isEmpty() || amount <= 0 || channel < 0
            || channel >= pipe.channelCount() || section < 0 || section > 6) {
            return 0;
        }
        int capacity = pipe.channelCapacity();
        int room = capacity - channelTotal(pipe, channel);
        int accepted = Math.min(amount, Math.max(0, room));
        if (accepted <= 0) {
            return 0;
        }
        FluidStack current = pipe.sectionFluid(channel, section);
        if (!current.isEmpty() && !current.isFluidEqual(fluid)) {
            return 0;
        }
        FluidStack updated = current.isEmpty() ? new FluidStack(fluid, accepted)
            : new FluidStack(current, current.getAmount() + accepted);
        pipe.setSectionFluid(channel, section, updated, readyAt);
        return accepted;
    }

    private static FluidStack sectionTake(LiquidPipeBlockEntity pipe, int channel, int section,
                                          int maxAmount) {
        FluidStack current = pipe.sectionFluid(channel, section);
        if (current.isEmpty() || maxAmount <= 0) {
            return FluidStack.EMPTY;
        }
        int take = Math.min(maxAmount, current.getAmount());
        FluidStack result = new FluidStack(current, take);
        FluidStack left = current.getAmount() - take <= 0 ? FluidStack.EMPTY
            : new FluidStack(current, current.getAmount() - take);
        pipe.setSectionFluid(channel, section, left, pipe.sectionReadyAt(channel, section));
        return result;
    }

    static void tick(ServerLevel level, BlockPos pos, LiquidPipeBlockEntity pipe, long now) {
        if (!pipe.hasFluids()) {
            return;
        }
        boolean changed = false;
        int delay = delayFor(pipe);
        int active = pipe.channelCount();
        // 1) Brazos -> vecinos/puertos (entrega).
        for (int ch = 0; ch < active; ch++) {
            for (Direction face : Direction.values()) {
                int sec = 1 + face.ordinal();
                FluidStack arm = pipe.sectionFluid(ch, sec);
                if (arm.isEmpty() || pipe.sectionReadyAt(ch, sec) > now) {
                    continue;
                }
                BlockState state = level.getBlockState(pos);
                if (!(state.getBlock() instanceof LiquidPipeBlock own)) {
                    continue;
                }
                ArmState armState = state.getValue(LiquidPipeBlock.ARMS.get(face));
                if (!armState.connected() || armState.arrow() != FlowArrow.OUT) {
                    // Un puerto de salida tambien puede recibir desde el brazo.
                    if (!canSinkPort(level, pos, pipe, face, arm)) {
                        continue;
                    }
                    int filled = fillSink(level, pos, face, arm);
                    if (filled > 0) {
                        sectionTake(pipe, ch, sec, filled);
                        changed = true;
                    }
                    continue;
                }
                BlockPos nextPos = pos.relative(face);
                if (!level.isLoaded(nextPos)) {
                    continue;
                }
                BlockState nextState = level.getBlockState(nextPos);
                if (nextState.getBlock() instanceof LiquidPipeBlock other
                    && level.getBlockEntity(nextPos) instanceof LiquidPipeBlockEntity otherBe) {
                    ArmState entering = nextState.getValue(
                        LiquidPipeBlock.ARMS.get(face.getOpposite()));
                    if (!entering.connected() || entering.arrow() != FlowArrow.IN) {
                        continue;
                    }
                    if (!(PipeCouplings.liquidCoupled(level, pos, face)
                        || other.thickness() == own.thickness())) {
                        continue;
                    }
                    otherBe.rebuildSectionMirror();
                    int otherCh = otherBe.channelSlotForFluid(arm, Math.min(active,
                        otherBe.channelCount()));
                    if (otherCh < 0) {
                        continue;
                    }
                    int maxOther = Math.min(active, otherBe.channelCount());
                    if (otherCh >= maxOther) {
                        continue;
                    }
                    // Transferir al brazo opuesto del vecino (o centro si ya tiene fluido).
                    int received = sectionAdd(otherBe, otherCh, 1 + face.getOpposite().ordinal(),
                        arm, Math.min(arm.getAmount(), pipe.channelCapacity()), now + delay);
                    if (received > 0) {
                        sectionTake(pipe, ch, sec, received);
                        pipe.setArmFlow(ch, face, 1, now + ARM_LOCK_TICKS);
                        otherBe.setArmFlow(otherCh, face.getOpposite(), -1, now + ARM_LOCK_TICKS);
                        otherBe.syncSections();
                        changed = true;
                    }
                } else if (canSinkPort(level, pos, pipe, face, arm)) {
                    int filled = fillSink(level, pos, face, arm);
                    if (filled > 0) {
                        sectionTake(pipe, ch, sec, filled);
                        changed = true;
                    }
                }
            }
        }
        // 2) Brazos -> centro (con retraso y bloqueo de sentido 60 ticks).
        for (int ch = 0; ch < active; ch++) {
            for (Direction face : Direction.values()) {
                int sec = 1 + face.ordinal();
                FluidStack arm = pipe.sectionFluid(ch, sec);
                if (arm.isEmpty() || pipe.sectionReadyAt(ch, sec) > now) {
                    continue;
                }
                long lockUntil = pipe.armLockUntil(ch, face);
                int lockDir = pipe.armFlowDir(ch, face);
                if (lockUntil > now && lockDir > 0) {
                    continue;
                }
                int moved = sectionAdd(pipe, ch, 0, arm, arm.getAmount(), now + delay);
                if (moved > 0) {
                    sectionTake(pipe, ch, sec, moved);
                    pipe.setArmFlow(ch, face, -1, now + ARM_LOCK_TICKS);
                    changed = true;
                }
            }
        }
        // 3) Centro -> brazos y puertos de salida, reparto equitativo.
        for (int ch = 0; ch < active; ch++) {
            FluidStack center = pipe.sectionFluid(ch, 0);
            if (center.isEmpty() || pipe.sectionReadyAt(ch, 0) > now) {
                continue;
            }
            BlockState state = level.getBlockState(pos);
            if (!(state.getBlock() instanceof LiquidPipeBlock own)) {
                continue;
            }
            List<Direction> exits = new ArrayList<>();
            List<Boolean> sinks = new ArrayList<>();
            for (Direction face : Direction.values()) {
                if (canSinkPort(level, pos, pipe, face, center)) {
                    exits.add(face);
                    sinks.add(true);
                    continue;
                }
                BlockState armState = state;
                ArmState ownArm = state.getValue(LiquidPipeBlock.ARMS.get(face));
                if (!ownArm.connected() || ownArm.arrow() != FlowArrow.OUT) {
                    continue;
                }
                BlockPos nextPos = pos.relative(face);
                if (!level.isLoaded(nextPos)) {
                    continue;
                }
                BlockState nextState = level.getBlockState(nextPos);
                if (nextState.getBlock() instanceof LiquidPipeBlock other) {
                    ArmState entering = nextState.getValue(
                        LiquidPipeBlock.ARMS.get(face.getOpposite()));
                    if (entering.connected() && entering.arrow() == FlowArrow.IN
                        && (PipeCouplings.liquidCoupled(level, pos, face)
                            || other.thickness() == own.thickness())) {
                        exits.add(face);
                        sinks.add(false);
                    }
                }
            }
            if (exits.isEmpty()) {
                continue;
            }
            int share = center.getAmount() / exits.size();
            for (int i = 0; i < exits.size(); i++) {
                Direction face = exits.get(i);
                int amount = i == exits.size() - 1
                    ? center.getAmount() - share * (exits.size() - 1) : share;
                if (amount <= 0) {
                    continue;
                }
                if (sinks.get(i)) {
                    FluidStack probe = new FluidStack(center, amount);
                    int filled = fillSink(level, pos, face, probe);
                    if (filled > 0) {
                        sectionTake(pipe, ch, 0, filled);
                        changed = true;
                    }
                } else {
                    int sec = 1 + face.ordinal();
                    FluidStack arm = pipe.sectionFluid(ch, sec);
                    long lockUntil = pipe.armLockUntil(ch, face);
                    int lockDir = pipe.armFlowDir(ch, face);
                    if (lockUntil > now && lockDir < 0) {
                        continue;
                    }
                    if (!arm.isEmpty() && !arm.isFluidEqual(center)) {
                        continue;
                    }
                    int moved = sectionAdd(pipe, ch, sec, center, amount, now + delay);
                    if (moved > 0) {
                        sectionTake(pipe, ch, 0, moved);
                        pipe.setArmFlow(ch, face, 1, now + ARM_LOCK_TICKS);
                        changed = true;
                    }
                }
            }
        }
        if (changed) {
            pipe.syncSections();
        }
    }

    private static boolean canSinkPort(ServerLevel level, BlockPos pos, LiquidPipeBlockEntity pipe,
                                      Direction face, FluidStack stack) {
        if (!pipe.hasPort(face) || pipe.isDisconnected(face)) {
            return false;
        }
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof LiquidPipeBlock)) {
            return false;
        }
        ArmState arm = state.getValue(LiquidPipeBlock.ARMS.get(face));
        if (!arm.connected() || arm.arrow() != FlowArrow.OUT) {
            return false;
        }
        PortMode mode = pipe.effectiveMode(level, face);
        if (!mode.canPush()) {
            return false;
        }
        if (!pipe.insertFilter(face).allows(stack)) {
            return false;
        }
        BlockEntity neighbor = level.getBlockEntity(pos.relative(face));
        if (neighbor == null) {
            return false;
        }
        IFluidHandler handler = neighbor.getCapability(ForgeCapabilities.FLUID_HANDLER,
            face.getOpposite()).orElse(null);
        if (handler == null) {
            return false;
        }
        return handler.fill(stack.copy(), IFluidHandler.FluidAction.SIMULATE) > 0;
    }

    private static int fillSink(ServerLevel level, BlockPos pos, Direction face, FluidStack stack) {
        BlockEntity neighbor = level.getBlockEntity(pos.relative(face));
        if (neighbor == null) {
            return 0;
        }
        IFluidHandler handler = neighbor.getCapability(ForgeCapabilities.FLUID_HANDLER,
            face.getOpposite()).orElse(null);
        if (handler == null) {
            return 0;
        }
        return handler.fill(stack.copy(), IFluidHandler.FluidAction.EXECUTE);
    }

    /** Pulso natural de extraccion en los puertos fuente de una tuberia. */
    static void naturalPulse(ServerLevel level, BlockPos pos, LiquidPipeBlockEntity pipe, long now) {
        if (!(level.getBlockState(pos).getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        int interval = Math.max(1, pipe.tier() == PipeTier.GOLD ? 5 : 10);
        int delay = delayFor(pipe);
        for (Direction face : Direction.values()) {
            if (!isSourcePort(level, pos, pipe, face)) {
                continue;
            }
            long due = pipe.nextPulseAt(face);
            if (due <= 0L) {
                pipe.setNextPulseAt(face, now + interval * 2L);
                continue;
            }
            if (now < due) {
                continue;
            }
            pipe.setNextPulseAt(face, now + interval);
            BlockEntity neighbor = level.getBlockEntity(pos.relative(face));
            if (neighbor == null) {
                continue;
            }
            IFluidHandler handler = neighbor.getCapability(ForgeCapabilities.FLUID_HANDLER,
                face.getOpposite()).orElse(null);
            if (handler == null) {
                continue;
            }
            int cap = Math.min(pipe.portTier(face).fluidPerCycleAtThickness(
                pipe.thickness().multiplier()), pipe.channelCapacity());
            FluidFilter filter = pipe.extractFilter(face);
            int active = pipe.channelCount();
            for (int tank = 0; tank < handler.getTanks(); tank++) {
                FluidStack inTank = handler.getFluidInTank(tank);
                if (inTank.isEmpty() || !filter.allows(inTank)) {
                    continue;
                }
                pipe.rebuildSectionMirror();
                int ch = pipe.channelSlotForFluid(inTank, active);
                if (ch < 0) {
                    continue;
                }
                int room = pipe.channelCapacity() - channelTotal(pipe, ch);
                int allow = Math.min(Math.min(cap, inTank.getAmount()), room);
                if (allow <= 0) {
                    continue;
                }
                FluidStack simulated = handler.drain(new FluidStack(inTank, allow),
                    IFluidHandler.FluidAction.SIMULATE);
                if (simulated.isEmpty()) {
                    continue;
                }
                int take = Math.min(allow, simulated.getAmount());
                FluidStack drained = handler.drain(new FluidStack(inTank, take),
                    IFluidHandler.FluidAction.EXECUTE);
                if (drained.isEmpty()) {
                    continue;
                }
                int inserted = sectionAdd(pipe, ch, 0, drained, drained.getAmount(), now + delay);
                if (inserted < drained.getAmount()) {
                    FluidStack rest = new FluidStack(drained, drained.getAmount() - inserted);
                    handler.fill(rest, IFluidHandler.FluidAction.EXECUTE);
                }
                if (inserted > 0) {
                    pipe.syncSections();
                }
            }
        }
    }

    private static boolean isSourcePort(ServerLevel level, BlockPos pos, LiquidPipeBlockEntity pipe,
                                       Direction face) {
        if (!pipe.hasPort(face) || pipe.isDisconnected(face)) {
            return false;
        }
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof LiquidPipeBlock)) {
            return false;
        }
        ArmState arm = state.getValue(LiquidPipeBlock.ARMS.get(face));
        if (!arm.connected() || arm.arrow() != FlowArrow.IN) {
            return false;
        }
        if (!pipe.effectiveMode(level, face).canPull()) {
            return false;
        }
        BlockEntity neighbor = level.getBlockEntity(pos.relative(face));
        return neighbor != null && neighbor.getCapability(ForgeCapabilities.FLUID_HANDLER,
            face.getOpposite()).isPresent();
    }
}
