package com.connie.linepipes;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.items.IItemHandler;

/**
 * Contabilidad de PROMESAS de entrega (1.3.1).
 *
 * <p>Una promesa es un contrato entre un puerto de extraccion y un puerto de
 * insercion concreto ({@code dim|pos|cara}); viaja en cada {@link TransitCargo}
 * y se persiste con el. La reserva activa se calcula sumando las cargas con
 * promesa de la componente de red, de modo que varias fuentes que apuntan al
 * mismo puerto de insercion comparten el mismo contador y nunca se sobre-envia.
 * La tuberia no lleva buffer propio ni tope fijo por tramo.
 */
final class TransitPromises {
    private TransitPromises() {
    }

    record PortKey(String dim, long pos, int face) {
        static PortKey of(ServerLevel level, BlockPos pos, Direction face) {
            return new PortKey(level.dimension().location().toString(), pos.asLong(), face.ordinal());
        }

        static PortKey of(String dim, long pos, int face) {
            return new PortKey(dim, pos, face);
        }
    }

    record Reservation(UUID id, ItemStack stack) {
    }

    private static long cacheVersion = Long.MIN_VALUE;
    private static long cacheEpoch = Long.MIN_VALUE;
    private static final Map<String, Map<PortKey, List<Reservation>>> CACHE = new HashMap<>();
    private static long version = 0L;

    /** Invalida la reserva agregada tras crear, cambiar o liberar una promesa. */
    static void bump() {
        version++;
        AutoCrafterEvents.signalPromiseChanged();
    }

    private static Map<PortKey, List<Reservation>> collectComponent(ServerLevel level, BlockPos origin) {
        Map<PortKey, List<Reservation>> out = new HashMap<>();
        List<GlobalPos> nodes = LineNetwork.allLoadedPipesInNetwork(level, origin);
        for (GlobalPos node : nodes) {
            ServerLevel nodeLevel = level.getServer().getLevel(node.dimension());
            if (nodeLevel == null || !nodeLevel.isLoaded(node.pos())) {
                continue;
            }
            if (!(nodeLevel.getBlockEntity(node.pos()) instanceof PipeBlockEntity be)) {
                continue;
            }
            for (TransitCargo cargo : be.transitMutable()) {
                if (!cargo.hasPromise() || cargo.stack.isEmpty() || cargo.promiseId == null) {
                    continue;
                }
                PortKey key = new PortKey(cargo.promiseDestDimension, cargo.promiseDestPos.asLong(),
                    cargo.promiseDestFace);
                out.computeIfAbsent(key, ignored -> new ArrayList<>())
                    .add(new Reservation(cargo.promiseId, cargo.stack.copy()));
            }
        }
        CraftReservations.appendTo(out);
        return out;
    }

    /** Reservas activas por puerto de insercion de la componente; se cachea por tick+epoca+version. */
    static Map<PortKey, List<Reservation>> reservations(ServerLevel level, BlockPos origin) {
        long epoch = LineNetwork.topologyEpoch();
        if (cacheEpoch != epoch || cacheVersion != version) {
            CACHE.clear();
            cacheEpoch = epoch;
            cacheVersion = version;
        }
        String componentKey;
        try {
            componentKey = level.dimension().location() + "|" + LineNetwork.controllerPos(level, origin).asLong();
        } catch (RuntimeException error) {
            componentKey = level.dimension().location() + "|" + origin.asLong();
        }
        Map<PortKey, List<Reservation>> found = CACHE.get(componentKey);
        if (found != null) {
            return found;
        }
        long nowTick = level.getGameTime();
        if (!CACHE.isEmpty() && cacheTick != nowTick) {
            CACHE.clear();
        }
        cacheTick = nowTick;
        Map<PortKey, List<Reservation>> built = collectComponent(level, origin);
        CACHE.put(componentKey, built);
        return built;
    }

    private static long cacheTick = Long.MIN_VALUE;

    private static int slotCapacity(IItemHandler handler, int slot, ItemStack item) {
        return Math.max(0, Math.min(handler.getSlotLimit(slot), item.getMaxStackSize()));
    }

    private static void allocateVirtual(IItemHandler handler, List<ItemStack> virtual, ItemStack reservation) {
        ItemStack remaining = reservation.copy();
        int slots = handler.getSlots();
        for (int slot = 0; slot < slots && !remaining.isEmpty(); slot++) {
            if (!handler.isItemValid(slot, remaining)) {
                continue;
            }
            int limit = slotCapacity(handler, slot, remaining);
            if (limit <= 0) {
                continue;
            }
            ItemStack current = virtual.get(slot);
            if (current.isEmpty()) {
                int move = Math.min(limit, remaining.getCount());
                virtual.set(slot, remaining.copyWithCount(move));
                remaining.shrink(move);
            } else if (ItemStack.isSameItemSameTags(current, remaining)) {
                int room = limit - current.getCount();
                if (room > 0) {
                    int move = Math.min(room, remaining.getCount());
                    current.grow(move);
                    remaining.shrink(move);
                }
            }
        }
    }

