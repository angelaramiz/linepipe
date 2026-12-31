package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.GlobalPos;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Enlaces inalambricos 1:1 entre tuberias Ender (H5-F1, unificadas en H7-F1).
 *
 * <p>Dos tuberias Ender se emparejan guardando cada una la posicion y
 * dimension de la otra ({@code WirelessPeer} en NBT, con las claves
 * {@code Dimension}, {@code Pos}, {@code Tier} y {@code Range}). El enlace es
 * mutual: solo se considera activo si ambos extremos se apuntan.
 *
 * <p>Reglas:
 * <ul>
 *   <li>Emparejamiento: clic derecho con Perla de Ender sobre el extremo A y
 *       luego sobre el B (agachado + perla desenlaza), o con los comandos
 *       {@code /linepipes wireless link|unlink|info}. La familia Ender no
 *       tiene metal: cualquier par de tiers T1..T5 puede enlazarse.</li>
 *   <li>Los extremos deben estar en chunks cargados para poder emparejarlos;
 *       nunca se fuerza la carga de un chunk.</li>
 *   <li>El enlace solo transfiere si ambos chunks extremos estan cargados y la
 *       distancia/dimension cae dentro del alcance efectivo (el menor tier de
 *       los dos extremos).</li>
 *   <li>Si el destino queda fuera de alcance, el enlace se conserva pero queda
 *       inactivo ({@link LinkStatus#OUT_OF_RANGE}) y no se extrae nada hacia el.</li>
 * </ul>
 */
public final class WirelessLinks {
    private static final Map<UUID, GlobalPos> PENDING = new ConcurrentHashMap<>();
    /** Registro de tuberias Ender cargadas; se mantiene al cargar/descargar chunks. */
    private static final Set<GlobalPos> ENDPOINTS = ConcurrentHashMap.newKeySet();

    /** Motivos de estado para GUI/Jade (se traducen en cliente). */
    public static final int REASON_NONE = 0;
    public static final int REASON_NO_PARTNER = 1;
    public static final int REASON_OUT_T1 = 2;
    public static final int REASON_OUT_T2 = 3;
    public static final int REASON_OUT_T3 = 4;
    public static final int REASON_OUT_DIM = 5;
    public static final int REASON_CHUNK_UNLOADED = 6;
    public static final int REASON_BROKEN = 7;

    /** Resultado completo del estado de enlace de una tuberia Ender. */
    public record LinkReport(LinkStatus status, int linked, int outOfRange, int total,
                             int reasonCode, @Nullable WirelessRange reasonRange,
                             boolean manual, List<GlobalPos> peers) {
        @Nullable
        public GlobalPos firstPeer() {
            return peers.isEmpty() ? null : peers.get(0);
        }

        public boolean hasReason() {
            return reasonCode != REASON_NONE;
        }
    }

    public static void registerEndpoint(ServerLevel level, BlockPos pos) {
        ENDPOINTS.add(GlobalPos.of(level.dimension(), pos.immutable()));
    }

    public static void unregisterEndpoint(ServerLevel level, BlockPos pos) {
        ENDPOINTS.remove(GlobalPos.of(level.dimension(), pos));
    }

    private WirelessLinks() {
    }

    /** Estado del enlace inalambrico de una tuberia, tal como lo muestra Jade. */
    public enum LinkStatus {
        LINKED("linked"),
        NO_PEER("no_peer"),
        OUT_OF_RANGE("out_of_range"),
        CHUNK_UNLOADED("chunk_unloaded"),
        BROKEN("broken"),
        /** Legado H5-F1: se conserva el id para idiomas/compatibilidad. */
        WRONG_METAL("wrong_metal");

        private final String id;

        LinkStatus(String id) {
            this.id = id;
        }

        public String id() {
            return id;
        }

        public String translationKey() {
            return "linepipes.wireless.status." + id;
        }

        public Component label() {
            return Component.translatable(translationKey());
        }
    }

    /** Resultado de intentar crear un enlace. */
    public enum PairResult {
        LINKED,
        NOT_WIRELESS,
        /** Legado H5-F1: la familia Ender unificada ya no rechaza por metal. */
        DIFFERENT_METAL,
        SAME_POS,
        NOT_LOADED
    }

    /** Estado actual del enlace (manual o por frecuencia) sin cargar chunks. */
    public static LinkStatus status(ServerLevel level, BlockPos pos, @Nullable PipeBlockEntity pipe) {
        return report(level, pos, pipe).status();
    }

    /** Clave de frecuencia: publica por canal, o privada por dueno + canal. */
    @Nullable
    public static String frequencyKey(PipeBlockEntity pipe) {
        if (pipe == null) {
            return null;
        }
        String channel = pipe.wirelessChannel();
        if (pipe.wirelessPublic()) {
            return "pub:" + channel;
        }
        UUID owner = pipe.wirelessOwner();
        return owner == null ? null : "priv:" + owner + ":" + channel;
    }

    /** Informe de estado: enlace manual (perla/comando) o automatico por frecuencia. */
    public static LinkReport report(ServerLevel level, BlockPos pos, @Nullable PipeBlockEntity pipe) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof WirelessPipeBlock wireless) || pipe == null) {
            return new LinkReport(LinkStatus.NO_PEER, 0, 0, 0, REASON_NONE, null, false, List.of());
        }
        if (pipe.hasWirelessPeer()) {
            return manualReport(level, pos, pipe, wireless);
        }
        return frequencyReport(level, pos, pipe, wireless);
    }

    private static LinkReport manualReport(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                           WirelessPipeBlock wireless) {
        GlobalPos peer = pipe.wirelessPeer();
        if (peer == null) {
            return new LinkReport(LinkStatus.NO_PEER, 0, 0, 0, REASON_NONE, null, true, List.of());
        }
        ResourceKey<Level> peerDim = peer.dimension();
        ServerLevel peerLevel = level.getServer().getLevel(peerDim);
        if (peerLevel == null) {
            return new LinkReport(LinkStatus.BROKEN, 0, 0, 1, REASON_BROKEN, null, true, List.of());
        }
        WirelessRange own = wireless.range();
        WirelessRange storedRange = pipe.wirelessPeerRange();
        WirelessRange assumed = own.effective(storedRange == null ? own : storedRange);
        if (!assumed.within(level.dimension(), pos, peerDim, peer.pos())) {
            Reason reason = outOfRangeReason(assumed, level.dimension(), pos, peerDim, peer.pos());
            return new LinkReport(LinkStatus.OUT_OF_RANGE, 0, 1, 1, reason.code, reason.range,
                true, List.of());
        }
        if (!peerLevel.isLoaded(peer.pos())) {
            return new LinkReport(LinkStatus.CHUNK_UNLOADED, 0, 0, 1, REASON_CHUNK_UNLOADED,
                assumed, true, List.of());
        }
        BlockState peerState = peerLevel.getBlockState(peer.pos());
        if (!(peerState.getBlock() instanceof WirelessPipeBlock peerBlock)
            || !(peerLevel.getBlockEntity(peer.pos()) instanceof PipeBlockEntity peerPipe)) {
            return new LinkReport(LinkStatus.BROKEN, 0, 0, 1, REASON_BROKEN, assumed, true, List.of());
        }
        if (!peerPipe.hasWirelessPeer()
            || !peerPipe.wirelessPeer().equals(GlobalPos.of(level.dimension(), pos.immutable()))) {
            return new LinkReport(LinkStatus.BROKEN, 0, 0, 1, REASON_BROKEN, assumed, true, List.of());
        }
        WirelessRange effective = own.effective(peerBlock.range());
        if (!effective.within(level.dimension(), pos, peerDim, peer.pos())) {
            Reason reason = outOfRangeReason(effective, level.dimension(), pos, peerDim, peer.pos());
            return new LinkReport(LinkStatus.OUT_OF_RANGE, 0, 1, 1, reason.code, reason.range,
                true, List.of());
        }
        return new LinkReport(LinkStatus.LINKED, 1, 0, 1, REASON_NONE, null, true,
            List.of(GlobalPos.of(peerDim, peer.pos().immutable())));
    }

    private static LinkReport frequencyReport(ServerLevel level, BlockPos pos, PipeBlockEntity pipe,
                                              WirelessPipeBlock wireless) {
        String key = frequencyKey(pipe);
        if (key == null) {
            return new LinkReport(LinkStatus.NO_PEER, 0, 0, 0, REASON_NO_PARTNER, null, false,
                List.of());
        }
        SelfRef self = new SelfRef(level.dimension(), pos.immutable());
        int linked = 0;
        int out = 0;
        int total = 0;
        int reasonCode = REASON_NONE;
        WirelessRange reasonRange = null;
        List<GlobalPos> peers = new ArrayList<>();
        for (GlobalPos candidate : List.copyOf(ENDPOINTS)) {
            if (candidate.dimension().equals(self.dimension) && candidate.pos().equals(self.pos)) {
                continue;
            }
            ServerLevel peerLevel = level.getServer().getLevel(candidate.dimension());
            if (peerLevel == null || !peerLevel.isLoaded(candidate.pos())) {
                continue;
            }
            BlockState peerState = peerLevel.getBlockState(candidate.pos());
            if (!(peerState.getBlock() instanceof WirelessPipeBlock peerBlock)) {
                continue;
            }
            if (!(peerLevel.getBlockEntity(candidate.pos()) instanceof PipeBlockEntity peerPipe)) {
                continue;
            }
            // Un enlace manual (perla/comando) manda sobre la frecuencia.
            if (peerPipe.hasWirelessPeer()) {
                continue;
            }
            if (!key.equals(frequencyKey(peerPipe))) {
                continue;
            }
            total++;
            WirelessRange effective = wireless.range().effective(peerBlock.range());
            if (!effective.within(self.dimension, self.pos, candidate.dimension(), candidate.pos())) {
                out++;
                if (reasonCode == REASON_NONE) {
                    Reason reason = outOfRangeReason(effective, self.dimension, self.pos,
                        candidate.dimension(), candidate.pos());
                    reasonCode = reason.code;
                    reasonRange = reason.range;
                }
                continue;
            }
            linked++;
            peers.add(candidate);
        }
        LinkStatus status;
        if (linked > 0) {
            status = LinkStatus.LINKED;
        } else if (total > 0) {
            status = LinkStatus.OUT_OF_RANGE;
            if (reasonCode == REASON_NONE) {
                reasonCode = REASON_OUT_T1;
                reasonRange = wireless.range();
            }
        } else {
            status = LinkStatus.NO_PEER;
            reasonCode = REASON_NO_PARTNER;
        }
        return new LinkReport(status, linked, out, total, reasonCode, reasonRange, false,
            List.copyOf(peers));
    }

    private record SelfRef(ResourceKey<Level> dimension, BlockPos pos) {
    }

    private record Reason(int code, @Nullable WirelessRange range) {
    }

    private static Reason outOfRangeReason(WirelessRange effective, ResourceKey<Level> fromDim,
                                           BlockPos from, ResourceKey<Level> toDim, BlockPos to) {
        if (!fromDim.equals(toDim)) {
            return new Reason(REASON_OUT_DIM, effective);
        }
        return switch (effective) {
            case T1 -> new Reason(REASON_OUT_T1, effective);
            case T2 -> new Reason(REASON_OUT_T2, effective);
            case T3 -> new Reason(REASON_OUT_T3, effective);
            default -> new Reason(REASON_OUT_T1, effective);
        };
    }

    /** Texto en espanol para el resumen de diagnostico (/linepipes jade/info). */
    public static String reasonTextEs(int code, @Nullable WirelessRange range) {
        String label = "T" + (range == null ? "1" : Integer.toString(range.ordinal() + 1));
        return switch (code) {
            case REASON_NO_PARTNER -> "sin pareja en la frecuencia";
            case REASON_OUT_T1 -> "fuera de alcance T1: chunk distinto";
            case REASON_OUT_T2 -> "fuera de alcance T2: fuera de 3×3 chunks";
            case REASON_OUT_T3 -> "fuera de alcance T3: fuera de 5×5 chunks";
            case REASON_OUT_DIM -> "fuera de alcance " + label + ": otra dimensión";
            case REASON_CHUNK_UNLOADED -> "chunk del extremo descargado";
            case REASON_BROKEN -> "enlace roto";
            default -> "";
        };
    }

    /** Clave de traduccion del motivo (para diagnostico/comandos). */
    public static String reasonKey(int code) {
        return switch (code) {
            case REASON_NO_PARTNER -> "linepipes.wireless.reason.no_partner";
            case REASON_OUT_T1 -> "linepipes.wireless.reason.out_of_range_t1";
            case REASON_OUT_T2 -> "linepipes.wireless.reason.out_of_range_t2";
            case REASON_OUT_T3 -> "linepipes.wireless.reason.out_of_range_t3";
            case REASON_OUT_DIM -> "linepipes.wireless.reason.out_of_range_dim";
            case REASON_CHUNK_UNLOADED -> "linepipes.wireless.reason.chunk_unloaded";
            case REASON_BROKEN -> "linepipes.wireless.reason.broken";
            default -> "";
        };
    }

    /** Traduce un motivo de estado a texto legible (cliente y servidor). */
    public static Component reasonComponent(int code, @Nullable WirelessRange range) {
        String label = "T" + (range == null ? "1" : Integer.toString(range.ordinal() + 1));
        String key = reasonKey(code);
        if (key.isEmpty()) {
            return Component.empty();
        }
        return Component.translatable(key, label);
    }

    /** Extremos activos: el enlace manual manda; si no hay, todos los de la frecuencia. */
    public static List<GlobalPos> activePeers(ServerLevel level, BlockPos pos, PipeBlockEntity pipe) {
        LinkReport report = report(level, pos, pipe);
        if (report.status() != LinkStatus.LINKED) {
            return List.of();
        }
        return report.peers();
    }

    /**
     * Posicion global del extremo activo, o null si la tuberia no esta enlazada,
     * el chunk destino no esta cargado o esta fuera de alcance. Nunca fuerza la
     * carga de chunks.
     */
    @Nullable
    public static GlobalPos activePeer(ServerLevel level, BlockPos pos, PipeBlockEntity pipe) {
        List<GlobalPos> peers = activePeers(level, pos, pipe);
        return peers.isEmpty() ? null : peers.get(0);
    }

    /** Alcance efectivo que muestra Jade/comandos: minimo entre ambos extremos. */
    public static WirelessRange effectiveRange(WirelessPipeBlock block, @Nullable PipeBlockEntity pipe) {
        WirelessRange own = block.range();
        if (pipe == null || !pipe.hasWirelessPeer()) {
            return own;
        }
        WirelessRange stored = pipe.wirelessPeerRange();
        return own.effective(stored == null ? own : stored);
    }

    /** Crea un enlace mutual 1:1 reemplazando los enlaces antiguos de ambos extremos. */
    public static PairResult pair(@Nullable ServerLevel aLevel, @Nullable BlockPos aPos,
                                  @Nullable ServerLevel bLevel, @Nullable BlockPos bPos) {
        if (aLevel == null || bLevel == null || aPos == null || bPos == null) {
            return PairResult.NOT_LOADED;
        }
        if (aLevel == bLevel && aPos.equals(bPos)) {
            return PairResult.SAME_POS;
        }
        // No se fuerza la carga de chunks: ambos extremos deben estar cargados.
        if (!aLevel.isLoaded(aPos) || !bLevel.isLoaded(bPos)) {
            return PairResult.NOT_LOADED;
        }
        BlockState aState = aLevel.getBlockState(aPos);
        BlockState bState = bLevel.getBlockState(bPos);
        if (!(aState.getBlock() instanceof WirelessPipeBlock aBlock)
            || !(bState.getBlock() instanceof WirelessPipeBlock bBlock)) {
            return PairResult.NOT_WIRELESS;
        }
        if (!(aLevel.getBlockEntity(aPos) instanceof PipeBlockEntity aPipe)
            || !(bLevel.getBlockEntity(bPos) instanceof PipeBlockEntity bPipe)) {
            return PairResult.NOT_WIRELESS;
        }
        // H7-F1: una sola familia Ender sin metal; T1..T5 son compatibles entre
        // si y el alcance efectivo sigue siendo el minimo de ambos extremos.
        clearPeerLink(aLevel, aPos, aPipe);
        clearPeerLink(bLevel, bPos, bPipe);
        aPipe.setWirelessPeer(GlobalPos.of(bLevel.dimension(), bPos.immutable()),
            bBlock.tier(), bBlock.range());
        bPipe.setWirelessPeer(GlobalPos.of(aLevel.dimension(), aPos.immutable()),
            aBlock.tier(), aBlock.range());
        LineNetwork.invalidate(aLevel);
        if (bLevel != aLevel) {
            LineNetwork.invalidate(bLevel);
        }
        return PairResult.LINKED;
    }

    /** Quita el enlace del extremo y, si esta cargado, el del otro extremo. */
    public static boolean unlink(ServerLevel level, BlockPos pos, @Nullable PipeBlockEntity pipe) {
        if (pipe == null || !pipe.hasWirelessPeer()) {
            return false;
        }
        clearPeerLink(level, pos, pipe);
        LineNetwork.invalidate(level);
        return true;
    }

    /** Limpia el enlace de un extremo y el reciproco si su chunk esta cargado. */
    private static void clearPeerLink(ServerLevel level, BlockPos pos, PipeBlockEntity pipe) {
        GlobalPos peer = pipe.wirelessPeer();
        if (peer == null) {
            return;
        }
        ServerLevel peerLevel = level.getServer().getLevel(peer.dimension());
        if (peerLevel != null && peerLevel.isLoaded(peer.pos())
            && peerLevel.getBlockEntity(peer.pos()) instanceof PipeBlockEntity other
            && other.hasWirelessPeer()
            && other.wirelessPeer().equals(GlobalPos.of(level.dimension(), pos.immutable()))) {
            other.setWirelessPeer(null, null, null);
            LineNetwork.invalidate(peerLevel);
        }
        pipe.setWirelessPeer(null, null, null);
    }

    /** Al romper una tuberia inalambrica se rompe tambien su enlace y se limpia el otro extremo. */
    public static void onRemoved(ServerLevel level, BlockPos pos, PipeBlockEntity pipe) {
        if (!pipe.hasWirelessPeer()) {
            return;
        }
        clearPeerLink(level, pos, pipe);
        LineNetwork.invalidate(level);
    }

    /** Clic derecho con Perla de Ender: selecciona extremo A o enlaza con el pendiente. */
    public static void selectOrLink(ServerPlayer player, ServerLevel level, BlockPos pos) {
        UUID uuid = player.getUUID();
        GlobalPos pending = PENDING.get(uuid);
        GlobalPos here = GlobalPos.of(level.dimension(), pos.immutable());
        if (pending != null && pending.equals(here)) {
            PENDING.remove(uuid);
            player.displayClientMessage(Component.translatable(
                "linepipes.message.wireless_selection_cleared"), true);
            return;
        }
        if (pending == null) {
            PENDING.put(uuid, here);
            player.displayClientMessage(Component.translatable(
                "linepipes.message.wireless_selected"), true);
            return;
        }
        ServerLevel aLevel = level.getServer().getLevel(pending.dimension());
        if (aLevel == null || !aLevel.isLoaded(pending.pos())) {
            PENDING.remove(uuid);
            player.displayClientMessage(Component.translatable(
                "linepipes.message.wireless_target_not_loaded"), true);
            return;
        }
        PairResult result = pair(aLevel, pending.pos(), level, pos);
        switch (result) {
            case LINKED -> {
                PENDING.remove(uuid);
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.wireless_linked",
                    formatPos(pending), formatPos(here)), true);
            }
            case NOT_WIRELESS -> {
                PENDING.remove(uuid);
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.wireless_not_wireless"), true);
            }
            case DIFFERENT_METAL -> player.displayClientMessage(Component.translatable(
                "linepipes.message.wireless_different_metal"), true);
            case NOT_LOADED -> player.displayClientMessage(Component.translatable(
                "linepipes.message.wireless_target_not_loaded"), true);
            case SAME_POS -> {
                PENDING.remove(uuid);
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.wireless_self"), true);
            }
        }
    }

    /** True si el jugador tiene un extremo A pendiente de enlazar. */
    public static boolean hasPending(Player player) {
        return PENDING.containsKey(player.getUUID());
    }

    public static void clearPending(Player player) {
        PENDING.remove(player.getUUID());
    }

    public static String formatPos(GlobalPos pos) {
        return pos.dimension().location() + " " + pos.pos().getX() + ", "
            + pos.pos().getY() + ", " + pos.pos().getZ();
    }

    /** Texto para el enlace que ve Jade y los comandos. */
    public static Component peerComponent(@Nullable GlobalPos peer) {
        if (peer == null) {
            return Component.translatable("linepipes.jade.link_none");
        }
        return Component.translatable("linepipes.jade.peer_at",
            peer.dimension().location().toString(),
            peer.pos().getX(), peer.pos().getY(), peer.pos().getZ());
    }

    /** Mensaje de estado para clic con mano vacia sobre una tuberia inalambrica. */
    public static Component describe(ServerLevel level, BlockPos pos, PipeBlockEntity pipe) {
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof WirelessPipeBlock wireless)) {
            return Component.empty();
        }
        LinkReport report = report(level, pos, pipe);
        GlobalPos peer = report.firstPeer();
        return Component.translatable("linepipes.message.wireless_status",
            wireless.range().label(), wireless.range().rangeTextEs(),
            peerComponent(peer), report.status().label());
    }

    /** True si el item en la mano es una Perla de Ender. */
    public static boolean isPearl(ItemStack stack) {
        return stack != null && !stack.isEmpty() && stack.is(Items.ENDER_PEARL);
    }
}
