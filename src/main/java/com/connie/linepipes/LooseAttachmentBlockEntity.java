package com.connie.linepipes;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientGamePacketListener;
import net.minecraft.network.protocol.game.ClientboundBlockEntityDataPacket;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.Containers;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * BlockEntity ligero (H8-F5/F6) que conserva los puertos y acoples que quedan
 * en el aire cuando falta la tuberia a la que estaban instalados. Guarda por
 * cara tier, modo, flecha, filtros y acoples, con su forma y render por codigo.
 * Cuando se coloca una tuberia compatible en esta posicion, el bloque se
 * sustituye y la tuberia adopta todo el contenido sin perder NBT.
 */
public class LooseAttachmentBlockEntity extends BlockEntity {
    private final boolean[] ports = new boolean[6];
    private final PipeTier[] portTiers = new PipeTier[6];
    private final PortMode[] modes = new PortMode[6];
    private final FlowArrow[] arrows = new FlowArrow[6];
    private final int[] couplingTiers = new int[6];
    private final Map<Direction, PortFilter> extractFilters = new EnumMap<>(Direction.class);
    private final Map<Direction, PortFilter> insertFilters = new EnumMap<>(Direction.class);
    private final Map<Direction, FluidFilter> fluidExtractFilters = new EnumMap<>(Direction.class);
    private final Map<Direction, FluidFilter> fluidInsertFilters = new EnumMap<>(Direction.class);
    private PipeThickness thickness = PipeThickness.NORMAL;
    private boolean liquid;
    private String pipeKind = PipeDisplayData.PORT_KIND_ITEM;
    private String pipeTier = "copper";
    private boolean suppressDrops;
    private boolean loading;
    /** Items reales de filtros antiguos pendientes de devolver una sola vez. */
    private final List<ItemStack> legacyFilterItems = new ArrayList<>();

    public LooseAttachmentBlockEntity(BlockPos pos, BlockState state) {
        super(LinePipes.LOOSE_ATTACHMENT_ENTITY.get(), pos, state);
        for (int i = 0; i < 6; i++) {
            portTiers[i] = PipeTier.COPPER;
            modes[i] = PortMode.AUTO;
            arrows[i] = FlowArrow.OUT;
        }
        for (Direction direction : Direction.values()) {
            extractFilters.put(direction, new PortFilter(this::changed, PipeTier.COPPER.filterSlots()));
            insertFilters.put(direction, new PortFilter(this::changed, PipeTier.COPPER.filterSlots()));
            fluidExtractFilters.put(direction,
                new FluidFilter(this::changed, PipeTier.COPPER.filterSlots()));
            fluidInsertFilters.put(direction,
                new FluidFilter(this::changed, PipeTier.COPPER.filterSlots()));
        }
    }

    private void changed() {
        if (loading) {
            return;
        }
        setChanged();
        if (level != null && !level.isClientSide) {
            BlockState state = getBlockState();
            level.sendBlockUpdated(worldPosition, state, state, Block.UPDATE_ALL);
        }
    }

    public void sync() {
        changed();
    }

    public boolean liquid() {
        return liquid;
    }

    public void setLiquid(boolean value) {
        this.liquid = value;
    }

    public PipeThickness thickness() {
        return thickness;
    }

    public void setThickness(PipeThickness value) {
        this.thickness = value == null ? PipeThickness.NORMAL : value;
    }

    public String pipeKind() {
        return pipeKind;
    }

    public void setPipeKind(String value) {
        this.pipeKind = value == null ? PipeDisplayData.PORT_KIND_ITEM : value;
    }

    public String pipeTier() {
        return pipeTier;
    }

    public void setPipeTier(String value) {
        this.pipeTier = value == null ? "copper" : value;
    }

    public boolean hasPort(Direction direction) {
        return ports[direction.ordinal()];
    }

    public int portMask() {
        int mask = 0;
        for (int i = 0; i < 6; i++) {
            if (ports[i]) {
                mask |= 1 << i;
            }
        }
        return mask;
    }

    public PipeTier portTier(Direction direction) {
        PipeTier tier = portTiers[direction.ordinal()];
        return tier == null ? PipeTier.COPPER : tier;
    }

    public PortMode mode(Direction direction) {
        PortMode mode = modes[direction.ordinal()];
        return mode == null ? PortMode.AUTO : mode;
    }

    public FlowArrow arrow(Direction direction) {
        FlowArrow arrow = arrows[direction.ordinal()];
        return arrow == null ? FlowArrow.OUT : arrow;
    }

    public PortFilter extractFilter(Direction direction) {
        return extractFilters.get(direction);
    }

