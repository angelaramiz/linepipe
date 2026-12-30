package com.connie.linepipes;

import java.util.EnumMap;
import java.util.Map;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientGamePacketListener;
import net.minecraft.network.protocol.game.ClientboundBlockEntityDataPacket;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.Fluid;
import net.minecraft.world.level.material.Fluids;
import net.minecraftforge.fluids.FluidStack;

/**
 * Entidad de bloque de una tuberia de liquidos multi-canal (H6-F1).
 *
 * <p>Cada bloque guarda canales independientes ({@code Channels} en NBT)
 * segun su grosor: 1 canal en 1x (Tier 1), 2 en 2x (Tier 2), 4 en 4x (Tier 3),
 * 6 en 8x (Tier 4) y 9 en 16x (Tier 5). Cada canal contiene como maximo un
 * fluido con su cantidad en mB: nunca se mezclan fluidos en un mismo canal y un
 * fluido concreto ocupa siempre un solo canal mientras quede hueco. La
 * capacidad de cada canal depende del metal y del grosor de la tuberia.
 *
 * <p>NBT de mundos antiguos: se reservan siempre 9 huecos internos. Si una
 * tuberia 1x o 2x carga canales guardados con indice mayor que su numero de
 * canales activos (por ejemplo los 4 canales de H6-F1), esos fluidos se
 * conservan en su hueco como canales dormidos: no se borran, no se mezclan,
 * no los ve la red ni Jade ni los comandos como canales activos, y se vuelven
 * a guardar intactos en {@code Channels}. Si la tuberia pasa a un grosor con
 * mas canales, vuelven a estar activos en su mismo indice.
 *
 * <p>Tambien guarda los puertos instalados por cara (los mismos items de
 * puerto que las tuberias de items), su modo, prioridades/orden, desconexion
 * manual y los filtros de fluido de extraccion e insercion.
 */
public class LiquidPipeBlockEntity extends BlockEntity {
    private final PortMode[] modes = new PortMode[6];
    private final boolean[] ports = new boolean[6];
    private final PipeTier[] portTiers = new PipeTier[6];
    /** Tier (1..4) del acople de liquidos instalado en cada cara (0 = ninguno), H8-F2. */
    private final int[] couplingTiers = new int[6];
    private final boolean[] disconnected = new boolean[6];
    private final int[] priorities = new int[6];
    private final int[] orders = new int[6];
    private final Map<Direction, FluidFilter> extractFilters = new EnumMap<>(Direction.class);
    private final Map<Direction, FluidFilter> insertFilters = new EnumMap<>(Direction.class);
    /** Huecos internos: 9 como maximo; solo los primeros channelCount() estan activos. */
    private final FluidStack[] channels = new FluidStack[PipeTier.MAX_LIQUID_CHANNELS];

    private long lastNaturalDispatchTick = Long.MIN_VALUE;
    private int lastMoved;
    private int oxidationTicks;
    private boolean suppressDrops;
    private boolean playerBroken;

    public LiquidPipeBlockEntity(BlockPos pos, BlockState state) {
        super(LinePipes.LIQUID_PIPE_ENTITY.get(), pos, state);
        for (int i = 0; i < 6; i++) {
            modes[i] = PortMode.AUTO;
            portTiers[i] = PipeTier.COPPER;
            priorities[i] = 0;
            orders[i] = i;
        }
        for (Direction direction : Direction.values()) {
            extractFilters.put(direction,
                new FluidFilter(this::setChanged, PipeTier.COPPER.filterSlots()));
            insertFilters.put(direction,
                new FluidFilter(this::setChanged, PipeTier.COPPER.filterSlots()));
        }
        for (int i = 0; i < channels.length; i++) {
            channels[i] = FluidStack.EMPTY;
        }
    }

