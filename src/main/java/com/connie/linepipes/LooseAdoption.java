package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.Containers;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.event.TickEvent;

/**
 * Utilidades de puertos/acoples sueltos (H8-F5/F6): convierten el NBT de una
 * tuberia rota en un bloque ligero que conserva filtros/modos, adoptan ese
 * estado al colocar una tuberia compatible y generan los items con NBT que
 * caen al romper el bloque suelto.
 */
public final class LooseAdoption {
    public static final String PORT_TAG = "LoosePort";
    public static final String COUPLING_TAG = "LooseCoupling";
    private static final Map<String, CompoundTag> PENDING = new ConcurrentHashMap<>();
    private static final Queue<PendingAdoption> QUEUE = new ConcurrentLinkedQueue<>();

    private record PendingAdoption(String key, ServerLevel level, BlockPos pos, int dueTick) {
    }

    private LooseAdoption() {
    }

    private static String key(ResourceKey<Level> dimension, BlockPos pos) {
        return dimension.location() + "@" + pos.asLong();
    }

    public static void stash(ServerLevel level, BlockPos pos, CompoundTag snapshot) {
        String key = key(level.dimension(), pos);
        PENDING.put(key, snapshot.copy());
        // MinecraftServer.execute() corre de inmediato cuando ya estamos en el
        // hilo del servidor (ReentrantBlockableEventLoop): no difiere nada. La
        // cola se vacia en TickEvent.ServerTickEvent END cuando llega el tick
        // siguiente, despues de que termina la rotura que llamo a onRemove.
        QUEUE.removeIf(pending -> pending.key().equals(key));
        QUEUE.add(new PendingAdoption(key, level, pos, level.getServer().getTickCount() + 1));
    }

    /** Procesa las adopciones/colocaciones diferidas al final de cada tick. */
    public static void onServerTick(TickEvent.ServerTickEvent event) {
        if (event.phase != TickEvent.Phase.END || event.getServer() == null) {
            return;
        }
        int tick = event.getServer().getTickCount();
        PendingAdoption pending;
        while ((pending = QUEUE.peek()) != null) {
            if (pending.dueTick() > tick) {
                break;
            }
            QUEUE.poll();
            adoptPending(pending.level(), pending.pos());
        }
    }

    public static void adoptPending(ServerLevel level, BlockPos pos) {
        CompoundTag snapshot = PENDING.remove(key(level.dimension(), pos));
        if (snapshot == null || !level.isLoaded(pos)) {
            return;
        }
        BlockState state = level.getBlockState(pos);
        LooseAttachmentBlockEntity temp = new LooseAttachmentBlockEntity(pos, state);
        temp.load(snapshot);
        if (state.getBlock() instanceof LiquidPipeBlock && temp.liquid()
            && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity liquid) {
            applyToLiquid(level, pos, liquid, temp);
        } else if (state.getBlock() instanceof PipeBlock && !(state.getBlock() instanceof LiquidPipeBlock)
            && !temp.liquid() && level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            applyToPipe(level, pos, pipe, temp);
        } else if (level.getBlockState(pos).isAir()) {
            LooseAttachmentBlock.placeLoose(level, pos, snapshot);
        } else if (!temp.isEmpty()) {
            dropAll(level, pos, temp);
        }
    }

    private static void applyToPipe(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                    LooseAttachmentBlockEntity loose) {
        for (Direction face : Direction.values()) {
            if (loose.hasPort(face) && pipe.installPort(face, loose.portTier(face))) {
                pipe.extractFilter(face).load(loose.extractFilter(face).save());
                pipe.insertFilter(face).load(loose.insertFilter(face).save());
                PipeBlock.setArrow(level, pos, face, loose.arrow(face));
                pipe.setMode(face, loose.mode(face));
            }
            if (loose.hasCoupling(face) && pipe.couplingTier(face) <= 0) {
                pipe.installCoupling(face, loose.couplingTier(face));
            }
        }
        pipe.refreshVisualState();
        LineNetwork.invalidate(level);
    }

    private static void applyToLiquid(ServerLevel level, BlockPos pos, LiquidPipeBlockEntity pipe,
                                      LooseAttachmentBlockEntity loose) {
        for (Direction face : Direction.values()) {
            if (loose.hasPort(face) && pipe.installPort(face, loose.portTier(face))) {
                pipe.extractFilter(face).load(loose.fluidExtractFilter(face).save());
                pipe.insertFilter(face).load(loose.fluidInsertFilter(face).save());
                LiquidPipeBlock.setArrow(level, pos, face, loose.arrow(face));
                pipe.setMode(face, loose.mode(face));
            }
            if (loose.hasCoupling(face) && pipe.couplingTier(face) <= 0) {
                pipe.installCoupling(face, loose.couplingTier(face));
            }
        }
        pipe.refreshVisualState();
        LiquidNetwork.invalidate(level);
    }

