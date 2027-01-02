package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.NonNullList;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientGamePacketListener;
import net.minecraft.network.protocol.game.ClientboundBlockEntityDataPacket;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Containers;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.Capability;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.common.util.LazyOptional;
import net.minecraftforge.items.IItemHandler;
import org.jetbrains.annotations.NotNull;

/**
 * Autocrafter pipe block entity (H10-F8/F9/F10).
 *
 * <p>Orientation: FACING is the front (channel of extraction ports); the back
 * (opposite) must touch a recipe controller. Four lateral faces are configured
 * as OFF / INPUT / OUTPUT / BOTH towards the machine. The block has an
 * internal 9-slot input buffer, 9-slot output buffer and a tier-limited list
 * of recipe slots. When the blockstate {@code active=false} the block has no
 * ticker at all (rest state); wake/sleep transitions are driven by events and
 * a slow backup poll.
 */
public class AutoCrafterPipeBlockEntity extends BlockEntity {
    public enum SideRole {
        OFF("off"),
        INPUT("input"),
        OUTPUT("output"),
        BOTH("both");

        private final String id;

        SideRole(String id) {
            this.id = id;
        }

        public String id() {
            return id;
        }

        public boolean allowsInput() {
            return this == INPUT || this == BOTH;
        }

        public boolean allowsOutput() {
            return this == OUTPUT || this == BOTH;
        }

        public static SideRole byName(String raw) {
            if (raw == null) {
                return null;
            }
            String normalized = raw.trim().toLowerCase(java.util.Locale.ROOT);
            if (normalized.equals("entrada")) {
                return INPUT;
            }
            if (normalized.equals("salida")) {
                return OUTPUT;
            }
            if (normalized.equals("ambos") || normalized.equals("in_out") || normalized.equals("input_output")) {
                return BOTH;
            }
            for (SideRole role : values()) {
                if (role.id.equals(normalized)) {
                    return role;
                }
            }
            return null;
        }
    }

    public static final int BUFFER_SLOTS = 9;

    private final AutoCrafterTier tier;
    private final SideRole[] sideRoles = new SideRole[6];
    private final NonNullList<ItemStack> inputBuffer =
        NonNullList.withSize(BUFFER_SLOTS, ItemStack.EMPTY);
    private final NonNullList<ItemStack> outputBuffer =
        NonNullList.withSize(BUFFER_SLOTS, ItemStack.EMPTY);
    @Nullable
    private AutoCrafterRecipe[] recipes;
    @Nullable
    private LazyOptional<IItemHandler>[] sideCaps;
    @Nullable
    private LazyOptional<IItemHandler> frontCap;
    private final SideHandler inputOnly = new SideHandler(SideRole.INPUT);
    private final SideHandler outputOnly = new SideHandler(SideRole.OUTPUT);

    private String statusId = "idle";
    private String statusDetail = "";
    private int progressA;
    private int progressB;
    private int waitingCount;
    private long ticksActive;
    private long inventoryScans;
    private long lastWakeTick = Long.MIN_VALUE;
    private boolean dropping;
    long trafficCycleStart = -1L;
    int trafficMoved;
    long wakeCount;
    long sleepCount;
    String lastWakeReason = "";
    @Nullable
    private CraftBatch activeBatch;

    // F9/F10 engine state lives in AutoCrafterEngine; these counters are diagnostics.
    public AutoCrafterPipeBlockEntity(BlockPos pos, BlockState state) {
        super(LinePipes.AUTOCRAFTER_PIPE_ENTITY.get(), pos, state);
        this.tier = state.getBlock() instanceof AutoCrafterPipeBlock block ? block.tier() : AutoCrafterTier.COPPER;
        for (Direction direction : Direction.values()) {
            sideRoles[direction.ordinal()] = SideRole.INPUT;
        }
        Direction front = facing();
        sideRoles[front.ordinal()] = SideRole.OFF;
        sideRoles[front.getOpposite().ordinal()] = SideRole.OFF;
        syncEngineFields();
    }

    private void syncEngineFields() {
        // Engine (F9/F10) hooks may attach per-instance state lazily by getters.
    }

