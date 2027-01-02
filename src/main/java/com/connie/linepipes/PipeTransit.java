package com.connie.linepipes;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Containers;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.items.IItemHandler;

/**
 * Motor local de transito de items (v1.2.8 pasos 7-10).
 *
 * <p>Cada carga pertenece a una sola tuberia. En el centro se decide una
 * salida local respetando flechas, filtros, prioridades, round-robin de
 * Hierro y la prohibicion de devolver de inmediato la carga por el mismo
 * puerto de origen. Si no hay salida, la carga queda retenida en el centro y
 * se reintenta cada 20 ticks (no se expulsa al suelo). El grafo cacheado de
 * LineNetwork se conserva como plan de solo lectura (presupuesto, grosor,
 * diagnostico y comprobacion previa de alcance).
 */
final class PipeTransit {
    private static final int RETRY_TICKS = 20;
    private static final int BASE_SETTLE_TICKS = 5200;
    /**
     * Limites del rastreo de sumideros y del transito: configurables en
     * serverconfig/linepipes-server.toml (maxTransitHops, maxSinkScanHops,
     * maxSinkScanNodes). Por defecto 1024 saltos y 16384 nodos; el rastreo
     * nunca usa menos saltos que el transito.
     */
    private static int sinkScanHops() {
        return LinePipesConfig.sinkScanHops();
    }

    private static int sinkScanNodes() {
        return LinePipesConfig.sinkScanNodes();
    }

    /** Margen de simulacion del pulso manual proporcional a los saltos configurados. */
    private static int settleLimit() {
        return Math.max(BASE_SETTLE_TICKS, LinePipesConfig.maxTransitHops() * 8 + 256);
    }

    private record SinkScanNode(ServerLevel level, BlockPos pos, int depth) {
    }

    private record Ref(ServerLevel level, BlockPos pos) {
    }

    private PipeTransit() {
    }

    // --- Velocidad y duracion ------------------------------------------------

    static double speedFor(ServerLevel level, BlockPos pos, BlockState state) {
        double base;
        if (state.getBlock() instanceof WirelessPipeBlock) {
            base = 0.25D;
        } else if (state.getBlock() instanceof PipeBlock pipe) {
            base = 0.25D;
            if (pipe.tier() == PipeTier.COPPER && state.hasProperty(PipeBlock.OXIDATION)) {
                CopperOxidation ox = state.getValue(PipeBlock.OXIDATION);
                base /= switch (ox) {
                    case NONE -> 1.0D;
                    case EXPOSED -> 2.0D;
                    case WEATHERED -> 4.0D;
                    case OXIDIZED -> 8.0D;
                };
            }
        } else {
            base = 0.08D;
        }
        return Math.max(0.01D, Math.min(0.25D, base));
    }

    private static int durationTicks(double distance, double speed) {
        double s = Math.max(0.01D, speed);
        return (int) Math.max(1L, Math.min(1200L, Math.ceil(distance / s)));
    }

    private static void launchTowardCenter(ServerLevel level, PipeBlockEntity pipe,
                                           TransitCargo cargo, BlockPos pos, long now) {
        cargo.state = TransitCargo.State.TO_CENTER;
        cargo.startTick = now;
        cargo.speed = speedFor(level, pos, level.getBlockState(pos));
        cargo.endTick = now + durationTicks(0.5D, cargo.speed);
        cargo.retryTick = 0L;
    }

    /** Devuelve al estado retenido una carga que no cabe en el presupuesto del ciclo. */
    private static void holdForBudget(PipeBlockEntity pipe, TransitCargo cargo, long now) {
        cargo.state = TransitCargo.State.HELD;
        cargo.face = null;
        cargo.exitKind = TransitCargo.ExitKind.NONE;
        cargo.exitTarget = null;
        cargo.exitTargetDimension = null;
        cargo.retryTick = now + 1L;
        pipe.syncTransit();
    }

    /** Parte una carga en transito para entregar solo lo que permite el presupuesto. */
    @Nullable
    private static TransitCargo splitForBudget(PipeBlockEntity pipe, TransitCargo cargo,
                                               int allowance, long now,
                                               @Nullable Set<java.util.UUID> countable) {
        if (allowance <= 0 || cargo.stack.getCount() <= allowance) {
            return null;
        }
        TransitCargo rest = cargo.copy();
        rest.id = java.util.UUID.randomUUID();
        rest.stack = cargo.stack.copyWithCount(cargo.stack.getCount() - allowance);
        rest.state = TransitCargo.State.HELD;
        rest.face = null;
        rest.exitKind = TransitCargo.ExitKind.NONE;
        rest.exitTarget = null;
        rest.exitTargetDimension = null;
        rest.startTick = now;
        rest.endTick = now;
        rest.retryTick = now + 1L;
        rest.failedMask = 0;
        rest.copyPromiseFrom(cargo, true, now);
        cargo.stack = cargo.stack.copyWithCount(allowance);
        TransitPromises.bump();
        if (countable != null && countable.contains(cargo.id)) {
            countable.add(rest.id);
        }
        pipe.transitMutable().add(rest);
        return rest;
    }

    private static void hold(PipeBlockEntity pipe, TransitCargo cargo, long now) {
        cargo.state = TransitCargo.State.HELD;
        cargo.face = null;
        cargo.exitKind = TransitCargo.ExitKind.NONE;
        cargo.exitTarget = null;
        cargo.exitTargetDimension = null;
        cargo.retryTick = now + RETRY_TICKS;
        if (cargo.hops >= PipeBlockEntity.maxTransitHops()) {
            cargo.blockedEpoch = LineNetwork.topologyEpoch();
            cargo.blockedEpoch = LineNetwork.topologyEpoch();
        }
        pipe.syncTransit();
    }

    // --- Tick natural --------------------------------------------------------

    static int tick(ServerLevel level, BlockPos pos, PipeBlockEntity pipe, long now) {
        return tick(level, pos, pipe, now, null, null);
    }

    static int tick(ServerLevel level, BlockPos pos, PipeBlockEntity pipe, long now,
                    @Nullable Set<java.util.UUID> frozen,
                    @Nullable Set<java.util.UUID> countable) {
        return tick(level, pos, pipe, now, frozen, countable, -1);
    }

    /**
     * Tick con tope opcional de entregas ({@code maxDeliver} >= 0) para que un
     * pulso manual no supere el presupuesto de la red al reenviar restos
     * retenidos por la particion hacia tuberias mas delgadas. Lo que no cabe
     * en el presupuesto vuelve a quedar HELD para el siguiente ciclo.
     */
    static int tick(ServerLevel level, BlockPos pos, PipeBlockEntity pipe, long now,
                    @Nullable Set<java.util.UUID> frozen,
                    @Nullable Set<java.util.UUID> countable,
                    int maxDeliver) {
        if (pipe.transitCargoCount() == 0 || pipe.isGateBlocked()) {
            return 0;
        }
        int delivered = 0;
        boolean changed = true;
        int guard = 0;
        while (changed && guard++ < 64) {
            if (maxDeliver >= 0 && delivered >= maxDeliver) {
                break;
            }
            changed = false;
            List<TransitCargo> list = pipe.transitMutable();
            for (int i = 0; i < list.size(); i++) {
                TransitCargo cargo = list.get(i);
                if (cargo.stack.isEmpty()) {
                    if (cargo.hasPromise()) {
                        TransitPromises.clearPromise(cargo);
                    }
                    list.remove(i);
                    TransitPromises.bump();
                    changed = true;
                    pipe.syncTransit();
                    break;
                }
                if (frozen != null && frozen.contains(cargo.id)) {
                    continue;
                }
                if (cargo.state == TransitCargo.State.HELD) {
                    if (now < cargo.retryTick) {
                        continue;
                    }
                    if (cargo.hasPromise() && now - cargo.promiseCreatedTick
                        > LinePipesConfig.promiseTimeoutTicks()) {
                        // Promesa huerfana: se cancela y la carga cae junto a la tuberia, nunca se borra.
                        TransitPromises.clearPromise(cargo);
                        Containers.dropItemStack(level, pos.getX() + 0.5, pos.getY() + 0.5,
                            pos.getZ() + 0.5, cargo.stack.copy());
                        list.remove(i);
                        TransitPromises.bump();
                        pipe.syncTransit();
                        changed = true;
                        break;
                    }
                    if (cargo.blockedEpoch != Long.MIN_VALUE) {
                        if (cargo.blockedEpoch == LineNetwork.topologyEpoch()) {
                            cargo.retryTick = now + RETRY_TICKS;
                            continue;
                        }
                        cargo.blockedEpoch = Long.MIN_VALUE;
                        cargo.hops = 0;
                        cargo.failedMask = 0;
                    }
                    if (retryCenter(level, pos, pipe, cargo, now, countable)) {
                        changed = true;
                        break;
                    }
                    cargo.retryTick = now + RETRY_TICKS;
                    continue;
                }
                if (now < cargo.endTick) {
                    continue;
                }
                if (cargo.state == TransitCargo.State.TO_CENTER) {
                    if (arriveCenter(level, pos, pipe, cargo, now, countable)) {
                        changed = true;
                        break;
                    }
                } else if (cargo.state == TransitCargo.State.TO_EXIT) {
                    if (maxDeliver >= 0) {
                        int allowance = maxDeliver - delivered;
                        if (allowance <= 0) {
                            holdForBudget(pipe, cargo, now);
                            changed = true;
                            break;
                        }
                        if (cargo.stack.getCount() > allowance) {
                            TransitCargo rest = splitForBudget(pipe, cargo, allowance, now,
                                countable);
                            if (rest != null) {
                                changed = true;
                            }
                        }
                    }
                    int got = arriveExit(level, pos, pipe, cargo, i, now, countable);
                    if (countable == null || countable.contains(cargo.id)) {
                        delivered += got;
                    }
                    changed = true;
                    break;
                }
            }
        }
        if (delivered > 0) {
            pipe.setLastMoved(pipe.lastMoved() + delivered);
        }
        return delivered;
    }

    private static boolean retryCenter(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                       TransitCargo cargo, long now,
                                       @Nullable Set<java.util.UUID> countable) {
        // Un reintento retenido vuelve a probar todas las salidas (p.ej. un
        // destino que se lleno y ya tiene hueco).
        cargo.failedMask = 0;
        if (cargo.hops >= PipeBlockEntity.maxTransitHops()) {
            cargo.blockedEpoch = LineNetwork.topologyEpoch();
            cargo.retryTick = now + RETRY_TICKS;
            return false;
        }
        Exit exit = chooseExit(level, pos, pipe, cargo, now);
        if (exit == null) {
            cargo.retryTick = now + RETRY_TICKS;
            return false;
        }
        launchExit(pipe, cargo, exit, now);
        return true;
    }

    private static boolean arriveCenter(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                        TransitCargo cargo, long now,
                                        @Nullable Set<java.util.UUID> countable) {
        if (cargo.hops >= PipeBlockEntity.maxTransitHops()) {
            hold(pipe, cargo, now);
            return true;
        }
        // Round-robin de Hierro: dividir en unidades de 1 item antes de decidir.
        if (isLocalIronCrossing(level, pos) && cargo.stack.getCount() > 1) {
            List<TransitCargo> list = pipe.transitMutable();
            int index = list.indexOf(cargo);
            if (index < 0) {
                return false;
            }
            list.remove(index);
            int count = cargo.stack.getCount();
            boolean counted = countable != null && countable.contains(cargo.id);
            for (int unit = 0; unit < count; unit++) {
                TransitCargo one = cargo.copy();
                one.id = java.util.UUID.randomUUID();
                one.copyPromiseFrom(cargo, true, now);
                if (counted) {
                    countable.add(one.id);
                }
                one.stack = cargo.stack.copyWithCount(1);
                one.state = TransitCargo.State.HELD;
                one.retryTick = now;
                list.add(one);
            }
            TransitPromises.bump();
            pipe.syncTransit();
            return true;
        }
        Exit exit = chooseExit(level, pos, pipe, cargo, now);
        if (exit == null) {
            hold(pipe, cargo, now);
            return true;
        }
        launchExit(pipe, cargo, exit, now);
        return true;
    }

    private static void launchExit(PipeBlockEntity pipe, TransitCargo cargo, Exit exit, long now) {
        cargo.state = TransitCargo.State.TO_EXIT;
        cargo.face = exit.face;
        cargo.exitKind = exit.kind;
        cargo.exitTarget = exit.targetPipe;
        cargo.exitTargetDimension = exit.targetDimension;
        cargo.startTick = now;
        cargo.endTick = now + durationTicks(0.5D, cargo.speed);
        cargo.retryTick = 0L;
        if (exit.kind == TransitCargo.ExitKind.PORT || exit.port != null) {
            // Se comprueba al llegar; el puerto puede llenarse entretanto.
        }
        if (exit.roundRobin) {
            // El cursor se avanza solo cuando se asigna realmente un item.
            advanceRoundRobin(pipe, null);
        }
        pipe.syncTransit();
    }

    /** Cada cruce de Hierro lleva su propio turno; nunca se comparte con el controlador. */
    private static void advanceRoundRobin(PipeBlockEntity pipe, @Nullable PipeBlockEntity ignored) {
        pipe.advanceRoundRobinTurn();
    }