    /** Crea el snapshot de todos los puertos/acoples de una tuberia de items/Ender. */
    public static CompoundTag snapshotPipe(PipeBlock pipeBlock, BlockState state,
                                           PipeBlockEntity pipe, BlockPos pos) {
        LooseAttachmentBlockEntity loose = new LooseAttachmentBlockEntity(pos, state);
        loose.setLiquid(false);
        loose.setThickness(pipeBlock.thickness());
        loose.setPipeKind(state.getBlock() instanceof WirelessPipeBlock
            ? PipeDisplayData.PORT_KIND_ENDER : PipeDisplayData.PORT_KIND_ITEM);
        loose.setPipeTier(pipeBlock.tier().id());
        for (Direction face : Direction.values()) {
            if (pipe.hasPort(face)) {
                loose.setPort(face, pipe.portTier(face), pipe.mode(face), pipe.arrow(face),
                    pipe.extractFilter(face).save(), pipe.insertFilter(face).save());
            }
            int coupling = pipe.couplingTier(face);
            if (coupling > 0) {
                loose.setCoupling(face, coupling);
            }
        }
        return loose.snapshot();
    }

    /** Crea el snapshot de todos los puertos/acoples de una tuberia de liquidos. */
    public static CompoundTag snapshotLiquid(LiquidPipeBlock pipeBlock, BlockState state,
                                             LiquidPipeBlockEntity pipe, BlockPos pos) {
        LooseAttachmentBlockEntity loose = new LooseAttachmentBlockEntity(pos, state);
        loose.setLiquid(true);
        loose.setThickness(pipeBlock.thickness());
        loose.setPipeKind(PipeDisplayData.PORT_KIND_LIQUID);
        loose.setPipeTier(pipeBlock.tier().id());
        for (Direction face : Direction.values()) {
            if (pipe.hasPort(face)) {
                loose.setPort(face, pipe.portTier(face), pipe.mode(face), pipe.arrow(face),
                    pipe.extractFilter(face).save(), pipe.insertFilter(face).save());
            }
            int coupling = pipe.couplingTier(face);
            if (coupling > 0) {
                loose.setCoupling(face, coupling);
            }
        }
        return loose.snapshot();
    }

    /** Conserva puertos/acoples al romper una tuberia de items/Ender (H8-F6). */
    public static void onPipeRemoved(ServerLevel server, BlockPos pos, BlockState oldState,
                                     BlockState newState, PipeBlock block, PipeBlockEntity pipe) {
        CompoundTag snapshot = snapshotPipe(block, oldState, pipe, pos);
        LooseAttachmentBlockEntity data = new LooseAttachmentBlockEntity(pos, oldState);
        data.load(snapshot);
        if (data.isEmpty()) {
            return;
        }
        boolean newItemPipe = newState.getBlock() instanceof PipeBlock
            && !(newState.getBlock() instanceof LiquidPipeBlock);
        if (newItemPipe) {
            stash(server, pos, snapshot);
            return;
        }
        {
            boolean movedCoupling = false;
            for (Direction face : Direction.values()) {
                if (!data.hasCoupling(face)) {
                    continue;
                }
                BlockPos neighborPos = pos.relative(face);
                if (!server.isLoaded(neighborPos)) {
                    continue;
                }
                BlockState neighborState = server.getBlockState(neighborPos);
                if (neighborState.getBlock() instanceof PipeBlock
                    && server.getBlockEntity(neighborPos) instanceof PipeBlockEntity other
                    && other.couplingTier(face.getOpposite()) <= 0
                    && other.installCoupling(face.getOpposite(), data.couplingTier(face))) {
                    data.removeCoupling(face);
                    movedCoupling = true;
                }
            }
            if (movedCoupling) {
                LineNetwork.invalidate(server);
            }
            if (data.isEmpty()) {
                return;
            }
            if (server.getBlockState(pos).isAir()) {
                // H8-F6: onRemove corre dentro del setBlock que rompe la tuberia;
                // colocar el bloque suelto aqui lo pisa el paquete de aire exterior.
                // Se difiere al siguiente tick del servidor igual que la adopcion.
                stash(server, pos, data.snapshot());
            } else if (!(server.getBlockState(pos).getBlock() instanceof PipeBlock)) {
                dropAll(server, pos, data);
            }
        }
    }