    public AutoCrafterTier tier() {
        return tier;
    }

    @Nullable
    public CraftBatch activeBatch() {
        return activeBatch;
    }

    public void setActiveBatch(@Nullable CraftBatch batch) {
        this.activeBatch = batch;
        setChanged();
    }

    public void markBatchDirty() {
        setChanged();
    }

    public Direction facing() {
        BlockState state = getBlockState();
        if (state.getBlock() instanceof AutoCrafterPipeBlock && state.hasProperty(AutoCrafterPipeBlock.FACING)) {
            return state.getValue(AutoCrafterPipeBlock.FACING);
        }
        return Direction.NORTH;
    }

    public boolean isLateral(Direction direction) {
        Direction front = facing();
        return direction != front && direction != front.getOpposite();
    }

    public SideRole sideRole(Direction direction) {
        Direction front = facing();
        if (direction == front) {
            return SideRole.OUTPUT;
        }
        if (direction == front.getOpposite()) {
            return SideRole.OFF;
        }
        return sideRoles[direction.ordinal()];
    }

    public boolean setSideRole(Direction direction, SideRole role) {
        if (!isLateral(direction) || role == null) {
            return false;
        }
        sideRoles[direction.ordinal()] = role;
        setChanged();
        sync();
        return true;
    }

    public BlockPos controllerPos() {
        return worldPosition.relative(facing().getOpposite());
    }

    @Nullable
    public RecipeControllerBlockEntity controller() {
        if (level == null || !level.isLoaded(controllerPos())) {
            return null;
        }
        return level.getBlockEntity(controllerPos()) instanceof RecipeControllerBlockEntity controller
            ? controller : null;
    }

    public boolean hasValidController() {
        RecipeControllerBlockEntity controller = controller();
        return controller != null && controller.mode() != RecipeControllerBlockEntity.Mode.INVALID;
    }

    public int recipeLimit() {
        return tier.recipeLimit();
    }

    @Nullable
    public AutoCrafterRecipe recipe(int index) {
        if (index < 0 || index >= recipeLimit()) {
            return null;
        }
        ensureRecipes();
        return recipes[index];
    }

    private void ensureRecipes() {
        if (recipes == null || recipes.length != recipeLimit()) {
            recipes = new AutoCrafterRecipe[recipeLimit()];
        }
    }

    public void setRecipe(int index, @Nullable AutoCrafterRecipe recipe) {
        if (index < 0 || index >= recipeLimit()) {
            return;
        }
        ensureRecipes();
        recipes[index] = recipe;
        setChanged();
        sync();
    }

    public int configuredRecipeCount() {
        ensureRecipes();
        int count = 0;
        for (AutoCrafterRecipe recipe : recipes) {
            if (recipe != null && recipe.isConfigured()) {
                count++;
            }
        }
        return count;
    }

    public List<AutoCrafterRecipe> configuredRecipes() {
        ensureRecipes();
        List<AutoCrafterRecipe> out = new ArrayList<>();
        for (AutoCrafterRecipe recipe : recipes) {
            if (recipe != null && recipe.isConfigured()) {
                out.add(recipe);
            }
        }
        return out;
    }

    public ItemStack displayRecipeStack() {
        ensureRecipes();
        for (AutoCrafterRecipe recipe : recipes) {
            if (recipe != null && recipe.enabled && !recipe.result.isEmpty()) {
                return recipe.result.copy();
            }
        }
        for (AutoCrafterRecipe recipe : recipes) {
            if (recipe != null && !recipe.result.isEmpty()) {
                return recipe.result.copy();
            }
        }
        return ItemStack.EMPTY;
    }

    // --- Buffers and capabilities -------------------------------------------

    public ItemStack insertInput(ItemStack stack, boolean simulate) {
        return insertInto(inputBuffer, stack, simulate);
    }

    public ItemStack insertOutput(ItemStack stack, boolean simulate) {
        return insertInto(outputBuffer, stack, simulate);
    }