    /** True solo si la tuberia en {@code pos} es un cruce de Hierro (round-robin local). */
    private static boolean isLocalIronCrossing(ServerLevel level, BlockPos pos) {
        BlockState state = level.getBlockState(pos);
        return state.getBlock() instanceof PipeBlock pipeBlock
            && pipeBlock.tier() == PipeTier.IRON;
    }

    private static int arriveExit(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                  TransitCargo cargo, int index, long now,
                                  @Nullable Set<java.util.UUID> countable) {
        Direction face = cargo.face;
        if (face == null) {
            failExit(level, pos, pipe, cargo, Direction.NORTH, now);
            return 0;
        }
        TransitCargo.ExitKind kind = cargo.exitKind;
        if (kind == TransitCargo.ExitKind.PORT) {
            return arrivePort(level, pos, pipe, cargo, index, face, now);
        }
        if (kind == TransitCargo.ExitKind.PIPE) {
            return arrivePipe(level, pos, pipe, cargo, index, face, now, countable);
        }
        if (kind == TransitCargo.ExitKind.ADAPTER) {
            return arriveAdapter(level, pos, pipe, cargo, index, face, now, countable);
        }
        if (kind == TransitCargo.ExitKind.ENDER) {
            return arriveEnder(level, pos, pipe, cargo, index, face, now);
        }
        // Sin tipo (NBT antiguo): inferir por vecino.
        BlockPos np = pos.relative(face);
        if (level.getBlockState(np).getBlock() instanceof PipeBlock) {
            return arrivePipe(level, pos, pipe, cargo, index, face, now, countable);
        }
        return arrivePort(level, pos, pipe, cargo, index, face, now);
    }

    private static int arrivePort(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                  TransitCargo cargo, int index, Direction face, long now) {
        if (cargo.hasPromise()) {
            String dim = level.dimension().location().toString();
            if (!dim.equals(cargo.promiseDestDimension) || cargo.promiseDestPos == null
                || !cargo.promiseDestPos.equals(pos) || cargo.promiseDestFace != face.ordinal()) {
                failExit(level, pos, pipe, cargo, face, now);
                return 0;
            }
        }
        BlockEntity neighbor = level.getBlockEntity(pos.relative(face));
        IItemHandler handler = neighbor == null ? null : neighbor
            .getCapability(ForgeCapabilities.ITEM_HANDLER, face.getOpposite()).orElse(null);
        if (handler == null || !isSinkPort(level, pos, pipe, face, cargo.stack, cargo)) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        ItemStack remaining = cargo.stack.copy();
        for (int slot = 0; slot < handler.getSlots() && !remaining.isEmpty(); slot++) {
            if (!handler.isItemValid(slot, remaining)) {
                continue;
            }
            remaining = handler.insertItem(slot, remaining, false);
        }
        int accepted = cargo.stack.getCount() - remaining.getCount();
        if (accepted <= 0) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        if (remaining.isEmpty()) {
            pipe.transitMutable().remove(index);
            if (cargo.hasPromise()) {
                TransitPromises.clearPromise(cargo);
            }
            TransitPromises.bump();
            pipe.syncTransit();
        } else {
            cargo.stack = remaining.copy();
            failExit(level, pos, pipe, cargo, face, now);
        }
        return accepted;
    }

    private static int arrivePipe(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                  TransitCargo cargo, int index, Direction face, long now,
                                  @Nullable Set<java.util.UUID> countable) {
        BlockPos nextPos = pos.relative(face);
        if (!level.isLoaded(nextPos)) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        BlockState nextState = level.getBlockState(nextPos);
        if (!(nextState.getBlock() instanceof PipeBlock nextPipe)
            || !(level.getBlockEntity(nextPos) instanceof PipeBlockEntity nextBe)
            || !canExitToPipe(level, pos, level.getBlockState(pos), face, nextPos, nextState, nextPipe)) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        TransitCargo remainder = splitForThinnerPipe(cargo, level.getBlockState(pos), nextState,
            nextBe.bufferCapacity(), now, countable);
        pipe.transitMutable().remove(index);
        cargo.hops = cargo.hops + 1;
        cargo.failedMask = 0;
        cargo.arrivedFromLink = null;
        cargo.arrivedFromDimension = null;
        cargo.exitKind = TransitCargo.ExitKind.NONE;
        cargo.exitTarget = null;
        cargo.exitTargetDimension = null;
        cargo.face = face.getOpposite();
        cargo.state = TransitCargo.State.TO_CENTER;
        cargo.startTick = now;
        cargo.speed = speedFor(level, nextPos, nextState);
        cargo.endTick = now + durationTicks(0.5D, cargo.speed);
        nextBe.transitMutable().add(cargo);
        nextBe.recordGoldItemWear(cargo.stack.getCount());
        if (remainder != null) {
            pipe.transitMutable().add(remainder);
        }
        pipe.syncTransit();
        nextBe.syncTransit();
        return 0;
    }

    /**
     * Paquete grande que cruza un acople/reductor hacia una tuberia mas
     * delgada: se parte segun la capacidad interna del tubo destino
     * (1x=4, 2x=8, 4x=16, 8x=32 items). El trozo que cabe continua con el id
     * original; el resto queda retenido en la tuberia origen y se reintenta en
     * el tick siguiente. Asi nunca se pierde ni se duplica ningun item.
     */
    @Nullable
    private static TransitCargo splitForThinnerPipe(TransitCargo cargo, BlockState sourceState,
                                                    BlockState targetState, int targetCapacity,
                                                    long now,
                                                    @Nullable Set<java.util.UUID> countable) {
        // 1.3.1: sin buffer fijo por tramo. La carga viaja entera con su promesa;
        // el espacio real del destino ya se reservo antes de extraer.
        if (true) {
            return null;
        }
        if (!(sourceState.getBlock() instanceof PipeBlock sourcePipe)
            || !(targetState.getBlock() instanceof PipeBlock targetPipe)) {
            return null;
        }
        if (targetPipe.thickness().multiplier() >= sourcePipe.thickness().multiplier()) {
            return null;
        }
        int count = cargo.stack.getCount();
        int limit = Math.max(1, targetCapacity);
        if (count <= limit) {
            return null;
        }
        TransitCargo remainder = cargo.copy();
        remainder.id = java.util.UUID.randomUUID();
        remainder.stack = cargo.stack.copyWithCount(count - limit);
        remainder.state = TransitCargo.State.HELD;
        remainder.face = null;
        remainder.exitKind = TransitCargo.ExitKind.NONE;
        remainder.exitTarget = null;
        remainder.exitTargetDimension = null;
        remainder.startTick = now;
        remainder.endTick = now;
        remainder.retryTick = now + 1L;
        remainder.failedMask = 0;
        cargo.stack = cargo.stack.copyWithCount(limit);
        if (countable != null && countable.contains(cargo.id)) {
            countable.add(remainder.id);
        }
        return remainder;
    }

    private static int arriveAdapter(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                     TransitCargo cargo, int index, Direction face, long now,
                                     @Nullable Set<java.util.UUID> countable) {
        BlockPos targetPos = cargo.exitTarget;
        BlockState state = level.getBlockState(pos);
        if (targetPos == null || !level.isLoaded(targetPos)
            || !(layerBlock(level, targetPos) instanceof PipeBlock targetPipe)
            || !(level.getBlockEntity(targetPos) instanceof PipeBlockEntity targetBe)) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        // Revalidar que el origen sigue mirando al Adaptador y que el destino
        // conserva flecha de entrada por el lado del Adaptador.
        BlockPos adapterPos = pos.relative(face);
        if (!state.getValue(PipeBlock.CONNECTIONS.get(face))
            || state.getValue(PipeBlock.ARROWS.get(face)) != FlowArrow.OUT
            || !level.isLoaded(adapterPos)
            || !(layerBlock(level, adapterPos) instanceof AdapterBlock)) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        if (!adapterTouches(level, adapterPos, targetPos, new HashSet<>())) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        PipeTier ownTier = state.getBlock() instanceof WirelessPipeBlock
            ? WirelessPipeBlock.ENDER_TIER
            : ((PipeBlock) state.getBlock()).tier();
        PipeTier targetTier = targetPipe instanceof WirelessPipeBlock
            ? WirelessPipeBlock.ENDER_TIER : targetPipe.tier();
        if (ownTier != targetTier) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        Direction entryFace = null;
        for (Direction d : Direction.values()) {
            BlockPos n = targetPos.relative(d);
            if (level.isLoaded(n) && layerBlock(level, n) instanceof AdapterBlock) {
                BlockState adState = level.getBlockState(n);
                // connection toward target is opposite of d
                if (adState.getValue(AdapterBlock.CONNECTIONS.get(d.getOpposite()))
                    && adState.getValue(AdapterBlock.CONNECTIONS.get(d))) {
                    entryFace = d;
                    break;
                }
            }
        }
        if (entryFace == null && targetPos != null) {
            entryFace = Direction.NORTH;
        }
        BlockState targetState = level.getBlockState(targetPos);
        if (targetState.getValue(PipeBlock.ARROWS.get(entryFace)) != FlowArrow.IN) {
            failExit(level, pos, pipe, cargo, face, now);
            return 0;
        }
        TransitCargo remainder = splitForThinnerPipe(cargo, state, targetState,
            targetBe.bufferCapacity(), now, countable);
        pipe.transitMutable().remove(index);
        if (remainder != null) {
            pipe.transitMutable().add(remainder);
        }
        cargo.hops = cargo.hops + 1;
        cargo.failedMask = 0;
        cargo.face = entryFace;
        cargo.arrivedFromLink = null;
        cargo.arrivedFromDimension = null;
        cargo.exitKind = TransitCargo.ExitKind.NONE;
        cargo.exitTarget = null;
        cargo.exitTargetDimension = null;
        cargo.state = TransitCargo.State.TO_CENTER;
        cargo.startTick = now;
        cargo.speed = speedFor(level, targetPos, targetState);
        cargo.endTick = now + durationTicks(0.5D, cargo.speed);
        if (cargo.hops >= PipeBlockEntity.maxTransitHops()) {
            cargo.state = TransitCargo.State.HELD;
            cargo.retryTick = now + RETRY_TICKS;
        }
        targetBe.transitMutable().add(cargo);
        targetBe.recordGoldItemWear(cargo.stack.getCount());
        pipe.syncTransit();
        targetBe.syncTransit();
        return 0;
    }

    private static Block layerBlock(ServerLevel level, BlockPos pos) {
        return level.getBlockState(pos).getBlock();
    }

    private static boolean adapterTouches(ServerLevel level, BlockPos from, BlockPos target,
                                          Set<BlockPos> seen) {
        if (!seen.add(from) || !level.isLoaded(from)
            || !(layerBlock(level, from) instanceof AdapterBlock)) {
            return false;
        }
        BlockState state = level.getBlockState(from);
        for (Direction d : Direction.values()) {
            if (!state.getValue(AdapterBlock.CONNECTIONS.get(d))) {
                continue;
            }
            BlockPos n = from.relative(d);
            if (n.equals(target)) {
                return true;
            }
            if (level.isLoaded(n) && layerBlock(level, n) instanceof AdapterBlock
                && adapterTouches(level, n, target, seen)) {
                return true;
            }
        }
        return false;
    }

    private static int arriveEnder(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                   TransitCargo cargo, int index, Direction face, long now) {
        BlockPos targetPos = cargo.exitTarget;
        String dim = cargo.exitTargetDimension;
        if (targetPos == null || dim == null) {
            hold(pipe, cargo, now);
            return 0;
        }
        ResourceKey<net.minecraft.world.level.Level> key = ResourceKey.create(
            net.minecraft.core.registries.Registries.DIMENSION,
            net.minecraft.resources.ResourceLocation.tryParse(dim));
        ServerLevel peerLevel = level.getServer().getLevel(key);
        if (peerLevel == null || !peerLevel.isLoaded(targetPos)
            || !(peerLevel.getBlockState(targetPos).getBlock() instanceof WirelessPipeBlock)
            || !(peerLevel.getBlockEntity(targetPos) instanceof PipeBlockEntity peerBe)) {
            // Extremo descargado o fuera de alcance: esperar sin perder la carga.
            hold(pipe, cargo, now);
            return 0;
        }
        BlockState peerState = peerLevel.getBlockState(targetPos);
        pipe.transitMutable().remove(index);
        cargo.hops = cargo.hops + 1;
        cargo.failedMask = 0;
        cargo.face = null;
        cargo.arrivedFromLink = pos.immutable();
        cargo.arrivedFromDimension = level.dimension().location().toString();
        cargo.exitKind = TransitCargo.ExitKind.NONE;
        cargo.exitTarget = null;
        cargo.exitTargetDimension = null;
        cargo.state = TransitCargo.State.TO_CENTER;
        cargo.startTick = now;
        cargo.speed = speedFor(peerLevel, targetPos, peerState);
        cargo.endTick = now + durationTicks(0.5D, cargo.speed);
        if (cargo.hops >= PipeBlockEntity.maxTransitHops()) {
            cargo.state = TransitCargo.State.HELD;
            cargo.retryTick = now + RETRY_TICKS;
        }
        peerBe.transitMutable().add(cargo);
        peerBe.recordGoldItemWear(cargo.stack.getCount());
        pipe.syncTransit();
        peerBe.syncTransit();
        return 0;
    }

