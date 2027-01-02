package com.connie.linepipes;

import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.item.ItemStack;

/**
 * Carga real de items en transito dentro de una tuberia (v1.2.8, R3/R11).
 * Cada carga pertenece a una sola PipeBlockEntity, tiene identidad estable,
 * estado de recorrido, velocidad y datos para reintentos y prevencion de
 * devolucion inmediata. El NBT lo versiona la entidad contenedora.
 */
final class TransitCargo {
    enum State {
        TO_CENTER("to_center"),
        TO_EXIT("to_exit"),
        HELD("held");

        final String id;

        State(String id) {
            this.id = id;
        }

        static State byId(String raw) {
            for (State state : values()) {
                if (state.id.equals(raw)) {
                    return state;
                }
            }
            return HELD;
        }
    }

    enum ExitKind {
        NONE("none"), PORT("port"), PIPE("pipe"), ADAPTER("adapter"), ENDER("ender");
        final String id;
        ExitKind(String id) { this.id = id; }
        static ExitKind byId(String raw) {
            for (ExitKind kind : values()) if (kind.id.equals(raw)) return kind;
            return NONE;
        }
    }

    UUID id;
    ItemStack stack;
    State state = State.HELD;
    /** Cara de entrada mientras va al centro, o cara de salida mientras va al borde. */
    @Nullable
    Direction face;
    /** Velocidad en bloques/tick aplicada al tramo actual. */
    double speed = 0.08D;
    long startTick;
    long endTick;
    /** Tipo de salida elegida en el centro (puerto, tuberia, adaptador o Ender). */
    ExitKind exitKind = ExitKind.NONE;
    /** Para salidas virtuales (Adaptador/Ender): tuberia destino y dimension. */
    @Nullable
    BlockPos exitTarget;
    @Nullable
    String exitTargetDimension;
    /** Mascara de caras ya rechazadas en la tuberia actual. */
    int failedMask;
    /** Numero de pasos entre tuberias (incluidos enlaces Ender). */
    int hops;
    /** Puerto de extraccion original para impedir devolucion inmediata por el mismo. */
    @Nullable
    BlockPos originPipe;
    int originFace = -1;
    /** Banca automatica que entrego esta carga a la tuberia (H9-F2). */
    @Nullable
    BlockPos originBench;
    @Nullable
    String originBenchDim;
    /** Extremo Ender del que llego la carga, para no rebotar de inmediato por el mismo enlace. */
    @Nullable
    BlockPos arrivedFromLink;
    @Nullable
    String arrivedFromDimension;
    /** Tick minimo del siguiente reintento cuando esta retenida. */
    long retryTick;
    /** Version de topologia en la que se bloqueo por limite de saltos. */
    long blockedEpoch = Long.MIN_VALUE;

    /* Promesa de entrega (1.3.1): contrato puerto extraccion -> puerto insercion concreto. */
    @Nullable
    UUID promiseId;
    @Nullable
    BlockPos promiseDestPos;
    @Nullable
    String promiseDestDimension;
    int promiseDestFace = -1;
    @Nullable
    BlockPos promiseOriginPos;
    @Nullable
    String promiseOriginDimension;
    int promiseOriginFace = -1;
    long promiseCreatedTick;

    boolean hasPromise() {
        return promiseId != null && promiseDestPos != null && promiseDestDimension != null
            && promiseDestFace >= 0;
    }

    void clearPromise() {
        promiseId = null;
        promiseDestPos = null;
        promiseDestDimension = null;
        promiseDestFace = -1;
        promiseCreatedTick = 0L;
        // Se conserva el origen (puerto de extraccion) para la siguiente promesa.
    }

    void copyPromiseFrom(TransitCargo source, boolean freshId, long now) {
        if (!source.hasPromise()) {
            clearPromise();
            return;
        }
        promiseId = freshId ? UUID.randomUUID() : source.promiseId;
        promiseDestPos = source.promiseDestPos == null ? null : source.promiseDestPos.immutable();
        promiseDestDimension = source.promiseDestDimension;
        promiseDestFace = source.promiseDestFace;
        promiseOriginPos = source.promiseOriginPos == null ? null : source.promiseOriginPos.immutable();
        promiseOriginDimension = source.promiseOriginDimension;
        promiseOriginFace = source.promiseOriginFace;
        promiseCreatedTick = freshId ? now : source.promiseCreatedTick;
    }

    TransitCargo(UUID id, ItemStack stack, State state) {
        this.id = id;
        this.stack = stack;
        this.state = state;
    }

    static TransitCargo held(ItemStack stack) {
        return new TransitCargo(UUID.randomUUID(), stack.copy(), State.HELD);
    }

    TransitCargo copy() {
        TransitCargo other = new TransitCargo(id, stack.copy(), state);
        other.face = face;
        other.speed = speed;
        other.startTick = startTick;
        other.endTick = endTick;
        other.exitKind = exitKind;
        other.exitTarget = exitTarget;
        other.exitTargetDimension = exitTargetDimension;
        other.failedMask = failedMask;
        other.hops = hops;
        other.originPipe = originPipe;
        other.originFace = originFace;
        other.originBench = originBench;
        other.originBenchDim = originBenchDim;
        other.arrivedFromLink = arrivedFromLink;
        other.arrivedFromDimension = arrivedFromDimension;
        other.retryTick = retryTick;
        other.blockedEpoch = blockedEpoch;
        other.promiseId = promiseId;
        other.promiseDestPos = promiseDestPos;
        other.promiseDestDimension = promiseDestDimension;
        other.promiseDestFace = promiseDestFace;
        other.promiseOriginPos = promiseOriginPos;
        other.promiseOriginDimension = promiseOriginDimension;
        other.promiseOriginFace = promiseOriginFace;
        other.promiseCreatedTick = promiseCreatedTick;
        return other;
    }

    CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        tag.putUUID("Id", id);
        CompoundTag stackTag = new CompoundTag();
        stack.save(stackTag);
        tag.put("Stack", stackTag);
        tag.putString("State", state.id);
        if (face != null) {
            tag.putString("Face", face.getName());
        }
        tag.putString("ExitKind", exitKind.id);
        if (exitTarget != null) {
            tag.putLong("ExitTarget", exitTarget.asLong());
            tag.putString("ExitTargetDimension", exitTargetDimension == null ? "" : exitTargetDimension);
        }
        tag.putDouble("Speed", speed);
        tag.putLong("StartTick", startTick);
        tag.putLong("EndTick", endTick);
        tag.putInt("FailedMask", failedMask);
        tag.putInt("Hops", hops);
        if (originPipe != null) {
            tag.putLong("OriginPipe", originPipe.asLong());
            tag.putInt("OriginFace", originFace);
        }
        if (originBench != null) {
            tag.putLong("OriginBench", originBench.asLong());
            if (originBenchDim != null) {
                tag.putString("OriginBenchDim", originBenchDim);
            }
        }
        if (arrivedFromLink != null && arrivedFromDimension != null) {
            tag.putLong("ArrivedFromLink", arrivedFromLink.asLong());
            tag.putString("ArrivedFromDimension", arrivedFromDimension);
        }
        tag.putLong("RetryTick", retryTick);
        tag.putLong("BlockedEpoch", blockedEpoch);
        if (hasPromise()) {
            CompoundTag promise = new CompoundTag();
            promise.putUUID("Id", promiseId);
            promise.putLong("DestPos", promiseDestPos.asLong());
            promise.putString("DestDim", promiseDestDimension);
            promise.putInt("DestFace", promiseDestFace);
            if (promiseOriginPos != null) {
                promise.putLong("OriginPos", promiseOriginPos.asLong());
                promise.putString("OriginDim", promiseOriginDimension == null ? "" : promiseOriginDimension);
                promise.putInt("OriginFace", promiseOriginFace);
            }
            promise.putLong("CreatedTick", promiseCreatedTick);
            tag.put("Promise", promise);
        }
        return tag;
    }

    @Nullable
    static TransitCargo load(CompoundTag tag) {
        if (!tag.hasUUID("Id") || !tag.contains("Stack", CompoundTag.TAG_COMPOUND)) {
            return null;
        }
        ItemStack stack = ItemStack.of(tag.getCompound("Stack"));
        if (stack.isEmpty()) {
            return null;
        }
        TransitCargo cargo = new TransitCargo(tag.getUUID("Id"), stack,
            State.byId(tag.getString("State")));
        cargo.face = tag.contains("Face", CompoundTag.TAG_STRING)
            ? Direction.byName(tag.getString("Face")) : null;
        cargo.exitKind = ExitKind.byId(tag.getString("ExitKind"));
        if (tag.contains("ExitTarget", CompoundTag.TAG_LONG)) {
            cargo.exitTarget = BlockPos.of(tag.getLong("ExitTarget"));
            cargo.exitTargetDimension = tag.getString("ExitTargetDimension");
        }
        cargo.speed = Math.max(0.01D, tag.getDouble("Speed"));
        cargo.startTick = tag.getLong("StartTick");
        cargo.endTick = tag.getLong("EndTick");
        cargo.failedMask = tag.getInt("FailedMask");
        cargo.hops = Math.max(0, tag.getInt("Hops"));
        if (tag.contains("OriginPipe", CompoundTag.TAG_LONG)) {
            cargo.originPipe = BlockPos.of(tag.getLong("OriginPipe"));
            cargo.originFace = tag.getInt("OriginFace");
        }
        if (tag.contains("OriginBench", CompoundTag.TAG_LONG)) {
            cargo.originBench = BlockPos.of(tag.getLong("OriginBench"));
            cargo.originBenchDim = tag.getString("OriginBenchDim");
        }
        if (tag.contains("ArrivedFromLink", CompoundTag.TAG_LONG)) {
            cargo.arrivedFromLink = BlockPos.of(tag.getLong("ArrivedFromLink"));
            cargo.arrivedFromDimension = tag.getString("ArrivedFromDimension");
        }
        cargo.retryTick = tag.getLong("RetryTick");
        cargo.blockedEpoch = tag.contains("BlockedEpoch", CompoundTag.TAG_LONG)
            ? tag.getLong("BlockedEpoch") : Long.MIN_VALUE;
        if (tag.contains("Promise", CompoundTag.TAG_COMPOUND)) {
            CompoundTag promise = tag.getCompound("Promise");
            if (promise.hasUUID("Id") && promise.contains("DestPos", CompoundTag.TAG_LONG)
                && promise.contains("DestDim", CompoundTag.TAG_STRING)) {
                cargo.promiseId = promise.getUUID("Id");
                cargo.promiseDestPos = BlockPos.of(promise.getLong("DestPos"));
                cargo.promiseDestDimension = promise.getString("DestDim");
                cargo.promiseDestFace = promise.getInt("DestFace");
                if (promise.contains("OriginPos", CompoundTag.TAG_LONG)) {
                    cargo.promiseOriginPos = BlockPos.of(promise.getLong("OriginPos"));
                    cargo.promiseOriginDimension = promise.getString("OriginDim");
                    cargo.promiseOriginFace = promise.getInt("OriginFace");
                }
                cargo.promiseCreatedTick = promise.getLong("CreatedTick");
                if (!cargo.hasPromise()) {
                    cargo.clearPromise();
                }
            }
        }
        return cargo;
    }
}
