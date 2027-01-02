package com.connie.linepipes;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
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
 * Read-only network scanner for the terminal (H10-F6 / H9-F6). Walks the
 * loaded pipe network reachable from the terminal and collects the contents
 * of every inventory attached through an installed item port, deduplicating
 * double chests and inventories reachable through several ports. It never
 * modifies any inventory, never loads chunks and never exposes a handler.
 */
final class TerminalScanner {
    record Entry(ItemStack stack, int count) {
    }

    private record Key(String id, int damage, String tag) {
    }

    private TerminalScanner() {
    }

    static List<Entry> scan(ServerLevel level, BlockPos terminalPos) {
        Set<String> visitedInventories = new HashSet<>();
        Set<String> visitedPipes = new HashSet<>();
        Map<Key, Entry> totals = new LinkedHashMap<>();
        for (Direction dir : Direction.values()) {
            BlockPos neighbor = terminalPos.relative(dir);
            if (!level.isLoaded(neighbor)) {
                continue;
            }
            BlockState state = level.getBlockState(neighbor);
            if (!(state.getBlock() instanceof PipeBlock) || state.getBlock() instanceof LiquidPipeBlock) {
                continue;
            }
            if (!(level.getBlockEntity(neighbor) instanceof PipeBlockEntity)) {
                continue;
            }
            for (GlobalPos node : LineNetwork.allLoadedPipesInNetwork(level, neighbor)) {
                ServerLevel nodeLevel = level.getServer().getLevel(node.dimension());
                if (nodeLevel == null || !nodeLevel.isLoaded(node.pos())) {
                    continue;
                }
                String pipeKey = node.dimension().location() + "|" + node.pos().asLong();
                if (!visitedPipes.add(pipeKey)) {
                    continue;
                }
                collectPipe(nodeLevel, node.pos(), visitedInventories, totals);
            }
        }
        List<Entry> out = new ArrayList<>(totals.values());
        out.sort(Comparator.comparing(entry -> keyString(entry.stack())));
        return out;
    }

    private static void collectPipe(ServerLevel level, BlockPos pipePos,
                                    Set<String> visitedInventories, Map<Key, Entry> totals) {
        BlockState state = level.getBlockState(pipePos);
        if (!(state.getBlock() instanceof PipeBlock) || state.getBlock() instanceof LiquidPipeBlock) {
            return;
        }
        if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
            return;
        }
        for (Direction face : Direction.values()) {
            if (!pipe.hasPort(face) || pipe.isDisconnected(face)
                || !state.getValue(PipeBlock.CONNECTIONS.get(face))) {
                continue;
            }
            BlockPos neighborPos = pipePos.relative(face);
            if (!level.isLoaded(neighborPos)) {
                continue;
            }
            BlockState neighborState = level.getBlockState(neighborPos);
            Block neighborBlock = neighborState.getBlock();
            if (neighborBlock instanceof PipeBlock || neighborBlock instanceof AdapterBlock
                || neighborBlock instanceof LooseAttachmentBlock
                || neighborBlock instanceof SignalCableBlock) {
                continue;
            }
            BlockEntity entity = level.getBlockEntity(neighborPos);
            if (entity == null) {
                continue;
            }
            IItemHandler handler = entity.getCapability(ForgeCapabilities.ITEM_HANDLER,
                face.getOpposite()).orElse(null);
            if (handler == null) {
                continue;
            }
            BlockPos inventoryKey = inventoryKey(level, neighborPos, neighborState);
            String key = level.dimension().location() + "|" + inventoryKey.asLong();
            if (!visitedInventories.add(key)) {
                continue;
            }
            for (int slot = 0; slot < handler.getSlots(); slot++) {
                ItemStack stack = handler.getStackInSlot(slot);
                if (stack.isEmpty()) {
                    continue;
                }
                String tag = stack.getTag() == null ? "" : stack.getTag().toString();
                Key itemKey = new Key(
                    net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(stack.getItem()).toString(),
                    stack.getDamageValue(), tag);
                Entry existing = totals.get(itemKey);
                if (existing == null) {
                    totals.put(itemKey, new Entry(stack.copyWithCount(1), stack.getCount()));
                } else {
                    existing = new Entry(existing.stack(), existing.count() + stack.getCount());
                    totals.put(itemKey, existing);
                }
            }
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

    static String keyString(ItemStack stack) {
        String id = net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
        String tag = stack.getTag() == null ? "" : stack.getTag().toString();
        return id + "|" + stack.getDamageValue() + "|" + tag;
    }
}
