package com.connie.linepipes;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.ChestBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.ChestType;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.items.IItemHandler;

/**
 * Conteo de existencias de la banca (H9-F2).
 *
 * <p>Cuenta el item resultante en (a) la salida de la propia banca, (b) las
 * cargas en transito de la red alcanzable desde sus puertos de salida ---
 * propias y de otras bancas, para que varias bancas que comparten destino no
 * sobreproduzcan --- y (c) los primeros inventarios de destino alcanzables por
 * sus puertos de salida respetando flechas, desconexiones, filtros, acoples,
 * Adaptadores y enlaces Ender. Si un destino es otra banca se cuentan sus
 * ingredientes de entrada, nunca su salida. Los cofres dobles y los destinos
 * conectados por varias rutas se cuentan una sola vez. Nunca carga chunks: si
 * una ruta o un destino esta en un chunk descargado devuelve complete=false
 * para que la banca espere.
 */
final class StockCounter {
    record Result(int count, boolean complete) {
    }

    private record Node(ServerLevel level, BlockPos pos) {
    }

    private StockCounter() {
    }

    static Result count(ServerLevel level, BlockPos benchPos, AutoCraftingBenchBlockEntity bench,
                        ItemStack target) {
        if (target == null || target.isEmpty()) {
            return new Result(0, true);
        }
        Counter counter = new Counter(level, benchPos, target);
        counter.total += bench.countOutputItems(target);

        List<BlockPos> starts = new ArrayList<>();
        for (Direction dir : Direction.values()) {
            BlockPos pipePos = benchPos.relative(dir);
            if (!level.isLoaded(pipePos)) {
                continue;
            }
            BlockState state = level.getBlockState(pipePos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
                continue;
            }
            Direction face = dir.getOpposite();
            if (!pipe.hasPort(face) || pipe.isDisconnected(face)
                || !state.getValue(PipeBlock.CONNECTIONS.get(face))) {
                continue;
            }
            PipeBlockEntity effectivePipe = pipe;
            net.minecraft.world.level.block.state.BlockState pipeState = state;
            PortMode mode = effectivePipe.effectiveMode(level, face);
            if (!mode.canPull()) {
                continue;
            }
            starts.add(pipePos);
        }
        if (starts.isEmpty()) {
            return new Result(counter.total, true);
        }

        // (b) Cargas en transito del componente conectado que alimenta la salida.
        for (BlockPos start : starts) {
            for (BlockPos p : LineNetwork.pipesInNetwork(level, start)) {
                if (!level.isLoaded(p)) {
                    counter.complete = false;
                    continue;
                }
                if (level.getBlockEntity(p) instanceof PipeBlockEntity pipe) {
                    counter.countTransit(pipe);
                    counter.countOtherBenchOutputs(p, pipe);
                }
            }
            counter.traverse(new Node(level, start));
        }
        return new Result(counter.total, counter.complete);
    }

    private static final class Counter {
        final ServerLevel baseLevel;
        final BlockPos benchPos;
        final ItemStack target;
        final Set<String> visitedPipes = new HashSet<>();
        final Set<String> destinations = new HashSet<>();
        final Set<UUID> countedCargo = new HashSet<>();
        final Set<Long> countedOtherBenches = new HashSet<>();
        int total;
        boolean complete = true;

        Counter(ServerLevel baseLevel, BlockPos benchPos, ItemStack target) {
            this.baseLevel = baseLevel;
            this.benchPos = benchPos;
            this.target = target;
        }

        void countTransit(PipeBlockEntity pipe) {
            for (TransitCargo cargo : pipe.transitSnapshot()) {
                if (cargo == null || cargo.stack == null || cargo.stack.isEmpty()) {
                    continue;
                }
                if (cargo.originBench == null) {
                    continue;
                }
                if (!ItemStack.isSameItemSameTags(cargo.stack, target)) {
                    continue;
                }
                if (countedCargo.add(cargo.id)) {
                    total += cargo.stack.getCount();
                }
            }
        }

        /** Salidas aun no extraidas de otras bancas conectadas a la misma red de salida. */
        void countOtherBenchOutputs(BlockPos pipePos, PipeBlockEntity pipe) {
            ServerLevel level = baseLevel;
            BlockState state = level.getBlockState(pipePos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                return;
            }
            for (Direction dir : Direction.values()) {
                BlockPos neighbor = pipePos.relative(dir);
                if (neighbor.equals(benchPos) || !level.isLoaded(neighbor)) {
                    continue;
                }
                if (!(level.getBlockEntity(neighbor) instanceof AutoCraftingBenchBlockEntity other)) {
                    continue;
                }
                Direction pipeFace = dir.getOpposite();
                if (!pipe.hasPort(pipeFace) || pipe.isDisconnected(pipeFace)
                    || !state.getValue(PipeBlock.CONNECTIONS.get(pipeFace))
                    || !pipe.effectiveMode(level, pipeFace).canPull()) {
                    continue;
                }
                if (countedOtherBenches.add(neighbor.asLong())) {
                    total += other.countOutputItems(target);
                }
            }
        }