    /** Conserva puertos/acoples al romper una tuberia de liquidos (H8-F6). */
    public static void onPipeRemoved(ServerLevel server, BlockPos pos, BlockState oldState,
                                     BlockState newState, LiquidPipeBlock block,
                                     LiquidPipeBlockEntity pipe) {
        CompoundTag snapshot = snapshotLiquid(block, oldState, pipe, pos);
        LooseAttachmentBlockEntity data = new LooseAttachmentBlockEntity(pos, oldState);
        data.load(snapshot);
        if (data.isEmpty()) {
            return;
        }
        if (newState.getBlock() instanceof LiquidPipeBlock) {
            stash(server, pos, snapshot);
            return;
        }
        {
            boolean movedCoupling = false;
            for (Direction face : Direction.values()) {
                if (!data.hasCoupling(face)) {
                    continue;
                }
                BlockPos neighborPos = pos.relative(face);
                if (!server.isLoaded(neighborPos)) {
                    continue;
                }
                BlockState neighborState = server.getBlockState(neighborPos);
                if (neighborState.getBlock() instanceof LiquidPipeBlock
                    && server.getBlockEntity(neighborPos) instanceof LiquidPipeBlockEntity other
                    && other.couplingTier(face.getOpposite()) <= 0
                    && other.installCoupling(face.getOpposite(), data.couplingTier(face))) {
                    data.removeCoupling(face);
                    movedCoupling = true;
                }
            }
            if (movedCoupling) {
                LiquidNetwork.invalidate(server);
            }
            if (data.isEmpty()) {
                return;
            }
            if (server.getBlockState(pos).isAir()) {
                // H8-F6: misma deferimiento que en items (evita que el cliente
                // reciba aire despues del bloque suelto y lo deje invisible).
                stash(server, pos, data.snapshot());
            } else if (!(server.getBlockState(pos).getBlock() instanceof LiquidPipeBlock)) {
                dropAll(server, pos, data);
            }
        }
    }

    public static void dropAll(ServerLevel level, BlockPos pos, LooseAttachmentBlockEntity loose) {
        for (ItemStack stack : dropStacks(loose)) {
            Containers.dropItemStack(level, pos.getX() + 0.5D, pos.getY() + 0.5D,
                pos.getZ() + 0.5D, stack);
        }
    }

    public static List<ItemStack> dropStacks(LooseAttachmentBlockEntity loose) {
        List<ItemStack> stacks = new ArrayList<>();
        for (Direction face : Direction.values()) {
            if (loose.hasPort(face)) {
                stacks.add(portStackFromLoose(loose, face));
            }
            if (loose.hasCoupling(face)) {
                stacks.add(couplingStackFromLoose(loose, face));
            }
        }
        return stacks;
    }

    public static ItemStack portStackFromLoose(LooseAttachmentBlockEntity loose, Direction face) {
        ItemStack stack = new ItemStack(LinePipes.portItemFor(loose.portTier(face)));
        CompoundTag tag = new CompoundTag();
        tag.putBoolean("Liquid", loose.liquid());
        tag.putString("Tier", loose.portTier(face).id());
        tag.putString("Mode", loose.mode(face).id());
        tag.putString("Arrow", loose.arrow(face).getSerializedName());
        tag.putString("Kind", loose.pipeKind());
        tag.putString("PipeTier", loose.pipeTier());
        tag.putString("Thickness", loose.thickness().id());
        tag.putString("Face", face.getName());
        if (loose.liquid()) {
            tag.put("Extract", loose.fluidExtractFilter(face).save());
            tag.put("Insert", loose.fluidInsertFilter(face).save());
        } else {
            tag.put("Extract", loose.extractFilter(face).save());
            tag.put("Insert", loose.insertFilter(face).save());
        }
        stack.addTagElement(PORT_TAG, tag);
        return stack;
    }

    public static ItemStack couplingStackFromLoose(LooseAttachmentBlockEntity loose, Direction face) {
        ItemStack stack = new ItemStack(loose.liquid()
            ? LinePipes.liquidCouplingFor(loose.couplingTier(face))
            : LinePipes.itemCouplingFor(loose.couplingTier(face)));
        CompoundTag tag = new CompoundTag();
        tag.putBoolean("Liquid", loose.liquid());
        tag.putInt("Tier", loose.couplingTier(face));
        tag.putString("Face", face.getName());
        stack.addTagElement(COUPLING_TAG, tag);
        return stack;
    }

    public static void giveOrDrop(Level level, BlockPos pos, @Nullable Player player, ItemStack stack) {
        if (player != null && !level.isClientSide) {
            if (player.getInventory().add(stack)) {
                return;
            }
        }
        Containers.dropItemStack(level, pos.getX() + 0.5D, pos.getY() + 0.5D,
            pos.getZ() + 0.5D, stack);
    }