    /**
     * Espacio realmente prometible para {@code stack} en el handler: huecos
     * validos por {@code isItemValid} + insercion simulada, menos las promesas
     * activas hacia ese mismo puerto y esos slots (se empaquetan virtualmente).
     */
    static int promisableSpace(IItemHandler handler, ItemStack stack,
                               Map<PortKey, List<Reservation>> reservations,
                               PortKey key, @Nullable UUID excludePromiseId) {
        if (handler == null || stack == null || stack.isEmpty()) {
            return 0;
        }
        int slots = handler.getSlots();
        List<ItemStack> virtual = new ArrayList<>(slots);
        for (int slot = 0; slot < slots; slot++) {
            virtual.add(handler.getStackInSlot(slot).copy());
        }
        if (key != null && reservations != null) {
            List<Reservation> reserved = reservations.get(key);
            if (reserved != null) {
                for (Reservation entry : reserved) {
                    if (excludePromiseId != null && excludePromiseId.equals(entry.id())) {
                        continue;
                    }
                    allocateVirtual(handler, virtual, entry.stack());
                }
            }
        }
        int stackMax = stack.getMaxStackSize();
        int total = 0;
        for (int slot = 0; slot < slots; slot++) {
            if (!handler.isItemValid(slot, stack)) {
                continue;
            }
            int limit = Math.min(handler.getSlotLimit(slot), stackMax);
            if (limit <= 0) {
                continue;
            }
            ItemStack actual = handler.getStackInSlot(slot);
            int realRoom;
            if (actual.isEmpty()) {
                realRoom = limit;
            } else if (ItemStack.isSameItemSameTags(actual, stack)) {
                realRoom = Math.max(0, limit - actual.getCount());
            } else {
                realRoom = 0;
            }
            if (realRoom <= 0) {
                continue;
            }
            ItemStack probe = stack.copyWithCount(realRoom);
            ItemStack rejected = handler.insertItem(slot, probe, true);
            if (rejected != null) {
                realRoom = Math.max(0, realRoom - rejected.getCount());
            }
            if (realRoom <= 0) {
                continue;
            }
            ItemStack parked = virtual.get(slot);
            int virtualRoom;
            if (parked.isEmpty()) {
                virtualRoom = limit;
            } else if (ItemStack.isSameItemSameTags(parked, stack)) {
                virtualRoom = Math.max(0, limit - parked.getCount());
            } else {
                virtualRoom = 0;
            }
            total += Math.max(0, Math.min(realRoom, virtualRoom));
        }
        return total;
    }

    static void setPromise(TransitCargo cargo, ServerLevel destLevel, BlockPos destPos,
                           Direction destFace, ServerLevel originLevel, BlockPos originPos,
                           Direction originFace, long now) {
        cargo.promiseId = UUID.randomUUID();
        cargo.promiseDestPos = destPos.immutable();
        cargo.promiseDestDimension = destLevel.dimension().location().toString();
        cargo.promiseDestFace = destFace.ordinal();
        if (originPos != null) {
            cargo.promiseOriginPos = originPos.immutable();
            cargo.promiseOriginDimension = originLevel == null ? null
                : originLevel.dimension().location().toString();
            cargo.promiseOriginFace = originFace == null ? -1 : originFace.ordinal();
        }
        cargo.promiseCreatedTick = now;
        bump();
    }

    static void clearPromise(TransitCargo cargo) {
        if (cargo.hasPromise()) {
            cargo.clearPromise();
            bump();
        }
    }

    /** Cambia la promesa de una carga viva a otro destino concreto y nuevo id. */
    static void repromise(TransitCargo cargo, ServerLevel destLevel, BlockPos destPos,
                          Direction destFace, long now) {
        cargo.promiseId = UUID.randomUUID();
        cargo.promiseDestPos = destPos.immutable();
        cargo.promiseDestDimension = destLevel.dimension().location().toString();
        cargo.promiseDestFace = destFace.ordinal();
        cargo.promiseCreatedTick = now;
        bump();
    }

    /** Cuenta items en camino prometidos desde un puerto de extraccion concreto. */
    static int waitingFromOrigin(ServerLevel level, BlockPos origin, BlockPos originPipe, int originFace) {
        String dim = level.dimension().location().toString();
        int count = 0;
        for (GlobalPos node : LineNetwork.allLoadedPipesInNetwork(level, origin)) {
            ServerLevel nodeLevel = level.getServer().getLevel(node.dimension());
            if (nodeLevel == null || !nodeLevel.isLoaded(node.pos())) {
                continue;
            }
            if (!(nodeLevel.getBlockEntity(node.pos()) instanceof PipeBlockEntity be)) {
                continue;
            }
            for (TransitCargo cargo : be.transitMutable()) {
                if (cargo.hasPromise() && cargo.promiseOriginPos != null
                    && cargo.promiseOriginPos.equals(originPipe)
                    && cargo.promiseOriginFace == originFace
                    && dim.equals(cargo.promiseOriginDimension)) {
                    count += cargo.stack.getCount();
                }
            }
        }
        return count;
    }
}