    public PortFilter insertFilter(Direction direction) {
        return insertFilters.get(direction);
    }

    public FluidFilter fluidExtractFilter(Direction direction) {
        return fluidExtractFilters.get(direction);
    }

    public FluidFilter fluidInsertFilter(Direction direction) {
        return fluidInsertFilters.get(direction);
    }

    public boolean hasCoupling(Direction direction) {
        return couplingTier(direction) > 0;
    }

    public int couplingTier(Direction direction) {
        return couplingTiers[direction.ordinal()];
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

    public boolean isEmpty() {
        return portMask() == 0 && couplingMask() == 0;
    }

    public void setPort(Direction direction, PipeTier tier, PortMode mode, FlowArrow arrow,
                        @Nullable CompoundTag extract, @Nullable CompoundTag insert) {
        int index = direction.ordinal();
        PipeTier installed = tier == null ? PipeTier.COPPER : tier;
        ports[index] = true;
        portTiers[index] = installed;
        modes[index] = mode == null ? PortMode.AUTO : mode;
        arrows[index] = arrow == null ? FlowArrow.OUT : arrow;
        int slots = installed.filterSlots();
        if (liquid) {
            fluidExtractFilters.get(direction).setActiveSlots(slots);
            fluidInsertFilters.get(direction).setActiveSlots(slots);
            if (extract != null) {
                fluidExtractFilters.get(direction).load(extract);
            }
            if (insert != null) {
                fluidInsertFilters.get(direction).load(insert);
            }
        } else {
            extractFilters.get(direction).setActiveSlots(slots);
            insertFilters.get(direction).setActiveSlots(slots);
            if (extract != null) {
                extractFilters.get(direction).load(extract);
            }
            if (insert != null) {
                insertFilters.get(direction).load(insert);
            }
            legacyFilterItems.addAll(extractFilters.get(direction).drainLegacyItems());
            legacyFilterItems.addAll(insertFilters.get(direction).drainLegacyItems());
            dropLegacyFilterItems();
        }
        changed();
    }

    /** Gira la flecha/modo de un puerto suelto como la llave sobre una tuberia. */
    public void togglePort(Direction direction) {
        int index = direction.ordinal();
        FlowArrow next;
        if (modes[index] == PortMode.OFF) {
            next = arrow(direction).next();
        } else {
            PortMode current = mode(direction);
            if (current == PortMode.AUTO) {
                current = arrow(direction) == FlowArrow.IN ? PortMode.PULL : PortMode.PUSH;
            }
            next = current.canPull() ? FlowArrow.OUT : FlowArrow.IN;
        }
        arrows[index] = next;
        if (modes[index] != PortMode.OFF) {
            modes[index] = next == FlowArrow.IN ? PortMode.PULL : PortMode.PUSH;
        }
        changed();
    }

    public void removePort(Direction direction) {
        ports[direction.ordinal()] = false;
        portTiers[direction.ordinal()] = PipeTier.COPPER;
        modes[direction.ordinal()] = PortMode.AUTO;
        arrows[direction.ordinal()] = FlowArrow.OUT;
        extractFilters.get(direction).clear();
        insertFilters.get(direction).clear();
        fluidExtractFilters.get(direction).clear();
        fluidInsertFilters.get(direction).clear();
        int slots = PipeTier.COPPER.filterSlots();
        extractFilters.get(direction).setActiveSlots(slots);
        insertFilters.get(direction).setActiveSlots(slots);
        fluidExtractFilters.get(direction).setActiveSlots(slots);
        fluidInsertFilters.get(direction).setActiveSlots(slots);
        changed();
    }

    public void setCoupling(Direction direction, int tier) {
        couplingTiers[direction.ordinal()] = Math.max(0, tier);
        changed();
    }

    public void removeCoupling(Direction direction) {
        couplingTiers[direction.ordinal()] = 0;
        changed();
    }

    public void suppressDrops() {
        suppressDrops = true;
    }

    public boolean dropsSuppressed() {
        return suppressDrops;
    }

    /**
     * Hit-test local sobre las cajas de puertos y acoples del bloque suelto.
     */
    public PipeHitTest.Hit hitAt(Vec3 location, @Nullable Direction fallbackFace) {
        if (location == null) {
            return new PipeHitTest.Hit(PipeHitTest.Part.NONE, null);
        }
        float lx = (float) ((location.x - worldPosition.getX()) * 16.0D);
        float ly = (float) ((location.y - worldPosition.getY()) * 16.0D);
        float lz = (float) ((location.z - worldPosition.getZ()) * 16.0D);
        for (Direction direction : Direction.values()) {
            if (hasPort(direction)
                && PipePortShapes.contains(direction, thickness, lx, ly, lz)) {
                return new PipeHitTest.Hit(PipeHitTest.Part.PORT, direction);
            }
        }
        int[] neighbors = neighborThicknessOrdinals();
        for (Direction direction : Direction.values()) {
            if (!hasCoupling(direction)) {
                continue;
            }
            PipeThickness neighbor = PipeThickness.values()[neighbors[direction.ordinal()]];
            java.util.List<float[]> boxes = liquid
                ? PipeCouplingShapes.liquidBoxes(thickness, neighbor, direction)
                : PipeCouplingShapes.itemBoxes(thickness, neighbor, direction);
            for (float[] box : boxes) {
                if (PipeCouplingShapes.containsBox(box, lx, ly, lz)) {
                    return new PipeHitTest.Hit(PipeHitTest.Part.COUPLING, direction);
                }
            }
        }
        return new PipeHitTest.Hit(PipeHitTest.Part.CORE,
            fallbackFace == null ? Direction.UP : fallbackFace);
    }

    private int[] neighborThicknessOrdinals() {
        int[] result = new int[6];
        java.util.Arrays.fill(result, thickness.ordinal());
        if (level != null) {
            for (Direction direction : Direction.values()) {
                BlockPos neighborPos = worldPosition.relative(direction);
                if (!level.isLoaded(neighborPos)) {
                    continue;
                }
                BlockState neighbor = level.getBlockState(neighborPos);
                if (neighbor.getBlock() instanceof PipeBlock pipe) {
                    result[direction.ordinal()] = pipe.thickness().ordinal();
                } else if (neighbor.getBlock() instanceof LiquidPipeBlock pipe) {
                    result[direction.ordinal()] = pipe.thickness().ordinal();
                }
            }
        }
        return result;
    }

    public VoxelShape shape() {
        VoxelShape result = Shapes.empty();
        if (portMask() != 0) {
            result = Shapes.or(result, PipePortShapes.maskShape(thickness, portMask()));
        }
        if (couplingMask() != 0) {
            int[] neighbors = neighborThicknessOrdinals();
            result = Shapes.or(result,
                liquid ? PipeCouplingShapes.liquidMaskShape(thickness, couplingMask(), neighbors)
                    : PipeCouplingShapes.itemMaskShape(thickness, couplingMask(), neighbors));
        }
        return result;
    }

    public CompoundTag snapshot() {
        CompoundTag tag = new CompoundTag();
        saveAdditional(tag);
        return tag;
    }

    public void applySnapshot(CompoundTag tag) {
        load(tag);
        changed();
    }

    @Override
    protected void saveAdditional(CompoundTag tag) {
        super.saveAdditional(tag);
        tag.putBoolean("Liquid", liquid);
        tag.putString("Kind", pipeKind);
        tag.putString("PipeTier", pipeTier);
        tag.putString("Thickness", thickness.id());
        byte[] portBytes = new byte[6];
        byte[] tierBytes = new byte[6];
        byte[] modeBytes = new byte[6];
        byte[] arrowBytes = new byte[6];
        byte[] couplingBytes = new byte[6];
        for (Direction direction : Direction.values()) {
            int index = direction.ordinal();
            portBytes[index] = (byte) (ports[index] ? 1 : 0);
            tierBytes[index] = (byte) portTier(direction).ordinal();
            modeBytes[index] = (byte) mode(direction).ordinal();
            arrowBytes[index] = (byte) arrow(direction).ordinal();
            couplingBytes[index] = (byte) couplingTiers[index];
        }
        tag.putByteArray("Ports", portBytes);
        tag.putByteArray("PortTiers", tierBytes);
        tag.putByteArray("PortModes", modeBytes);
        tag.putByteArray("Arrows", arrowBytes);
        tag.putByteArray("Couplings", couplingBytes);
        CompoundTag itemFilters = new CompoundTag();
        CompoundTag fluidFilters = new CompoundTag();
        for (Direction direction : Direction.values()) {
            CompoundTag itemFace = new CompoundTag();
            itemFace.put("Extract", extractFilters.get(direction).save());
            itemFace.put("Insert", insertFilters.get(direction).save());
            itemFilters.put(direction.getName(), itemFace);
            CompoundTag fluidFace = new CompoundTag();
            fluidFace.put("Extract", fluidExtractFilters.get(direction).save());
            fluidFace.put("Insert", fluidInsertFilters.get(direction).save());
            fluidFilters.put(direction.getName(), fluidFace);
        }
        tag.put("PortFilters", itemFilters);
        tag.put("FluidPortFilters", fluidFilters);
    }

    @Override
    public void load(CompoundTag tag) {
        super.load(tag);
        loading = true;
        try {
            liquid = tag.getBoolean("Liquid");
            pipeKind = tag.contains("Kind") ? tag.getString("Kind") : PipeDisplayData.PORT_KIND_ITEM;
            pipeTier = tag.contains("PipeTier") ? tag.getString("PipeTier") : "copper";
            thickness = PipeThickness.byId(tag.getString("Thickness"));
            if (thickness == null) {
                thickness = PipeThickness.NORMAL;
            }
            for (int i = 0; i < 6; i++) {
                ports[i] = false;
                portTiers[i] = PipeTier.COPPER;
                modes[i] = PortMode.AUTO;
                arrows[i] = FlowArrow.OUT;
                couplingTiers[i] = 0;
            }
            byte[] portBytes = tag.getByteArray("Ports");
            byte[] tierBytes = tag.getByteArray("PortTiers");
            byte[] modeBytes = tag.getByteArray("PortModes");
            byte[] arrowBytes = tag.getByteArray("Arrows");
            byte[] couplingBytes = tag.getByteArray("Couplings");
            for (Direction direction : Direction.values()) {
                int index = direction.ordinal();
                if (index < portBytes.length) {
                    ports[index] = portBytes[index] != 0;
                }
                if (index < tierBytes.length) {
                    portTiers[index] = PipeTier.fromOrdinal(tierBytes[index] & 0xFF);
                }
                if (index < modeBytes.length) {
                    PortMode[] all = PortMode.values();
                    int ord = modeBytes[index] & 0xFF;
                    modes[index] = ord < all.length ? all[ord] : PortMode.AUTO;
                }
                if (index < arrowBytes.length) {
                    FlowArrow[] all = FlowArrow.values();
                    int ord = arrowBytes[index] & 0xFF;
                    arrows[index] = ord < all.length ? all[ord] : FlowArrow.OUT;
                }
                if (index < couplingBytes.length) {
                    int value = couplingBytes[index] & 0xFF;
                    couplingTiers[index] = PipeCouplings.validTier(liquid, value) ? value : 0;
                }
            }
            for (Direction direction : Direction.values()) {
                int slots = portTier(direction).filterSlots();
                extractFilters.get(direction).setActiveSlots(slots);
                insertFilters.get(direction).setActiveSlots(slots);
                fluidExtractFilters.get(direction).setActiveSlots(slots);
                fluidInsertFilters.get(direction).setActiveSlots(slots);
                extractFilters.get(direction).clear();
                insertFilters.get(direction).clear();
                fluidExtractFilters.get(direction).clear();
                fluidInsertFilters.get(direction).clear();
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
                for (Direction direction : Direction.values()) {
                    legacyFilterItems.addAll(extractFilters.get(direction).drainLegacyItems());
                    legacyFilterItems.addAll(insertFilters.get(direction).drainLegacyItems());
                }
                dropLegacyFilterItems();
            }
            if (tag.contains("FluidPortFilters", Tag.TAG_COMPOUND)) {
                CompoundTag filters = tag.getCompound("FluidPortFilters");
                for (Direction direction : Direction.values()) {
                    if (!filters.contains(direction.getName(), Tag.TAG_COMPOUND)) {
                        continue;
                    }
                    CompoundTag faceTag = filters.getCompound(direction.getName());
                    if (faceTag.contains("Extract", Tag.TAG_COMPOUND)) {
                        fluidExtractFilters.get(direction).load(faceTag.getCompound("Extract"));
                    }
                    if (faceTag.contains("Insert", Tag.TAG_COMPOUND)) {
                        fluidInsertFilters.get(direction).load(faceTag.getCompound("Insert"));
                    }
                }
            }
        } finally {
            loading = false;
        }
        if (level != null && level.isClientSide) {
            requestModelDataUpdate();
        }
    }

    @Override
    public void setLevel(Level currentLevel) {
        super.setLevel(currentLevel);
        dropLegacyFilterItems();
    }

    private void dropLegacyFilterItems() {
        if (legacyFilterItems.isEmpty() || !(level instanceof ServerLevel server)) {
            return;
        }
        for (ItemStack stack : legacyFilterItems) {
            if (!stack.isEmpty()) {
                Containers.dropItemStack(server, worldPosition.getX() + 0.5,
                    worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack.copy());
            }
        }
        legacyFilterItems.clear();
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
}
