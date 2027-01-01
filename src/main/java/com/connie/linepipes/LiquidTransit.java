package com.connie.linepipes;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.fluids.FluidStack;
import net.minecraft.world.level.material.Fluid;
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

    private record AdapterTarget(BlockPos pipe, Direction face) {
    }

    private record HeldFluid(LiquidPipeBlockEntity pipe, int channel, int section,
                             FluidStack stack, long readyAt) {
    }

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
        tick(level, pos, pipe, now, null, null);
    }

    /**
     * Tick local con presupuesto opcional por fluido para el pulso manual
     * (force). Con budget != null solo avanza/hunde hasta el limite restante
     * de cada fluido, dejando el sobrante aguas arriba; asi el comando manual
     * respeta los retrasos de seccion y el presupuesto de red.
     */
    static int tick(ServerLevel level, BlockPos pos, LiquidPipeBlockEntity pipe, long now,
                    @Nullable Map<Fluid, Integer> budget, @Nullable boolean[] changedOut) {
        if (!pipe.hasFluids()) {
            return 0;
        }
        boolean changed = false;
        int delivered = 0;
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
                int limit = budgetAllowed(arm, budget);
                if (limit <= 0) {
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
                    int filled = fillSink(level, pos, face, arm, budget);
                    if (filled > 0) {
                        sectionTake(pipe, ch, sec, filled);
                        changed = true;
                        delivered += filled;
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
                    FluidStack transfer = limit < arm.getAmount() ? new FluidStack(arm, limit) : arm;
                    int received = sectionAdd(otherBe, otherCh, 1 + face.getOpposite().ordinal(),
                        transfer, Math.min(transfer.getAmount(), pipe.channelCapacity()), now + delay);
                    if (received > 0) {
                        sectionTake(pipe, ch, sec, received);
                        pipe.setArmFlow(ch, face, 1, now + ARM_LOCK_TICKS);
                        otherBe.setArmFlow(otherCh, face.getOpposite(), -1, now + ARM_LOCK_TICKS);
                        otherBe.syncSections();
                        recordFluidUse(otherBe, received, transfer);
                        changed = true;
                    }
                } else if (nextState.getBlock() instanceof AdapterBlock) {
                    for (AdapterTarget target : adapterTargets(level, nextPos, own.tier(), pos)) {
                        if (!level.isLoaded(target.pipe())) {
                            continue;
                        }
                        BlockState targetState = level.getBlockState(target.pipe());
                        if (!(targetState.getBlock() instanceof LiquidPipeBlock other)
                            || !(level.getBlockEntity(target.pipe()) instanceof LiquidPipeBlockEntity otherBe)) {
                            continue;
                        }
                        ArmState entering = targetState.getValue(
                            LiquidPipeBlock.ARMS.get(target.face()));
                        if (!entering.connected() || entering.arrow() != FlowArrow.IN) {
                            continue;
                        }
                        otherBe.rebuildSectionMirror();
                        int otherCh = otherBe.channelSlotForFluid(arm, Math.min(active,
                            otherBe.channelCount()));
                        if (otherCh < 0 || otherCh >= Math.min(active, otherBe.channelCount())) {
                            continue;
                        }
                        FluidStack transfer = limit < arm.getAmount()
                            ? new FluidStack(arm, limit) : arm;
                        int received = sectionAdd(otherBe, otherCh,
                            1 + target.face().ordinal(), transfer,
                            Math.min(transfer.getAmount(), pipe.channelCapacity()), now + delay);
                        if (received > 0) {
                            sectionTake(pipe, ch, sec, received);
                            pipe.setArmFlow(ch, face, 1, now + ARM_LOCK_TICKS);
                            otherBe.setArmFlow(otherCh, target.face(), -1, now + ARM_LOCK_TICKS);
                            otherBe.syncSections();
                            recordFluidUse(otherBe, received, transfer);
                            changed = true;
                        }
                    }
                } else if (canSinkPort(level, pos, pipe, face, arm)) {
                    int filled = fillSink(level, pos, face, arm, budget);
                    if (filled > 0) {
                        sectionTake(pipe, ch, sec, filled);
                        changed = true;
                        delivered += filled;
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
                int limit = budgetAllowed(arm, budget);
                if (limit <= 0) {
                    continue;
                }
                long lockUntil = pipe.armLockUntil(ch, face);
                int lockDir = pipe.armFlowDir(ch, face);
                if (lockUntil > now && lockDir > 0) {
                    continue;
                }
                FluidStack transfer = limit < arm.getAmount() ? new FluidStack(arm, limit) : arm;
                int moved = sectionAdd(pipe, ch, 0, transfer, transfer.getAmount(), now + delay);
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
            int limit = budgetAllowed(center, budget);
            if (limit <= 0) {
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
                } else if (nextState.getBlock() instanceof AdapterBlock) {
                    for (AdapterTarget target : adapterTargets(level, nextPos, own.tier(), pos)) {
                        if (!level.isLoaded(target.pipe())) {
                            continue;
                        }
                        BlockState targetState = level.getBlockState(target.pipe());
                        if (!(targetState.getBlock() instanceof LiquidPipeBlock)) {
                            continue;
                        }
                        ArmState entering = targetState.getValue(
                            LiquidPipeBlock.ARMS.get(target.face()));
                        if (entering.connected() && entering.arrow() == FlowArrow.IN) {
                            exits.add(face);
                            sinks.add(false);
                            break;
                        }
                    }
                }
            }
            if (exits.isEmpty()) {
                continue;
            }
            int movable = Math.min(center.getAmount(), limit);
            int share = movable / exits.size();
            for (int i = 0; i < exits.size(); i++) {
                Direction face = exits.get(i);
                int amount = i == exits.size() - 1
                    ? movable - share * (exits.size() - 1) : share;
                if (amount <= 0) {
                    continue;
                }
                if (sinks.get(i)) {
                    FluidStack probe = new FluidStack(center, amount);
                    int filled = fillSink(level, pos, face, probe, budget);
                    if (filled > 0) {
                        sectionTake(pipe, ch, 0, filled);
                        changed = true;
                        delivered += filled;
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
                    FluidStack transfer = new FluidStack(center, amount);
                    int moved = sectionAdd(pipe, ch, sec, transfer, amount, now + delay);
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
        if (changedOut != null) {
            changedOut[0] |= changed;
        }
        return delivered;
    }

    private static int budgetAllowed(FluidStack stack, @Nullable Map<Fluid, Integer> budget) {
        if (budget == null) {
            return stack.getAmount();
        }
        return Math.min(stack.getAmount(), Math.max(0, budget.getOrDefault(stack.getFluid(), 0)));
    }

    /** Tuberias de liquido del mismo tier alcanzables a traves de una cadena de Adaptadores. */
    private static List<AdapterTarget> adapterTargets(ServerLevel level, BlockPos startAdapter,
                                                      PipeTier tier, BlockPos origin) {
        List<AdapterTarget> result = new ArrayList<>();
        if (tier == null) {
            return result;
        }
        ArrayDeque<BlockPos> queue = new ArrayDeque<>();
        Set<BlockPos> visited = new HashSet<>();
        queue.add(startAdapter);
        while (!queue.isEmpty()) {
            BlockPos adapterPos = queue.poll();
            if (!visited.add(adapterPos) || !level.isLoaded(adapterPos)) {
                continue;
            }
            BlockState adapterState = level.getBlockState(adapterPos);
            if (!(adapterState.getBlock() instanceof AdapterBlock)) {
                continue;
            }
            for (Direction direction : Direction.values()) {
                if (!adapterState.getValue(AdapterBlock.CONNECTIONS.get(direction))) {
                    continue;
                }
                BlockPos next = adapterPos.relative(direction);
                if (!level.isLoaded(next) || next.equals(origin)) {
                    continue;
                }
                BlockState nextState = level.getBlockState(next);
                if (nextState.getBlock() instanceof AdapterBlock) {
                    queue.add(next);
                } else if (nextState.getBlock() instanceof LiquidPipeBlock nextPipe) {
                    if (nextPipe.tier() != tier) {
                        continue;
                    }
                    Direction pipeFace = direction.getOpposite();
                    ArmState arm = nextState.getValue(LiquidPipeBlock.ARMS.get(pipeFace));
                    if (arm.connected()) {
                        result.add(new AdapterTarget(next, pipeFace));
                    }
                }
            }
        }
        return result;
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
        return fillSink(level, pos, face, stack, null);
    }

    private static int fillSink(ServerLevel level, BlockPos pos, Direction face, FluidStack stack,
                                @Nullable Map<Fluid, Integer> budget) {
        BlockEntity neighbor = level.getBlockEntity(pos.relative(face));
        if (neighbor == null) {
            return 0;
        }
        IFluidHandler handler = neighbor.getCapability(ForgeCapabilities.FLUID_HANDLER,
            face.getOpposite()).orElse(null);
        if (handler == null) {
            return 0;
        }
        int allowed = stack.getAmount();
        if (budget != null) {
            int remaining = budget.getOrDefault(stack.getFluid(), 0);
            if (remaining <= 0) {
                return 0;
            }
            allowed = Math.min(allowed, remaining);
        }
        FluidStack request = allowed == stack.getAmount() ? stack : new FluidStack(stack, allowed);
        int filled = handler.fill(request.copy(), IFluidHandler.FluidAction.EXECUTE);
        if (filled > 0 && budget != null) {
            budget.put(stack.getFluid(),
                Math.max(0, budget.getOrDefault(stack.getFluid(), 0) - filled));
        }
        return filled;
    }

    /**
     * Pulso manual (/linepipes run) sobre el flujo local de secciones.
     * Extrae de los puertos fuente dentro del presupuesto de red y avanza
     * secciones/retrasos/bloqueos sinteticamente hasta estabilizar; devuelve
     * el mB realmente entregado a destinos.
     */
    static int force(ServerLevel level, BlockPos origin) {
        if (!level.isLoaded(origin)) {
            return 0;
        }
        LiquidNetwork.ForceContext ctx = LiquidNetwork.forceContext(level, origin);
        if (ctx == null || ctx.pipes().isEmpty()) {
            return 0;
        }
        long realNow = level.getGameTime();
        long[] clock = {realNow};
        for (LiquidNetwork.Node node : ctx.pipes()) {
            if (!node.level().isLoaded(node.pos())
                || !(node.level().getBlockEntity(node.pos()) instanceof LiquidPipeBlockEntity pipe)) {
                continue;
            }
            for (int ch = 0; ch < pipe.channelCount(); ch++) {
                for (int sec = 0; sec < 7; sec++) {
                    if (!pipe.sectionFluid(ch, sec).isEmpty()) {
                        clock[0] = Math.max(clock[0], pipe.sectionReadyAt(ch, sec));
                    }
                }
            }
        }
        int maxChannels = Math.max(1, ctx.maxChannels());
        int networkLimit = Math.max(1, ctx.networkLimit());
        Map<Fluid, Integer> remaining = new HashMap<>();
        Set<Fluid> admitted = new LinkedHashSet<>();
        // Primero los fluidos ya presentes en las secciones/canales de la red.
        for (LiquidNetwork.Node node : ctx.pipes()) {
            if (!node.level().isLoaded(node.pos())
                || !(node.level().getBlockEntity(node.pos()) instanceof LiquidPipeBlockEntity pipe)) {
                continue;
            }
            for (int ch = 0; ch < pipe.channelCount(); ch++) {
                FluidStack stack = pipe.channel(ch);
                if (!stack.isEmpty()) {
                    admitFluid(admitted, remaining, stack.getFluid(), maxChannels, networkLimit);
                }
            }
        }
        // Si ya hay mas fluido en secciones que el presupuesto de este pulso,
        // se retiene el exceso en su sitio y se restaura al terminar: el pulso
        // solo avanza como maximo networkLimit por fluido (deja el sobrante
        // aguas arriba, como el comportamiento anterior de canales).
        List<HeldFluid> held = new ArrayList<>();
        holdBackExcess(ctx, remaining, held);
        int moved = simulate(ctx, clock, remaining);
        // Extraccion manual de los puertos fuente (con tope por puerto y red).
        for (LiquidNetwork.Node node : ctx.pipes()) {
            if (!node.level().isLoaded(node.pos())
                || !(node.level().getBlockEntity(node.pos()) instanceof LiquidPipeBlockEntity pipe)) {
                continue;
            }
            ServerLevel pipeLevel = node.level();
            BlockPos pipePos = node.pos();
            BlockState state = pipeLevel.getBlockState(pipePos);
            if (!(state.getBlock() instanceof LiquidPipeBlock)) {
                continue;
            }
            for (Direction face : Direction.values()) {
                if (!isSourcePort(pipeLevel, pipePos, pipe, face)) {
                    continue;
                }
                BlockEntity neighbor = pipeLevel.getBlockEntity(pipePos.relative(face));
                if (neighbor == null) {
                    continue;
                }
                IFluidHandler handler = neighbor.getCapability(ForgeCapabilities.FLUID_HANDLER,
                    face.getOpposite()).orElse(null);
                if (handler == null) {
                    continue;
                }
                FluidFilter filter = pipe.extractFilter(face);
                int portCap = pipe.portTier(face).fluidPerCycleAtThickness(ctx.thicknessMult());
                Map<Fluid, Integer> portUsed = new HashMap<>();
                for (int tank = 0; tank < handler.getTanks(); tank++) {
                    FluidStack inTank = handler.getFluidInTank(tank);
                    if (inTank.isEmpty() || !filter.allows(inTank)) {
                        continue;
                    }
                    Fluid fluid = inTank.getFluid();
                    if (!admitted.contains(fluid)) {
                        if (admitted.size() >= maxChannels) {
                            continue;
                        }
                        admitted.add(fluid);
                        remaining.putIfAbsent(fluid, networkLimit);
                    }
                    int portLeft = portCap - portUsed.getOrDefault(fluid, 0);
                    if (portLeft <= 0) {
                        continue;
                    }
                    int networkLeft = remaining.getOrDefault(fluid, 0)
                        - fluidInSections(ctx, fluid);
                    if (networkLeft <= 0) {
                        continue;
                    }
                    int ch = pipe.channelSlotForFluid(new FluidStack(fluid, 1), maxChannels);
                    if (ch < 0) {
                        continue;
                    }
                    int room = pipe.channelCapacity() - channelTotal(pipe, ch);
                    if (room <= 0) {
                        continue;
                    }
                    int allow = Math.min(Math.min(portLeft, networkLeft),
                        Math.min(inTank.getAmount(), room));
                    if (allow <= 0) {
                        continue;
                    }
                    FluidStack simulated = handler.drain(
                        new FluidStack(inTank, allow), IFluidHandler.FluidAction.SIMULATE);
                    if (simulated.isEmpty()) {
                        continue;
                    }
                    int take = Math.min(allow, simulated.getAmount());
                    FluidStack drained = handler.drain(
                        new FluidStack(inTank, take), IFluidHandler.FluidAction.EXECUTE);
                    if (drained.isEmpty()) {
                        continue;
                    }
                    int inserted = sectionAdd(pipe, ch, 0, drained, drained.getAmount(),
                        clock[0] + delayFor(pipe));
                    if (inserted < drained.getAmount()) {
                        FluidStack rest = new FluidStack(drained, drained.getAmount() - inserted);
                        handler.fill(rest, IFluidHandler.FluidAction.EXECUTE);
                    }
                    if (inserted > 0) {
                        pipe.syncSections();
                        recordFluidUse(pipe, inserted, drained);
                        portUsed.merge(fluid, inserted, Integer::sum);
                    }
                }
            }
        }
        moved += simulate(ctx, clock, remaining);
        restoreHeld(held);
        for (LiquidNetwork.Node node : ctx.pipes()) {
            if (node.level().isLoaded(node.pos())
                && node.level().getBlockEntity(node.pos()) instanceof LiquidPipeBlockEntity pipe) {
                pipe.markLiquidPulsesFrom(realNow, ctx.intervalTicks());
            }
        }
        if (ctx.dispatcher() != null) {
            ctx.dispatcher().setLastMoved(moved);
            if (ctx.coupledOrMixed()) {
                ctx.dispatcher().setLastNaturalDispatchTick(realNow);
            }
        }
        return moved;
    }

    private static int fluidInSections(LiquidNetwork.ForceContext ctx, Fluid fluid) {
        int total = 0;
        for (LiquidNetwork.Node node : ctx.pipes()) {
            if (!node.level().isLoaded(node.pos())
                || !(node.level().getBlockEntity(node.pos()) instanceof LiquidPipeBlockEntity pipe)) {
                continue;
            }
            for (int ch = 0; ch < pipe.channelCount(); ch++) {
                for (int sec = 0; sec < 7; sec++) {
                    FluidStack stack = pipe.sectionFluid(ch, sec);
                    if (!stack.isEmpty() && stack.getFluid() == fluid) {
                        total += stack.getAmount();
                    }
                }
            }
        }
        return total;
    }

    private static void holdBackExcess(LiquidNetwork.ForceContext ctx,
                                       Map<Fluid, Integer> remaining, List<HeldFluid> held) {
        for (Fluid fluid : new ArrayList<>(remaining.keySet())) {
            int limit = Math.max(0, remaining.getOrDefault(fluid, 0));
            int excess = fluidInSections(ctx, fluid) - limit;
            if (excess <= 0) {
                continue;
            }
            for (LiquidNetwork.Node node : ctx.pipes()) {
                if (excess <= 0) {
                    break;
                }
                if (!node.level().isLoaded(node.pos())
                    || !(node.level().getBlockEntity(node.pos()) instanceof LiquidPipeBlockEntity pipe)) {
                    continue;
                }
                for (int ch = 0; ch < pipe.channelCount() && excess > 0; ch++) {
                    for (int sec = 0; sec < 7 && excess > 0; sec++) {
                        FluidStack current = pipe.sectionFluid(ch, sec);
                        if (current.isEmpty() || current.getFluid() != fluid) {
                            continue;
                        }
                        int take = Math.min(excess, current.getAmount());
                        long readyAt = pipe.sectionReadyAt(ch, sec);
                        FluidStack rest = take >= current.getAmount() ? FluidStack.EMPTY
                            : new FluidStack(current, current.getAmount() - take);
                        pipe.setSectionFluid(ch, sec, rest, readyAt);
                        pipe.syncSections();
                        held.add(new HeldFluid(pipe, ch, sec, new FluidStack(current, take), readyAt));
                        excess -= take;
                    }
                }
            }
        }
    }

    private static void restoreHeld(List<HeldFluid> held) {
        for (HeldFluid entry : held) {
            LiquidPipeBlockEntity pipe = entry.pipe();
            FluidStack current = pipe.sectionFluid(entry.channel(), entry.section());
            if (current.isEmpty() || current.isFluidEqual(entry.stack())) {
                int total = current.isEmpty() ? entry.stack().getAmount()
                    : current.getAmount() + entry.stack().getAmount();
                pipe.setSectionFluid(entry.channel(), entry.section(),
                    new FluidStack(entry.stack(), total), entry.readyAt());
            } else {
                sectionAdd(pipe, entry.channel(), 0, entry.stack(), entry.stack().getAmount(),
                    entry.readyAt());
            }
            pipe.syncSections();
        }
    }

    private static void admitFluid(Set<Fluid> admitted, Map<Fluid, Integer> remaining,
                                   Fluid fluid, int maxChannels, int networkLimit) {
        if (admitted.contains(fluid) || admitted.size() >= Math.max(1, maxChannels)) {
            return;
        }
        admitted.add(fluid);
        remaining.putIfAbsent(fluid, Math.max(1, networkLimit));
    }

    private static int simulate(LiquidNetwork.ForceContext ctx, long[] clock,
                                Map<Fluid, Integer> remaining) {
        int total = 0;
        int stalled = 0;
        int maxSteps = Math.max(300, Math.min(20000, ctx.pipes().size() * 80 + 300));
        for (int step = 0; step < maxSteps; step++) {
            long tickNow = clock[0]++;
            boolean[] changed = {false};
            int stepMoved = 0;
            for (LiquidNetwork.Node node : ctx.pipes()) {
                if (!node.level().isLoaded(node.pos())
                    || !(node.level().getBlockEntity(node.pos()) instanceof LiquidPipeBlockEntity pipe)) {
                    continue;
                }
                stepMoved += tick(node.level(), node.pos(), pipe, tickNow, remaining, changed);
            }
            total += stepMoved;
            if (stepMoved > 0 || changed[0]) {
                stalled = 0;
            } else {
                stalled++;
            }
            // 70 ticks cubre el retraso de seccion (10) y el bloqueo de brazo (60).
            if (stalled >= 70) {
                break;
            }
        }
        return total;
    }

    /** Pulso natural de extraccion en los puertos fuente de una tuberia. */
    static void naturalPulse(ServerLevel level, BlockPos pos, LiquidPipeBlockEntity pipe, long now) {
        BlockState pulseState = level.getBlockState(pos);
        if (!(pulseState.getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        double interval = Math.max(1.0D, PipeCouplings.liquidNaturalIntervalExact(
            pulseState, pipe.tier()));
        int delay = delayFor(pipe);
        for (Direction face : Direction.values()) {
            if (!isSourcePort(level, pos, pipe, face)) {
                continue;
            }
            double due = pipe.nextPulseAt(face);
            if (due <= 0.0D) {
                pipe.setNextPulseAt(face, now + interval * 2.0D);
                continue;
            }
            if (now < due) {
                continue;
            }
            pipe.setNextPulseAt(face, due + interval);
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
                    recordFluidUse(pipe, inserted, drained);
                }
            }
        }
    }

    /** Registra uso real en tuberias de Oro (desgaste) y Netherite (costra/agua). */
    private static void recordFluidUse(LiquidPipeBlockEntity pipe, int mb, FluidStack stack) {
        if (mb <= 0 || pipe == null || stack == null || stack.isEmpty()) {
            return;
        }
        pipe.recordGoldFluidWear(mb, stack);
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
