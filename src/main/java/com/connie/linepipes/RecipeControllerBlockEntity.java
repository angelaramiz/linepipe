package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.NonNullList;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.AbstractFurnaceBlock;
import net.minecraft.world.level.block.BlastFurnaceBlock;
import net.minecraft.world.level.block.SmokerBlock;
import net.minecraft.world.level.block.SmithingTableBlock;
import net.minecraft.world.level.block.StonecutterBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.items.IItemHandler;
import net.minecraftforge.registries.ForgeRegistries;

/**
 * Block entity of the recipe controller port (H10-F7).
 *
 * <p>Detects the machine in front (facing direction) and reports its recipe
 * type and real slots: automatic bench = crafting; furnace/blast furnace/
 * smoker = smelting/blasting/smoking; stonecutter; smithing table; RecipeType
 * of other mods (heuristic registry match or manual id); otherwise custom
 * mode. Furnace slots expose real faces: input UP, fuel side, output DOWN.
 */
public class RecipeControllerBlockEntity extends BlockEntity {
    public enum Mode {
        BENCH("bench"),
        FURNACE("furnace"),
        STONECUTTER("stonecutter"),
        SMITHING("smithing"),
        OTHER("other"),
        CUSTOM("custom"),
        INVALID("invalid");

        private final String id;

        Mode(String id) {
            this.id = id;
        }

        public String id() {
            return id;
        }

        public static Mode byId(String raw) {
            for (Mode mode : values()) {
                if (mode.id.equals(raw)) {
                    return mode;
                }
            }
            return CUSTOM;
        }
    }

    public static final int CUSTOM_SLOTS = 9;

    private Mode mode = Mode.INVALID;
    private String machineBlockId = "";
    private String recipeTypeId = "";
    private String manualRecipeType = "";
    private final NonNullList<ItemStack> customItems = NonNullList.withSize(CUSTOM_SLOTS, ItemStack.EMPTY);
    private long lastDetectionTick = Long.MIN_VALUE;

    public RecipeControllerBlockEntity(BlockPos pos, BlockState state) {
        super(LinePipes.RECIPE_CONTROLLER_ENTITY.get(), pos, state);
    }

    public Direction facing() {
        BlockState state = getBlockState();
        if (state.getBlock() instanceof RecipeControllerBlock && state.hasProperty(RecipeControllerBlock.FACING)) {
            return state.getValue(RecipeControllerBlock.FACING);
        }
        return Direction.NORTH;
    }

    public BlockPos machinePos() {
        return worldPosition.relative(facing());
    }

    public Mode mode() {
        return mode;
    }

    public String machineBlockId() {
        return machineBlockId;
    }

    public String recipeTypeId() {
        return recipeTypeId;
    }

    public boolean hasMachine() {
        return mode != Mode.INVALID && level != null && level.isLoaded(machinePos());
    }

    @Nullable
    public BlockEntity machineEntity() {
        if (level == null) {
            return null;
        }
        BlockPos pos = machinePos();
        return level.isLoaded(pos) ? level.getBlockEntity(pos) : null;
    }