    public static void serverTick(Level level, BlockPos pos, BlockState state, LiquidPipeBlockEntity pipe) {
        if (!(level instanceof ServerLevel server)) {
            return;
        }
        pipe.tickOxidation(server, pos);
        long time = level.getGameTime();
        int quantum = PipeTier.GOLD_IMPULSE_TICKS;
        int offset = Math.floorMod(pos.hashCode(), quantum);
        if (time % quantum != offset) {
            return;
        }
        LiquidNetwork.serve(server, pos, pipe);
    }

    /** Avanza la oxidacion del Cobre de liquidos (visual, H8-F9) si no esta encerado. */
    private void tickOxidation(ServerLevel server, BlockPos pos) {
        BlockState state = getBlockState();
        if (!(state.getBlock() instanceof LiquidPipeBlock pipe) || pipe.tier() != PipeTier.COPPER) {
            return;
        }
        if (!state.hasProperty(LiquidPipeBlock.WAXED)
            || !state.hasProperty(LiquidPipeBlock.OXIDATION)) {
            return;
        }
        if (state.getValue(LiquidPipeBlock.WAXED)) {
            return;
        }
        CopperOxidation stage = state.getValue(LiquidPipeBlock.OXIDATION);
        if (stage == CopperOxidation.OXIDIZED) {
            return;
        }
        oxidationTicks++;
        if (oxidationTicks % 200 == 0) {
            super.setChanged();
        }
        if (oxidationTicks >= CopperOxidation.TICKS_PER_STAGE) {
            oxidationTicks = 0;
            server.setBlock(pos, state.setValue(LiquidPipeBlock.OXIDATION, stage.next()),
                Block.UPDATE_ALL);
            super.setChanged();
        }
    }

    public int oxidationTicks() {
        return oxidationTicks;
    }

    // --- Identidad ----------------------------------------------------------

    public PipeTier tier() {
        BlockState state = getBlockState();
        return state.getBlock() instanceof LiquidPipeBlock pipe ? pipe.tier() : PipeTier.COPPER;
    }

    public PipeThickness thickness() {
        BlockState state = getBlockState();
        return state.getBlock() instanceof LiquidPipeBlock pipe
            ? pipe.thickness() : PipeThickness.NORMAL;
    }

    /** Capacidad en mB de cada canal activo (metal x grosor). */
    public int channelCapacity() {
        return tier().fluidBufferAtThickness(thickness().multiplier());
    }

    /** Numero de canales activos del grosor actual: 1, 2, 4, 6 o 9. */
    public int channelCount() {
        return Math.min(thickness().liquidChannels(), channels.length);
    }

    /** Canales con fluido que quedan fuera del grosor actual (NBT antiguo). */
    public int dormantChannelCount() {
        int count = 0;
        for (int i = channelCount(); i < channels.length; i++) {
            FluidStack channel = channels[i];
            if (channel != null && !channel.isEmpty()) {
                count++;
            }
        }
        return count;
    }

    public int totalFluidMb() {
        int total = 0;
        for (int i = 0; i < channelCount(); i++) {
            FluidStack channel = channels[i];
            if (channel != null && !channel.isEmpty()) {
                total += channel.getAmount();
            }
        }
        return total;
    }

    public boolean hasFluids() {
        return totalFluidMb() > 0;
    }

    /** Copia del contenido de un canal activo (indice 0..channelCount()-1), o vacio. */
    public FluidStack channel(int index) {
        if (index < 0 || index >= channelCount() || channels[index] == null) {
            return FluidStack.EMPTY;
        }
        return channels[index].copy();
    }

    /** Copia de los canales activos del grosor, en orden estable de indice. */
    public FluidStack[] channelSnapshot() {
        int count = channelCount();
        FluidStack[] copy = new FluidStack[count];
        for (int i = 0; i < count; i++) {
            copy[i] = channels[i] == null ? FluidStack.EMPTY : channels[i].copy();
        }
        return copy;
    }