    private static void failExit(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                 TransitCargo cargo, Direction face, long now) {
        TransitPromises.clearPromise(cargo);
        cargo.failedMask |= 1 << face.ordinal();
        cargo.state = TransitCargo.State.TO_CENTER;
        cargo.face = face;
        cargo.exitKind = TransitCargo.ExitKind.NONE;
        cargo.exitTarget = null;
        cargo.exitTargetDimension = null;
        cargo.startTick = now;
        cargo.speed = speedFor(level, pos, level.getBlockState(pos));
        cargo.endTick = now + durationTicks(0.5D, cargo.speed);
        cargo.retryTick = 0L;
        pipe.syncTransit();
    }

    // --- Decision local en el centro ----------------------------------------

    private record Exit(TransitCargo.ExitKind kind, Direction face,
                        @Nullable BlockPos targetPipe, @Nullable String targetDimension,
                        @Nullable IItemHandler port, boolean roundRobin,
                        @Nullable PipeBlockEntity decider, long score, int priority,
                        int order, boolean linkExit,
                        @Nullable String sinkDim, @Nullable BlockPos sinkPos,
                        @Nullable Direction sinkFace, @Nullable IItemHandler sinkHandler) {
        Exit(TransitCargo.ExitKind kind, Direction face,
             @Nullable BlockPos targetPipe, @Nullable String targetDimension,
             @Nullable IItemHandler port, boolean roundRobin,
             @Nullable PipeBlockEntity decider, long score, int priority,
             int order, boolean linkExit) {
            this(kind, face, targetPipe, targetDimension, port, roundRobin, decider, score,
                priority, order, linkExit, null, null, null, null);
        }
    }

    private record SinkTarget(ServerLevel level, BlockPos pos, Direction face,
                              IItemHandler handler, long score, int priority, int order,
                              int distance) {
    }

    @Nullable
    private record SinkCandidate(ServerLevel level, BlockPos pos, BlockState state, int depth,
                                 int distance) {
    }

    private static boolean betterSink(SinkTarget candidate, @Nullable SinkTarget current) {
        if (candidate == null) {
            return false;
        }
        if (current == null) {
            return true;
        }
        if (candidate.score != current.score) {
            return candidate.score > current.score;
        }
        if (candidate.priority != current.priority) {
            return candidate.priority > current.priority;
        }
        if (candidate.order != current.order) {
            return candidate.order < current.order;
        }
        int cmp = candidate.pos.compareTo(current.pos);
        if (cmp != 0) {
            return cmp < 0;
        }
        return candidate.face.ordinal() < current.face.ordinal();
    }

    /**
     * Mejor sumidero alcanzable desde una tuberia vecina, con recorrido
     * iterativo (sin recursion): soporta rectas de 600+ tuberias y usa los
     * limites configurables de saltos y de nodos visitados.
     */
    @Nullable
    private static SinkTarget bestDownstreamSink(ServerLevel level, BlockPos pos, BlockPos targetPos,
                                                 BlockState targetState, PipeBlock targetPipe,
                                                 ItemStack stack, TransitCargo cargo, int distance,
                                                 Set<String> ignoredVisited, int startDepth,
                                                 Map<TransitPromises.PortKey,
                                                     List<TransitPromises.Reservation>> reservations,
                                                 @Nullable java.util.UUID excludePromiseId) {
        int maxHops = sinkScanHops();
        int maxNodes = sinkScanNodes();
        ArrayDeque<SinkCandidate> queue = new ArrayDeque<>();
        queue.add(new SinkCandidate(level, targetPos, targetState, startDepth, distance));
        Set<String> visited = new HashSet<>();
        SinkTarget best = null;
        int visitedCount = 0;
        while (!queue.isEmpty()) {
            SinkCandidate cur = queue.poll();
            if (cur.depth() > maxHops || visitedCount >= maxNodes) {
                continue;
            }
            ServerLevel curLevel = cur.level();
            BlockPos curPos = cur.pos();
            BlockState curState = cur.state();
            String key = curLevel.dimension().location() + "|" + curPos.asLong();
            if (!visited.add(key)) {
                continue;
            }
            if (!(curLevel.getBlockEntity(curPos) instanceof PipeBlockEntity be)) {
                continue;
            }
            visitedCount++;
            // Puertos sumidero locales de la tuberia alcanzada.
            for (Direction face : Direction.values()) {
                IItemHandler handler = sinkHandler(curLevel, curPos, be, curState, face);
                if (handler == null || !isSinkPort(curLevel, curPos, be, face, stack, cargo)) {
                    continue;
                }
                TransitPromises.PortKey portKey = TransitPromises.PortKey.of(curLevel, curPos, face);
                if (sinkRoom(curLevel, curPos, face, handler, stack, reservations, portKey,
                    excludePromiseId) <= 0) {
                    continue;
                }
                long score = portScore(be, face, handler, stack, cur.distance());
                SinkTarget c = new SinkTarget(curLevel, curPos.immutable(), face, handler, score,
                    be.priority(face), be.order(face), cur.distance());
                if (betterSink(c, best)) {
                    best = c;
                }
            }
            // Salidas hacia mas tuberias.
            for (Direction face : Direction.values()) {
                BlockPos n = curPos.relative(face);
                if (!curLevel.isLoaded(n)) {
                    continue;
                }
                BlockState ns = curLevel.getBlockState(n);
                if (ns.getBlock() instanceof PipeBlock np) {
                    if (canExitToPipe(curLevel, curPos, curState, face, n, ns, np)) {
                        queue.add(new SinkCandidate(curLevel, n, ns, cur.depth() + 1,
                            cur.distance() + 1));
                    }
                } else if (ns.getBlock() instanceof AdapterBlock
                    && curState.getValue(PipeBlock.ARROWS.get(face)) == FlowArrow.OUT) {
                    for (BlockPos t : adapterTargets(curLevel, n, curState)) {
                        if (t.equals(curPos) || !curLevel.isLoaded(t)) {
                            continue;
                        }
                        BlockState ts = curLevel.getBlockState(t);
                        if (ts.getBlock() instanceof PipeBlock) {
                            queue.add(new SinkCandidate(curLevel, t, ts, cur.depth() + 1,
                                cur.distance() + 1));
                        }
                    }
                }
            }
            if (curState.getBlock() instanceof WirelessPipeBlock
                && curLevel.getBlockEntity(curPos) instanceof PipeBlockEntity wbe) {
                List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
                if (wbe.hasWirelessPeer()) {
                    net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(curLevel, curPos, wbe);
                    if (active != null) {
                        peers.add(active);
                    }
                } else {
                    peers.addAll(WirelessLinks.activePeers(curLevel, curPos, wbe));
                }
                for (net.minecraft.core.GlobalPos peer : peers) {
                    ServerLevel pl = curLevel.getServer().getLevel(peer.dimension());
                    if (pl == null || !pl.isLoaded(peer.pos())) {
                        continue;
                    }
                    BlockState ps = pl.getBlockState(peer.pos());
                    if (ps.getBlock() instanceof PipeBlock) {
                        queue.add(new SinkCandidate(pl, peer.pos(), ps, cur.depth() + 1,
                            cur.distance() + 1));
                    }
                }
            }
        }
        return best;
    }

    static List<BlockPos> adapterTargets(ServerLevel level, BlockPos adapterPos,
                                        BlockState originState) {
        List<BlockPos> targets = new ArrayList<>();
        if (!(originState.getBlock() instanceof PipeBlock own)) {
            return targets;
        }
        PipeTier tier = own instanceof WirelessPipeBlock ? WirelessPipeBlock.ENDER_TIER : own.tier();
        collectAdapterTargets(level, adapterPos, tier, new HashSet<>(), targets);
        return targets;
    }

    private record RouteStep(TransitCargo.ExitKind kind, Direction face) {
    }

    private record RouteNode(BlockPos pos, int depth) {
    }

    private static final Map<String, Map<Long, RouteStep>> ROUTE_CACHE = new HashMap<>();
    private static long routeCacheEpoch = Long.MIN_VALUE;

    /** Rutas inversas por destino (desde cada tuberia, primer paso hacia el puerto prometido). */
    private static Map<Long, RouteStep> reverseRoutes(ServerLevel level, BlockPos targetPos,
                                                       Direction targetFace) {
        long epoch = LineNetwork.topologyEpoch();
        if (routeCacheEpoch != epoch) {
            ROUTE_CACHE.clear();
            routeCacheEpoch = epoch;
        }
        String key = level.dimension().location() + "|" + targetPos.asLong() + "|"
            + targetFace.ordinal();
        Map<Long, RouteStep> cached = ROUTE_CACHE.get(key);
        if (cached != null) {
            return cached;
        }
        Map<Long, RouteStep> map = new HashMap<>();
        ROUTE_CACHE.put(key, map);
        if (!level.isLoaded(targetPos)) {
            return map;
        }
        BlockState targetState = level.getBlockState(targetPos);
        if (!(targetState.getBlock() instanceof PipeBlock targetPipe)) {
            return map;
        }
        ArrayDeque<RouteNode> queue = new ArrayDeque<>();
        queue.add(new RouteNode(targetPos.immutable(), 0));
        Set<Long> seen = new HashSet<>();
        seen.add(targetPos.asLong());
        int visited = 0;
        int maxHops = sinkScanHops();
        int maxNodes = sinkScanNodes();
        while (!queue.isEmpty()) {
            RouteNode cur = queue.poll();
            if (cur.depth() >= maxHops || visited >= maxNodes) {
                continue;
            }
            BlockPos curPos = cur.pos();
            BlockState curState = level.getBlockState(curPos);
            if (!(curState.getBlock() instanceof PipeBlock curPipe)) {
                continue;
            }
            visited++;
            for (Direction d : Direction.values()) {
                BlockPos pred = curPos.relative(d);
                if (!level.isLoaded(pred) || seen.contains(pred.asLong())) {
                    continue;
                }
                BlockState predState = level.getBlockState(pred);
                if (!(predState.getBlock() instanceof PipeBlock predPipe)) {
                    continue;
                }
                Direction stepFace = d.getOpposite();
                if (!canExitToPipe(level, pred, predState, stepFace, curPos, curState, curPipe)) {
                    continue;
                }
                if (seen.add(pred.asLong())) {
                    map.put(pred.asLong(), new RouteStep(TransitCargo.ExitKind.PIPE, stepFace));
                    queue.add(new RouteNode(pred.immutable(), cur.depth() + 1));
                }
            }
        }
        return map;
    }

    private static ServerLevel destinationLevel(ServerLevel origin, String dim) {
        if (origin.dimension().location().toString().equals(dim)) {
            return origin;
        }
        ResourceKey<net.minecraft.world.level.Level> key = ResourceKey.create(
            net.minecraft.core.registries.Registries.DIMENSION,
            net.minecraft.resources.ResourceLocation.tryParse(dim));
        return origin.getServer().getLevel(key);
    }

    private static void promiseToSink(TransitCargo cargo, Exit exit, ServerLevel originLevel,
                                      BlockPos originPipe, long now) {
        if (exit.sinkDim() == null || exit.sinkPos() == null || exit.sinkFace() == null) {
            return;
        }
        ServerLevel destLevel = destinationLevel(originLevel, exit.sinkDim());
        if (destLevel == null) {
            return;
        }
        if (cargo.promiseOriginPos == null) {
            BlockPos originPos = cargo.originPipe != null ? cargo.originPipe : originPipe;
            Direction originFace = cargo.originFace >= 0 && cargo.originFace < 6
                ? Direction.values()[cargo.originFace] : exit.face();
            TransitPromises.setPromise(cargo, destLevel, exit.sinkPos(), exit.sinkFace(),
                originLevel, originPos, originFace, now);
        } else {
            TransitPromises.setPromise(cargo, destLevel, exit.sinkPos(), exit.sinkFace(),
                null, null, null, now);
        }
    }

    private static Exit exitFromSink(TransitCargo.ExitKind kind, Direction face,
                                     @Nullable BlockPos targetPipe, @Nullable String targetDim,
                                     @Nullable IItemHandler port, boolean roundRobin,
                                     boolean linkExit, SinkTarget sink) {
        return new Exit(kind, face, targetPipe, targetDim, port, roundRobin, null,
            sink.score(), sink.priority(), sink.order(), linkExit,
            sink.level().dimension().location().toString(), sink.pos(), sink.face(),
            sink.handler());
    }

    /** Comprueba que la cara del puerto prometido sigue siendo valida para la carga. */
    private static boolean promisePortValid(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                            TransitCargo cargo, Direction face) {
        BlockState state = level.getBlockState(pos);
        IItemHandler handler = sinkHandler(level, pos, pipe, state, face);
        return handler != null && isSinkPort(level, pos, pipe, face, cargo.stack, cargo);
    }