    /** Aplica el NBT de un item de puerto recuperado (si existe) a una tuberia de items. */
    public static void applyPortTag(PipeBlockEntity pipe, Direction face, ItemStack stack,
                                    ServerLevel level, BlockPos pos) {
        CompoundTag tag = stack.getTagElement(PORT_TAG);
        if (tag == null || tag.getBoolean("Liquid")) {
            return;
        }
        applyPortFields(tag, new PortTarget() {
            @Override
            public void loadItemFilters(@Nullable CompoundTag extract, @Nullable CompoundTag insert) {
                if (extract != null) {
                    pipe.extractFilter(face).load(extract);
                }
                if (insert != null) {
                    pipe.insertFilter(face).load(insert);
                }
            }

            @Override
            public void setArrow(FlowArrow arrow) {
                PipeBlock.setArrow(level, pos, face, arrow);
            }

            @Override
            public void setMode(PortMode mode) {
                pipe.setMode(face, mode);
            }
        });
        for (ItemStack legacy : pipe.extractFilter(face).drainLegacyItems()) {
            giveOrDrop(level, pos, null, legacy);
        }
        for (ItemStack legacy : pipe.insertFilter(face).drainLegacyItems()) {
            giveOrDrop(level, pos, null, legacy);
        }
    }

    /** Aplica el NBT de un item de puerto recuperado a una tuberia de liquidos. */
    public static void applyPortTag(LiquidPipeBlockEntity pipe, Direction face, ItemStack stack,
                                    ServerLevel level, BlockPos pos) {
        CompoundTag tag = stack.getTagElement(PORT_TAG);
        if (tag == null || !tag.getBoolean("Liquid")) {
            return;
        }
        applyPortFields(tag, new PortTarget() {
            @Override
            public void loadItemFilters(@Nullable CompoundTag extract, @Nullable CompoundTag insert) {
                if (extract != null) {
                    pipe.extractFilter(face).load(extract);
                }
                if (insert != null) {
                    pipe.insertFilter(face).load(insert);
                }
            }

            @Override
            public void setArrow(FlowArrow arrow) {
                LiquidPipeBlock.setArrow(level, pos, face, arrow);
            }

            @Override
            public void setMode(PortMode mode) {
                pipe.setMode(face, mode);
            }
        });
    }

    /** Aplica el NBT de un item de puerto a un bloque suelto. */
    public static void applyPortTag(LooseAttachmentBlockEntity loose, Direction face, ItemStack stack) {
        CompoundTag tag = stack.getTagElement(PORT_TAG);
        if (tag == null) {
            return;
        }
        if (tag.getBoolean("Liquid") != loose.liquid()) {
            return;
        }
        PortMode mode = PortMode.byName(tag.getString("Mode"));
        FlowArrow arrow = FlowArrow.byName(tag.getString("Arrow"));
        CompoundTag extract = tag.contains("Extract", Tag.TAG_COMPOUND)
            ? tag.getCompound("Extract") : null;
        CompoundTag insert = tag.contains("Insert", Tag.TAG_COMPOUND)
            ? tag.getCompound("Insert") : null;
        loose.setPort(face, loose.portTier(face), mode == null ? loose.mode(face) : mode,
            arrow == null ? loose.arrow(face) : arrow, extract, insert);
    }

    private interface PortTarget {
        void loadItemFilters(@Nullable CompoundTag extract, @Nullable CompoundTag insert);
        void setArrow(FlowArrow arrow);
        void setMode(PortMode mode);
    }

    private static void applyPortFields(CompoundTag tag, PortTarget target) {
        CompoundTag extract = tag.contains("Extract", Tag.TAG_COMPOUND)
            ? tag.getCompound("Extract") : null;
        CompoundTag insert = tag.contains("Insert", Tag.TAG_COMPOUND)
            ? tag.getCompound("Insert") : null;
        target.loadItemFilters(extract, insert);
        FlowArrow arrow = FlowArrow.byName(tag.getString("Arrow"));
        if (arrow != null) {
            target.setArrow(arrow);
        }
        PortMode mode = PortMode.byName(tag.getString("Mode"));
        if (mode != null) {
            target.setMode(mode);
        }
    }

    /** Quita un puerto de un bloque suelto y entrega el item con NBT. */
    public static void removePort(LooseAttachmentBlockEntity loose, Level level, BlockPos pos,
                                  Direction face, @Nullable Player player) {
        ItemStack stack = portStackFromLoose(loose, face);
        loose.removePort(face);
        giveOrDrop(level, pos, player, stack);
    }

    /** Quita un acople de un bloque suelto y entrega el item con NBT. */
    public static void removeCoupling(LooseAttachmentBlockEntity loose, Level level, BlockPos pos,
                                      Direction face, @Nullable Player player) {
        ItemStack stack = couplingStackFromLoose(loose, face);
        loose.removeCoupling(face);
        giveOrDrop(level, pos, player, stack);
    }

    public static Component faceName(Direction face) {
        return Component.translatable("linepipes.face." + face.getName());
    }
}
