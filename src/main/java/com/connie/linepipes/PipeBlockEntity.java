package com.connie.linepipes;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientGamePacketListener;
import net.minecraft.network.protocol.game.ClientboundBlockEntityDataPacket;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Containers;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Stores the line configuration of every pipe face: what each face does,
 * which priority and line order it has, which items it accepts and the item
 * filters of its connection ports.
 */
public class PipeBlockEntity extends BlockEntity {
    private final PortMode[] modes = new PortMode[6];
    private final boolean[] ports = new boolean[6];
    /** Faces hidden by hand with Shift + wrench; they never connect while set. */
    private final boolean[] disconnected = new boolean[6];
    /** Material tier of the port installed on each face (COPPER when none). */
    private final PipeTier[] portTiers = new PipeTier[6];
    /** Tier (1..3) del acople de items instalado en cada cara (0 = ninguno), H8-F1. */
    private final int[] couplingTiers = new int[6];
    /** Visual state per face (no port / extract / insert / both / off), synced to clients. */
    private final PortVisual[] visuals = new PortVisual[6];
    private final int[] priorities = new int[6];
    /** Prioridad de extraccion por cara, separada de la prioridad de insercion (v1.3.2). */
    private final int[] extractPriorities = new int[6];
    private final int[] orders = new int[6];
    private final Map<Direction, List<PortRule>> rules = new EnumMap<>(Direction.class);
    private final Map<Direction, PortFilter> extractFilters = new EnumMap<>(Direction.class);
    private final Map<Direction, PortFilter> insertFilters = new EnumMap<>(Direction.class);
    /** Logic gates installed on each face (H10-F1), at most one per face. */
    private final GateState[] gates = new GateState[6];
    /** Per-face requester configuration (H10-F5). */
    private final RequesterConfig[] requesters = new RequesterConfig[6];
    /** True while an active DISABLE_PIPE gate pauses the whole pipe (H10-F2). */
    private boolean gateBlocked;
    /** Buffer legado tipo tolva; se migra una vez a cargas retenidas (R11/paso 6). */
    private final PipeBuffer buffer = new PipeBuffer();
    /** Cargas reales en transito/retenidas; cada una pertenece solo a esta tuberia. */
    private final List<TransitCargo> transit = new ArrayList<>();
    public static final int TRANSIT_NBT_VERSION = 1;
    /** Valor por defecto historico del tope de saltos (configurable en servidor). */
    public static final int DEFAULT_MAX_TRANSIT_HOPS = LinePipesConfig.DEFAULT_MAX_TRANSIT_HOPS;

    /** Tope efectivo de saltos de transito segun la configuracion del servidor. */
    public static int maxTransitHops() {
        return LinePipesConfig.maxTransitHops();
    }
    /** Extremo opuesto del enlace inalambrico (solo tuberias inalambricas). */
    @Nullable
    private GlobalPos wirelessPeer;
    @Nullable
    private PipeTier wirelessPeerTier;
    @Nullable
    private WirelessRange wirelessPeerRange;
    /** Dueno de la tuberia Ender (para frecuencias privadas). */
    @Nullable
    private UUID wirelessOwner;
    /** Frecuencia/canal Ender (color): tuberias con el mismo canal se enlazan solas. */
    private String wirelessChannel = "white";
    /** True = canal publico (cualquier dueno); false = privado por dueno. */
    private boolean wirelessPublic;

    private int cursor;
    /** Turno Round-Robin de destinos de una red de Hierro; se guarda en NBT. */
    private int roundRobinTurn;
    /** Ticks acumulados de oxidación del Cobre (se guarda en NBT). */
    private int oxidationTicks;
    /** Unidades ponderadas de desgaste del Oro (items; solo tier Oro). */
    private long goldWearCount;
    /** Último tick de juego en que esta red despachó de forma natural (no se guarda). */
    private long lastNaturalDispatchTick = Long.MIN_VALUE;
    private int lastMoved;
    /** Set when a creative player breaks the pipe: the break must not drop ports or filters. */
    private boolean suppressDrops;
    /** Set when a survival player breaks the pipe: drop the pipe item even if loose attachment takes its pos. */
    private boolean playerBroken;
    /**
     * Set when a chunk loads a pipe; the visual state is refreshed on the next
     * server tick instead of inside chunk loading (which would block on the
     * chunk future when calling setChanged/sendBlockUpdated).
     */
    private boolean visualDirty;
    /** Items reales de filtros antiguos que se devuelven una sola vez al cargar. */
    private final List<ItemStack> legacyFilterItems = new ArrayList<>();

    /** Estado local de conexion por cara (R2): sin conexion, tuberia, acople o puerto. */
    public enum FaceLink {
        NONE, PIPE, COUPLING, PORT
    }

    private final FaceLink[] faceLinks = new FaceLink[6];
    private long faceLinksEpoch = Long.MIN_VALUE;
    /** Siguiente tick natural de pulso de extraccion por puerto (transitorio). */
    private final double[] nextPulseAt = new double[6];

    static {
        // Valores por defecto antes de la primera lectura.
    }

    public PipeBlockEntity(BlockPos pos, BlockState state) {
        super(LinePipes.PIPE_ENTITY.get(), pos, state);
        for (int i = 0; i < 6; i++) {
            modes[i] = PortMode.AUTO;
            portTiers[i] = PipeTier.COPPER;
            priorities[i] = 0;
            extractPriorities[i] = 0;
            orders[i] = i;
            visuals[i] = PortVisual.NONE;
            faceLinks[i] = FaceLink.NONE;
        }
        for (Direction direction : Direction.values()) {
            rules.put(direction, new ArrayList<>());
            extractFilters.put(direction, new PortFilter(this::setChanged, PipeTier.COPPER.filterSlots()));
            insertFilters.put(direction, new PortFilter(this::setChanged, PipeTier.COPPER.filterSlots()));
            requesters[direction.ordinal()] = new RequesterConfig();
        }
    }

    /** Gate installed on a face, or null when the face has none. */
    @Nullable
    public GateState gate(Direction direction) {
        return gates[direction.ordinal()];
    }

    public boolean hasGate(Direction direction) {
        return gates[direction.ordinal()] != null;
    }

    /** Installs a gate on a face; false when a gate already exists there. */
    public boolean installGate(Direction direction, GateTier tier) {
        int index = direction.ordinal();
        if (gates[index] != null) {
            return false;
        }
        gates[index] = new GateState(tier == null ? GateTier.COPPER : tier);
        setChanged();
        syncGateState();
        return true;
    }

    /** Removes the gate of a face without dropping anything; returns its state. */
    @Nullable
    public GateState removeGate(Direction direction) {
        int index = direction.ordinal();
        GateState removed = gates[index];
        if (removed == null) {
            return null;
        }
        gates[index] = null;
        setChanged();
        GateEngine.onGateRemoved(this, direction, removed);
        syncGateState();
        return removed;
    }

    /** Uninstalls a gate and gives its item back to the player or drops it once. */
    public boolean uninstallGate(Level level, Direction direction, @Nullable Player player) {
        GateState removed = removeGate(direction);
        if (removed == null) {
            return false;
        }
        ItemStack stack = new ItemStack(LinePipes.gateItemFor(removed.tier()));
        if (player != null && !level.isClientSide) {
            boolean stored = player.getInventory().add(stack);
            if (!stored && !stack.isEmpty()) {
                Containers.dropItemStack(level, worldPosition.getX() + 0.5,
                    worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack);
            }
        } else {
            Containers.dropItemStack(level, worldPosition.getX() + 0.5,
                worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack);
        }
        return true;
    }