    /** True si desde startPos (tuberia) se alcanza la tuberia/puerto destino por salidas validas. */
    private static boolean leadsToPromiseTarget(ServerLevel level, BlockPos startPos,
                                                BlockPos targetPos, String targetDim,
                                                Direction targetFace, TransitCargo cargo) {
        int maxHops = sinkScanHops();
        int maxNodes = sinkScanNodes();
        ArrayDeque<SinkScanNode> queue = new ArrayDeque<>();
        queue.add(new SinkScanNode(level, startPos, 0));
        Set<String> seen = new HashSet<>();
        int visited = 0;
        while (!queue.isEmpty()) {
            SinkScanNode cur = queue.poll();
            if (cur.depth() > maxHops || visited >= maxNodes) {
                continue;
            }
            ServerLevel cl = cur.level();
            BlockPos cp = cur.pos();
            if (!cl.isLoaded(cp)) {
                continue;
            }
            String key = cl.dimension().location() + "|" + cp.asLong();
            if (!seen.add(key)) {
                continue;
            }
            visited++;
            if (cl.dimension().location().toString().equals(targetDim) && cp.equals(targetPos)) {
                if (cl.getBlockEntity(cp) instanceof PipeBlockEntity be) {
                    return promisePortValid(cl, cp, be, cargo, targetFace);
                }
                return false;
            }
            BlockState cs = cl.getBlockState(cp);
            if (!(cs.getBlock() instanceof PipeBlock cpipe)) {
                continue;
            }
            for (Direction d : Direction.values()) {
                if (!cs.getValue(PipeBlock.CONNECTIONS.get(d))) {
                    continue;
                }
                BlockPos n = cp.relative(d);
                if (!cl.isLoaded(n)) {
                    continue;
                }
                BlockState ns = cl.getBlockState(n);
                if (ns.getBlock() instanceof PipeBlock np) {
                    if (canExitToPipe(cl, cp, cs, d, n, ns, np)) {
                        queue.add(new SinkScanNode(cl, n, cur.depth() + 1));
                    }
                } else if (ns.getBlock() instanceof AdapterBlock
                    && cs.getValue(PipeBlock.ARROWS.get(d)) == FlowArrow.OUT) {
                    for (BlockPos t : adapterTargets(cl, n, cs)) {
                        if (!t.equals(cp) && cl.isLoaded(t)
                            && cl.getBlockState(t).getBlock() instanceof PipeBlock) {
                            queue.add(new SinkScanNode(cl, t, cur.depth() + 1));
                        }
                    }
                }
            }
            if (cs.getBlock() instanceof WirelessPipeBlock && cl.getBlockEntity(cp) instanceof PipeBlockEntity wbe) {
                List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
                if (wbe.hasWirelessPeer()) {
                    net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(cl, cp, wbe);
                    if (active != null) peers.add(active);
                } else {
                    peers.addAll(WirelessLinks.activePeers(cl, cp, wbe));
                }
                for (net.minecraft.core.GlobalPos peer : peers) {
                    ServerLevel pl = cl.getServer().getLevel(peer.dimension());
                    if (pl != null && pl.isLoaded(peer.pos())
                        && pl.getBlockState(peer.pos()).getBlock() instanceof PipeBlock) {
                        queue.add(new SinkScanNode(pl, peer.pos(), cur.depth() + 1));
                    }
                }
            }
        }
        return false;
    }

    @Nullable
    private static Exit exitTowardPromise(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                          BlockState state, TransitCargo cargo, ItemStack stack) {
        if (!cargo.hasPromise() || cargo.promiseDestPos == null || cargo.promiseDestFace < 0) {
            return null;
        }
        String targetDim = cargo.promiseDestDimension;
        BlockPos targetPos = cargo.promiseDestPos;
        Direction targetFace = Direction.values()[cargo.promiseDestFace];
        String hereDim = level.dimension().location().toString();
        if (hereDim.equals(targetDim) && pos.equals(targetPos)) {
            if (!promisePortValid(level, pos, pipe, cargo, targetFace)) {
                return null;
            }
            IItemHandler handler = sinkHandler(level, pos, pipe, state, targetFace);
            if (handler == null) {
                return null;
            }
            SinkTarget sink = new SinkTarget(level, pos.immutable(), targetFace, handler,
                portScore(pipe, targetFace, handler, stack, cargo.hops), pipe.priority(targetFace),
                pipe.order(targetFace), cargo.hops);
            return exitFromSink(TransitCargo.ExitKind.PORT, targetFace, null, null, handler,
                false, false, sink);
        }
        // Camino rapido: rutas inversas en la misma dimension (redes de tuberias).
        if (hereDim.equals(targetDim)) {
            Map<Long, RouteStep> routes = reverseRoutes(level, targetPos, targetFace);
            RouteStep step = routes.get(pos.asLong());
            if (step != null && step.kind() == TransitCargo.ExitKind.PIPE) {
                BlockPos nextPos = pos.relative(step.face());
                if (level.isLoaded(nextPos)) {
                    BlockState nextState = level.getBlockState(nextPos);
                    if (nextState.getBlock() instanceof PipeBlock nextPipe
                        && canExitToPipe(level, pos, state, step.face(), nextPos, nextState, nextPipe)) {
                        // El objetivo real se resuelve al llegar; solo importa el primer paso.
                        return new Exit(TransitCargo.ExitKind.PIPE, step.face(), null, null,
                            null, false, null, 0L, 0, 0, false,
                            targetDim, targetPos, targetFace, null);
                    }
                }
            }
        }
        // Ruta general: tuberias, Adaptadores y enlaces Ender.
        for (Direction face : Direction.values()) {
            if (!state.getValue(PipeBlock.CONNECTIONS.get(face))) {
                continue;
            }
            BlockPos nextPos = pos.relative(face);
            if (!level.isLoaded(nextPos)) {
                continue;
            }
            BlockState nextState = level.getBlockState(nextPos);
            if (nextState.getBlock() instanceof PipeBlock nextPipe) {
                if (!canExitToPipe(level, pos, state, face, nextPos, nextState, nextPipe)) {
                    continue;
                }
                if (leadsToPromiseTarget(level, nextPos, targetPos, targetDim, targetFace, cargo)) {
                    if (hereDim.equals(targetDim) && nextPos.equals(targetPos)) {
                        SinkTarget sink = new SinkTarget(level, targetPos, targetFace, null,
                            0L, 0, 0, 0);
                        return new Exit(TransitCargo.ExitKind.PIPE, face, null, null, null,
                            false, null, 0L, 0, 0, false, targetDim, targetPos, targetFace,
                            null);
                    }
                    return new Exit(TransitCargo.ExitKind.PIPE, face, null, null, null,
                        false, null, 0L, 0, 0, false, targetDim, targetPos, targetFace, null);
                }
            } else if (nextState.getBlock() instanceof AdapterBlock
                && state.getValue(PipeBlock.ARROWS.get(face)) == FlowArrow.OUT) {
                for (BlockPos t : adapterTargets(level, nextPos, state)) {
                    if (t.equals(pos) || !level.isLoaded(t)
                        || !(level.getBlockState(t).getBlock() instanceof PipeBlock)) {
                        continue;
                    }
                    if (leadsToPromiseTarget(level, t, targetPos, targetDim, targetFace, cargo)) {
                        return new Exit(TransitCargo.ExitKind.ADAPTER, face, t, null, null,
                            false, null, 0L, 0, 0, false, targetDim, targetPos, targetFace,
                            null);
                    }
                }
            }
        }
        if (state.getBlock() instanceof WirelessPipeBlock) {
            List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
            if (pipe.hasWirelessPeer()) {
                net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(level, pos, pipe);
                if (active != null) peers.add(active);
            } else {
                peers.addAll(WirelessLinks.activePeers(level, pos, pipe));
            }
            for (net.minecraft.core.GlobalPos peer : peers) {
                ServerLevel pl = level.getServer().getLevel(peer.dimension());
                if (pl == null || !pl.isLoaded(peer.pos())) {
                    continue;
                }
                if (!pl.getBlockState(peer.pos()).getBlock().getClass().equals(WirelessPipeBlock.class)) {
                    continue;
                }
                if (leadsToPromiseTarget(pl, peer.pos(), targetPos, targetDim, targetFace, cargo)) {
                    return new Exit(TransitCargo.ExitKind.ENDER, Direction.NORTH, peer.pos(),
                        peer.dimension().location().toString(), null, false, null, 0L, 0, 0,
                        true, targetDim, targetPos, targetFace, null);
                }
            }
        }
        return null;
    }

    private static List<Exit> collectExitCandidates(ServerLevel level, BlockPos pos,
                                                    PipeBlockEntity pipe, BlockState state,
                                                    TransitCargo cargo, ItemStack stack,
                                                    Map<TransitPromises.PortKey,
                                                        List<TransitPromises.Reservation>> reservations,
                                                    @Nullable java.util.UUID excludePromiseId,
                                                    @Nullable Direction onlyFace) {
        List<Exit> candidates = new ArrayList<>();
        for (Direction face : Direction.values()) {
            if (onlyFace != null && face != onlyFace) {
                continue;
            }
            if (!state.getValue(PipeBlock.CONNECTIONS.get(face))) {
                continue;
            }
            IItemHandler handler = sinkHandler(level, pos, pipe, state, face);
            if (handler != null && isSinkPort(level, pos, pipe, face, stack, cargo)) {
                TransitPromises.PortKey key = TransitPromises.PortKey.of(level, pos, face);
                if (sinkRoom(level, pos, face, handler, stack, reservations, key,
                    excludePromiseId) > 0) {
                    SinkTarget sink = new SinkTarget(level, pos.immutable(), face, handler,
                        portScore(pipe, face, handler, stack, cargo.hops),
                        pipe.priority(face), pipe.order(face), cargo.hops);
                    candidates.add(exitFromSink(TransitCargo.ExitKind.PORT, face, null, null,
                        handler, false, false, sink));
                }
            }
            BlockPos nextPos = pos.relative(face);
            if (!level.isLoaded(nextPos)) {
                continue;
            }
            BlockState nextState = level.getBlockState(nextPos);
            if (nextState.getBlock() instanceof PipeBlock nextPipe) {
                if (canExitToPipe(level, pos, state, face, nextPos, nextState, nextPipe)) {
                    SinkTarget downstream = bestDownstreamSink(level, pos, nextPos, nextState,
                        nextPipe, stack, cargo, cargo.hops + 1, new HashSet<>(), 0,
                        reservations, excludePromiseId);
                    if (downstream != null) {
                        candidates.add(exitFromSink(TransitCargo.ExitKind.PIPE, face, null,
                            null, null, false, false, downstream));
                    }
                }
            } else if (nextState.getBlock() instanceof AdapterBlock) {
                if (state.getValue(PipeBlock.ARROWS.get(face)) == FlowArrow.OUT) {
                    for (BlockPos t : adapterTargets(level, nextPos, state)) {
                        if (t.equals(pos) || !level.isLoaded(t)) {
                            continue;
                        }
                        BlockState ts = level.getBlockState(t);
                        if (!(ts.getBlock() instanceof PipeBlock tp)) {
                            continue;
                        }
                        SinkTarget downstream = bestDownstreamSink(level, pos, t, ts, tp, stack,
                            cargo, cargo.hops + 1, new HashSet<>(), 0, reservations,
                            excludePromiseId);
                        if (downstream != null) {
                            candidates.add(exitFromSink(TransitCargo.ExitKind.ADAPTER, face, t,
                                null, null, false, false, downstream));
                        }
                    }
                }
            }
        }
        if (state.getBlock() instanceof WirelessPipeBlock && onlyFace == null) {
            List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
            if (pipe.hasWirelessPeer()) {
                net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(level, pos, pipe);
                if (active != null) peers.add(active);
            } else {
                peers.addAll(WirelessLinks.activePeers(level, pos, pipe));
            }
            for (net.minecraft.core.GlobalPos peer : peers) {
                if (cargo.arrivedFromLink != null && cargo.arrivedFromDimension != null
                    && cargo.arrivedFromLink.equals(peer.pos())
                    && cargo.arrivedFromDimension.equals(peer.dimension().location().toString())) {
                    continue;
                }
                ServerLevel pl = level.getServer().getLevel(peer.dimension());
                if (pl == null || !pl.isLoaded(peer.pos())) {
                    continue;
                }
                BlockState ps = pl.getBlockState(peer.pos());
                if (!(ps.getBlock() instanceof WirelessPipeBlock)) {
                    continue;
                }
                SinkTarget downstream = bestDownstreamSink(pl, pos, peer.pos(), ps,
                    (PipeBlock) ps.getBlock(), stack, cargo, cargo.hops + 1, new HashSet<>(), 0,
                    reservations, excludePromiseId);
                if (downstream != null) {
                    candidates.add(exitFromSink(TransitCargo.ExitKind.ENDER, Direction.NORTH,
                        peer.pos(), peer.dimension().location().toString(), null, false, true,
                        downstream));
                }
            }
        }
        return candidates;
    }