    public void refreshDetection() {
        if (!(level instanceof ServerLevel server)) {
            return;
        }
        BlockPos machinePos = machinePos();
        if (!server.isLoaded(machinePos)) {
            return;
        }
        BlockState machineState = server.getBlockState(machinePos);
        BlockEntity machineBe = server.getBlockEntity(machinePos);
        Mode detected = Mode.INVALID;
        String blockId = "";
        String typeId = "";
        if (!machineState.isAir() && !(machineState.getBlock() instanceof PipeBlock)
            && !(machineState.getBlock() instanceof RecipeControllerBlock)) {
            blockId = BuiltInRegistries.BLOCK.getKey(machineState.getBlock()).toString();
            if (machineBe instanceof AutoCraftingBenchBlockEntity) {
                detected = Mode.BENCH;
                typeId = "minecraft:crafting";
            } else if (machineState.getBlock() instanceof AbstractFurnaceBlock) {
                detected = Mode.FURNACE;
                if (machineState.getBlock() instanceof BlastFurnaceBlock) {
                    typeId = "minecraft:blasting";
                } else if (machineState.getBlock() instanceof SmokerBlock) {
                    typeId = "minecraft:smoking";
                } else {
                    typeId = "minecraft:smelting";
                }
            } else if (machineState.getBlock() instanceof StonecutterBlock) {
                detected = Mode.STONECUTTER;
                typeId = "minecraft:stonecutting";
            } else if (machineState.getBlock() instanceof SmithingTableBlock) {
                detected = Mode.SMITHING;
                typeId = "minecraft:smithing";
            } else {
                String otherType = detectOtherRecipeType(server, machineState);
                if (otherType != null) {
                    detected = Mode.OTHER;
                    typeId = otherType;
                } else if (!manualRecipeType.isEmpty()) {
                    detected = Mode.OTHER;
                    typeId = manualRecipeType;
                } else {
                    detected = Mode.CUSTOM;
                    typeId = "linepipes:custom";
                }
            }
        } else if (!manualRecipeType.isEmpty()) {
            detected = Mode.OTHER;
            typeId = manualRecipeType;
        }
        if (detected != mode || !typeId.equals(recipeTypeId) || !blockId.equals(machineBlockId)) {
            mode = detected;
            recipeTypeId = typeId;
            machineBlockId = blockId;
            setChanged();
        }
        lastDetectionTick = server.getGameTime();
    }

    /**
     * Heuristic detection of another mod's RecipeType: looks for a registered
     * RecipeType whose namespace matches the block and whose path shares a
     * meaningful token with the block id (e.g. farmersdelight:cooking for
     * farmersdelight:cooking_pot).
     */
    @Nullable
    private static String detectOtherRecipeType(ServerLevel level, BlockState machineState) {
        ResourceLocation blockKey = BuiltInRegistries.BLOCK.getKey(machineState.getBlock());
        if (blockKey == null) {
            return null;
        }
        String blockNamespace = blockKey.getNamespace();
        String blockPath = blockKey.getPath();
        String best = null;
        int bestScore = 0;
        for (RecipeType<?> type : ForgeRegistries.RECIPE_TYPES.getValues()) {
            ResourceLocation typeKey = ForgeRegistries.RECIPE_TYPES.getKey(type);
            if (typeKey == null) {
                continue;
            }
            if (!typeKey.getNamespace().equals(blockNamespace)
                || typeKey.getNamespace().equals("minecraft")) {
                continue;
            }
            String typePath = typeKey.getPath();
            int score = 0;
            if (blockPath.equals(typePath) || blockPath.startsWith(typePath)
                || typePath.startsWith(blockPath)) {
                score = 3;
            } else {
                for (String token : typePath.split("_")) {
                    if (token.length() >= 3 && blockPath.contains(token)) {
                        score += 1;
                    }
                }
            }
            if (score > bestScore) {
                bestScore = score;
                best = typeKey.toString();
            }
        }
        return best;
    }

    public void setManualRecipeType(@Nullable String id) {
        manualRecipeType = id == null ? "" : id.trim();
        refreshDetection();
        if (mode == Mode.INVALID && !manualRecipeType.isEmpty()) {
            mode = Mode.OTHER;
            recipeTypeId = manualRecipeType;
        } else if (manualRecipeType.isEmpty() && mode == Mode.OTHER
            && recipeTypeId.equals(manualRecipeType)) {
            refreshDetection();
        }
        setChanged();
    }

    public String manualRecipeType() {
        return manualRecipeType;
    }

    public ResourceLocation recipeTypeLocation() {
        return ResourceLocation.tryParse(recipeTypeId);
    }

    public boolean isRecipeType(ResourceLocation type) {
        return type != null && type.toString().equals(recipeTypeId);
    }