    /** Drops every installed gate item once (used when the pipe block is removed). */
    public void dropGates(Level level, BlockPos pos) {
        for (Direction direction : Direction.values()) {
            GateState gate = gates[direction.ordinal()];
            if (gate != null) {
                gates[direction.ordinal()] = null;
                Containers.dropItemStack(level, pos.getX() + 0.5, pos.getY() + 0.5,
                    pos.getZ() + 0.5, new ItemStack(LinePipes.gateItemFor(gate.tier())));
            }
        }
    }

    /** Persists and tells clients the gate configuration changed. */
    public void syncGateState() {
        super.setChanged();
        if (level instanceof ServerLevel server && server.isLoaded(worldPosition)) {
            BlockState state = getBlockState();
            server.sendBlockUpdated(worldPosition, state, state, 3);
        }
    }

    /** True while a gate action keeps the pipe paused; no item or fluid is lost. */
    public boolean isGateBlocked() {
        return gateBlocked;
    }

    void setGateBlocked(boolean blocked) {
        if (this.gateBlocked != blocked) {
            this.gateBlocked = blocked;
            if (level instanceof ServerLevel server) {
                LineNetwork.invalidate(server);
            }
        }
    }

    /** Redstone power emitted by gates of this pipe (0..15). */
    public int gateRedstonePower() {
        int power = 0;
        for (GateState gate : gates) {
            if (gate != null && gate.output() > power) {
                power = gate.output();
            }
        }
        return power;
    }

    public boolean hasGates() {
        for (GateState gate : gates) {
            if (gate != null) {
                return true;
            }
        }
        return false;
    }

    public RequesterConfig requester(Direction direction) {
        int index = direction.ordinal();
        if (requesters[index] == null) {
            requesters[index] = new RequesterConfig();
        }
        return requesters[index];
    }

    public static void serverTick(Level level, BlockPos pos, BlockState state, PipeBlockEntity pipe) {
        if (!(level instanceof ServerLevel server)) {
            return;
        }
        if (!pipe.legacyFilterItems.isEmpty()) {
            for (ItemStack stack : pipe.legacyFilterItems) {
                if (!stack.isEmpty()) {
                    Containers.dropItemStack(server, pos.getX() + 0.5, pos.getY() + 0.5,
                        pos.getZ() + 0.5, stack.copy());
                }
            }
            pipe.legacyFilterItems.clear();
        }
        if (pipe.visualDirty) {
            pipe.visualDirty = false;
            pipe.refreshVisualState();
        }
        GateEngine.tick(server, pos, pipe);
        pipe.tickOxidation(server, pos);
        long time = level.getGameTime();
        // R1/R4: cada tuberia cargada actualiza su transito y sus pulsos de
        // extraccion en el servidor una vez por tick; el despacho viejo ya no
        // corre (una sola ruta activa).
        PipeTransit.tick(server, pos, pipe, time);
        PipeTransit.naturalPulse(server, pos, pipe, time);
    }

    /**
     * Avanza la oxidación del Cobre: una etapa cada
     * {@link CopperOxidation#TICKS_PER_STAGE} ticks de juego cargados, salvo que
     * la tubería esté encerada o ya oxidada. El cambio de etapa actualiza el
     * blockstate (modelos y texturas de la etapa) y lo sincroniza al cliente.
     */
    private void tickOxidation(ServerLevel server, BlockPos pos) {
        BlockState state = getBlockState();
        if (!(state.getBlock() instanceof PipeBlock pipe)) {
            return;
        }
        if (!state.hasProperty(PipeBlock.WAXED)) {
            return;
        }
        if (state.getValue(PipeBlock.WAXED)) {
            return;
        }
        if (pipe.tier() == PipeTier.COPPER) {
            if (!state.hasProperty(PipeBlock.OXIDATION)) {
                return;
            }
            CopperOxidation stage = state.getValue(PipeBlock.OXIDATION);
            if (stage == CopperOxidation.OXIDIZED) {
                return;
            }
            oxidationTicks++;
            if (oxidationTicks % 200 == 0) {
                super.setChanged();
            }
            if (oxidationTicks >= CopperOxidation.TICKS_PER_STAGE) {
                oxidationTicks = 0;
                server.setBlock(pos, state.setValue(PipeBlock.OXIDATION, stage.next()), Block.UPDATE_ALL);
                LineNetwork.invalidate(server);
                super.setChanged();
            }
        } else if (pipe.tier() == PipeTier.IRON) {
            if (!state.hasProperty(PipeBlock.RUST)) {
                return;
            }
            IronOxidation stage = state.getValue(PipeBlock.RUST);
            if (stage == IronOxidation.CORRODED) {
                return;
            }
            oxidationTicks++;
            if (oxidationTicks % 200 == 0) {
                super.setChanged();
            }
            if (oxidationTicks >= LinePipesConfig.ironOxidationTicksPerStage()) {
                oxidationTicks = 0;
                server.setBlock(pos, state.setValue(PipeBlock.RUST, stage.next()), Block.UPDATE_ALL);
                LineNetwork.invalidate(server);
                super.setChanged();
            }
        }
    }

    /** Fija los ticks de oxidacion (comando de prueba /linepipes oxidation). */
    public void setOxidationTicks(int ticks) {
        oxidationTicks = Math.max(0, ticks);
        super.setChanged();
    }

    /** Acumula desgaste del Oro por items que realmente pasan por esta tuberia. */
    public void recordGoldItemWear(int items) {
        if (items <= 0) {
            return;
        }
        BlockState state = getBlockState();
        if (!(state.getBlock() instanceof PipeBlock block) || block.tier() != PipeTier.GOLD
            || !state.hasProperty(PipeBlock.GOLD_WEAR)) {
            return;
        }
        GoldWear wear = state.getValue(PipeBlock.GOLD_WEAR);
        if (wear == GoldWear.WORN) {
            return;
        }
        long threshold = Math.max(1L, LinePipesConfig.goldItemsPerStage())
            * block.thickness().multiplier();
        goldWearCount += items;
        boolean changed = false;
        while (goldWearCount >= threshold && wear != GoldWear.WORN) {
            goldWearCount -= threshold;
            wear = wear.next();
            changed = true;
        }
        if (wear == GoldWear.WORN) {
            goldWearCount = threshold;
        }
        if (changed && level instanceof ServerLevel server) {
            server.setBlock(worldPosition, state.setValue(PipeBlock.GOLD_WEAR, wear), Block.UPDATE_ALL);
            LineNetwork.invalidate(server);
        }
        super.setChanged();
    }

    public long goldWearCount() {
        return goldWearCount;
    }

    public long goldWearThreshold() {
        BlockState state = getBlockState();
        if (state.getBlock() instanceof PipeBlock block && block.tier() == PipeTier.GOLD) {
            return Math.max(1L, LinePipesConfig.goldItemsPerStage())
                * block.thickness().multiplier();
        }
        return Math.max(1L, LinePipesConfig.goldItemsPerStage());
    }