    @Nullable
    private static Exit chooseExit(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                   TransitCargo cargo, long now) {
        ItemStack stack = cargo.stack;
        if (stack.isEmpty()) {
            return null;
        }
        BlockState state = level.getBlockState(pos);
        boolean iron = isLocalIronCrossing(level, pos);
        java.util.UUID excludeId = cargo.hasPromise() ? cargo.promiseId : null;
        Map<TransitPromises.PortKey, List<TransitPromises.Reservation>> reservations =
            TransitPromises.reservations(level, pos);

        if (cargo.hasPromise() && !iron) {
            Exit toward = exitTowardPromise(level, pos, pipe, state, cargo, stack);
            if (toward != null) {
                return toward;
            }
            TransitPromises.clearPromise(cargo);
            excludeId = null;
            reservations = TransitPromises.reservations(level, pos);
        }

        List<Exit> candidates = collectExitCandidates(level, pos, pipe, state, cargo, stack,
            reservations, excludeId, null);
        if (candidates.isEmpty()) {
            return null;
        }
        if (iron) {
            List<Exit> ring = new ArrayList<>(candidates);
            ring.sort((a, b) -> compareStable(a, b, level));
            int start = Math.floorMod(pipe.roundRobinTurn(), ring.size());
            Exit chosen = ring.get(start);
            promiseToSink(cargo, chosen, level, pos, now);
            return new Exit(chosen.kind(), chosen.face(), chosen.targetPipe(),
                chosen.targetDimension(), chosen.port(), ring.size() > 1, null,
                chosen.score(), chosen.priority(), chosen.order(), chosen.linkExit(),
                chosen.sinkDim(), chosen.sinkPos(), chosen.sinkFace(), chosen.sinkHandler());
        }
        candidates.sort((a, b) -> {
            int cmp = Long.compare(b.score(), a.score());
            if (cmp != 0) {
                return cmp;
            }
            return compareStable(a, b, level);
        });
        Exit chosen = candidates.get(0);
        promiseToSink(cargo, chosen, level, pos, now);
        return chosen;
    }

    private static int compareStable(Exit a, Exit b, ServerLevel level) {
        int cmp = Integer.compare(b.priority, a.priority);
        if (cmp != 0) {
            return cmp;
        }
        cmp = Integer.compare(a.order, b.order);
        if (cmp != 0) {
            return cmp;
        }
        if (a.targetPipe != null && b.targetPipe != null) {
            cmp = a.targetPipe.compareTo(b.targetPipe);
            if (cmp != 0) {
                return cmp;
            }
        }
        return Integer.compare(a.face.ordinal(), b.face.ordinal());
    }