    @Nullable
    public IItemHandler machineHandler(@Nullable Direction side) {
        BlockEntity machine = machineEntity();
        if (machine == null) {
            return null;
        }
        return machine.getCapability(ForgeCapabilities.ITEM_HANDLER, side).orElse(null);
    }

    /**
     * Real machine slots exposed by the controller. For furnace: input UP,
     * fuel side, output DOWN. For bench: 4 real inputs + 2 real outputs plus
     * the 9 crafting pattern slots via {@link #pattern()}. For custom and
     * virtual vanilla stations: internal slots.
     */
    public List<ControllerSlot> slots() {
        List<ControllerSlot> out = new ArrayList<>();
        switch (mode) {
            case BENCH -> {
                for (int i = 0; i < 4; i++) {
                    out.add(new ControllerSlot(out.size(), ControllerSlot.Role.INPUT, null, i,
                        "linepipes.controller.slot.bench_input"));
                }
                for (int i = 0; i < 2; i++) {
                    out.add(new ControllerSlot(out.size(), ControllerSlot.Role.OUTPUT, null, 4 + i,
                        "linepipes.controller.slot.bench_output"));
                }
            }
            case FURNACE -> {
                out.add(new ControllerSlot(out.size(), ControllerSlot.Role.INPUT, Direction.UP, 0,
                    "linepipes.controller.slot.input"));
                out.add(new ControllerSlot(out.size(), ControllerSlot.Role.FUEL, Direction.NORTH, 0,
                    "linepipes.controller.slot.fuel"));
                out.add(new ControllerSlot(out.size(), ControllerSlot.Role.OUTPUT, Direction.DOWN, 0,
                    "linepipes.controller.slot.output"));
            }
            case STONECUTTER, SMITHING -> {
                out.add(new ControllerSlot(out.size(), ControllerSlot.Role.INPUT, null, 0,
                    "linepipes.controller.slot.input"));
                out.add(new ControllerSlot(out.size(), ControllerSlot.Role.OUTPUT, null, 8,
                    "linepipes.controller.slot.output"));
            }
            case OTHER -> {
                IItemHandler handler = machineHandler(null);
                if (handler != null && handler.getSlots() > 0) {
                    int slots = Math.min(handler.getSlots(), 9);
                    for (int i = 0; i < slots; i++) {
                        out.add(new ControllerSlot(out.size(), ControllerSlot.Role.CUSTOM, null, i,
                            "linepipes.controller.slot.real"));
                    }
                } else {
                    out.add(new ControllerSlot(out.size(), ControllerSlot.Role.INPUT, null, 0,
                        "linepipes.controller.slot.input"));
                    out.add(new ControllerSlot(out.size(), ControllerSlot.Role.OUTPUT, null, 8,
                        "linepipes.controller.slot.output"));
                }
            }
            case CUSTOM -> {
                for (int i = 0; i < 3; i++) {
                    out.add(new ControllerSlot(out.size(), ControllerSlot.Role.INPUT, null, i,
                        "linepipes.controller.slot.custom_input"));
                }
                out.add(new ControllerSlot(out.size(), ControllerSlot.Role.OUTPUT, null, 8,
                    "linepipes.controller.slot.custom_output"));
            }
            case INVALID -> {
            }
        }
        return out;
    }

    @Nullable
    public ControllerSlot slotByIndex(int index) {
        for (ControllerSlot slot : slots()) {
            if (slot.index() == index) {
                return slot;
            }
        }
        return null;
    }