    public boolean containsFluid(FluidStack fluid) {
        if (fluid == null || fluid.isEmpty()) {
            return false;
        }
        for (int i = 0; i < channelCount(); i++) {
            FluidStack channel = channels[i];
            if (channel != null && !channel.isEmpty() && channel.isFluidEqual(fluid)) {
                return true;
            }
        }
        return false;
    }

    /** Hueco libre para este fluido: su canal propio o, si no lo tiene, un canal vacio. */
    public int roomForFluid(FluidStack fluid) {
        return roomForFluid(fluid, channelCount());
    }

    /** Hueco libre limitado a los primeros maxChannels canales (acople H8-F2). */
    public int roomForFluid(FluidStack fluid, int maxChannels) {
        if (fluid == null || fluid.isEmpty()) {
            return 0;
        }
        int capacity = channelCapacity();
        boolean emptySeen = false;
        int count = Math.min(channelCount(), Math.max(1, maxChannels));
        for (int i = 0; i < count; i++) {
            FluidStack channel = channels[i];
            if (channel == null || channel.isEmpty()) {
                emptySeen = true;
            } else if (channel.isFluidEqual(fluid)) {
                return Math.max(0, capacity - channel.getAmount());
            }
        }
        return emptySeen ? capacity : 0;
    }

    /**
     * Inserta fluido en un canal activo: primero en el canal que ya tiene ese
     * mismo fluido, si no en el primer canal activo vacio. Nunca mezcla fluidos
     * distintos en un canal ni reparte un mismo fluido en dos canales ni toca
     * canales dormidos. Devuelve los mB aceptados.
     */
    public int insertFluid(FluidStack input, boolean simulate) {
        return insertFluid(input, simulate, channelCount());
    }

    /** Inserta fluido usando solo los primeros maxChannels canales (H8-F2). */
    public int insertFluid(FluidStack input, boolean simulate, int maxChannels) {
        if (input == null || input.isEmpty() || input.getAmount() <= 0) {
            return 0;
        }
        int capacity = channelCapacity();
        int active = Math.min(channelCount(), Math.max(1, maxChannels));
        int existing = -1;
        int empty = -1;
        for (int i = 0; i < active; i++) {
            FluidStack channel = channels[i];
            if (channel == null || channel.isEmpty()) {
                if (empty < 0) {
                    empty = i;
                }
            } else if (channel.isFluidEqual(input)) {
                existing = i;
                break;
            }
        }
        int slot = existing >= 0 ? existing : empty;
        if (slot < 0) {
            return 0;
        }
        int current = existing >= 0 ? channels[slot].getAmount() : 0;
        int accepted = Math.min(Math.max(0, capacity - current), input.getAmount());
        if (accepted <= 0) {
            return 0;
        }
        if (!simulate) {
            if (existing >= 0) {
                channels[slot].grow(accepted);
            } else {
                channels[slot] = new FluidStack(input, accepted);
            }
            super.setChanged();
        }
        return accepted;
    }

    /** Extrae hasta {@code maxAmount} mB del canal activo indicado. */
    public FluidStack extractFluid(int index, int maxAmount, boolean simulate) {
        if (index < 0 || index >= channelCount() || maxAmount <= 0) {
            return FluidStack.EMPTY;
        }
        FluidStack channel = channels[index];
        if (channel == null || channel.isEmpty()) {
            return FluidStack.EMPTY;
        }
        int taken = Math.min(maxAmount, channel.getAmount());
        if (taken <= 0) {
            return FluidStack.EMPTY;
        }
        FluidStack result = new FluidStack(channel, taken);
        if (!simulate) {
            channel.shrink(taken);
            if (channel.getAmount() <= 0) {
                channels[index] = FluidStack.EMPTY;
            }
            super.setChanged();
        }
        return result;
    }

    // --- Puertos (mismos items que las tuberias de items) -------------------

    public PortMode mode(Direction direction) {
        return modes[direction.ordinal()];
    }