    public double goldWearProgress() {
        GoldWear wear = getBlockState().hasProperty(PipeBlock.GOLD_WEAR)
            ? getBlockState().getValue(PipeBlock.GOLD_WEAR) : GoldWear.POLISHED;
        if (wear == GoldWear.WORN) {
            return 100.0D;
        }
        long threshold = Math.max(1L, goldWearThreshold());
        return Math.max(0.0D, Math.min(100.0D, 100.0D * goldWearCount / threshold));
    }

    public int oxidationTicks() {
        return oxidationTicks;
    }

    public long lastNaturalDispatchTick() {
        return lastNaturalDispatchTick;
    }

    public void setLastNaturalDispatchTick(long tick) {
        this.lastNaturalDispatchTick = tick;
    }

    public PortMode mode(Direction direction) {
        return modes[direction.ordinal()];
    }

    public void setMode(Direction direction, PortMode mode) {
        modes[direction.ordinal()] = mode;
        refreshVisualState();
    }

    /** Extraction filter of the port on this face (items leaving the inventory). */
    public PortFilter extractFilter(Direction direction) {
        return extractFilters.get(direction);
    }

    /** Insertion filter of the port on this face (items entering the inventory). */
    public PortFilter insertFilter(Direction direction) {
        return insertFilters.get(direction);
    }

    /** True when a connection port item is installed on this face. */
    public boolean hasPort(Direction direction) {
        return ports[direction.ordinal()];
    }

    /** Mascara de 6 bits (Direction.ordinal) con los puertos instalados (H7-F2). */
    public int portMask() {
        int mask = 0;
        for (int i = 0; i < 6; i++) {
            if (ports[i]) {
                mask |= 1 << i;
            }
        }
        return mask;
    }

    /** Tier del acople de items instalado en esta cara (0 = ninguno). */
    public int couplingTier(Direction direction) {
        return couplingTiers[direction.ordinal()];
    }

    public boolean hasCoupling(Direction direction) {
        return couplingTier(direction) > 0;
    }

    public int couplingMask() {
        int mask = 0;
        for (int i = 0; i < 6; i++) {
            if (couplingTiers[i] > 0) {
                mask |= 1 << i;
            }
        }
        return mask;
    }

    /**
     * Instala un acople de items en esta cara. Rechaza si ya hay puerto o
     * acople en la misma cara. La union se valida contra la vecina en
     * {@link CouplingItem}; aqui solo se guarda el tier y se sincroniza.
     */
    public boolean installCoupling(Direction direction, int tier) {
        int index = direction.ordinal();
        if (!PipeCouplings.validTier(false, tier) || ports[index] || couplingTiers[index] > 0) {
            return false;
        }
        couplingTiers[index] = tier;
        disconnected[index] = false;
        refreshVisualState();
        if (level instanceof ServerLevel server) {
            PipeBlock.refreshCouplingAt(server, worldPosition, direction);
        }
        return true;
    }

    public boolean removeCoupling(Direction direction) {
        int index = direction.ordinal();
        if (couplingTiers[index] <= 0) {
            return false;
        }
        couplingTiers[index] = 0;
        refreshVisualState();
        if (level instanceof ServerLevel server) {
            PipeBlock.refreshCouplingAt(server, worldPosition, direction);
        }
        return true;
    }

    /** Quita el acople de esta cara y devuelve el item de su mismo tier. */
    public boolean uninstallCoupling(Level currentLevel, Direction direction, @Nullable Player player) {
        int index = direction.ordinal();
        int tier = couplingTiers[index];
        if (tier <= 0) {
            return false;
        }
        couplingTiers[index] = 0;
        refreshVisualState();
        if (currentLevel instanceof ServerLevel server) {
            PipeBlock.refreshCouplingAt(server, worldPosition, direction);
        }
        ItemStack stack = new ItemStack(LinePipes.itemCouplingFor(tier));
        if (player != null && !currentLevel.isClientSide) {
            boolean stored = player.getInventory().add(stack);
            if (!stored && !stack.isEmpty()) {
                Containers.dropItemStack(currentLevel, worldPosition.getX() + 0.5,
                    worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack);
            }
        } else {
            Containers.dropItemStack(currentLevel, worldPosition.getX() + 0.5,
                worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack);
        }
        return true;
    }


    /**
     * Conexion local de una cara (R2) calculada bajo demanda y cacheada por
     * version de topologia. Solo lectura; no altera el transporte.
     */
    public FaceLink faceLink(Direction direction) {
        ensureFaceLinks();
        return faceLinks[direction.ordinal()];
    }

    /** Mascara de 6 bits con las caras que tienen cualquier enlace local. */
    public int faceLinkMask() {
        ensureFaceLinks();
        int mask = 0;
        for (int i = 0; i < 6; i++) {
            if (faceLinks[i] != FaceLink.NONE) {
                mask |= 1 << i;
            }
        }
        return mask;
    }

    public void invalidateFaceLinks() {
        faceLinksEpoch = Long.MIN_VALUE;
    }

    private void ensureFaceLinks() {
        long epoch = LineNetwork.topologyEpoch();
        if (faceLinksEpoch == epoch) {
            return;
        }
        faceLinksEpoch = epoch;
        for (Direction direction : Direction.values()) {
            faceLinks[direction.ordinal()] = computeFaceLink(direction);
        }
    }

    private FaceLink computeFaceLink(Direction direction) {
        if (!(level instanceof ServerLevel server) || !server.isLoaded(worldPosition)) {
            return FaceLink.NONE;
        }
        BlockState state = server.getBlockState(worldPosition);
        if (!(state.getBlock() instanceof PipeBlock)) {
            return FaceLink.NONE;
        }
        if (isDisconnected(direction) || !state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
            return FaceLink.NONE;
        }
        BlockPos neighborPos = worldPosition.relative(direction);
        if (!server.isLoaded(neighborPos)) {
            return FaceLink.NONE;
        }
        BlockState neighborState = server.getBlockState(neighborPos);
        if (neighborState.getBlock() instanceof PipeBlock) {
            return PipeCouplings.itemCoupled(server, worldPosition, direction)
                ? FaceLink.COUPLING : FaceLink.PIPE;
        }
        if (neighborState.getBlock() instanceof AdapterBlock) {
            return FaceLink.PIPE;
        }
        if (hasPort(direction) && server.getBlockEntity(neighborPos) != null) {
            boolean hasHandler = server.getBlockEntity(neighborPos)
                .getCapability(net.minecraftforge.common.capabilities.ForgeCapabilities.ITEM_HANDLER,
                    direction.getOpposite()).isPresent();
            return hasHandler ? FaceLink.PORT : FaceLink.NONE;
        }
        return FaceLink.NONE;
    }

    /** True when this face was manually disconnected with Shift + wrench. */
    public boolean isDisconnected(Direction direction) {
        return disconnected[direction.ordinal()];
    }

    /** Marks or clears the manual disconnection flag of one face. */
    public void setDisconnected(Direction direction, boolean value) {
        int index = direction.ordinal();
        if (disconnected[index] != value) {
            disconnected[index] = value;
            setChanged();
        }
    }

    /** Tier of the port installed on this face; COPPER when none is installed. */
    public PipeTier portTier(Direction direction) {
        PipeTier tier = portTiers[direction.ordinal()];
        return tier == null ? PipeTier.COPPER : tier;
    }