        void traverse(Node start) {
            ArrayDeque<Node> queue = new ArrayDeque<>();
            queue.add(start);
            while (!queue.isEmpty()) {
                Node node = queue.poll();
                ServerLevel level = node.level();
                BlockPos pos = node.pos();
                String key = level.dimension().location() + "|" + pos.asLong();
                if (!visitedPipes.add(key)) {
                    continue;
                }
                if (!level.isLoaded(pos)) {
                    complete = false;
                    continue;
                }
                BlockState state = level.getBlockState(pos);
                if (!(state.getBlock() instanceof PipeBlock)) {
                    continue;
                }
                if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
                    continue;
                }
                countTransit(pipe);

                for (Direction face : Direction.values()) {
                    BlockPos nextPos = pos.relative(face);
                    boolean connected = state.getValue(PipeBlock.CONNECTIONS.get(face));
                    boolean hasPort = pipe.hasPort(face) && !pipe.isDisconnected(face);
                    if (!level.isLoaded(nextPos)) {
                        if (connected || hasPort) {
                            complete = false;
                        }
                        continue;
                    }
                    BlockState nextState = level.getBlockState(nextPos);
                    Block nextBlock = nextState.getBlock();
                    // (c) Primer inventario de destino en esta tuberia.
                    if (hasPort && connected && !(nextBlock instanceof PipeBlock)
                        && !(nextBlock instanceof AdapterBlock)) {
                        FlowArrow arrow = state.getValue(PipeBlock.ARROWS.get(face));
                        PortMode effective = pipe.effectiveMode(level, face);
                        if (arrow == FlowArrow.OUT && effective.canPush()
                            && pipe.allows(face, target) && pipe.insertFilter(face).allows(target)) {
                            BlockEntity neighbor = level.getBlockEntity(nextPos);
                            if (neighbor != null) {
                                IItemHandler handler = neighbor.getCapability(
                                    ForgeCapabilities.ITEM_HANDLER, face.getOpposite()).orElse(null);
                                if (handler != null && !nextPos.equals(benchPos)) {
                                    String destKey = level.dimension().location() + "|"
                                        + inventoryKey(level, nextPos, nextState).asLong();
                                    if (destinations.add(destKey)) {
                                        total += countInInventory(level, nextPos, neighbor, handler);
                                    }
                                }
                            }
                        }
                    }
                    if (nextBlock instanceof PipeBlock nextPipe) {
                        if (PipeTransit.canExitToPipe(level, pos, state, face, nextPos, nextState,
                            nextPipe)) {
                            queue.add(new Node(level, nextPos));
                        }
                    } else if (nextBlock instanceof AdapterBlock
                        && state.getValue(PipeBlock.ARROWS.get(face)) == FlowArrow.OUT) {
                        for (BlockPos targetPos : PipeTransit.adapterTargets(level, nextPos, state)) {
                            if (targetPos.equals(pos)) {
                                continue;
                            }
                            if (!level.isLoaded(targetPos)) {
                                complete = false;
                                continue;
                            }
                            BlockState ts = level.getBlockState(targetPos);
                            if (ts.getBlock() instanceof PipeBlock) {
                                queue.add(new Node(level, targetPos));
                            }
                        }
                    }
                }
                if (state.getBlock() instanceof WirelessPipeBlock) {
                    List<GlobalPos> peers = new ArrayList<>();
                    if (pipe.hasWirelessPeer()) {
                        GlobalPos active = WirelessLinks.activePeer(level, pos, pipe);
                        if (active != null) {
                            peers.add(active);
                        }
                    } else {
                        peers.addAll(WirelessLinks.activePeers(level, pos, pipe));
                    }
                    for (GlobalPos peer : peers) {
                        ServerLevel peerLevel = level.getServer().getLevel(peer.dimension());
                        if (peerLevel == null || !peerLevel.isLoaded(peer.pos())) {
                            complete = false;
                            continue;
                        }
                        if (peerLevel.getBlockState(peer.pos()).getBlock() instanceof PipeBlock) {
                            queue.add(new Node(peerLevel, peer.pos()));
                        }
                    }
                }
            }
        }

        int countInInventory(ServerLevel level, BlockPos pos, BlockEntity entity,
                             IItemHandler handler) {
            if (entity instanceof AutoCraftingBenchBlockEntity otherBench) {
                return otherBench.countInputItems(target);
            }
            int count = 0;
            for (int slot = 0; slot < handler.getSlots(); slot++) {
                ItemStack stack = handler.getStackInSlot(slot);
                if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, target)) {
                    count += stack.getCount();
                }
            }
            return count;
        }
    }

    private static BlockPos inventoryKey(ServerLevel level, BlockPos pos, BlockState state) {
        if (state.getBlock() instanceof ChestBlock && state.hasProperty(ChestBlock.TYPE)
            && state.getValue(ChestBlock.TYPE) != ChestType.SINGLE) {
            BlockPos other = pos.relative(ChestBlock.getConnectedDirection(state));
            return other.compareTo(pos) < 0 ? other : pos;
        }
        return pos;
    }
}