    private static ItemStack insertInto(NonNullList<ItemStack> slots, ItemStack stack, boolean simulate) {
        if (stack == null || stack.isEmpty()) {
            return ItemStack.EMPTY;
        }
        ItemStack remaining = stack.copy();
        int limit = Math.max(1, Math.min(64, remaining.getMaxStackSize()));
        for (int i = 0; i < slots.size() && !remaining.isEmpty(); i++) {
            ItemStack current = slots.get(i);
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
        for (int i = 0; i < slots.size() && !remaining.isEmpty(); i++) {
            if (slots.get(i).isEmpty()) {
                int move = Math.min(limit, remaining.getCount());
                if (!simulate) {
                    slots.set(i, remaining.copyWithCount(move));
                }
                remaining.shrink(move);
            }
        }
        return remaining;
    }

    private static ItemStack extractFrom(NonNullList<ItemStack> slots, int slot, int amount, boolean simulate) {
        if (slot < 0 || slot >= slots.size() || amount <= 0) {
            return ItemStack.EMPTY;
        }
        ItemStack current = slots.get(slot);
        if (current.isEmpty()) {
            return ItemStack.EMPTY;
        }
        int take = Math.min(amount, current.getCount());
        if (simulate) {
            return current.copyWithCount(take);
        }
        ItemStack removed = current.split(take);
        if (current.isEmpty()) {
            slots.set(slot, ItemStack.EMPTY);
        }
        return removed;
    }

    public ItemStack extractOutput(int slot, int amount, boolean simulate) {
        return extractFrom(outputBuffer, slot, amount, simulate);
    }

    public int countBuffer(NonNullList<ItemStack> slots, ItemStack target) {
        int total = 0;
        if (target == null || target.isEmpty()) {
            return 0;
        }
        for (ItemStack stack : slots) {
            if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, target)) {
                total += stack.getCount();
            }
        }
        return total;
    }

    public int countInput(ItemStack target) {
        return countBuffer(inputBuffer, target);
    }

    public int countOutput(ItemStack target) {
        return countBuffer(outputBuffer, target);
    }

    public int inputItemCount() {
        int total = 0;
        for (ItemStack stack : inputBuffer) {
            total += stack.getCount();
        }
        return total;
    }

    public int outputItemCount() {
        int total = 0;
        for (ItemStack stack : outputBuffer) {
            total += stack.getCount();
        }
        return total;
    }

    public ItemStack inputAt(int slot) {
        return slot >= 0 && slot < BUFFER_SLOTS ? inputBuffer.get(slot).copy() : ItemStack.EMPTY;
    }

    public ItemStack outputAt(int slot) {
        return slot >= 0 && slot < BUFFER_SLOTS ? outputBuffer.get(slot).copy() : ItemStack.EMPTY;
    }

    /** Direct buffer access for the recipe engine (same package). */
    NonNullList<ItemStack> inputSlots() {
        return inputBuffer;
    }

    NonNullList<ItemStack> outputSlots() {
        return outputBuffer;
    }

    @Override
    public <T> LazyOptional<T> getCapability(@NotNull Capability<T> cap, @Nullable Direction side) {
        if (cap == ForgeCapabilities.ITEM_HANDLER) {
            if (side == null) {
                return frontCap().cast();
            }
            if (side == facing()) {
                return frontCap().cast();
            }
            if (side == facing().getOpposite()) {
                return LazyOptional.empty();
            }
            SideRole role = sideRole(side);
            if (role == SideRole.OFF) {
                return LazyOptional.empty();
            }
            int index = side.ordinal();
            if (sideCaps == null) {
                sideCaps = new LazyOptional[6];
            }
            if (sideCaps[index] == null) {
                final Direction querySide = side;
                sideCaps[index] = LazyOptional.of(() -> new SideHandler(null, querySide));
            }
            return sideCaps[index].cast();
        }
        return super.getCapability(cap, side);
    }

    private LazyOptional<IItemHandler> frontCap() {
        if (frontCap == null) {
            frontCap = LazyOptional.of(() -> outputOnly);
        }
        return frontCap;
    }

    @Override
    public void invalidateCaps() {
        super.invalidateCaps();
        if (frontCap != null) {
            frontCap.invalidate();
            frontCap = null;
        }
        if (sideCaps != null) {
            for (LazyOptional<IItemHandler> cap : sideCaps) {
                if (cap != null) {
                    cap.invalidate();
                }
            }
        }
        sideCaps = null;
    }

    private final class SideHandler implements IItemHandler {
        private final SideRole fixedRole;
        @Nullable
        private final Direction side;

        SideHandler(SideRole fixedRole) {
            this(fixedRole, null);
        }

        SideHandler(@Nullable SideRole fixedRole, @Nullable Direction side) {
            this.fixedRole = fixedRole;
            this.side = side;
        }

        private SideRole role() {
            if (fixedRole != null) {
                return fixedRole;
            }
            return side == null ? SideRole.OUTPUT : sideRole(side);
        }

        @Override
        public int getSlots() {
            SideRole role = role();
            if (role == SideRole.BOTH) {
                return BUFFER_SLOTS * 2;
            }
            return role == SideRole.OFF ? 0 : BUFFER_SLOTS;
        }

        @Override
        public ItemStack getStackInSlot(int slot) {
            SideRole role = role();
            if (role == SideRole.BOTH) {
                return slot < BUFFER_SLOTS ? inputBuffer.get(slot).copy()
                    : slot < BUFFER_SLOTS * 2 ? outputBuffer.get(slot - BUFFER_SLOTS).copy()
                    : ItemStack.EMPTY;
            }
            if (slot < 0 || slot >= BUFFER_SLOTS) {
                return ItemStack.EMPTY;
            }
            if (role == SideRole.INPUT) {
                return inputBuffer.get(slot).copy();
            }
            if (role == SideRole.OUTPUT) {
                return outputBuffer.get(slot).copy();
            }
            return ItemStack.EMPTY;
        }

        @Override
        public ItemStack insertItem(int slot, ItemStack stack, boolean simulate) {
            SideRole role = role();
            if (stack == null || stack.isEmpty()) {
                return ItemStack.EMPTY;
            }
            if (!role.allowsInput()) {
                return stack;
            }
            int index = role == SideRole.BOTH && slot >= BUFFER_SLOTS ? -1 : slot;
            if (index < 0 || index >= BUFFER_SLOTS) {
                return stack;
            }
            return insertIntoSingle(inputBuffer, index, stack, simulate);
        }

        @Override
        public ItemStack extractItem(int slot, int amount, boolean simulate) {
            SideRole role = role();
            if (amount <= 0 || !role.allowsOutput()) {
                return ItemStack.EMPTY;
            }
            int index = role == SideRole.BOTH
                ? (slot >= BUFFER_SLOTS ? slot - BUFFER_SLOTS : -1) : slot;
            if (index < 0 || index >= BUFFER_SLOTS) {
                return ItemStack.EMPTY;
            }
            return extractFrom(outputBuffer, index, amount, simulate);
        }

        @Override
        public int getSlotLimit(int slot) {
            return 64;
        }

        @Override
        public boolean isItemValid(int slot, ItemStack stack) {
            return role().allowsInput() && slot >= 0 && slot < getSlots();
        }
    }

    private static ItemStack insertIntoSingle(NonNullList<ItemStack> buffer, int slot, ItemStack stack,
                                              boolean simulate) {
        ItemStack current = buffer.get(slot);
        int limit = Math.max(1, Math.min(64, stack.getMaxStackSize()));
        if (!current.isEmpty() && !ItemStack.isSameItemSameTags(current, stack)) {
            return stack;
        }
        int room = current.isEmpty() ? limit : Math.max(0, limit - current.getCount());
        int move = Math.min(room, stack.getCount());
        if (move <= 0) {
            return stack;
        }
        if (!simulate) {
            if (current.isEmpty()) {
                buffer.set(slot, stack.copyWithCount(move));
            } else {
                current.grow(move);
            }
        }
        return stack.copyWithCount(stack.getCount() - move);
    }

    // --- Status and lifecycle ------------------------------------------------

    public String statusId() {
        return statusId;
    }

    public String statusDetail() {
        return statusDetail == null ? "" : statusDetail;
    }

    public int progressA() {
        return progressA;
    }

    public int progressB() {
        return progressB;
    }

    public int waitingCount() {
        return waitingCount;
    }

    public long ticksActive() {
        return ticksActive;
    }

    public long inventoryScans() {
        return inventoryScans;
    }

    public void recordInventoryScan() {
        inventoryScans++;
    }

    public void resetDiagnostics() {
        ticksActive = 0;
        inventoryScans = 0;
    }

    public long wakeCount() {
        return wakeCount;
    }

    public long sleepCount() {
        return sleepCount;
    }

    public String lastWakeReason() {
        return lastWakeReason;
    }

    public void setStatus(String id, String detail) {
        String normalizedId = id == null ? "idle" : id;
        String normalizedDetail = detail == null ? "" : detail;
        if (!normalizedId.equals(statusId) || !normalizedDetail.equals(statusDetail)) {
            statusId = normalizedId;
            statusDetail = normalizedDetail;
            setChanged();
        }
    }

    public void setProgress(int a, int b, int waiting) {
        if (progressA != a || progressB != b || waitingCount != waiting) {
            progressA = a;
            progressB = b;
            waitingCount = waiting;
            setChanged();
        }
    }

    public void sync() {
        super.setChanged();
        if (level instanceof ServerLevel server && server.isLoaded(worldPosition)) {
            BlockState state = getBlockState();
            server.sendBlockUpdated(worldPosition, state, state, 3);
        }
    }

    public boolean isAwake() {
        BlockState state = getBlockState();
        return state.getBlock() instanceof AutoCrafterPipeBlock && state.getValue(AutoCrafterPipeBlock.ACTIVE);
    }

    public void wake(ServerLevel server, String reason) {
        if (server == null || !server.isLoaded(worldPosition)) {
            return;
        }
        lastWakeTick = server.getGameTime();
        AutoCrafterEvents.unregister(server, worldPosition);
        if (!isAwake()) {
            wakeCount++;
            lastWakeReason = reason == null ? "" : reason;
            BlockState state = getBlockState();
            if (state.getBlock() instanceof AutoCrafterPipeBlock) {
                server.setBlock(worldPosition, state.setValue(AutoCrafterPipeBlock.ACTIVE, Boolean.TRUE),
                    Block.UPDATE_ALL);
            }
        }
    }

    public void sleep(ServerLevel server) {
        if (server == null || !server.isLoaded(worldPosition)) {
            return;
        }
        if (isAwake()) {
            sleepCount++;
            BlockState state = getBlockState();
            if (state.getBlock() instanceof AutoCrafterPipeBlock) {
                server.setBlock(worldPosition, state.setValue(AutoCrafterPipeBlock.ACTIVE, Boolean.FALSE),
                    Block.UPDATE_ALL);
            }
        }
        AutoCrafterEvents.registerSleeping(server, worldPosition);
    }

    public long lastWakeTick() {
        return lastWakeTick;
    }

    public static void serverTick(Level level, BlockPos pos, BlockState state, AutoCrafterPipeBlockEntity be) {
        if (!(level instanceof ServerLevel server)) {
            return;
        }
        // Forge may hand a ticker the state captured at registration time;
        // always check the live blockstate so resting blocks do no work.
        if (!be.isAwake()) {
            return;
        }
        be.ticksActive++;
        AutoCrafterEngine.tick(server, pos, be);
    }

    public void onNeighborChanged(ServerLevel server, BlockPos fromPos) {
        if (fromPos.equals(controllerPos())) {
            RecipeControllerBlockEntity controller = controller();
            if (controller != null) {
                controller.refreshDetection();
            }
        }
        wake(server, "neighbor");
    }

    public void dropContents(ServerLevel server) {
        if (dropping) {
            return;
        }
        dropping = true;
        try {
            AutoCrafterEngine.onBlockRemoved(server, worldPosition, this);
            for (ItemStack stack : inputBuffer) {
                if (!stack.isEmpty()) {
                    Containers.dropItemStack(server, worldPosition.getX() + 0.5,
                        worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack.copy());
                }
            }
            for (ItemStack stack : outputBuffer) {
                if (!stack.isEmpty()) {
                    Containers.dropItemStack(server, worldPosition.getX() + 0.5,
                        worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5, stack.copy());
                }
            }
            for (int i = 0; i < BUFFER_SLOTS; i++) {
                inputBuffer.set(i, ItemStack.EMPTY);
                outputBuffer.set(i, ItemStack.EMPTY);
            }
        } finally {
            dropping = false;
        }
    }

    // --- NBT ----------------------------------------------------------------

    @Override
    protected void saveAdditional(CompoundTag tag) {
        super.saveAdditional(tag);
        byte[] roles = new byte[6];
        for (int i = 0; i < 6; i++) {
            SideRole role = sideRoles[i] == null ? SideRole.INPUT : sideRoles[i];
            roles[i] = (byte) role.ordinal();
        }
        tag.putByteArray("SideRoles", roles);
        ensureRecipes();
        ListTag recipeList = new ListTag();
        for (int i = 0; i < recipes.length; i++) {
            if (recipes[i] != null) {
                CompoundTag entry = recipes[i].save();
                entry.putByte("Slot", (byte) i);
                recipeList.add(entry);
            }
        }
        tag.put("Recipes", recipeList);
        tag.put("Input", saveBuffer(inputBuffer));
        tag.put("Output", saveBuffer(outputBuffer));
        tag.putString("Status", statusId);
        tag.putString("StatusDetail", statusDetail);
        if (activeBatch != null) {
            tag.put("ActiveBatch", activeBatch.save());
        }
    }

    private static ListTag saveBuffer(NonNullList<ItemStack> buffer) {
        ListTag list = new ListTag();
        for (int i = 0; i < buffer.size(); i++) {
            ItemStack stack = buffer.get(i);
            if (!stack.isEmpty()) {
                CompoundTag entry = stack.save(new CompoundTag());
                entry.putByte("Slot", (byte) i);
                list.add(entry);
            }
        }
        return list;
    }

    private static void loadBuffer(NonNullList<ItemStack> buffer, ListTag list) {
        for (int i = 0; i < buffer.size(); i++) {
            buffer.set(i, ItemStack.EMPTY);
        }
        for (int i = 0; i < list.size(); i++) {
            CompoundTag entry = list.getCompound(i);
            int slot = entry.getByte("Slot") & 0xFF;
            if (slot >= 0 && slot < buffer.size()) {
                buffer.set(slot, ItemStack.of(entry));
            }
        }
    }

    @Override
    public void load(CompoundTag tag) {
        super.load(tag);
        for (Direction direction : Direction.values()) {
            sideRoles[direction.ordinal()] = SideRole.INPUT;
        }
        if (tag.contains("SideRoles", Tag.TAG_BYTE_ARRAY)) {
            byte[] roles = tag.getByteArray("SideRoles");
            for (int i = 0; i < Math.min(6, roles.length); i++) {
                int ordinal = roles[i] & 0xFF;
                SideRole[] all = SideRole.values();
                sideRoles[i] = ordinal < all.length ? all[ordinal] : SideRole.INPUT;
            }
        }
        sideRoles[facing().ordinal()] = SideRole.OFF;
        sideRoles[facing().getOpposite().ordinal()] = SideRole.OFF;
        ensureRecipes();
        for (int i = 0; i < recipes.length; i++) {
            recipes[i] = null;
        }
        ListTag recipeList = tag.getList("Recipes", Tag.TAG_COMPOUND);
        for (int i = 0; i < recipeList.size(); i++) {
            CompoundTag entry = recipeList.getCompound(i);
            int slot = entry.getByte("Slot") & 0xFF;
            if (slot >= 0 && slot < recipes.length) {
                recipes[slot] = AutoCrafterRecipe.load(entry);
            }
        }
        loadBuffer(inputBuffer, tag.getList("Input", Tag.TAG_COMPOUND));
        loadBuffer(outputBuffer, tag.getList("Output", Tag.TAG_COMPOUND));
        statusId = tag.contains("Status", Tag.TAG_STRING) ? tag.getString("Status") : "idle";
        statusDetail = tag.getString("StatusDetail");
        activeBatch = tag.contains("ActiveBatch", Tag.TAG_COMPOUND)
            ? CraftBatch.load(tag.getCompound("ActiveBatch")) : null;
        AutoCrafterEngine.onBlockLoaded(this);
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