    /**
     * Installs one port of the given tier on a face. A face that already has
     * a port is left untouched and this returns false (replacement is
     * rejected so filters and the installed tier are never lost by accident).
     * Installing clears a manual disconnection on that face and recomputes the
     * pipe connections so the arm appears at once next to an inventory.
     */
    public boolean installPort(Direction direction, PipeTier tier) {
        int index = direction.ordinal();
        if (ports[index] || couplingTiers[index] > 0) {
            return false;
        }
        PipeTier installed = tier == null ? PipeTier.COPPER : tier;
        ports[index] = true;
        portTiers[index] = installed;
        disconnected[index] = false;
        int slots = installed.filterSlots();
        extractFilters.get(direction).setActiveSlots(slots);
        insertFilters.get(direction).setActiveSlots(slots);
        if (modes[index] != PortMode.OFF) {
            modes[index] = arrowMode(direction);
        }
        refreshVisualState();
        refreshPortConnections(level);
        return true;
    }

    /** Removes the port flag and resets the face tier/filters to copper defaults. */
    private void removePort(Direction direction) {
        int index = direction.ordinal();
        if (!ports[index]) {
            return;
        }
        ports[index] = false;
        portTiers[index] = PipeTier.COPPER;
        extractFilters.get(direction).setActiveSlots(PipeTier.COPPER.filterSlots());
        insertFilters.get(direction).setActiveSlots(PipeTier.COPPER.filterSlots());
        refreshVisualState();
    }

    /**
     * Recomputes CONNECTIONS from the current block state and synchronises it
     * to clients. Shared by install and uninstall so both the item and the
     * command keep the arm state in sync with the installed ports.
     */
    private void refreshPortConnections(@Nullable Level currentLevel) {
        if (!(currentLevel instanceof ServerLevel server) || !server.isLoaded(worldPosition)) {
            return;
        }
        BlockState state = server.getBlockState(worldPosition);
        if (!(state.getBlock() instanceof PipeBlock)) {
            return;
        }
        BlockState updated = PipeBlock.computeConnections(server, worldPosition, state);
        if (updated != state) {
            server.setBlock(worldPosition, updated, Block.UPDATE_ALL);
        }
        LineNetwork.invalidate(server);
    }

    /** Installs or removes the connection port of one face (legacy API, copper). */
    public void setPort(Direction direction, boolean installed) {
        if (installed) {
            if (!ports[direction.ordinal()]) {
                installPort(direction, PipeTier.COPPER);
            }
            return;
        }
        removePort(direction);
        refreshPortConnections(level);
    }

    /** Arrow painted on the arm of this face. */
    public FlowArrow arrow(Direction direction) {
        BlockState state = getBlockState();
        if (state.getBlock() instanceof PipeBlock) {
            return state.getValue(PipeBlock.ARROWS.get(direction));
        }
        return FlowArrow.OUT;
    }

    /** Mode the arm arrow means while the port is active: in extracts, out inserts. */
    public PortMode arrowMode(Direction direction) {
        return arrow(direction) == FlowArrow.IN ? PortMode.PULL : PortMode.PUSH;
    }

    /** True when the arrow points into the junction: extraction mode. */
    public boolean extracting(Direction direction) {
        return arrow(direction) == FlowArrow.IN;
    }

    /** True while the face port is paused (mode off), whatever the arrow says. */
    public boolean isPaused(Direction direction) {
        return modes[direction.ordinal()] == PortMode.OFF;
    }

    /**
     * Activates or pauses the face. An active port takes its direction from
     * the arrow of the arm (in = extract, out = insert).
     */
    public void setPortActive(Direction direction, boolean active) {
        modes[direction.ordinal()] = active ? arrowMode(direction) : PortMode.OFF;
        refreshVisualState();
    }

    /**
     * Called after the arm arrow changes: an active port switches between
     * extraction and insertion, visuals are recomputed and sent to clients.
     */
    public void onArrowChanged(Direction direction) {
        if (ports[direction.ordinal()] && modes[direction.ordinal()] != PortMode.OFF) {
            modes[direction.ordinal()] = arrowMode(direction);
        }
        refreshVisualState();
    }

    /** Visual state of a face, synced from the server for rendering. */
    public PortVisual portVisual(Direction direction) {
        PortVisual visual = visuals[direction.ordinal()];
        return visual == null ? PortVisual.NONE : visual;
    }

    /**
     * Recomputes the visual state of every face (installed port + effective
     * mode, including port markers) and sends the block entity to clients.
     * Called on every port or mode change.
     */
    public void refreshVisualState() {
        Level currentLevel = level;
        boolean serverSide = currentLevel instanceof ServerLevel;
        if (currentLevel == null) {
            for (int i = 0; i < 6; i++) {
                visuals[i] = PortVisual.of(ports[i], modes[i]);
            }
            setChanged();
            return;
        }
        for (Direction direction : Direction.values()) {
            int index = direction.ordinal();
            PortMode mode = serverSide
                ? effectiveMode((ServerLevel) currentLevel, direction)
                : modes[index];
            visuals[index] = PortVisual.of(ports[index], mode);
        }
        setChanged();
        if (serverSide) {
            BlockState state = getBlockState();
            currentLevel.sendBlockUpdated(worldPosition, state, state, 3);
        }
    }

    @Override
    public void setLevel(Level currentLevel) {
        super.setLevel(currentLevel);
        if (currentLevel instanceof ServerLevel server) {
            visualDirty = true;
            if (getBlockState().getBlock() instanceof WirelessPipeBlock) {
                WirelessLinks.registerEndpoint(server, worldPosition);
            }
        }
    }

    @Override
    public void setRemoved() {
        if (level instanceof ServerLevel server) {
            WirelessLinks.unregisterEndpoint(server, worldPosition);
        }
        super.setRemoved();
    }

    @Override
    public CompoundTag getUpdateTag() {
        return saveWithoutMetadata();
    }

    @Nullable
    @Override
    public Packet<ClientGamePacketListener> getUpdatePacket() {
        return ClientboundBlockEntityDataPacket.create(this);
    }

    /**
     * Mode that really applies: paused (off) wins, then the port marker, then
     * the arm arrow decides between extraction (in) and insertion (out).
     */
    public PortMode effectiveMode(ServerLevel level, Direction direction) {
        PortMode mode = mode(direction);
        if (mode == PortMode.OFF) {
            return PortMode.OFF;
        }
        PortRole mark = PortMarks.get(level).roleAt(worldPosition.relative(direction));
        return mark == null ? arrowMode(direction) : mark.asMode();
    }

    /**
     * Marks this pipe as broken by a creative player, so removing it does not
     * throw its ports or filter items on the ground. Transient on purpose: it
     * is never saved in NBT.
     */
    public void suppressDrops() {
        this.suppressDrops = true;
    }

    public boolean dropsSuppressed() {
        return suppressDrops;
    }

    public void markPlayerBroken() {
        this.playerBroken = true;
    }

    public boolean playerBroken() {
        return playerBroken;
    }

    /**
     * Uninstalls the port of one face like the crouching empty-hand click:
     * removes it, drops its filter items and gives back the port item.
     * Shared by the in-game click and /linepipes port ... remove.
     */
    public void uninstallPort(Level level, Direction direction) {
        uninstallPort(level, direction, null);
    }