    public void setMode(Direction direction, PortMode mode) {
        modes[direction.ordinal()] = mode == null ? PortMode.AUTO : mode;
        setChanged();
    }

    public boolean hasPort(Direction direction) {
        return ports[direction.ordinal()];
    }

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

    /** Instala un acople de liquidos en esta cara (rechaza puerto/acople previo). */
    public boolean installCoupling(Direction direction, int tier) {
        int index = direction.ordinal();
        if (!PipeCouplings.validTier(true, tier) || ports[index] || couplingTiers[index] > 0) {
            return false;
        }
        couplingTiers[index] = tier;
        disconnected[index] = false;
        refreshVisualState();
        if (level instanceof ServerLevel server) {
            LiquidPipeBlock.refreshCouplingAt(server, worldPosition, direction);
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
            LiquidPipeBlock.refreshCouplingAt(server, worldPosition, direction);
        }
        return true;
    }

    /** Quita el acople de esta cara y devuelve el item de su mismo tier. */
    public boolean uninstallCoupling(Level currentLevel, Direction direction,
                                     @Nullable net.minecraft.world.entity.player.Player player) {
        int index = direction.ordinal();
        int tier = couplingTiers[index];
        if (tier <= 0) {
            return false;
        }
        couplingTiers[index] = 0;
        refreshVisualState();
        if (currentLevel instanceof ServerLevel server) {
            LiquidPipeBlock.refreshCouplingAt(server, worldPosition, direction);
        }
        net.minecraft.world.item.ItemStack stack =
            new net.minecraft.world.item.ItemStack(LinePipes.liquidCouplingFor(tier));
        if (player != null && !currentLevel.isClientSide) {
            boolean stored = player.getInventory().add(stack);
            if (!stored && !stack.isEmpty()) {
                net.minecraft.world.Containers.dropItemStack(currentLevel, worldPosition.getX() + 0.5,
                    worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack);
            }
        } else {
            net.minecraft.world.Containers.dropItemStack(currentLevel, worldPosition.getX() + 0.5,
                worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack);
        }
        return true;
    }