    public ItemStack displayStack(ControllerSlot slot) {
        if (slot == null) {
            return ItemStack.EMPTY;
        }
        if (mode == Mode.BENCH) {
            IItemHandler handler = machineHandler(null);
            if (handler != null && slot.handlerSlot() < handler.getSlots()) {
                return handler.getStackInSlot(slot.handlerSlot()).copy();
            }
            return ItemStack.EMPTY;
        }
        if (mode == Mode.FURNACE) {
            IItemHandler handler = machineHandler(slot.machineSide());
            if (handler != null && slot.handlerSlot() < handler.getSlots()) {
                return handler.getStackInSlot(slot.handlerSlot()).copy();
            }
            return ItemStack.EMPTY;
        }
        if (mode == Mode.OTHER) {
            IItemHandler handler = machineHandler(null);
            if (handler != null && slot.handlerSlot() < handler.getSlots()
                && slot.role() == ControllerSlot.Role.CUSTOM) {
                return handler.getStackInSlot(slot.handlerSlot()).copy();
            }
            return customItems.get(clampedCustom(slot.handlerSlot())).copy();
        }
        return customItems.get(clampedCustom(slot.handlerSlot())).copy();
    }

    private static int clampedCustom(int slot) {
        return Math.max(0, Math.min(CUSTOM_SLOTS - 1, slot));
    }

    public ItemStack insertInto(ControllerSlot slot, ItemStack stack, boolean simulate) {
        if (slot == null || stack.isEmpty()) {
            return stack;
        }
        if (mode == Mode.BENCH || mode == Mode.FURNACE) {
            IItemHandler handler = machineHandler(slot.machineSide());
            if (handler == null || slot.handlerSlot() >= handler.getSlots()) {
                return stack;
            }
            return handler.insertItem(slot.handlerSlot(), stack, simulate);
        }
        if (mode == Mode.OTHER && slot.role() == ControllerSlot.Role.CUSTOM) {
            IItemHandler handler = machineHandler(null);
            if (handler != null && slot.handlerSlot() < handler.getSlots()) {
                return handler.insertItem(slot.handlerSlot(), stack, simulate);
            }
        }
        int index = clampedCustom(slot.handlerSlot());
        ItemStack current = customItems.get(index);
        if (!current.isEmpty() && !ItemStack.isSameItemSameTags(current, stack)) {
            return stack;
        }
        int limit = Math.min(64, stack.getMaxStackSize());
        int room = current.isEmpty() ? limit : limit - current.getCount();
        int move = Math.min(room, stack.getCount());
        if (move <= 0) {
            return stack;
        }
        if (!simulate) {
            if (current.isEmpty()) {
                customItems.set(index, stack.copyWithCount(move));
            } else {
                current.grow(move);
            }
            setChanged();
        }
        return stack.copyWithCount(stack.getCount() - move);
    }

    public ItemStack extractFrom(ControllerSlot slot, int maxAmount, boolean simulate) {
        if (slot == null || maxAmount <= 0) {
            return ItemStack.EMPTY;
        }
        if (mode == Mode.FURNACE || mode == Mode.BENCH) {
            IItemHandler handler = machineHandler(slot.machineSide());
            if (handler == null || slot.handlerSlot() >= handler.getSlots()) {
                return ItemStack.EMPTY;
            }
            if (slot.role() != ControllerSlot.Role.OUTPUT) {
                return ItemStack.EMPTY;
            }
            return handler.extractItem(slot.handlerSlot(), maxAmount, simulate);
        }
        if (mode == Mode.OTHER && slot.role() == ControllerSlot.Role.CUSTOM) {
            IItemHandler handler = machineHandler(null);
            if (handler != null && slot.handlerSlot() < handler.getSlots()) {
                return handler.extractItem(slot.handlerSlot(), maxAmount, simulate);
            }
        }
        int index = clampedCustom(slot.handlerSlot());
        ItemStack current = customItems.get(index);
        if (current.isEmpty()) {
            return ItemStack.EMPTY;
        }
        int take = Math.min(maxAmount, current.getCount());
        if (simulate) {
            return current.copyWithCount(take);
        }
        ItemStack removed = current.split(take);
        if (current.isEmpty()) {
            customItems.set(index, ItemStack.EMPTY);
        }
        setChanged();
        return removed;
    }