    /**
     * Uninstalls the port of one face. When a player is given, the port item
     * goes first into that player's inventory and only falls on the floor if
     * the inventory is full; without a player it falls next to the pipe as
     * before (commands and other non-player removals).
     */
    public void uninstallPort(Level level, Direction direction, @Nullable Player player) {
        if (!hasPort(direction)) {
            return;
        }
        PipeTier tier = portTier(direction);
        removePort(direction);
        refreshPortConnections(level);
        dropFaceFilters(level, worldPosition, direction);
        ItemStack portStack = new ItemStack(LinePipes.portItemFor(tier));
        if (player != null && !level.isClientSide) {
            boolean stored = player.getInventory().add(portStack);
            if (!stored && !portStack.isEmpty()) {
                Containers.dropItemStack(level, worldPosition.getX() + 0.5,
                    worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, portStack);
            }
            return;
        }
        Containers.dropItemStack(level, worldPosition.getX() + 0.5, worldPosition.getY() + 0.5,
            worldPosition.getZ() + 0.5, portStack);
    }

    /** Limpia los filtros de todos los puertos: son referencias, no se tiran items. */
    public void dropFilters(Level level, BlockPos pos) {
        for (Direction direction : Direction.values()) {
            dropFaceFilters(level, pos, direction);
        }
    }

    /** Limpia los filtros de una cara sin tirar ni devolver items de referencia. */
    public void dropFaceFilters(Level level, BlockPos pos, Direction direction) {
        extractFilters.get(direction).clearContent();
        insertFilters.get(direction).clearContent();
    }

    /** Limpia un filtro (extraer o insertar) de una cara sin tirar items. */
    public void dropPortFilter(Level level, BlockPos pos, Direction direction, boolean extract) {
        (extract ? extractFilters.get(direction) : insertFilters.get(direction)).clearContent();
    }

    public int priority(Direction direction) {
        return priorities[direction.ordinal()];
    }

    public void setPriority(Direction direction, int priority) {
        priorities[direction.ordinal()] = priority;
        setChanged();
    }

    /** Prioridad del puerto de extraccion de esta cara (0..99). */
    public int extractionPriority(Direction direction) {
        return extractPriorities[direction.ordinal()];
    }

    public void setExtractionPriority(Direction direction, int priority) {
        extractPriorities[direction.ordinal()] = Math.max(0, Math.min(99, priority));
        setChanged();
    }

    public int order(Direction direction) {
        return orders[direction.ordinal()];
    }

    public void setOrder(Direction direction, int order) {
        orders[direction.ordinal()] = order;
        setChanged();
    }

    public List<PortRule> rules(Direction direction) {
        return rules.computeIfAbsent(direction, key -> new ArrayList<>());
    }

    public void addRule(Direction direction, PortRule rule) {
        rules(direction).add(rule);
        setChanged();
    }

    public void clearRules(Direction direction) {
        rules(direction).clear();
        setChanged();
    }

    public boolean allows(Direction direction, ItemStack stack) {
        List<PortRule> face = rules(direction);
        if (face.isEmpty()) {
            return true;
        }
        boolean hasAllow = false;
        boolean allowed = false;
        for (PortRule rule : face) {
            if (rule.isDeny()) {
                if (rule.matches(stack)) {
                    return false;
                }
            } else {
                hasAllow = true;
                allowed |= rule.matches(stack);
            }
        }
        return hasAllow ? allowed : true;
    }

    public int cursor() {
        return cursor;
    }

    public void setCursor(int cursor) {
        this.cursor = Math.max(0, cursor);
    }

    /**
     * Any change of the pipe configuration (ports, modes, filters, rules,
     * priorities, visual state) invalidates the cached network topology so
     * the next cycle already works with the new state.
     */
    @Override
    public void setChanged() {
        super.setChanged();
        if (level instanceof ServerLevel server) {
            LineNetwork.invalidate(server);
            long now = server.getGameTime();
            double interval = naturalPulseInterval();
            double due = now + interval + 2.0D;
            for (int i = 0; i < 6; i++) {
                nextPulseAt[i] = due;
            }
        }
    }

    private double naturalPulseInterval() {
        BlockState state = getBlockState();
        if (state.getBlock() instanceof PipeBlock pipe) {
            if (pipe.tier() == PipeTier.GOLD) {
                GoldWear wear = state.hasProperty(PipeBlock.GOLD_WEAR)
                    ? state.getValue(PipeBlock.GOLD_WEAR) : GoldWear.POLISHED;
                return wear.cycleTicks();
            }
            if (pipe.tier() == PipeTier.COPPER && state.hasProperty(PipeBlock.OXIDATION)) {
                return state.getValue(PipeBlock.OXIDATION).cycleTicks();
            }
            if (pipe.tier() == PipeTier.IRON && state.hasProperty(PipeBlock.RUST)) {
                return state.getValue(PipeBlock.RUST).cycleTicks();
            }
        }
        return LinePipes.TRANSFER_INTERVAL;
    }

    /** Tick del proximo pulso natural de extraccion de esta cara. */
    public double nextPulseAt(Direction direction) {
        return nextPulseAt[direction.ordinal()];
    }

    public void setNextPulseAt(Direction direction, double tick) {
        nextPulseAt[direction.ordinal()] = Math.max(0.0D, tick);
    }

    /** Evita que un pulso natural inmediato duplique un pulso manual (force). */
    public void markNaturalPulsesFrom(long now, double interval) {
        double next = now + Math.max(1.0D, interval);
        for (int i = 0; i < 6; i++) {
            nextPulseAt[i] = next;
        }
    }

    /** Guarda y sincroniza con los clientes el estado de las cargas en transito. */
    public void syncTransit() {
        super.setChanged();
        if (level instanceof ServerLevel server && server.isLoaded(worldPosition)) {
            BlockState state = getBlockState();
            server.sendBlockUpdated(worldPosition, state, state, 3);
        }
    }

    /** Turno persistente del reparto Round-Robin de Hierro (índice de la rotación). */
    public int roundRobinTurn() {
        return roundRobinTurn;
    }

    public void setRoundRobinTurn(int value) {
        int normalized = Math.max(0, value);
        if (this.roundRobinTurn != normalized) {
            this.roundRobinTurn = normalized;
            super.setChanged();
        }
    }

    /** Avanza un turno tras entregar un objeto en una red de Hierro. */
    public void advanceRoundRobinTurn() {
        int next = roundRobinTurn == Integer.MAX_VALUE ? 0 : roundRobinTurn + 1;
        setRoundRobinTurn(next);
    }

    /** Grosor del bloque de esta tubería (1x si no se puede determinar). */
    public PipeThickness thickness() {
        BlockState state = getBlockState();
        return state.getBlock() instanceof PipeBlock pipe ? pipe.thickness() : PipeThickness.NORMAL;
    }

    /** Capacidad en ítems del buffer interno: 4, 8, 16 o 32 según el grosor. */
    public int bufferCapacity() {
        return thickness().bufferCapacity();
    }

    /** Ocupación actual en ítems: cargas reales en tránsito/retenidas + buffer legado. */
    public int bufferCount() {
        return transitCount();
    }

    /** Copia de los stacks retenidos/en tránsito (para drops, Jade y pruebas). */
    public List<ItemStack> bufferStacks() {
        List<ItemStack> out = new ArrayList<>();
        for (TransitCargo cargo : transit) {
            if (!cargo.stack.isEmpty()) {
                out.add(cargo.stack.copy());
            }
        }
        return out;
    }

    /** Numero total de items en cargas reales de transito (incluye retenidas). */
    public int transitCount() {
        int total = 0;
        for (TransitCargo cargo : transit) {
            total += cargo.stack.getCount();
        }
        return total;
    }