    /** Hueco de canal para un fluido dentro de los primeros maxChannels canales. */
    public int channelSlotForFluid(FluidStack fluid, int maxChannels) {
        if (fluid == null || fluid.isEmpty()) {
            return -1;
        }
        int limit = Math.min(channelCount(), Math.max(1, maxChannels));
        int empty = -1;
        for (int i = 0; i < limit; i++) {
            FluidStack channel = channels[i];
            if (channel == null || channel.isEmpty()) {
                if (empty < 0) {
                    empty = i;
                }
            } else if (channel.isFluidEqual(fluid)) {
                return i;
            }
        }
        return empty;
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

    /**
     * Recalcula el estado visual logico (puertos/modos) y sincroniza la block
     * entity al cliente para que la forma de seleccion/colision del puerto se
     * vea al instante (H7-F2).
     */
    public void refreshVisualState() {
        setChanged();
        if (level instanceof ServerLevel server && server.isLoaded(worldPosition)) {
            BlockState state = getBlockState();
            server.sendBlockUpdated(worldPosition, state, state, 3);
        }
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

    public boolean isDisconnected(Direction direction) {
        return disconnected[direction.ordinal()];
    }

    public void setDisconnected(Direction direction, boolean value) {
        int index = direction.ordinal();
        if (disconnected[index] != value) {
            disconnected[index] = value;
            setChanged();
        }
    }

    public PipeTier portTier(Direction direction) {
        PipeTier tier = portTiers[direction.ordinal()];
        return tier == null ? PipeTier.COPPER : tier;
    }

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
        // Una tuberia colocada junto a un tanque nace sin brazo (sin puerto);
        // al instalar el primer puerto en esa cara el brazo nace IN (extraer),
        // igual que la regla de colocacion de las tuberias fisicas.
        if (level instanceof ServerLevel server && server.isLoaded(worldPosition)) {
            BlockState state = server.getBlockState(worldPosition);
            if (state.getBlock() instanceof LiquidPipeBlock) {
                var property = LiquidPipeBlock.ARMS.get(direction);
                if (state.getValue(property) == ArmState.NONE
                    && LiquidPipeBlock.hasFluidHandlerAt(server, worldPosition, direction)) {
                    server.setBlock(worldPosition, state.setValue(property, ArmState.IN), Block.UPDATE_ALL);
                }
            }
        }
        refreshPortConnections(level);
        refreshVisualState();
        return true;
    }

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

    private void refreshPortConnections(@Nullable Level currentLevel) {
        if (!(currentLevel instanceof ServerLevel server) || !server.isLoaded(worldPosition)) {
            return;
        }
        BlockState state = server.getBlockState(worldPosition);
        if (!(state.getBlock() instanceof LiquidPipeBlock)) {
            return;
        }
        BlockState updated = LiquidPipeBlock.computeConnections(server, worldPosition, state);
        if (updated != state) {
            server.setBlock(worldPosition, updated, Block.UPDATE_ALL);
        }
        LiquidNetwork.invalidate(server);
    }

    public void uninstallPort(Level level, Direction direction) {
        uninstallPort(level, direction, null);
    }

    public void uninstallPort(Level level, Direction direction, @Nullable net.minecraft.world.entity.player.Player player) {
        if (!hasPort(direction)) {
            return;
        }
        PipeTier tier = portTier(direction);
        removePort(direction);
        refreshPortConnections(level);
        if (level instanceof ServerLevel server && server.isLoaded(worldPosition)) {
            BlockState state = getBlockState();
            server.sendBlockUpdated(worldPosition, state, state, 3);
        }
        net.minecraft.world.item.ItemStack portStack =
            new net.minecraft.world.item.ItemStack(LinePipes.portItemFor(tier));
        if (player != null && !level.isClientSide) {
            boolean stored = player.getInventory().add(portStack);
            if (!stored && !portStack.isEmpty()) {
                net.minecraft.world.Containers.dropItemStack(level, worldPosition.getX() + 0.5,
                    worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, portStack);
            }
            setChanged();
            return;
        }
        net.minecraft.world.Containers.dropItemStack(level, worldPosition.getX() + 0.5,
            worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, portStack);
        setChanged();
    }

    public FlowArrow arrow(Direction direction) {
        BlockState state = getBlockState();
        if (state.getBlock() instanceof LiquidPipeBlock) {
            return state.getValue(LiquidPipeBlock.ARMS.get(direction)).arrow();
        }
        return FlowArrow.OUT;
    }

    public PortMode arrowMode(Direction direction) {
        return arrow(direction) == FlowArrow.IN ? PortMode.PULL : PortMode.PUSH;
    }

    public boolean extracting(Direction direction) {
        return arrow(direction) == FlowArrow.IN;
    }

    public PortMode effectiveMode(ServerLevel level, Direction direction) {
        PortMode mode = mode(direction);
        if (mode == PortMode.OFF) {
            return PortMode.OFF;
        }
        PortRole mark = PortMarks.get(level).roleAt(worldPosition.relative(direction));
        return mark == null ? arrowMode(direction) : mark.asMode();
    }

    public void onArrowChanged(Direction direction) {
        if (ports[direction.ordinal()] && modes[direction.ordinal()] != PortMode.OFF) {
            modes[direction.ordinal()] = arrowMode(direction);
        }
        setChanged();
    }

    public FluidFilter extractFilter(Direction direction) {
        return extractFilters.get(direction);
    }

    public FluidFilter insertFilter(Direction direction) {
        return insertFilters.get(direction);
    }

    public int priority(Direction direction) {
        return priorities[direction.ordinal()];
    }

    public void setPriority(Direction direction, int priority) {
        priorities[direction.ordinal()] = priority;
        setChanged();
    }

    public int order(Direction direction) {
        return orders[direction.ordinal()];
    }

    public void setOrder(Direction direction, int order) {
        orders[direction.ordinal()] = order;
        setChanged();
    }

    // --- Ciclo y persistencia ------------------------------------------------

    public long lastNaturalDispatchTick() {
        return lastNaturalDispatchTick;
    }

    public void setLastNaturalDispatchTick(long tick) {
        this.lastNaturalDispatchTick = tick;
    }

    public int lastMoved() {
        return lastMoved;
    }

    public void setLastMoved(int moved) {
        this.lastMoved = moved;
    }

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

    @Override
    public void setChanged() {
        super.setChanged();
        if (level instanceof ServerLevel server) {
            LiquidNetwork.invalidate(server);
        }
    }

    @Override
    protected void saveAdditional(CompoundTag tag) {
        super.saveAdditional(tag);
        byte[] modeBytes = new byte[6];
        byte[] portBytes = new byte[6];
        byte[] portTierBytes = new byte[6];
        byte[] disconnectedBytes = new byte[6];
        int[] prio = new int[6];
        int[] order = new int[6];
        for (Direction direction : Direction.values()) {
            int i = direction.ordinal();
            modeBytes[i] = (byte) modes[i].ordinal();
            portBytes[i] = (byte) (ports[i] ? 1 : 0);
            portTierBytes[i] = (byte) portTier(direction).ordinal();
            disconnectedBytes[i] = (byte) (disconnected[i] ? 1 : 0);
            prio[i] = priorities[i];
            order[i] = orders[i];
        }
        byte[] couplingBytes = new byte[6];
        for (int i = 0; i < 6; i++) {
            couplingBytes[i] = (byte) couplingTiers[i];
        }
        tag.putByteArray("Couplings", couplingBytes);
        tag.putByteArray("Modes", modeBytes);
        tag.putByteArray("Ports", portBytes);
        tag.putByteArray("PortTiers", portTierBytes);
        tag.putByteArray("Disconnected", disconnectedBytes);
        tag.putIntArray("Priorities", prio);
        tag.putIntArray("Orders", order);

        CompoundTag filters = new CompoundTag();
        for (Direction direction : Direction.values()) {
            CompoundTag faceTag = new CompoundTag();
            faceTag.put("Extract", extractFilters.get(direction).save());
            faceTag.put("Insert", insertFilters.get(direction).save());
            filters.put(direction.getName(), faceTag);
        }
        tag.put("FluidPortFilters", filters);

        ListTag channelList = new ListTag();
        // Se guardan los 9 huecos: los activos y los dormidos de NBT antiguo.
        for (int i = 0; i < channels.length; i++) {
            FluidStack channel = channels[i];
            if (channel == null || channel.isEmpty()) {
                continue;
            }
            String id = FluidFilter.fluidId(channel);
            if (id.isEmpty()) {
                continue;
            }
            CompoundTag entry = new CompoundTag();
            entry.putInt("Channel", i);
            entry.putString("Fluid", id);
            entry.putInt("Amount", channel.getAmount());
            channelList.add(entry);
        }
        tag.put("Channels", channelList);
        tag.putInt("Cursor", 0);
        tag.putInt("LastMoved", lastMoved);
        tag.putInt("OxidationTicks", oxidationTicks);
    }

    @Override
    public void load(CompoundTag tag) {
        super.load(tag);
        if (tag.contains("Modes", Tag.TAG_BYTE_ARRAY)) {
            byte[] modeBytes = tag.getByteArray("Modes");
            PortMode[] all = PortMode.values();
            for (int i = 0; i < Math.min(6, modeBytes.length); i++) {
                int index = modeBytes[i] & 0xFF;
                modes[i] = index < all.length ? all[index] : PortMode.AUTO;
            }
        }
        for (int i = 0; i < 6; i++) {
            ports[i] = false;
            portTiers[i] = PipeTier.COPPER;
            disconnected[i] = false;
            couplingTiers[i] = 0;
        }
        if (tag.contains("Couplings", Tag.TAG_BYTE_ARRAY)) {
            byte[] couplingBytes = tag.getByteArray("Couplings");
            for (int i = 0; i < Math.min(6, couplingBytes.length); i++) {
                int value = couplingBytes[i] & 0xFF;
                couplingTiers[i] = PipeCouplings.validTier(true, value) ? value : 0;
            }
        }
        if (tag.contains("Ports", Tag.TAG_BYTE_ARRAY)) {
            byte[] portBytes = tag.getByteArray("Ports");
            for (int i = 0; i < Math.min(6, portBytes.length); i++) {
                ports[i] = portBytes[i] != 0;
            }
        }
        if (tag.contains("PortTiers", Tag.TAG_BYTE_ARRAY)) {
            byte[] tierBytes = tag.getByteArray("PortTiers");
            for (int i = 0; i < Math.min(6, tierBytes.length); i++) {
                portTiers[i] = PipeTier.fromOrdinal(tierBytes[i] & 0xFF);
            }
        }
        if (tag.contains("Disconnected", Tag.TAG_BYTE_ARRAY)) {
            byte[] disconnectedBytes = tag.getByteArray("Disconnected");
            for (int i = 0; i < Math.min(6, disconnectedBytes.length); i++) {
                disconnected[i] = disconnectedBytes[i] != 0;
            }
        }
        if (tag.contains("Priorities", Tag.TAG_INT_ARRAY)) {
            int[] prio = tag.getIntArray("Priorities");
            System.arraycopy(prio, 0, priorities, 0, Math.min(6, prio.length));
        }
        if (tag.contains("Orders", Tag.TAG_INT_ARRAY)) {
            int[] order = tag.getIntArray("Orders");
            System.arraycopy(order, 0, orders, 0, Math.min(6, order.length));
        }
        for (Direction direction : Direction.values()) {
            extractFilters.get(direction).clear();
            insertFilters.get(direction).clear();
            extractFilters.get(direction).setActiveSlots(PipeTier.COPPER.filterSlots());
            insertFilters.get(direction).setActiveSlots(PipeTier.COPPER.filterSlots());
        }
        if (tag.contains("FluidPortFilters", Tag.TAG_COMPOUND)) {
            CompoundTag filters = tag.getCompound("FluidPortFilters");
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
            int slots = portTier(direction).filterSlots();
            extractFilters.get(direction).setActiveSlots(slots);
            insertFilters.get(direction).setActiveSlots(slots);
        }
        for (int i = 0; i < channels.length; i++) {
            channels[i] = FluidStack.EMPTY;
        }
        ListTag channelList = tag.getList("Channels", Tag.TAG_COMPOUND);
        int capacity = channelCapacity();
        int active = channelCount();
        for (int i = 0; i < channelList.size(); i++) {
            CompoundTag entry = channelList.getCompound(i);
            int index = entry.contains("Channel") ? entry.getInt("Channel") : i;
            if (index < 0 || index >= channels.length || !channels[index].isEmpty()) {
                continue;
            }
            ResourceLocation fluidId = ResourceLocation.tryParse(entry.getString("Fluid"));
            if (fluidId == null) {
                continue;
            }
            Fluid fluid = BuiltInRegistries.FLUID.get(fluidId);
            int rawAmount = Math.max(0, entry.getInt("Amount"));
            // Los canales activos se limitan a su capacidad; los dormidos
            // conservan su cantidad original para no perder mB al actualizar.
            int amount = index < active ? Math.min(capacity, rawAmount) : rawAmount;
            if (fluid == null || fluid == Fluids.EMPTY || amount <= 0) {
                continue;
            }
            channels[index] = new FluidStack(fluid, amount);
        }
        lastMoved = tag.getInt("LastMoved");
        oxidationTicks = Math.max(0, tag.getInt("OxidationTicks"));
    }
}