    /** Virtual custom inventory helpers used by the autocrafter engine for custom-like machines. */
    public ItemStack insertVirtual(ItemStack stack, boolean simulate) {
        if (stack == null || stack.isEmpty()) {
            return ItemStack.EMPTY;
        }
        ItemStack remaining = stack.copy();
        int limit = Math.max(1, Math.min(64, remaining.getMaxStackSize()));
        for (int i = 0; i < CUSTOM_SLOTS && !remaining.isEmpty(); i++) {
            ItemStack current = customItems.get(i);
            if (!current.isEmpty() && ItemStack.isSameItemSameTags(current, remaining)) {
                int room = limit - current.getCount();
                if (room > 0) {
                    int move = Math.min(room, remaining.getCount());
                    if (!simulate) {
                        current.grow(move);
                    }
                    remaining.shrink(move);
                }
            }
        }
        for (int i = 0; i < CUSTOM_SLOTS && !remaining.isEmpty(); i++) {
            if (customItems.get(i).isEmpty()) {
                int move = Math.min(limit, remaining.getCount());
                if (!simulate) {
                    customItems.set(i, remaining.copyWithCount(move));
                }
                remaining.shrink(move);
            }
        }
        if (!simulate) {
            setChanged();
        }
        return remaining;
    }

    public int countVirtual(ItemStack key) {
        if (key == null || key.isEmpty()) {
            return 0;
        }
        int total = 0;
        for (ItemStack stack : customItems) {
            if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, key)) {
                total += stack.getCount();
            }
        }
        return total;
    }

    public ItemStack extractVirtual(ItemStack key, int amount, boolean simulate) {
        if (key == null || key.isEmpty() || amount <= 0) {
            return ItemStack.EMPTY;
        }
        int left = amount;
        ItemStack out = ItemStack.EMPTY;
        for (int i = 0; i < CUSTOM_SLOTS && left > 0; i++) {
            ItemStack current = customItems.get(i);
            if (current.isEmpty() || !ItemStack.isSameItemSameTags(current, key)) {
                continue;
            }
            int take = Math.min(left, current.getCount());
            if (take <= 0) {
                continue;
            }
            if (simulate) {
                if (out.isEmpty()) {
                    out = current.copyWithCount(take);
                } else {
                    out.grow(take);
                }
            } else {
                ItemStack piece = current.split(take);
                if (current.isEmpty()) {
                    customItems.set(i, ItemStack.EMPTY);
                }
                if (out.isEmpty()) {
                    out = piece;
                } else {
                    out.grow(piece.getCount());
                }
            }
            left -= take;
        }
        if (!simulate && !out.isEmpty()) {
            setChanged();
        }
        return out;
    }

    /** Drops virtual custom inventory contents once (block removed). */
    public void dropCustomContents(Level level, BlockPos pos) {
        for (int i = 0; i < CUSTOM_SLOTS; i++) {
            ItemStack stack = customItems.get(i);
            if (!stack.isEmpty()) {
                net.minecraft.world.Containers.dropItemStack(level, pos.getX() + 0.5,
                    pos.getY() + 0.5, pos.getZ() + 0.5, stack.copy());
                customItems.set(i, ItemStack.EMPTY);
            }
        }
    }

    /** Pattern ghost items of the bench machine (9 slots, 3x3), or empty list. */
    public List<ItemStack> pattern() {
        List<ItemStack> out = new ArrayList<>();
        if (mode == Mode.BENCH && machineEntity() instanceof AutoCraftingBenchBlockEntity bench) {
            for (int i = 0; i < BenchPattern.SIZE; i++) {
                out.add(bench.pattern().getItem(i).copy());
            }
        }
        return out;
    }

    public ItemStack previewResult() {
        if (mode == Mode.BENCH && machineEntity() instanceof AutoCraftingBenchBlockEntity bench) {
            return bench.previewResult();
        }
        return ItemStack.EMPTY;
    }

    public String benchRecipeId() {
        if (mode == Mode.BENCH && machineEntity() instanceof AutoCraftingBenchBlockEntity bench) {
            return bench.recipeId();
        }
        return "";
    }

    public String describe() {
        StringBuilder out = new StringBuilder();
        out.append("mode=").append(mode.id());
        out.append(" block=").append(machineBlockId.isEmpty() ? "-" : machineBlockId);
        out.append(" recipeType=").append(recipeTypeId.isEmpty() ? "-" : recipeTypeId);
        if (!manualRecipeType.isEmpty()) {
            out.append(" manual=").append(manualRecipeType);
        }
        out.append(" facing=").append(facing().getName());
        out.append(" machine=").append(machinePos().toShortString());
        if (mode == Mode.BENCH) {
            out.append(" | pattern=").append(patternSummary());
            ItemStack preview = previewResult();
            if (!preview.isEmpty()) {
                out.append(" result=").append(BuiltInRegistries.ITEM.getKey(preview.getItem()))
                    .append(" x").append(preview.getCount());
            }
        }
        return out.toString();
    }

    private String patternSummary() {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < BenchPattern.SIZE; i++) {
            if (i > 0) {
                out.append(',');
            }
            if (mode == Mode.BENCH && machineEntity() instanceof AutoCraftingBenchBlockEntity bench) {
                ItemStack stack = bench.pattern().getItem(i);
                out.append(stack.isEmpty() ? "-"
                    : BuiltInRegistries.ITEM.getKey(stack.getItem()).toString());
            } else {
                out.append('-');
            }
        }
        return out.toString();
    }

    public Component summaryComponent() {
        return Component.literal(describe());
    }

    @Override
    public void setLevel(Level level) {
        super.setLevel(level);
        if (level instanceof ServerLevel server) {
            // Never query neighbours synchronously while a chunk is loading
            // (would wait on the chunk future from the server thread).
            AutoCrafterEvents.requestControllerRefresh(server, worldPosition);
        }
    }

    @Override
    protected void saveAdditional(CompoundTag tag) {
        super.saveAdditional(tag);
        tag.putString("Mode", mode.id());
        tag.putString("MachineBlock", machineBlockId);
        tag.putString("RecipeType", recipeTypeId);
        tag.putString("ManualRecipeType", manualRecipeType);
        net.minecraft.nbt.ListTag items = new net.minecraft.nbt.ListTag();
        for (int i = 0; i < CUSTOM_SLOTS; i++) {
            ItemStack stack = customItems.get(i);
            if (!stack.isEmpty()) {
                CompoundTag entry = stack.save(new CompoundTag());
                entry.putByte("Slot", (byte) i);
                items.add(entry);
            }
        }
        tag.put("CustomItems", items);
    }

    @Override
    public void load(CompoundTag tag) {
        super.load(tag);
        mode = Mode.byId(tag.getString("Mode"));
        machineBlockId = tag.getString("MachineBlock");
        recipeTypeId = tag.getString("RecipeType");
        manualRecipeType = tag.getString("ManualRecipeType");
        for (int i = 0; i < CUSTOM_SLOTS; i++) {
            customItems.set(i, ItemStack.EMPTY);
        }
        net.minecraft.nbt.ListTag items = tag.getList("CustomItems", Tag.TAG_COMPOUND);
        for (int i = 0; i < items.size(); i++) {
            CompoundTag entry = items.getCompound(i);
            int slot = entry.getByte("Slot") & 0xFF;
            if (slot >= 0 && slot < CUSTOM_SLOTS) {
                customItems.set(slot, ItemStack.of(entry));
            }
        }
        lastDetectionTick = Long.MIN_VALUE;
    }

    @Override
    public CompoundTag getUpdateTag() {
        return saveWithoutMetadata();
    }
}