    /** Numero de items en cargas retenidas en el centro (HELD). */
    public int heldCount() {
        int total = 0;
        for (TransitCargo cargo : transit) {
            if (cargo.state == TransitCargo.State.HELD) {
                total += cargo.stack.getCount();
            }
        }
        return total;
    }

    public int transitCargoCount() {
        return transit.size();
    }

    /** Copia profunda de las cargas para diagnostico, pruebas y render. */
    public List<TransitCargo> transitSnapshot() {
        List<TransitCargo> out = new ArrayList<>(transit.size());
        for (TransitCargo cargo : transit) {
            out.add(cargo.copy());
        }
        return out;
    }

    /** Acceso de escritura controlado para el motor de transito (mismo paquete). */
    List<TransitCargo> transitMutable() {
        return transit;
    }

    /** Reemplaza la lista de cargas (usado por el motor de transito y las pruebas). */
    public void setTransit(List<TransitCargo> cargos) {
        transit.clear();
        for (TransitCargo cargo : cargos) {
            transit.add(cargo);
        }
        TransitPromises.bump();
        super.setChanged();
    }

    /** Añade una carga real; no usa buffer. */
    public void addTransit(TransitCargo cargo) {
        transit.add(cargo);
        TransitPromises.bump();
        super.setChanged();
    }

    /**
     * Inserta en el buffer legado respetando capacidad y maxStackSize.
     * Devuelve la cantidad insertada; marca guardado sin invalidar la red.
     */
    public int insertBuffer(ItemStack stack, boolean simulate) {
        int inserted = buffer.insert(stack, bufferCapacity(), simulate);
        if (inserted > 0 && !simulate) {
            super.setChanged();
        }
        return inserted;
    }

    /** Extrae hasta {@code max} ítems del buffer legado (empezando por el primer stack). */
    public ItemStack extractBuffer(int max, boolean simulate) {
        ItemStack extracted = buffer.extractFirst(max, simulate);
        if (!extracted.isEmpty() && !simulate) {
            super.setChanged();
        }
        return extracted;
    }

    /** Migra el buffer legado a cargas retenidas en el centro (una sola vez, R11/paso 6). */
    private void migrateLegacyBuffer() {
        if (buffer.isEmpty()) {
            return;
        }
        for (ItemStack legacy : buffer.snapshot()) {
            ItemStack rest = legacy.copy();
            int limit = Math.max(1, rest.getMaxStackSize());
            while (!rest.isEmpty()) {
                int take = Math.min(limit, rest.getCount());
                ItemStack piece = rest.split(take);
                transit.add(TransitCargo.held(piece));
            }
        }
        buffer.clear();
    }

    /** Vacía cargas reales (transito y retenidas) y el buffer legado soltando todo una vez. */
    public void dropBuffer(Level level, BlockPos pos) {
        if (transit.isEmpty() && buffer.isEmpty()) {
            return;
        }
        for (TransitCargo cargo : transit) {
            if (!cargo.stack.isEmpty()) {
                Containers.dropItemStack(level, pos.getX() + 0.5, pos.getY() + 0.5,
                    pos.getZ() + 0.5, cargo.stack.copy());
            }
        }
        transit.clear();
        buffer.clear();
        TransitPromises.bump();
        super.setChanged();
    }

    /** Suelta solo cargas retenidas/en transito (equivalente al drop de rotura). */
    public void dropTransit(Level level, BlockPos pos) {
        dropBuffer(level, pos);
    }

    public int lastMoved() {
        return lastMoved;
    }

    public void setLastMoved(int moved) {
        this.lastMoved = moved;
    }

    // --- Enlace inalambrico (H5-F1) -----------------------------------------

    public boolean hasWirelessPeer() {
        return wirelessPeer != null;
    }

    @Nullable
    public GlobalPos wirelessPeer() {
        return wirelessPeer;
    }

    @Nullable
    public PipeTier wirelessPeerTier() {
        return wirelessPeerTier;
    }

    @Nullable
    public WirelessRange wirelessPeerRange() {
        return wirelessPeerRange;
    }

    /** Guarda o borra el extremo opuesto del enlace inalambrico y persiste el bloque. */
    public void setWirelessPeer(@Nullable GlobalPos peer, @Nullable PipeTier peerTier,
                                @Nullable WirelessRange peerRange) {
        if (peer == null) {
            wirelessPeer = null;
            wirelessPeerTier = null;
            wirelessPeerRange = null;
        } else {
            wirelessPeer = GlobalPos.of(peer.dimension(), peer.pos().immutable());
            wirelessPeerTier = peerTier;
            wirelessPeerRange = peerRange;
        }
        setChanged();
    }

    public boolean isWireless() {
        return getBlockState().getBlock() instanceof WirelessPipeBlock;
    }

    @Nullable
    public UUID wirelessOwner() {
        return wirelessOwner;
    }

    public void setWirelessOwner(@Nullable UUID owner) {
        wirelessOwner = owner;
        setChanged();
    }

    public String wirelessChannel() {
        return wirelessChannel == null || wirelessChannel.isEmpty() ? "white" : wirelessChannel;
    }

    public DyeColor wirelessChannelColor() {
        DyeColor color = DyeColor.byName(wirelessChannel(), DyeColor.WHITE);
        return color == null ? DyeColor.WHITE : color;
    }

    public boolean wirelessPublic() {
        return wirelessPublic;
    }

    public void setWirelessChannel(DyeColor color) {
        wirelessChannel = (color == null ? DyeColor.WHITE : color).getName();
        setChanged();
        syncWirelessConfig();
    }

    public void setWirelessPublic(boolean value) {
        wirelessPublic = value;
        setChanged();
        syncWirelessConfig();
    }

    /** Persiste y sincroniza la configuracion de frecuencia con clientes y red. */
    public void syncWirelessConfig() {
        if (level instanceof ServerLevel server) {
            BlockState state = getBlockState();
            server.sendBlockUpdated(worldPosition, state, state, Block.UPDATE_ALL);
            LineNetwork.invalidate(server);
        }
    }

    private boolean bufferMatchesTransit() {
        List<ItemStack> legacy = buffer.snapshot();
        int legacyTotal = 0;
        for (ItemStack s : legacy) {
            legacyTotal += s.getCount();
        }
        if (legacyTotal != transitCount()) {
            return false;
        }
        // Comparar por tipo/cantidad agregada para tolerar distinta division en stacks.
        java.util.Map<String, Integer> a = new java.util.HashMap<>();
        java.util.Map<String, Integer> b = new java.util.HashMap<>();
        for (ItemStack s : legacy) {
            a.merge(s.getItem() + "|" + s.getDamageValue() + "|" + s.getTag(), s.getCount(), Integer::sum);
        }
        for (TransitCargo c : transit) {
            ItemStack s = c.stack;
            b.merge(s.getItem() + "|" + s.getDamageValue() + "|" + s.getTag(), s.getCount(), Integer::sum);
        }
        return a.equals(b);
    }

    /** Refleja las cargas reales en el Buffer legado solo para lectura de NBT antiguo. */
    private void syncLegacyBufferMirror() {
        buffer.clear();
        for (TransitCargo cargo : transit) {
            if (!cargo.stack.isEmpty()) {
                buffer.insert(cargo.stack.copy(), Integer.MAX_VALUE, false);
            }
        }
    }