    private static long portScore(PipeBlockEntity pipe, Direction face, IItemHandler handler,
                                  ItemStack stack, int distance) {
        long priority = (long) pipe.priority(face) * 1_000_000L;
        long holds = 0L;
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            ItemStack current = handler.getStackInSlot(slot);
            if (!current.isEmpty() && ItemStack.isSameItemSameTags(current, stack)) {
                holds = 100_000L;
                break;
            }
        }
        long whiteBonus = 0L;
        PortFilter insertFilter = pipe.insertFilter(face);
        if (insertFilter.isWhitelist() && insertFilter.entryCount() > 0
            && insertFilter.allows(stack)) {
            // Un destino con filtro blanco explicito para este item gana a un
            // sumidero generico que ya guarda el mismo item (p. ej. el horno
            // de Angel frente al barril de origen en un anillo).
            whiteBonus = 200_000L;
        }
        long fill = 10_000L;
        long used = 0;
        long total = 0;
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            int limit = handler.getSlotLimit(slot);
            total += limit;
            used += Math.min(handler.getStackInSlot(slot).getCount(), limit);
        }
        if (total > 0) {
            fill = Math.round((1.0D - (double) used / (double) total) * 10_000.0D);
        }
        return priority + holds + whiteBonus + fill - (long) pipe.order(face) * 1_000L
            - (long) distance * 10L;
    }

    // --- Puertos y tuberias --------------------------------------------------

    @Nullable
    private static IItemHandler handlerFor(ServerLevel level, BlockPos pos, Direction face) {
        BlockPos neighborPos = pos.relative(face);
        if (!level.isLoaded(neighborPos)) {
            return null;
        }
        BlockState state = level.getBlockState(neighborPos);
        if (state.getBlock() instanceof PipeBlock || state.getBlock() instanceof AdapterBlock) {
            return null;
        }
        BlockEntity be = level.getBlockEntity(neighborPos);
        if (be == null) {
            return null;
        }
        return be.getCapability(ForgeCapabilities.ITEM_HANDLER, face.getOpposite()).orElse(null);
    }

    @Nullable
    private static IItemHandler sinkHandler(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                            BlockState state, Direction face) {
        if (!pipe.hasPort(face) || !state.getValue(PipeBlock.CONNECTIONS.get(face))) {
            return null;
        }
        return handlerFor(level, pos, face);
    }

    private static boolean redstoneDisabled(ServerLevel level, BlockPos pos, Direction face) {
        // Senal vanilla de una fuente de redstone adyacente a la tuberia. Se
        // consulta el getSignal propio del bloque vecino (no el debil
        // propagado por un contenedor/banca electrificado) para no confundir
        // la redstone de una banca con el apagado del puerto de su tuberia.
        for (Direction d : Direction.values()) {
            BlockPos neighbor = pos.relative(d);
            if (!level.isLoaded(neighbor)) {
                continue;
            }
            BlockState neighborState = level.getBlockState(neighbor);
            if (neighborState.getSignal(level, neighbor, d) > 0
                || neighborState.getDirectSignal(level, neighbor, d.getOpposite()) > 0) {
                return true;
            }
        }
        return false;
    }

    static boolean isSourcePort(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                BlockState state, Direction face) {
        if (!pipe.hasPort(face) || pipe.isDisconnected(face) || pipe.isGateBlocked()) {
            return false;
        }
        FlowArrow arrow = state.getValue(PipeBlock.ARROWS.get(face));
        PortMode effective = pipe.effectiveMode(level, face);
        if (arrow != FlowArrow.IN || !effective.canPull()) {
            return false;
        }
        if (redstoneDisabled(level, pos, face)) {
            return false;
        }
        return handlerFor(level, pos, face) != null;
    }

    /**
     * Remaining units a requester port still accepts for this stack: target
     * minus what the destination already holds minus active promises toward
     * this insertion port. Integer.MAX_VALUE when no requester is configured.
     */
    static int requesterRoom(ServerLevel level, BlockPos pipePos, Direction face, ItemStack stack,
                             @Nullable Map<TransitPromises.PortKey,
                                 List<TransitPromises.Reservation>> reservations,
                             @Nullable java.util.UUID excludePromiseId) {
        if (stack == null || stack.isEmpty()
            || !(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
            return Integer.MAX_VALUE;
        }
        RequesterConfig requester = pipe.requester(face);
        if (!requester.enabled()) {
            return Integer.MAX_VALUE;
        }
        if (!requester.matches(stack)) {
            return 0;
        }
        IItemHandler handler = handlerFor(level, pipePos, face);
        if (handler == null) {
            return 0;
        }
        int have = requester.countIn(handler);
        int incoming = 0;
        if (reservations != null) {
            List<TransitPromises.Reservation> list = reservations.get(
                TransitPromises.PortKey.of(level, pipePos, face));
            if (list != null) {
                for (TransitPromises.Reservation reservation : list) {
                    if (excludePromiseId != null && excludePromiseId.equals(reservation.id())) {
                        continue;
                    }
                    if (ItemStack.isSameItemSameTags(reservation.stack(), stack)) {
                        incoming += reservation.stack().getCount();
                    }
                }
            }
        }
        return Math.max(0, requester.target() - have - incoming);
    }

    private static int sinkRoom(ServerLevel level, BlockPos pos, Direction face, IItemHandler handler,
                                ItemStack stack,
                                @Nullable Map<TransitPromises.PortKey,
                                    List<TransitPromises.Reservation>> reservations,
                                TransitPromises.PortKey key,
                                @Nullable java.util.UUID excludePromiseId) {
        int space = TransitPromises.promisableSpace(handler, stack, reservations, key,
            excludePromiseId);
        if (space <= 0) {
            return 0;
        }
        int requester = requesterRoom(level, pos, face, stack, reservations, excludePromiseId);
        return Math.min(space, requester);
    }

    private static boolean isSinkPort(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                      Direction face, ItemStack stack, TransitCargo cargo) {
        BlockState state = level.getBlockState(pos);
        if (!pipe.hasPort(face) || pipe.isDisconnected(face) || pipe.isGateBlocked()
            || !state.getValue(PipeBlock.CONNECTIONS.get(face))) {
            return false;
        }
        FlowArrow arrow = state.getValue(PipeBlock.ARROWS.get(face));
        PortMode effective = pipe.effectiveMode(level, face);
        if (arrow != FlowArrow.OUT || !effective.canPush()) {
            return false;
        }
        // R7: no devolver de inmediato por el mismo puerto que extrajo la carga.
        if (cargo.originPipe != null && cargo.originPipe.equals(pos)
            && cargo.originFace == face.ordinal()) {
            return false;
        }
        if (!pipe.allows(face, stack) || !pipe.insertFilter(face).allows(stack)) {
            return false;
        }
        IItemHandler handler = handlerFor(level, pos, face);
        if (handler == null || freeSpaceFor(handler, stack) <= 0) {
            return false;
        }
        java.util.UUID exclude = cargo != null && cargo.hasPromise() ? cargo.promiseId : null;
        return requesterRoom(level, pos, face, stack, TransitPromises.reservations(level, pos),
            exclude) > 0;
    }

    static boolean canExitToPipe(ServerLevel level, BlockPos pos, BlockState state,
                                 Direction face, BlockPos nextPos, BlockState nextState,
                                 PipeBlock nextPipe) {
        if (!state.getValue(PipeBlock.CONNECTIONS.get(face))) {
            return false;
        }
        FlowArrow leaving = state.getValue(PipeBlock.ARROWS.get(face));
        if (leaving != FlowArrow.OUT) {
            return false;
        }
        if (!nextState.getValue(PipeBlock.CONNECTIONS.get(face.getOpposite()))) {
            return false;
        }
        PipeBlock ownPipe = state.getBlock() instanceof PipeBlock p ? p : null;
        if (ownPipe == null) {
            return false;
        }
        if (level.getBlockEntity(nextPos) instanceof PipeBlockEntity nextBe && nextBe.isGateBlocked()) {
            return false;
        }
        boolean coupled = PipeCouplings.itemCoupled(level, pos, face);
        if (!coupled && nextPipe.thickness() != ownPipe.thickness()) {
            return false;
        }
        FlowArrow entering = nextState.getValue(PipeBlock.ARROWS.get(face.getOpposite()));
        if (entering == FlowArrow.IN) {
            return true;
        }
        return entering == FlowArrow.OUT && componentHasBranch(level, pos, state);
    }

    private static void addAdapterExits(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                        BlockState state, Direction face, BlockPos adapterPos,
                                        ItemStack stack, TransitCargo cargo, boolean iron,
                                        @Nullable PipeBlockEntity controller, List<Exit> out) {
        // Se completa en el paso 10 (acoples, adaptadores y Ender).
        if (!state.getValue(PipeBlock.CONNECTIONS.get(face))
            || state.getValue(PipeBlock.ARROWS.get(face)) != FlowArrow.OUT) {
            return;
        }
        if (!(state.getBlock() instanceof PipeBlock own)) {
            return;
        }
        PipeTier ownTier = own instanceof WirelessPipeBlock ? WirelessPipeBlock.ENDER_TIER : own.tier();
        Set<BlockPos> visited = new HashSet<>();
        addAdapterExitsRec(level, pos, face, adapterPos, ownTier, visited, out, pipe, controller);
    }

    private static void addAdapterExitsRec(ServerLevel level, BlockPos origin, Direction originFace,
                                           BlockPos adapterPos, PipeTier ownTier,
                                           Set<BlockPos> visited, List<Exit> out,
                                           PipeBlockEntity pipe, @Nullable PipeBlockEntity controller) {
        if (!visited.add(adapterPos) || !level.isLoaded(adapterPos)
            || !(level.getBlockState(adapterPos).getBlock() instanceof AdapterBlock)) {
            return;
        }
        BlockState adapterState = level.getBlockState(adapterPos);
        for (Direction d : Direction.values()) {
            if (!adapterState.getValue(AdapterBlock.CONNECTIONS.get(d))) {
                continue;
            }
            BlockPos n = adapterPos.relative(d);
            if (!level.isLoaded(n) || n.equals(origin)) {
                continue;
            }
            BlockState ns = level.getBlockState(n);
            if (ns.getBlock() instanceof AdapterBlock) {
                addAdapterExitsRec(level, origin, originFace, n, ownTier, visited, out, pipe, controller);
            } else if (ns.getBlock() instanceof PipeBlock np) {
                PipeTier nt = np instanceof WirelessPipeBlock ? WirelessPipeBlock.ENDER_TIER : np.tier();
                if (nt != ownTier) {
                    continue;
                }
                FlowArrow entering = ns.getValue(PipeBlock.ARROWS.get(d.getOpposite()));
                if (entering != FlowArrow.IN) {
                    continue;
                }
                if (ns.getValue(PipeBlock.CONNECTIONS.get(d.getOpposite()))) {
                    out.add(new Exit(TransitCargo.ExitKind.ADAPTER, originFace, n, null, null,
                        false, controller, -900_000L - (long) pipe.order(originFace) * 1000L,
                        0, pipe.order(originFace), false));
                }
            }
        }
    }

    private static void addEnderExits(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                      BlockState state, ItemStack stack, TransitCargo cargo,
                                      boolean iron, @Nullable PipeBlockEntity controller,
                                      List<Exit> out) {
        // Se completa en el paso 10. Por ahora solo enlaces activos cargados.
        if (!(state.getBlock() instanceof WirelessPipeBlock)) {
            return;
        }
        List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
        if (pipe.hasWirelessPeer()) {
            net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(level, pos, pipe);
            if (active != null) {
                peers.add(active);
            }
        } else {
            peers.addAll(WirelessLinks.activePeers(level, pos, pipe));
        }
        for (net.minecraft.core.GlobalPos peer : peers) {
            if (cargo.arrivedFromLink != null && cargo.arrivedFromDimension != null
                && cargo.arrivedFromLink.equals(peer.pos())
                && cargo.arrivedFromDimension.equals(peer.dimension().location().toString())) {
                continue;
            }
            ServerLevel peerLevel = level.getServer().getLevel(peer.dimension());
            if (peerLevel == null || !peerLevel.isLoaded(peer.pos())) {
                continue;
            }
            if (!(peerLevel.getBlockEntity(peer.pos()) instanceof PipeBlockEntity peerBe)
                || !(peerLevel.getBlockState(peer.pos()).getBlock() instanceof WirelessPipeBlock)) {
                continue;
            }
            out.add(new Exit(TransitCargo.ExitKind.ENDER, Direction.NORTH, peer.pos(),
                peer.dimension().location().toString(), null, false, controller,
                -800_000L, 0, 0, true));
        }
    }

    private static volatile long branchEpoch = Long.MIN_VALUE;
    private static final Map<String, Boolean> BRANCH_CACHE = new java.util.concurrent.ConcurrentHashMap<>();

    private static boolean componentHasBranch(ServerLevel level, BlockPos pos, BlockState state) {
        long epoch = LineNetwork.topologyEpoch();
        if (branchEpoch != epoch) {
            BRANCH_CACHE.clear();
            branchEpoch = epoch;
        }
        String key = level.dimension().location() + "|" + pos.asLong();
        Boolean cached = BRANCH_CACHE.get(key);
        if (cached != null) {
            return cached;
        }
        boolean result = isBranch(level, pos, state) || scanBranch(level, pos, new HashSet<>(), 0);
        BRANCH_CACHE.put(key, result);
        return result;
    }

    /** Recorrido iterativo de la componente en busca de un cruce (tres o mas brazos). */
    private static boolean scanBranch(ServerLevel level, BlockPos start, Set<BlockPos> ignored,
                                      int startDepth) {
        int maxHops = sinkScanHops();
        int maxNodes = sinkScanNodes();
        ArrayDeque<SinkScanNode> queue = new ArrayDeque<>();
        queue.add(new SinkScanNode(level, start, startDepth));
        Set<String> seen = new HashSet<>();
        int visited = 0;
        while (!queue.isEmpty()) {
            SinkScanNode cur = queue.poll();
            if (cur.depth() > maxHops || visited >= maxNodes) {
                continue;
            }
            ServerLevel curLevel = cur.level();
            BlockPos pos = cur.pos();
            if (!curLevel.isLoaded(pos)) {
                continue;
            }
            String key = curLevel.dimension().location() + "|" + pos.asLong();
            if (!seen.add(key)) {
                continue;
            }
            visited++;
            BlockState state = curLevel.getBlockState(pos);
            if (!(state.getBlock() instanceof PipeBlock pipeBlock)) {
                continue;
            }
            if (isBranch(curLevel, pos, state)) {
                return true;
            }
            for (Direction d : Direction.values()) {
                if (!state.getValue(PipeBlock.CONNECTIONS.get(d))) {
                    continue;
                }
                BlockPos n = pos.relative(d);
                if (!curLevel.isLoaded(n)) {
                    continue;
                }
                BlockState ns = curLevel.getBlockState(n);
                if (ns.getBlock() instanceof PipeBlock other
                    && ns.getValue(PipeBlock.CONNECTIONS.get(d.getOpposite()))
                    && (other.thickness() == pipeBlock.thickness()
                        || PipeCouplings.itemCoupled(curLevel, pos, d))) {
                    queue.add(new SinkScanNode(curLevel, n, cur.depth() + 1));
                }
            }
        }
        return false;
    }

    private static boolean isBranch(ServerLevel level, BlockPos pos, BlockState state) {
        int count = 0;
        for (Direction d : Direction.values()) {
            if (!state.getValue(PipeBlock.CONNECTIONS.get(d))) {
                continue;
            }
            BlockPos n = pos.relative(d);
            if (level.isLoaded(n) && level.getBlockState(n).getBlock() instanceof PipeBlock) {
                count++;
            }
        }
        return count >= 3;
    }

    private static int freeSpaceFor(IItemHandler handler, ItemStack stack) {
        int free = 0;
        int stackLimit = stack.getMaxStackSize();
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            ItemStack current = handler.getStackInSlot(slot);
            int limit = Math.min(handler.getSlotLimit(slot), stackLimit);
            int room = current.isEmpty() ? limit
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

    // --- Extraccion por pulsos ----------------------------------------------

    /**
     * Extrae de un puerto fuente respetando el filtro y el presupuesto dado.
     * Devuelve la cantidad extraida (crea cargas TO_CENTER).
     */
    private static void blockLocalSink(Map<TransitPromises.PortKey,
                                           List<TransitPromises.Reservation>> local,
                                       TransitPromises.PortKey key, ItemStack stack) {
        List<TransitPromises.Reservation> list = new ArrayList<>(local.getOrDefault(key, List.of()));
        list.add(new TransitPromises.Reservation(java.util.UUID.randomUUID(),
            stack.copyWithCount(1_000_000)));
        local.put(key, list);
    }

    private record PrioritySource(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                  Direction face, int priority) {
    }

    /**
     * Extractores de la componente con prioridad de extraccion estrictamente
     * mayor que {@code priority}, en orden descendente estable.
     */
    private static List<PrioritySource> higherPrioritySources(ServerLevel level, BlockPos pos,
                                                               int priority) {
        List<PrioritySource> out = new ArrayList<>();
        for (net.minecraft.core.GlobalPos node : LineNetwork.allLoadedPipesInNetwork(level, pos)) {
            ServerLevel nodeLevel = level.getServer().getLevel(node.dimension());
            if (nodeLevel == null || !nodeLevel.isLoaded(node.pos())) {
                continue;
            }
            if (!(nodeLevel.getBlockEntity(node.pos()) instanceof PipeBlockEntity be)) {
                continue;
            }
            BlockState nodeState = nodeLevel.getBlockState(node.pos());
            if (!(nodeState.getBlock() instanceof PipeBlock)) {
                continue;
            }
            for (Direction d : Direction.values()) {
                int otherPriority = be.extractionPriority(d);
                if (otherPriority <= priority) {
                    continue;
                }
                if (!isSourcePort(nodeLevel, node.pos(), be, nodeState, d)) {
                    continue;
                }
                out.add(new PrioritySource(nodeLevel, node.pos().immutable(), be, d, otherPriority));
            }
        }
        out.sort((a, b) -> {
            int cmp = Integer.compare(b.priority(), a.priority());
            if (cmp != 0) {
                return cmp;
            }
            cmp = a.level().dimension().location().toString()
                .compareTo(b.level().dimension().location().toString());
            if (cmp != 0) {
                return cmp;
            }
            cmp = a.pos().compareTo(b.pos());
            if (cmp != 0) {
                return cmp;
            }
            return Integer.compare(a.face().ordinal(), b.face().ordinal());
        });
        return out;
    }

    /** Unidades extraibles de este mismo item+NBT en el handler fuente. */
    private static int extractableCount(IItemHandler handler, ItemStack stack) {
        int total = 0;
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            ItemStack current = handler.getStackInSlot(slot);
            if (current.isEmpty() || !ItemStack.isSameItemSameTags(current, stack)) {
                continue;
            }
            ItemStack simulated = handler.extractItem(slot, current.getCount(), true);
            if (simulated != null && !simulated.isEmpty()) {
                total += Math.min(current.getCount(), simulated.getCount());
            }
        }
        return total;
    }

    /**
     * Reserva virtualmente, solo dentro de este calculo, el espacio que los
     * extractores de mayor prioridad pueden reclamar para {@code stack}. No
     * extrae nada ni altera sus pulsos: unicamente impide que un extractor de
     * menor prioridad prometa ese espacio antes de que el mayor pulse.
     */
    private static void applyHigherPriorityClaims(List<PrioritySource> sources, ItemStack stack,
                                                  Map<TransitPromises.PortKey,
                                                      List<TransitPromises.Reservation>> local) {
        for (PrioritySource source : sources) {
            BlockState sourceState = source.level().getBlockState(source.pos());
            if (!isSourcePort(source.level(), source.pos(), source.pipe(), sourceState,
                source.face())) {
                continue;
            }
            if (!source.pipe().extractFilter(source.face()).allows(stack)) {
                continue;
            }
            IItemHandler handler = handlerFor(source.level(), source.pos(), source.face());
            if (handler == null) {
                continue;
            }
            int remaining = extractableCount(handler, stack);
            if (remaining <= 0 || !(sourceState.getBlock() instanceof PipeBlock startPipe)) {
                continue;
            }
            TransitCargo probe = new TransitCargo(java.util.UUID.randomUUID(),
                stack.copyWithCount(1), TransitCargo.State.TO_CENTER);
            probe.originPipe = source.pos();
            probe.originFace = source.face().ordinal();
            // Reparte la reclamacion por todos los destinos alcanzables en su
            // orden preferente, hasta agotar las unidades disponibles.
            while (remaining > 0) {
                SinkTarget sink = bestDownstreamSink(source.level(), source.pos(), source.pos(),
                    sourceState, startPipe, stack, probe, 0, new HashSet<>(), 0, local, null);
                if (sink == null) {
                    break;
                }
                TransitPromises.PortKey key = TransitPromises.PortKey.of(sink.level(), sink.pos(),
                    sink.face());
                int room = sinkRoom(sink.level(), sink.pos(), sink.face(), sink.handler(), stack,
                    local, key, null);
                if (room <= 0) {
                    break;
                }
                int claim = Math.min(remaining, room);
                List<TransitPromises.Reservation> list =
                    new ArrayList<>(local.getOrDefault(key, List.of()));
                list.add(new TransitPromises.Reservation(java.util.UUID.randomUUID(),
                    stack.copyWithCount(claim)));
                local.put(key, list);
                remaining -= claim;
            }
        }
    }

    static int extractFromPort(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                               Direction face, long now, int maxAmount, long budgetEpoch) {
        if (maxAmount <= 0) {
            return 0;
        }
        BlockState state = level.getBlockState(pos);
        if (!isSourcePort(level, pos, pipe, state, face)
            || !(state.getBlock() instanceof PipeBlock startPipe)) {
            return 0;
        }
        IItemHandler handler = handlerFor(level, pos, face);
        if (handler == null) {
            return 0;
        }
        PortFilter filter = pipe.extractFilter(face);
        int remaining = maxAmount;
        int extracted = 0;
        int thicknessMult = LineNetwork.effectiveThickness(level, pos).multiplier();
        Map<TransitPromises.PortKey, List<TransitPromises.Reservation>> cachedReservations =
            TransitPromises.reservations(level, pos);
        Map<TransitPromises.PortKey, List<TransitPromises.Reservation>> local =
            new HashMap<>(cachedReservations);
        Map<TransitPromises.PortKey, Integer> sinkCycleBudget = new HashMap<>();
        int ownPriority = pipe.extractionPriority(face);
        List<PrioritySource> higherSources = higherPrioritySources(level, pos, ownPriority);
        List<ItemStack> claimedVariants = new ArrayList<>();
        for (int slot = 0; slot < handler.getSlots() && remaining > 0; slot++) {
            while (remaining > 0) {
                ItemStack stack = handler.getStackInSlot(slot);
                if (stack.isEmpty() || !filter.allows(stack)) {
                    break;
                }
                boolean alreadyClaimed = false;
                for (ItemStack variant : claimedVariants) {
                    if (ItemStack.isSameItemSameTags(variant, stack)) {
                        alreadyClaimed = true;
                        break;
                    }
                }
                if (!alreadyClaimed && !higherSources.isEmpty()) {
                    claimedVariants.add(stack.copyWithCount(1));
                    applyHigherPriorityClaims(higherSources, stack, local);
                }
                TransitCargo probe = new TransitCargo(java.util.UUID.randomUUID(),
                    stack.copyWithCount(1), TransitCargo.State.TO_CENTER);
                probe.originPipe = pos.immutable();
                probe.originFace = face.ordinal();
                SinkTarget sink = bestDownstreamSink(level, pos, pos, state, startPipe, stack,
                    probe, 0, new HashSet<>(), 0, local, null);
                if (sink == null) {
                    break;
                }
                TransitPromises.PortKey key = TransitPromises.PortKey.of(sink.level(), sink.pos(),
                    sink.face());
                int room = sinkRoom(sink.level(), sink.pos(), sink.face(), sink.handler(), stack,
                    local, key, null);
                if (room <= 0) {
                    blockLocalSink(local, key, stack);
                    break;
                }
                int sinkPortCap = Integer.MAX_VALUE;
                if (sink.level().getBlockEntity(sink.pos()) instanceof PipeBlockEntity sinkPipe) {
                    sinkPortCap = Math.max(1, sinkPipe.portTier(sink.face())
                        .itemsPerCycleAtThickness(thicknessMult));
                }
                int portBudget = sinkCycleBudget.containsKey(key)
                    ? sinkCycleBudget.get(key) : sinkPortCap;
                if (portBudget <= 0) {
                    blockLocalSink(local, key, stack);
                    continue;
                }
                int take = Math.min(Math.min(remaining, stack.getCount()), Math.min(room, portBudget));
                if (take <= 0) {
                    break;
                }
                ItemStack simulated = handler.extractItem(slot, take, true);
                if (simulated.isEmpty()) {
                    break;
                }
                int amount = Math.min(take, simulated.getCount());
                ItemStack planned = simulated.copyWithCount(amount);
                TransitCargo cargo = new TransitCargo(java.util.UUID.randomUUID(), planned,
                    TransitCargo.State.TO_CENTER);
                cargo.face = face;
                cargo.originPipe = pos.immutable();
                cargo.originFace = face.ordinal();
                BlockPos sourcePos = pos.relative(face);
                if (level.isLoaded(sourcePos)
                    && level.getBlockEntity(sourcePos) instanceof AutoCraftingBenchBlockEntity) {
                    cargo.originBench = sourcePos.immutable();
                    cargo.originBenchDim = level.dimension().location().toString();
                }
                cargo.startTick = now;
                cargo.speed = speedFor(level, pos, state);
                cargo.endTick = now + durationTicks(0.5D, cargo.speed);
                cargo.hops = 0;
                cargo.failedMask = 0;
                // La promesa se crea ANTES de extraer; sin promesa no sale nada del puerto.
                TransitPromises.setPromise(cargo, sink.level(), sink.pos(), sink.face(),
                    level, pos, face, now);
                ItemStack taken = handler.extractItem(slot, amount, false);
                if (taken.isEmpty()) {
                    TransitPromises.clearPromise(cargo);
                    break;
                }
                if (taken.getCount() != amount) {
                    cargo.stack = taken.copy();
                    TransitPromises.bump();
                }
                List<TransitPromises.Reservation> list =
                    new ArrayList<>(local.getOrDefault(key, List.of()));
                list.add(new TransitPromises.Reservation(cargo.promiseId, cargo.stack.copy()));
                local.put(key, list);
                sinkCycleBudget.put(key, portBudget - taken.getCount());
                if (portBudget - taken.getCount() <= 0) {
                    blockLocalSink(local, key, stack);
                }
                pipe.transitMutable().add(cargo);
                pipe.recordGoldItemWear(taken.getCount());
                remaining -= taken.getCount();
                extracted += taken.getCount();
            }
        }
        if (extracted > 0) {
            pipe.syncTransit();
        }
        return extracted;
    }

    /** Comprueba que desde esta tuberia/puerto se alcanza un sumidero compatible. */
    static boolean hasReachableSink(ServerLevel level, BlockPos startPos, PipeBlockEntity startPipe,
                                    BlockState startState, Direction sourceFace, ItemStack stack,
                                    int amount) {
        ItemStack probe = stack.copyWithCount(Math.max(1, Math.min(amount, stack.getMaxStackSize())));
        return hasReachableSinkRec(level, startPos, sourceFace, probe,
            new HashSet<>(), 0);
    }

    private static int reachableSinkCapacity(ServerLevel level, BlockPos startPos,
                                             PipeBlockEntity startPipe, BlockState startState,
                                             ItemStack stack, TransitCargo cargo,
                                             int thicknessMult, Set<String> seen, int depth) {
        // BFS iterativo (sin recursion): soporta lineas rectas de 600+ tuberias
        // con los limites configurables de saltos y de nodos visitados.
        int maxHops = sinkScanHops();
        int maxNodes = sinkScanNodes();
        ArrayDeque<SinkScanNode> queue = new ArrayDeque<>();
        queue.add(new SinkScanNode(level, startPos, 0));
        int total = 0;
        int visited = 0;
        while (!queue.isEmpty()) {
            SinkScanNode current = queue.poll();
            if (current.depth() > maxHops || visited >= maxNodes) {
                continue;
            }
            ServerLevel currentLevel = current.level();
            BlockPos pos = current.pos();
            if (!currentLevel.isLoaded(pos)) {
                continue;
            }
            String key = currentLevel.dimension().location() + "|" + pos.asLong();
            if (!seen.add(key)) {
                continue;
            }
            visited++;
            BlockState state = currentLevel.getBlockState(pos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            if (!(currentLevel.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
                continue;
            }
            for (Direction face : Direction.values()) {
                IItemHandler handler = sinkHandler(currentLevel, pos, pipe, state, face);
                if (handler != null && isSinkPort(currentLevel, pos, pipe, face, stack, cargo)) {
                    total += pipe.portTier(face).itemsPerCycleAtThickness(thicknessMult);
                }
            }
            for (Direction face : Direction.values()) {
                BlockPos n = pos.relative(face);
                if (!currentLevel.isLoaded(n)) {
                    continue;
                }
                BlockState ns = currentLevel.getBlockState(n);
                if (ns.getBlock() instanceof PipeBlock np) {
                    if (canExitToPipe(currentLevel, pos, state, face, n, ns, np)) {
                        queue.add(new SinkScanNode(currentLevel, n, current.depth() + 1));
                    }
                } else if (ns.getBlock() instanceof AdapterBlock
                    && state.getValue(PipeBlock.ARROWS.get(face)) == FlowArrow.OUT) {
                    for (BlockPos t : adapterTargets(currentLevel, n, state)) {
                        if (t.equals(pos) || !currentLevel.isLoaded(t)) {
                            continue;
                        }
                        BlockState ts = currentLevel.getBlockState(t);
                        if (ts.getBlock() instanceof PipeBlock) {
                            queue.add(new SinkScanNode(currentLevel, t, current.depth() + 1));
                        }
                    }
                }
            }
            if (state.getBlock() instanceof WirelessPipeBlock) {
                List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
                if (pipe.hasWirelessPeer()) {
                    net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(currentLevel, pos, pipe);
                    if (active != null) {
                        peers.add(active);
                    }
                } else {
                    peers.addAll(WirelessLinks.activePeers(currentLevel, pos, pipe));
                }
                for (net.minecraft.core.GlobalPos peer : peers) {
                    ServerLevel pl = currentLevel.getServer().getLevel(peer.dimension());
                    if (pl != null && pl.isLoaded(peer.pos())
                        && pl.getBlockState(peer.pos()).getBlock() instanceof PipeBlock) {
                        queue.add(new SinkScanNode(pl, peer.pos(), current.depth() + 1));
                    }
                }
            }
        }
        return total;
    }

    private record ReachNode(ServerLevel level, BlockPos pos, @Nullable Direction sourceFace,
                             int depth) {
    }

    private record AdapterTarget(ServerLevel level, BlockPos pos, Direction entryFace) {
    }

    /**
     * Comprobacion previa de sumidero alcanzable, iterativa (sin recursion)
     * y acotada por los limites configurables de saltos y nodos. Recorre
     * tuberias, Adaptadores del mismo metal y enlaces Ender cargados.
     */
    private static boolean hasReachableSinkRec(ServerLevel level, BlockPos startPos,
                                               @Nullable Direction sourceFace, ItemStack probe,
                                               Set<BlockPos> ignoredSeen, int startDepth) {
        int maxHops = sinkScanHops();
        int maxNodes = sinkScanNodes();
        ArrayDeque<ReachNode> queue = new ArrayDeque<>();
        queue.add(new ReachNode(level, startPos, sourceFace, startDepth));
        Set<String> seen = new HashSet<>();
        int visited = 0;
        while (!queue.isEmpty()) {
            ReachNode cur = queue.poll();
            if (cur.depth() > maxHops || visited >= maxNodes) {
                continue;
            }
            ServerLevel curLevel = cur.level();
            BlockPos pos = cur.pos();
            if (!curLevel.isLoaded(pos)) {
                continue;
            }
            String key = curLevel.dimension().location() + "|" + pos.asLong();
            if (!seen.add(key)) {
                continue;
            }
            visited++;
            if (!(curLevel.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
                continue;
            }
            BlockState state = curLevel.getBlockState(pos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            // Sumidero directo en esta tuberia.
            for (Direction face : Direction.values()) {
                if (cur.sourceFace() != null && face == cur.sourceFace()) {
                    continue;
                }
                IItemHandler handler = handlerFor(curLevel, pos, face);
                if (handler == null || !pipe.hasPort(face)
                    || !state.getValue(PipeBlock.CONNECTIONS.get(face))) {
                    continue;
                }
                FlowArrow arrow = state.getValue(PipeBlock.ARROWS.get(face));
                PortMode effective = pipe.effectiveMode(curLevel, face);
                if (arrow != FlowArrow.OUT || !effective.canPush()) {
                    continue;
                }
                if (!pipe.allows(face, probe) || !pipe.insertFilter(face).allows(probe)) {
                    continue;
                }
                if (freeSpaceFor(handler, probe) > 0
                    && requesterRoom(curLevel, pos, face, probe,
                        TransitPromises.reservations(curLevel, pos), null) > 0) {
                    return true;
                }
            }
            // Vecinos de tuberia directos y Adaptadores.
            for (Direction face : Direction.values()) {
                if (!state.getValue(PipeBlock.CONNECTIONS.get(face))) {
                    continue;
                }
                BlockPos nextPos = pos.relative(face);
                if (!curLevel.isLoaded(nextPos)) {
                    continue;
                }
                BlockState nextState = curLevel.getBlockState(nextPos);
                if (nextState.getBlock() instanceof PipeBlock nextPipe) {
                    if (canExitToPipe(curLevel, pos, state, face, nextPos, nextState, nextPipe)) {
                        queue.add(new ReachNode(curLevel, nextPos, face.getOpposite(),
                            cur.depth() + 1));
                    }
                } else if (nextState.getBlock() instanceof AdapterBlock
                    && state.getValue(PipeBlock.ARROWS.get(face)) == FlowArrow.OUT) {
                    if (!(state.getBlock() instanceof PipeBlock own)) {
                        continue;
                    }
                    PipeTier ownTier = own instanceof WirelessPipeBlock
                        ? WirelessPipeBlock.ENDER_TIER : own.tier();
                    for (AdapterTarget target : adapterReachTargets(curLevel, pos, nextPos, ownTier)) {
                        queue.add(new ReachNode(target.level(), target.pos(), target.entryFace(),
                            cur.depth() + 1));
                    }
                }
            }
            // Enlace Ender.
            if (state.getBlock() instanceof WirelessPipeBlock) {
                List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
                if (pipe.hasWirelessPeer()) {
                    net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(curLevel, pos, pipe);
                    if (active != null) {
                        peers.add(active);
                    }
                } else {
                    peers.addAll(WirelessLinks.activePeers(curLevel, pos, pipe));
                }
                for (net.minecraft.core.GlobalPos peer : peers) {
                    ServerLevel peerLevel = curLevel.getServer().getLevel(peer.dimension());
                    if (peerLevel != null && peerLevel.isLoaded(peer.pos())) {
                        queue.add(new ReachNode(peerLevel, peer.pos(), null, cur.depth() + 1));
                    }
                }
            }
        }
        return false;
    }

    /** Destinos de tuberia alcanzables desde una red de Adaptadores (iterativo). */
    private static List<AdapterTarget> adapterReachTargets(ServerLevel level, BlockPos origin,
                                                           BlockPos adapterPos, PipeTier ownTier) {
        List<AdapterTarget> out = new ArrayList<>();
        ArrayDeque<BlockPos> queue = new ArrayDeque<>();
        Set<BlockPos> visited = new HashSet<>();
        queue.add(adapterPos);
        while (!queue.isEmpty() && visited.size() < sinkScanNodes()) {
            BlockPos current = queue.poll();
            if (!visited.add(current) || !level.isLoaded(current)
                || !(level.getBlockState(current).getBlock() instanceof AdapterBlock)) {
                continue;
            }
            BlockState adapterState = level.getBlockState(current);
            for (Direction d : Direction.values()) {
                if (!adapterState.getValue(AdapterBlock.CONNECTIONS.get(d))) {
                    continue;
                }
                BlockPos n = current.relative(d);
                if (!level.isLoaded(n) || n.equals(origin)) {
                    continue;
                }
                BlockState ns = level.getBlockState(n);
                if (ns.getBlock() instanceof AdapterBlock) {
                    queue.add(n);
                } else if (ns.getBlock() instanceof PipeBlock np) {
                    PipeTier nt = np instanceof WirelessPipeBlock
                        ? WirelessPipeBlock.ENDER_TIER : np.tier();
                    if (nt != ownTier) {
                        continue;
                    }
                    if (ns.getValue(PipeBlock.ARROWS.get(d.getOpposite())) == FlowArrow.IN) {
                        out.add(new AdapterTarget(level, n, d.getOpposite()));
                    }
                }
            }
        }
        return out;
    }

    // --- Pulso forzado / comando run ----------------------------------------

    /** Una pasada de extraccion manual sobre la red y avance hasta estabilizar. */
    public static int force(ServerLevel level, BlockPos origin) {
        if (!level.isLoaded(origin)) {
            return 0;
        }
        List<Ref> scope = collectScope(level, origin);
        if (scope.isEmpty()) {
            return 0;
        }
        long now = level.getGameTime();
        int budget = LineNetwork.effectiveBudget(level, origin);
        double interval = LineNetwork.naturalInterval(level, origin);
        int thicknessMult = LineNetwork.effectiveThickness(level, origin).multiplier();
        long epoch = LineNetwork.topologyEpoch();
        Set<java.util.UUID> movingBefore = new HashSet<>();
        Set<java.util.UUID> countable = new HashSet<>();
        for (Ref ref : scope) {
            if (ref.level().isLoaded(ref.pos())
                && ref.level().getBlockEntity(ref.pos()) instanceof PipeBlockEntity be) {
                for (TransitCargo cargo : be.transitMutable()) {
                    if (cargo.state == TransitCargo.State.HELD) {
                        countable.add(cargo.id);
                    } else {
                        movingBefore.add(cargo.id);
                    }
                }
            }
        }
        int delivered = retryHeldAll(scope, now, Math.min(budget, 1_000_000), null, countable);
        int remaining = Math.max(0, budget - delivered);
        if (remaining > 0) {
            pulseSources(scope, level, origin, now, remaining, thicknessMult, interval, epoch);
        }
        for (Ref ref : scope) {
            if (ref.level().isLoaded(ref.pos())
                && ref.level().getBlockEntity(ref.pos()) instanceof PipeBlockEntity be) {
                for (TransitCargo cargo : be.transitMutable()) {
                    if (!movingBefore.contains(cargo.id)) {
                        countable.add(cargo.id);
                    }
                }
            }
        }
        delivered += settle(scope, now, null, countable, Math.max(0, budget - delivered));
        for (Ref ref : scope) {
            if (ref.level().isLoaded(ref.pos())
                && ref.level().getBlockEntity(ref.pos()) instanceof PipeBlockEntity be) {
                be.markNaturalPulsesFrom(now, interval);
            }
        }
        return delivered;
    }

    /** Alcance de pipes cargadas conectadas (incluye Adaptadores y enlaces Ender). */
    private static List<Ref> collectScope(ServerLevel originLevel, BlockPos origin) {
        List<Ref> scope = new ArrayList<>();
        java.util.ArrayDeque<Ref> queue = new java.util.ArrayDeque<>();
        Set<net.minecraft.core.GlobalPos> seen = new HashSet<>();
        for (BlockPos p : LineNetwork.pipesInNetwork(originLevel, origin)) {
            addScope(queue, seen, originLevel, p);
        }
        if (queue.isEmpty()) {
            addScope(queue, seen, originLevel, origin);
        }
        while (!queue.isEmpty() && scope.size() < 20000) {
            Ref ref = queue.poll();
            ServerLevel lvl = ref.level();
            BlockPos pos = ref.pos();
            if (!lvl.isLoaded(pos)) {
                continue;
            }
            BlockState state = lvl.getBlockState(pos);
            if (!(state.getBlock() instanceof PipeBlock pipeBlock)) {
                continue;
            }
            scope.add(ref);
            PipeTier ownTier = state.getBlock() instanceof WirelessPipeBlock
                ? WirelessPipeBlock.ENDER_TIER : pipeBlock.tier();
            for (Direction d : Direction.values()) {
                if (!state.getValue(PipeBlock.CONNECTIONS.get(d))) {
                    continue;
                }
                BlockPos n = pos.relative(d);
                if (!lvl.isLoaded(n)) {
                    continue;
                }
                BlockState ns = lvl.getBlockState(n);
                if (ns.getBlock() instanceof PipeBlock other) {
                    if (ns.getValue(PipeBlock.CONNECTIONS.get(d.getOpposite()))
                        && (other.thickness() == pipeBlock.thickness()
                            || PipeCouplings.itemCoupled(lvl, pos, d))) {
                        addScope(queue, seen, lvl, n);
                    }
                } else if (ns.getBlock() instanceof AdapterBlock) {
                    List<BlockPos> targets = new ArrayList<>();
                    collectAdapterTargets(lvl, n, ownTier, new HashSet<>(), targets);
                    for (BlockPos t : targets) {
                        if (!t.equals(pos)) {
                            addScope(queue, seen, lvl, t);
                        }
                    }
                }
            }
            if (state.getBlock() instanceof WirelessPipeBlock
                && lvl.getBlockEntity(pos) instanceof PipeBlockEntity be) {
                List<net.minecraft.core.GlobalPos> peers = new ArrayList<>();
                if (be.hasWirelessPeer()) {
                    net.minecraft.core.GlobalPos active = WirelessLinks.activePeer(lvl, pos, be);
                    if (active != null) {
                        peers.add(active);
                    }
                } else {
                    peers.addAll(WirelessLinks.activePeers(lvl, pos, be));
                }
                for (net.minecraft.core.GlobalPos peer : peers) {
                    ServerLevel pl = lvl.getServer().getLevel(peer.dimension());
                    if (pl != null && pl.isLoaded(peer.pos())) {
                        addScope(queue, seen, pl, peer.pos());
                    }
                }
            }
        }
        return scope;
    }

    private static void addScope(java.util.ArrayDeque<Ref> queue,
                                 Set<net.minecraft.core.GlobalPos> seen,
                                 ServerLevel level, BlockPos pos) {
        net.minecraft.core.GlobalPos key = net.minecraft.core.GlobalPos.of(
            level.dimension(), pos.immutable());
        if (seen.add(key)) {
            queue.add(new Ref(level, pos.immutable()));
        }
    }

    private static void collectAdapterTargets(ServerLevel level, BlockPos adapterPos,
                                              PipeTier ownTier, Set<BlockPos> visited,
                                              List<BlockPos> out) {
        if (!visited.add(adapterPos) || !level.isLoaded(adapterPos)
            || !(level.getBlockState(adapterPos).getBlock() instanceof AdapterBlock)) {
            return;
        }
        BlockState state = level.getBlockState(adapterPos);
        for (Direction d : Direction.values()) {
            if (!state.getValue(AdapterBlock.CONNECTIONS.get(d))) {
                continue;
            }
            BlockPos n = adapterPos.relative(d);
            if (!level.isLoaded(n)) {
                continue;
            }
            BlockState ns = level.getBlockState(n);
            if (ns.getBlock() instanceof AdapterBlock) {
                collectAdapterTargets(level, n, ownTier, visited, out);
            } else if (ns.getBlock() instanceof PipeBlock np) {
                PipeTier nt = np instanceof WirelessPipeBlock ? WirelessPipeBlock.ENDER_TIER : np.tier();
                if (nt == ownTier && ns.getValue(PipeBlock.CONNECTIONS.get(d.getOpposite()))
                    && ns.getValue(PipeBlock.ARROWS.get(d.getOpposite())) == FlowArrow.IN) {
                    out.add(n);
                }
            }
        }
    }

    private static int retryHeldAll(List<Ref> refs, long now, int budget,
                                    @Nullable Set<java.util.UUID> frozen,
                                    @Nullable Set<java.util.UUID> countable) {
        int moved = 0;
        for (Ref ref : refs) {
            if (!ref.level().isLoaded(ref.pos())
                || !(ref.level().getBlockEntity(ref.pos()) instanceof PipeBlockEntity be)) {
                continue;
            }
            boolean any = false;
            for (TransitCargo cargo : be.transitMutable()) {
                if (cargo.state == TransitCargo.State.HELD) {
                    cargo.retryTick = now;
                    any = true;
                }
            }
            if (!any) {
                continue;
            }
            for (int step = 0; step < 600 && moved < budget; step++) {
                boolean moving = false;
                int got = tick(ref.level(), ref.pos(), be, now + step, frozen, countable,
                    budget - moved);
                moved += got;
                if (moved >= budget) {
                    break;
                }
                for (TransitCargo c : be.transitMutable()) {
                    if (c.state != TransitCargo.State.HELD) {
                        moving = true;
                        break;
                    }
                }
                if (!moving) {
                    break;
                }
            }
        }
        return moved;
    }

    private static void pulseSources(List<Ref> refs, ServerLevel originLevel, BlockPos origin,
                                     long now, int budget, int thicknessMult, double interval,
                                     long epoch) {
        List<SourcePort> sources = new ArrayList<>();
        for (Ref ref : refs) {
            ServerLevel lvl = ref.level();
            BlockPos pos = ref.pos();
            if (!lvl.isLoaded(pos) || !(lvl.getBlockEntity(pos) instanceof PipeBlockEntity be)) {
                continue;
            }
            BlockState state = lvl.getBlockState(pos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            for (Direction face : Direction.values()) {
                if (isSourcePort(lvl, pos, be, state, face)) {
                    sources.add(new SourcePort(lvl, pos, be, face));
                }
            }
        }
        if (sources.isEmpty()) {
            return;
        }
        PipeBlockEntity controller = controllerOf(originLevel, origin);
        int cursor = controller == null ? 0 : Math.floorMod(controller.cursor(), sources.size());
        int remainingBudget = budget;
        for (int step = 0; step < sources.size() && remainingBudget > 0; step++) {
            SourcePort sp = sources.get((cursor + step) % sources.size());
            int portCap = portCapacity(sp.pipe(), sp.face(), thicknessMult);
            int cap = Math.min(portCap, remainingBudget);
            int extracted = extractFromPort(sp.level(), sp.pos(), sp.pipe(), sp.face(), now,
                cap, epoch);
            if (extracted > 0) {
                sp.pipe().setNextPulseAt(sp.face(), now + Math.max(1, interval));
                remainingBudget -= extracted;
            }
        }
        if (controller != null) {
            controller.setCursor((cursor + 1) % sources.size());
        }
    }

    private record SourcePort(ServerLevel level, BlockPos pos, PipeBlockEntity pipe, Direction face) {
    }

    private static PipeBlockEntity controllerOf(ServerLevel level, BlockPos origin) {
        BlockPos controller = LineNetwork.controllerPos(level, origin);
        return level.getBlockEntity(controller) instanceof PipeBlockEntity be ? be : null;
    }

    static int portCapacity(PipeBlockEntity pipe, Direction face, int thicknessMult) {
        return pipe.portTier(face).itemsPerCycleAtThickness(thicknessMult);
    }

    /** Avanza todas las cargas en movimiento del alcance hasta entregar o retener. */
    private static int settle(List<Ref> refs, long baseTime,
                              @Nullable Set<java.util.UUID> frozen,
                              @Nullable Set<java.util.UUID> countable,
                              int maxDeliver) {
        int delivered = 0;
        int limit = settleLimit();
        for (int step = 0; step < limit; step++) {
            if (maxDeliver >= 0 && delivered >= maxDeliver) {
                break;
            }
            boolean anyMoving = false;
            long t = baseTime + step;
            for (Ref ref : refs) {
                if (!ref.level().isLoaded(ref.pos())
                    || !(ref.level().getBlockEntity(ref.pos()) instanceof PipeBlockEntity be)) {
                    continue;
                }
                boolean movingHere = false;
                for (TransitCargo c : be.transitMutable()) {
                    if (c.state != TransitCargo.State.HELD
                        && (frozen == null || !frozen.contains(c.id))) {
                        movingHere = true;
                        anyMoving = true;
                        break;
                    }
                }
                if (movingHere) {
                    int allowance = maxDeliver < 0 ? -1 : maxDeliver - delivered;
                    delivered += tick(ref.level(), ref.pos(), be, t, frozen, countable,
                        allowance);
                }
            }
            if (!anyMoving) {
                break;
            }
        }
        for (Ref ref : refs) {
            if (ref.level().isLoaded(ref.pos())
                && ref.level().getBlockEntity(ref.pos()) instanceof PipeBlockEntity be) {
                for (TransitCargo c : be.transitMutable()) {
                    if (c.state != TransitCargo.State.HELD
                        && (frozen == null || !frozen.contains(c.id))) {
                        c.endTick = Math.min(c.endTick, baseTime + 1);
                    }
                }
            }
        }
        return delivered;
    }

    /** Extraccion natural por pulso de los puertos fuente de una tuberia. */
    static int naturalPulse(ServerLevel level, BlockPos pos, PipeBlockEntity pipe, long now) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock) || pipe.isGateBlocked()) {
            return 0;
        }
        double interval = Math.max(1.0D, LineNetwork.naturalInterval(level, pos));
        int budget = LineNetwork.effectiveBudget(level, pos);
        int thicknessMult = LineNetwork.effectiveThickness(level, pos).multiplier();
        int extracted = 0;
        for (Direction face : Direction.values()) {
            if (!isSourcePort(level, pos, pipe, state, face)) {
                continue;
            }
            double due = pipe.nextPulseAt(face);
            if (due <= 0.0D) {
                // Primer aviso: esperar un intervalo antes del primer pulso
                // natural para no competir con el pulso manual inicial.
                pipe.setNextPulseAt(face, now + interval);
                continue;
            }
            if (now < due) {
                continue;
            }
            int cap = Math.min(budget, portCapacity(pipe, face, thicknessMult));
            int got = extractFromPort(level, pos, pipe, face, now, cap, LineNetwork.topologyEpoch());
            // Conserva la fraccion (6.25/7.5 ticks del Oro) avanzando desde el vencimiento.
            pipe.setNextPulseAt(face, due + interval);
            extracted += got;
        }
        return extracted;
    }
}