    @Override
    protected void saveAdditional(CompoundTag tag) {
        super.saveAdditional(tag);
        if (wirelessOwner != null) {
            tag.putString("WirelessOwner", wirelessOwner.toString());
        }
        tag.putString("WirelessChannel", wirelessChannel());
        tag.putBoolean("WirelessPublic", wirelessPublic);
        byte[] modeBytes = new byte[6];
        int[] prio = new int[6];
        int[] extractPrio = new int[6];
        int[] order = new int[6];
        for (int i = 0; i < 6; i++) {
            modeBytes[i] = (byte) modes[i].ordinal();
            prio[i] = priorities[i];
            extractPrio[i] = extractPriorities[i];
            order[i] = orders[i];
        }
        tag.putByteArray("Modes", modeBytes);
        tag.putIntArray("Priorities", prio);
        tag.putIntArray("ExtractPriorities", extractPrio);
        tag.putIntArray("Orders", order);

        ListTag list = new ListTag();
        for (Direction direction : Direction.values()) {
            for (PortRule rule : rules(direction)) {
                CompoundTag entry = new CompoundTag();
                entry.putString("Face", direction.getName());
                entry.putString("Kind", rule.kind().name());
                entry.putString("Pattern", rule.pattern());
                entry.putBoolean("Deny", rule.isDeny());
                list.add(entry);
            }
        }
        tag.put("Rules", list);
        tag.putInt("TransitVersion", TRANSIT_NBT_VERSION);
        ListTag transitList = new ListTag();
        for (TransitCargo cargo : transit) {
            if (!cargo.stack.isEmpty()) {
                transitList.add(cargo.save());
            }
        }
        tag.put("Transit", transitList);
        syncLegacyBufferMirror();
        tag.put("Buffer", buffer.save());
        if (wirelessPeer != null) {
            CompoundTag peerTag = new CompoundTag();
            peerTag.putString("Dimension", wirelessPeer.dimension().location().toString());
            peerTag.putLong("Pos", wirelessPeer.pos().asLong());
            if (wirelessPeerTier != null) {
                peerTag.putString("Tier", wirelessPeerTier.id());
            }
            if (wirelessPeerRange != null) {
                peerTag.putString("Range", wirelessPeerRange.id());
            }
            tag.put("WirelessPeer", peerTag);
        }
        tag.putInt("Cursor", cursor);
        tag.putInt("RoundRobinTurn", roundRobinTurn);
        tag.putInt("OxidationTicks", oxidationTicks);
        if (getBlockState().getBlock() instanceof PipeBlock goldBlock
            && goldBlock.tier() == PipeTier.GOLD) {
            tag.putLong("GoldWear", goldWearCount);
        }

        byte[] portBytes = new byte[6];
        for (int i = 0; i < 6; i++) {
            portBytes[i] = (byte) (ports[i] ? 1 : 0);
        }
        tag.putByteArray("Ports", portBytes);

        byte[] disconnectedBytes = new byte[6];
        for (int i = 0; i < 6; i++) {
            disconnectedBytes[i] = (byte) (disconnected[i] ? 1 : 0);
        }
        tag.putByteArray("Disconnected", disconnectedBytes);

        byte[] couplingBytes = new byte[6];
        for (int i = 0; i < 6; i++) {
            couplingBytes[i] = (byte) couplingTiers[i];
        }
        tag.putByteArray("Couplings", couplingBytes);

        byte[] portTierBytes = new byte[6];
        for (Direction direction : Direction.values()) {
            portTierBytes[direction.ordinal()] = (byte) portTier(direction).ordinal();
        }
        tag.putByteArray("PortTiers", portTierBytes);

        byte[] visualBytes = new byte[6];
        for (int i = 0; i < 6; i++) {
            PortVisual visual = visuals[i] == null ? PortVisual.NONE : visuals[i];
            visualBytes[i] = (byte) visual.ordinal();
        }
        tag.putByteArray("Visuals", visualBytes);

        CompoundTag filters = new CompoundTag();
        for (Direction direction : Direction.values()) {
            CompoundTag faceTag = new CompoundTag();
            faceTag.put("Extract", extractFilters.get(direction).save());
            faceTag.put("Insert", insertFilters.get(direction).save());
            filters.put(direction.getName(), faceTag);
        }
        tag.put("PortFilters", filters);

        CompoundTag gateTag = new CompoundTag();
        CompoundTag requesterTag = new CompoundTag();
        for (Direction direction : Direction.values()) {
            GateState gate = gates[direction.ordinal()];
            if (gate != null) {
                gateTag.put(direction.getName(), gate.save());
            }
            RequesterConfig requester = requesters[direction.ordinal()];
            if (requester != null && requester.enabled()) {
                requesterTag.put(direction.getName(), requester.save());
            }
        }
        tag.put("Gates", gateTag);
        tag.put("Requesters", requesterTag);
    }

    @Override
    public void load(CompoundTag tag) {
        super.load(tag);
        invalidateFaceLinks();
        if (tag.contains("Modes", Tag.TAG_BYTE_ARRAY)) {
            byte[] modeBytes = tag.getByteArray("Modes");
            for (int i = 0; i < Math.min(6, modeBytes.length); i++) {
                PortMode[] all = PortMode.values();
                int index = modeBytes[i] & 0xFF;
                modes[i] = index < all.length ? all[index] : PortMode.AUTO;
            }
        }
        if (tag.contains("Priorities", Tag.TAG_INT_ARRAY)) {
            int[] prio = tag.getIntArray("Priorities");
            System.arraycopy(prio, 0, priorities, 0, Math.min(6, prio.length));
        }
        // Migracion desde 1.3.1: sin ExtractPriorities las seis caras quedan en 0.
        java.util.Arrays.fill(extractPriorities, 0);
        String extractKey = tag.contains("ExtractPriorities", Tag.TAG_INT_ARRAY)
            ? "ExtractPriorities"
            : tag.contains("ExtractionPriorities", Tag.TAG_INT_ARRAY) ? "ExtractionPriorities" : null;
        if (extractKey != null) {
            int[] prio = tag.getIntArray(extractKey);
            for (int i = 0; i < Math.min(6, prio.length); i++) {
                extractPriorities[i] = Math.max(0, Math.min(99, prio[i]));
            }
        }
        if (tag.contains("Orders", Tag.TAG_INT_ARRAY)) {
            int[] order = tag.getIntArray("Orders");
            System.arraycopy(order, 0, orders, 0, Math.min(6, order.length));
        }
        for (int i = 0; i < 6; i++) {
            ports[i] = false;
            portTiers[i] = PipeTier.COPPER;
            couplingTiers[i] = 0;
        }
        if (tag.contains("Couplings", Tag.TAG_BYTE_ARRAY)) {
            byte[] couplingBytes = tag.getByteArray("Couplings");
            for (int i = 0; i < Math.min(6, couplingBytes.length); i++) {
                int value = couplingBytes[i] & 0xFF;
                couplingTiers[i] = PipeCouplings.validTier(false, value) ? value : 0;
            }
        }
        if (tag.contains("Ports", Tag.TAG_BYTE_ARRAY)) {
            byte[] portBytes = tag.getByteArray("Ports");
            for (int i = 0; i < Math.min(6, portBytes.length); i++) {
                ports[i] = portBytes[i] != 0;
            }
        }
        // Migration from 0.6.0: worlds with Ports[i] == 1 but no PortTiers entry
        // (or an unknown ordinal) load as copper ports.
        if (tag.contains("PortTiers", Tag.TAG_BYTE_ARRAY)) {
            byte[] tierBytes = tag.getByteArray("PortTiers");
            for (int i = 0; i < Math.min(6, tierBytes.length); i++) {
                portTiers[i] = PipeTier.fromOrdinal(tierBytes[i] & 0xFF);
            }
        }
        for (int i = 0; i < 6; i++) {
            disconnected[i] = false;
        }
        if (tag.contains("Disconnected", Tag.TAG_BYTE_ARRAY)) {
            byte[] disconnectedBytes = tag.getByteArray("Disconnected");
            for (int i = 0; i < Math.min(6, disconnectedBytes.length); i++) {
                disconnected[i] = disconnectedBytes[i] != 0;
            }
        }
        for (Direction direction : Direction.values()) {
            int slots = portTier(direction).filterSlots();
            extractFilters.get(direction).setActiveSlots(slots);
            insertFilters.get(direction).setActiveSlots(slots);
        }
        PortVisual[] allVisuals = PortVisual.values();
        for (int i = 0; i < 6; i++) {
            visuals[i] = PortVisual.of(ports[i], modes[i]);
        }
        if (tag.contains("Visuals", Tag.TAG_BYTE_ARRAY)) {
            byte[] visualBytes = tag.getByteArray("Visuals");
            for (int i = 0; i < Math.min(6, visualBytes.length); i++) {
                int index = visualBytes[i] & 0xFF;
                visuals[i] = index < allVisuals.length ? allVisuals[index] : PortVisual.NONE;
            }
        }
        for (List<PortRule> list : rules.values()) {
            list.clear();
        }
        ListTag list = tag.getList("Rules", Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size(); i++) {
            CompoundTag entry = list.getCompound(i);
            Direction face = Direction.byName(entry.getString("Face"));
            if (face == null) {
                continue;
            }
            PortRule.Kind kind;
            try {
                kind = PortRule.Kind.valueOf(entry.getString("Kind"));
            } catch (IllegalArgumentException error) {
                continue;
            }
            rules(face).add(new PortRule(kind, entry.getString("Pattern"), entry.getBoolean("Deny")));
        }
        if (tag.contains("PortFilters", Tag.TAG_COMPOUND)) {
            CompoundTag filters = tag.getCompound("PortFilters");
            for (Direction direction : Direction.values()) {
                if (!filters.contains(direction.getName(), Tag.TAG_COMPOUND)) {
                    continue;
                }
                CompoundTag faceTag = filters.getCompound(direction.getName());
                if (faceTag.contains("Extract", Tag.TAG_COMPOUND)) {
                    extractFilters.get(direction).load(faceTag.getCompound("Extract"));
                }
                if (faceTag.contains("Insert", Tag.TAG_COMPOUND)) {
                    insertFilters.get(direction).load(faceTag.getCompound("Insert"));
                }
            }
        }
        for (Direction direction : Direction.values()) {
            legacyFilterItems.addAll(extractFilters.get(direction).drainLegacyItems());
            legacyFilterItems.addAll(insertFilters.get(direction).drainLegacyItems());
        }
        transit.clear();
        buffer.clear();
        if (tag.contains("TransitVersion", Tag.TAG_INT) && tag.getInt("TransitVersion") >= 1) {
            ListTag transitList = tag.getList("Transit", Tag.TAG_COMPOUND);
            for (int i = 0; i < transitList.size(); i++) {
                TransitCargo cargo = TransitCargo.load(transitList.getCompound(i));
                if (cargo != null) {
                    transit.add(cargo);
                }
            }
            if (tag.contains("Buffer", Tag.TAG_LIST)) {
                buffer.load(tag.getList("Buffer", Tag.TAG_COMPOUND), Integer.MAX_VALUE);
                if (!buffer.isEmpty() && !bufferMatchesTransit()) {
                    // Edicion externa/NBT clasico (p. ej. data merge Buffer):
                    // resembrar cargas retenidas a partir del Buffer indicado.
                    List<ItemStack> stacks = buffer.snapshot();
                    buffer.clear();
                    transit.clear();
                    for (ItemStack legacy : stacks) {
                        ItemStack rest = legacy.copy();
                        int limit = Math.max(1, rest.getMaxStackSize());
                        while (!rest.isEmpty()) {
                            int take = Math.min(limit, rest.getCount());
                            transit.add(TransitCargo.held(rest.split(take)));
                        }
                    }
                } else {
                    buffer.clear();
                }
            }
        } else {
            if (tag.contains("Buffer", Tag.TAG_LIST)) {
                // 1.3.1: sin tope fijo por tramo; los acumulados antiguos se migran completos.
                buffer.load(tag.getList("Buffer", Tag.TAG_COMPOUND), Integer.MAX_VALUE);
            }
            // Migracion unica de mundos anteriores: PipeBuffer -> cargas retenidas.
            migrateLegacyBuffer();
        }
        TransitPromises.bump();
        wirelessOwner = null;
        if (tag.contains("WirelessOwner", Tag.TAG_STRING)) {
            try {
                wirelessOwner = UUID.fromString(tag.getString("WirelessOwner"));
            } catch (IllegalArgumentException ignored) {
                wirelessOwner = null;
            }
        }
        wirelessChannel = tag.contains("WirelessChannel", Tag.TAG_STRING)
            ? tag.getString("WirelessChannel") : "white";
        wirelessPublic = tag.getBoolean("WirelessPublic");
        wirelessPeer = null;
        wirelessPeerTier = null;
        wirelessPeerRange = null;
        if (tag.contains("WirelessPeer", Tag.TAG_COMPOUND)) {
            CompoundTag peerTag = tag.getCompound("WirelessPeer");
            ResourceLocation dimensionId = ResourceLocation.tryParse(peerTag.getString("Dimension"));
            if (dimensionId != null) {
                ResourceKey<Level> dimension = ResourceKey.create(Registries.DIMENSION, dimensionId);
                wirelessPeer = GlobalPos.of(dimension, BlockPos.of(peerTag.getLong("Pos")));
                wirelessPeerTier = PipeTier.byName(peerTag.getString("Tier"));
                wirelessPeerRange = WirelessRange.byId(peerTag.getString("Range"));
            }
        }
        cursor = tag.getInt("Cursor");
        roundRobinTurn = Math.max(0, tag.getInt("RoundRobinTurn"));
        oxidationTicks = Math.max(0, tag.getInt("OxidationTicks"));
        goldWearCount = Math.max(0L, tag.getLong("GoldWear"));
        for (int i = 0; i < 6; i++) {
            gates[i] = null;
        }
        if (tag.contains("Gates", Tag.TAG_COMPOUND)) {
            CompoundTag gateTag = tag.getCompound("Gates");
            for (Direction direction : Direction.values()) {
                if (gateTag.contains(direction.getName(), Tag.TAG_COMPOUND)) {
                    gates[direction.ordinal()] = GateState.load(
                        gateTag.getCompound(direction.getName()));
                }
            }
        }
        for (int i = 0; i < 6; i++) {
            requesters[i] = new RequesterConfig();
        }
        if (tag.contains("Requesters", Tag.TAG_COMPOUND)) {
            CompoundTag requesterTag = tag.getCompound("Requesters");
            for (Direction direction : Direction.values()) {
                if (requesterTag.contains(direction.getName(), Tag.TAG_COMPOUND)) {
                    requesters[direction.ordinal()].load(
                        requesterTag.getCompound(direction.getName()));
                }
            }
        }
    }
}
