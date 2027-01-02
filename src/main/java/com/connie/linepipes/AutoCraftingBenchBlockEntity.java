package com.connie.linepipes;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.NonNullList;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.Container;
import net.minecraft.world.Containers;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.player.StackedContents;
import net.minecraft.world.inventory.CraftingContainer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.CraftingRecipe;
import net.minecraft.world.item.crafting.CustomRecipe;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.crafting.RecipeType;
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
 * Banca automática física (H9-F1): cuadrícula fantasma 3x3, entrada real de
 * ingredientes y salida real de resultados, expuestas como un único
 * {@link IItemHandler} con roles por ranura:
 * <ul>
 *   <li>las 9 ranuras de entrada aceptan solo ingredientes de la receta y
 *       nunca se extraen por puertos;</li>
 *   <li>las 18 ranuras de salida extraen resultados/restos y nunca aceptan
 *       inserciones externas;</li>
 *   <li>el patrón fantasma no forma parte del handler.</li>
 * </ul>
 * Así cualquier puerto de LinePipes reutiliza su flecha/modo: insertar en la
 * banca llena la entrada; extraer de la banca saca la salida.
 */
public class AutoCraftingBenchBlockEntity extends BlockEntity {
    public static final int DATA_STATUS = 0;
    public static final int DATA_PROGRESS = 1;
    public static final int DATA_CRAFT_TICKS = 2;
    public static final int DATA_TARGET = 3;
    public static final int DATA_STOCK = 4;
    public static final int DATA_STOCK_KNOWN = 5;
    public static final int DATA_REDSTONE = 6;
    public static final int DATA_CONTINUOUS = 7;
    public static final int DATA_REDSTONE_POWERED = 8;
    public static final int DATA_COUNT = 9;
    /** Version NBT con 4 entrada / 2 salida y PendingDrops (1.3.1). */
    private static final int STORAGE_VERSION = 2;
    /** Rango valido del objetivo de existencias (sincronizado como short). */
    public static final int TARGET_MIN = 1;
    public static final int TARGET_MAX = 32767;

    private final AutoCraftingBenchDefinition definition = AutoCraftingBenchDefinition.BASE;
    private final BenchPattern pattern;
    private final NonNullList<ItemStack> input;
    private final NonNullList<ItemStack> output;
    private final BenchItemHandler handler = new BenchItemHandler();
    private final LazyOptional<IItemHandler> itemCapability = LazyOptional.of(() -> handler);
    private final PatternCraftingInput craftInput = new PatternCraftingInput();
    /** 1.3.0: sobrantes de la migracion a 4/2 que aun no se han soltado al suelo. */
    private final List<ItemStack> pendingDrops = new ArrayList<>();

    @Nullable
    private Recipe<CraftingContainer> recipe;
    private String recipeId = "";
    private ItemStack preview = ItemStack.EMPTY;
    private boolean unsupportedRecipe;
    private boolean recipeDirty = true;
    private boolean patternDirty = true;
    private long lastRecipeCheckTick = Long.MIN_VALUE;
    private int progress;
    private BenchStatus status = BenchStatus.NO_RECIPE;
    private int progressSerial;

    /* H9-F2: objetivo, existencias y redstone. */
    private int target = 64;
    @Nullable
    private BenchRedstoneMode redstoneMode = BenchRedstoneMode.REQUIRE_ON;
    private boolean continuous;
    private long stockCacheTick = Long.MIN_VALUE;
    private int cachedStock;
    private boolean cachedStockComplete = true;

    private final Runnable patternChanged = () -> {
        patternDirty = true;
        recipeDirty = true;
        preview = ItemStack.EMPTY;
        progress = 0;
        markChanged();
    };

    public AutoCraftingBenchBlockEntity(BlockPos pos, BlockState state) {
        super(LinePipes.AUTO_CRAFTING_BENCH_ENTITY.get(), pos, state);
        this.pattern = new BenchPattern(patternChanged);
        this.input = NonNullList.withSize(definition.inputSlots(), ItemStack.EMPTY);
        this.output = NonNullList.withSize(definition.outputSlots(), ItemStack.EMPTY);
    }

    public AutoCraftingBenchDefinition definition() {
        return definition;
    }

    public BenchPattern pattern() {
        return pattern;
    }

    public int progress() {
        return progress;
    }

    public int target() {
        return target;
    }

    public boolean continuous() {
        return continuous;
    }

    public BenchRedstoneMode redstoneMode() {
        return redstoneMode == null ? BenchRedstoneMode.REQUIRE_ON : redstoneMode;
    }

    public String recipeId() {
        return recipeId;
    }

    public BenchStatus status() {
        return status;
    }

    public int stock() {
        return cachedStock;
    }

    public boolean stockKnown() {
        return cachedStockComplete;
    }

    @Nullable
    public Recipe<CraftingContainer> currentRecipe() {
        return recipe;
    }

    public ItemStack previewResult() {
        return preview.isEmpty() ? ItemStack.EMPTY : preview.copy();
    }

    @Override
    public <T> LazyOptional<T> getCapability(@NotNull Capability<T> cap, @Nullable Direction side) {
        if (cap == ForgeCapabilities.ITEM_HANDLER) {
            return itemCapability.cast();
        }
        return super.getCapability(cap, side);
    }

    @Override
    public void invalidateCaps() {
        super.invalidateCaps();
        itemCapability.invalidate();
    }

    private void markChanged() {
        super.setChanged();
    }

    /** Solo se llama cuando cambia el patrón. */
    public void onPatternChanged() {
        patternDirty = true;
        recipeDirty = true;
        progress = 0;
        markChanged();
    }

    // --- Resolución de receta ------------------------------------------------

    private void resolveRecipe(ServerLevel level) {
        Recipe<CraftingContainer> best = null;
        ResourceLocation bestId = null;
        boolean specialMatch = false;
        if (!pattern.isEmpty()) {
            List<Recipe<CraftingContainer>> recipes = new ArrayList<>();
            for (CraftingRecipe candidate : level.getRecipeManager()
                .getAllRecipesFor(RecipeType.CRAFTING)) {
                recipes.add(candidate);
            }
            recipes.sort(Comparator.comparing(r -> {
                ResourceLocation id = r.getId();
                return id == null ? "" : id.toString();
            }));
            for (Recipe<CraftingContainer> candidate : recipes) {
                boolean special = candidate.isSpecial() || candidate instanceof CustomRecipe;
                try {
                    if (special) {
                        if (!specialMatch && candidate.matches(craftInput, level)) {
                            specialMatch = true;
                        }
                        continue;
                    }
                    if (!candidate.matches(craftInput, level)) {
                        continue;
                    }
                    ItemStack result = candidate.getResultItem(level.registryAccess());
                    if (result == null || result.isEmpty()) {
                        continue;
                    }
                    ResourceLocation id = candidate.getId();
                    if (best == null || (id != null
                        && (bestId == null || id.toString().compareTo(bestId.toString()) < 0))) {
                        best = candidate;
                        bestId = id;
                    }
                } catch (RuntimeException ignored) {
                    // Una receta de otro mod incompatible no debe romper la banca.
                }
            }
        }
        recipe = best;
        recipeId = best == null || best.getId() == null ? "" : best.getId().toString();
        unsupportedRecipe = best == null && specialMatch;
        preview = best == null ? ItemStack.EMPTY
            : best.getResultItem(level.registryAccess()).copy();
        recipeDirty = false;
        patternDirty = false;
        lastRecipeCheckTick = level.getGameTime();
    }

    private void ensureRecipe(ServerLevel level) {
        long now = level.getGameTime();
        boolean periodic = now % 20L == 0L && lastRecipeCheckTick != now;
        if (recipeDirty || patternDirty || periodic) {
            resolveRecipe(level);
        }
    }

    private List<Requirement> requirements() {
        List<Requirement> out = new ArrayList<>();
        if (recipe == null) {
            return out;
        }
        for (int i = 0; i < BenchPattern.SIZE; i++) {
            ItemStack stack = pattern.recipeItem(i);
            if (stack.isEmpty()) {
                continue;
            }
            boolean merged = false;
            for (int j = 0; j < out.size(); j++) {
                Requirement req = out.get(j);
                if (ItemStack.isSameItemSameTags(req.key, stack)) {
                    out.set(j, new Requirement(req.key, req.count + 1));
                    merged = true;
                    break;
                }
            }
            if (!merged) {
                out.add(new Requirement(stack.copyWithCount(1), 1));
            }
        }
        return out;
    }

    private record Requirement(ItemStack key, int count) {
    }

    private int countInput(ItemStack key) {
        int total = 0;
        for (ItemStack stack : input) {
            if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, key)) {
                total += stack.getCount();
            }
        }
        return total;
    }

    public boolean hasIngredients() {
        for (Requirement req : requirements()) {
            if (countInput(req.key) < req.count) {
                return false;
            }
        }
        return recipe != null;
    }

    /** True si el stack es un ingrediente de la receta actual y no su producto. */
    public boolean acceptsIngredient(ItemStack stack) {
        if (stack == null || stack.isEmpty() || recipe == null) {
            return false;
        }
        if (!preview.isEmpty() && ItemStack.isSameItemSameTags(preview, stack)) {
            return false; // una banca nunca reinserta su propio producto en la entrada
        }
        for (Requirement req : requirements()) {
            if (ItemStack.isSameItemSameTags(req.key, stack)) {
                return true;
            }
        }
        return false;
    }

    public boolean canGuiPlace(int slot, ItemStack stack) {
        if (slot < 0 || slot >= input.size() || !acceptsIngredient(stack)) {
            return false;
        }
        ItemStack current = input.get(slot);
        if (!current.isEmpty() && !ItemStack.isSameItemSameTags(current, stack)) {
            return false;
        }
        int others = 0;
        for (int i = 0; i < input.size(); i++) {
            if (i == slot) {
                continue;
            }
            ItemStack other = input.get(i);
            if (!other.isEmpty() && ItemStack.isSameItemSameTags(other, stack)) {
                others += other.getCount();
            }
        }
        int merged = stack.getCount();
        if (!current.isEmpty()) {
            merged = Math.min(stack.getMaxStackSize(), current.getCount() + stack.getCount());
        }
        return others + merged <= definition.ingredientCapacity();
    }

    private int insertInputSlot(int slot, ItemStack stack, boolean simulate) {
        if (slot < 0 || slot >= input.size() || stack == null || stack.isEmpty()
            || !acceptsIngredient(stack)) {
            return 0;
        }
        ItemStack current = input.get(slot);
        if (!current.isEmpty() && !ItemStack.isSameItemSameTags(current, stack)) {
            return 0;
        }
        int total = countInput(stack);
        int capacityLeft = definition.ingredientCapacity() - total;
        if (capacityLeft <= 0) {
            return 0;
        }
        int limit = Math.min(64, stack.getMaxStackSize());
        int roomSlot = current.isEmpty() ? limit : limit - current.getCount();
        int accepted = Math.min(stack.getCount(), Math.min(roomSlot, capacityLeft));
        if (accepted <= 0) {
            return 0;
        }
        if (!simulate) {
            if (current.isEmpty()) {
                input.set(slot, stack.copyWithCount(accepted));
            } else {
                current.grow(accepted);
            }
            markChanged();
        }
        return accepted;
    }

    private ItemStack removeInputKey(ItemStack key, int amount) {
        int left = amount;
        for (int i = 0; i < input.size() && left > 0; i++) {
            ItemStack stack = input.get(i);
            if (stack.isEmpty() || !ItemStack.isSameItemSameTags(stack, key)) {
                continue;
            }
            int take = Math.min(left, stack.getCount());
            stack.shrink(take);
            if (stack.isEmpty()) {
                input.set(i, ItemStack.EMPTY);
            }
            left -= take;
        }
        return left == 0 ? ItemStack.EMPTY : ItemStack.EMPTY;
    }

    // --- Salida ---------------------------------------------------------------

    private static List<ItemStack> copyStacks(NonNullList<ItemStack> slots) {
        List<ItemStack> copies = new ArrayList<>(slots.size());
        for (ItemStack stack : slots) {
            copies.add(stack.copy());
        }
        return copies;
    }

    private static ItemStack insertInto(List<ItemStack> slots, ItemStack stack) {
        ItemStack remaining = stack.copy();
        if (remaining.isEmpty()) {
            return ItemStack.EMPTY;
        }
        for (int i = 0; i < slots.size() && !remaining.isEmpty(); i++) {
            ItemStack current = slots.get(i);
            if (!current.isEmpty() && ItemStack.isSameItemSameTags(current, remaining)) {
                int limit = Math.min(64, current.getMaxStackSize());
                int move = Math.min(remaining.getCount(), limit - current.getCount());
                if (move > 0) {
                    current.grow(move);
                    remaining.shrink(move);
                    slots.set(i, current);
                }
            }
        }
        for (int i = 0; i < slots.size() && !remaining.isEmpty(); i++) {
            ItemStack current = slots.get(i);
            if (current.isEmpty()) {
                int move = Math.min(remaining.getCount(), Math.min(64, remaining.getMaxStackSize()));
                slots.set(i, remaining.copyWithCount(move));
                remaining.shrink(move);
            }
        }
        return remaining;
    }

    private boolean canAcceptOutputs(List<ItemStack> stacks) {
        List<ItemStack> simulation = copyStacks(output);
        for (ItemStack stack : stacks) {
            if (stack == null || stack.isEmpty()) {
                continue;
            }
            if (!insertInto(simulation, stack).isEmpty()) {
                return false;
            }
        }
        return true;
    }

    private void insertOutputs(List<ItemStack> stacks) {
        List<ItemStack> live = new ArrayList<>(output.size());
        for (ItemStack stack : output) {
            live.add(stack);
        }
        for (ItemStack stack : stacks) {
            if (stack == null || stack.isEmpty()) {
                continue;
            }
            insertInto(live, stack);
        }
        for (int i = 0; i < output.size(); i++) {
            output.set(i, live.get(i));
        }
    }

    public boolean outputHasSpaceForCraft() {
        if (recipe == null) {
            return false;
        }
        return canAcceptOutputs(craftOutputs());
    }

    private List<ItemStack> craftOutputs() {
        List<ItemStack> out = new ArrayList<>();
        if (recipe == null) {
            return out;
        }
        ItemStack result = recipe.getResultItem(level.registryAccess());
        if (result == null || result.isEmpty()) {
            return out;
        }
        out.add(result.copy());
        NonNullList<ItemStack> remaining = recipe.getRemainingItems(craftInput);
        for (ItemStack stack : remaining) {
            if (stack != null && !stack.isEmpty()) {
                out.add(stack.copy());
            }
        }
        return out;
    }

    // --- Tick y fabricación ------------------------------------------------

    public static void serverTick(Level level, BlockPos pos, BlockState state,
                                  AutoCraftingBenchBlockEntity bench) {
        if (!(level instanceof ServerLevel server)) {
            return;
        }
        bench.tick(server, pos);
    }

    private void tick(ServerLevel level, BlockPos pos) {
        dropPending(level, pos);
        ensureRecipe(level);
        boolean powered = level.getBestNeighborSignal(pos) > 0;
        boolean working = false;
        BenchStatus next;
        if (pattern.isEmpty()) {
            next = BenchStatus.NO_RECIPE;
        } else if (recipe == null) {
            next = unsupportedRecipe ? BenchStatus.UNSUPPORTED_RECIPE : BenchStatus.INVALID_RECIPE;
        } else if (!redstoneEnabled(powered)) {
            next = BenchStatus.REDSTONE_OFF;
        } else {
            long now = level.getGameTime();
            if (stockCacheTick == Long.MIN_VALUE || now - stockCacheTick >= 10L) {
                refreshStock(level, pos);
                stockCacheTick = now;
            }
            if (!continuous && !cachedStockComplete) {
                next = BenchStatus.WAITING_CHUNKS;
            } else if (!continuous && cachedStock >= target) {
                next = BenchStatus.TARGET_REACHED;
            } else if (!hasIngredients()) {
                next = BenchStatus.MISSING_INGREDIENTS;
            } else if (!canAcceptOutputs(craftOutputs())) {
                next = BenchStatus.OUTPUT_FULL;
            } else {
                next = BenchStatus.CRAFTING;
                working = true;
            }
        }
        status = next;
        if (working) {
            progress++;
            if (progress >= definition.craftTicks()) {
                if (!continuous) {
                    // Revalidar existencias y rutas justo antes de consumir:
                    // otra banca pudo alcanzar el objetivo o un chunk pudo descargarse.
                    refreshStock(level, pos);
                    stockCacheTick = level.getGameTime();
                    if (!cachedStockComplete) {
                        status = BenchStatus.WAITING_CHUNKS;
                        progress = 0;
                        markChanged();
                        setActive(level, pos, false);
                        return;
                    }
                    if (cachedStock >= target) {
                        status = BenchStatus.TARGET_REACHED;
                        progress = 0;
                        markChanged();
                        setActive(level, pos, false);
                        return;
                    }
                }
                progress = 0;
                if (craftOnce(level, pos)) {
                    stockCacheTick = Long.MIN_VALUE;
                }
            }
            markChanged();
            progressSerial++;
        }
        setActive(level, pos, working);
    }

    private void refreshStock(ServerLevel level, BlockPos pos) {
        StockCounter.Result result = StockCounter.count(level, pos, this, preview);
        cachedStock = result.count();
        cachedStockComplete = result.complete();
    }

    private boolean redstoneEnabled(boolean powered) {
        return redstoneMode().enabled(powered);
    }

    private boolean craftOnce(ServerLevel level, BlockPos pos) {
        if (recipe == null) {
            return false;
        }
        List<ItemStack> outputs = craftOutputs();
        if (outputs.isEmpty() || !canAcceptOutputs(outputs) || !hasIngredients()) {
            return false;
        }
        List<Requirement> reqs = requirements();
        for (Requirement req : reqs) {
            if (countInput(req.key) < req.count) {
                return false;
            }
        }
        for (Requirement req : reqs) {
            int left = req.count;
            for (int i = 0; i < input.size() && left > 0; i++) {
                ItemStack stack = input.get(i);
                if (stack.isEmpty() || !ItemStack.isSameItemSameTags(stack, req.key)) {
                    continue;
                }
                int take = Math.min(left, stack.getCount());
                stack.shrink(take);
                if (stack.isEmpty()) {
                    input.set(i, ItemStack.EMPTY);
                }
                left -= take;
            }
            if (left > 0) {
                return false; // no debería ocurrir tras comprobar; nunca consume a medias
            }
        }
        insertOutputs(outputs);
        level.playSound(null, pos, SoundEvents.UI_CARTOGRAPHY_TABLE_TAKE_RESULT,
            SoundSource.BLOCKS, 0.6F, 1.0F);
        markChanged();
        return true;
    }

    private void setActive(ServerLevel level, BlockPos pos, boolean activeNow) {
        BlockState state = getBlockState();
        if (!(state.getBlock() instanceof AutoCraftingBenchBlock)
            || !state.hasProperty(AutoCraftingBenchBlock.ACTIVE)) {
            return;
        }
        if (state.getValue(AutoCraftingBenchBlock.ACTIVE) != activeNow) {
            level.setBlock(pos, state.setValue(AutoCraftingBenchBlock.ACTIVE, activeNow),
                Block.UPDATE_ALL);
        }
    }

    // --- Existencias (H9-F2) -------------------------------------------------

    public void invalidateStockCache() {
        stockCacheTick = Long.MIN_VALUE;
    }

    // --- Ajustes --------------------------------------------------------------

    public boolean setTarget(int value) {
        if (value < TARGET_MIN || value > TARGET_MAX) {
            return false;
        }
        target = value;
        invalidateStockCache();
        markChanged();
        return true;
    }

    /** Ajusta al rango valido en lugar de rechazar (campo de texto de la GUI). */
    public boolean setTargetClamped(int value) {
        int clamped = Math.max(TARGET_MIN, Math.min(TARGET_MAX, value));
        return setTarget(clamped);
    }

    public void cycleRedstoneMode() {
        redstoneMode = redstoneMode().next();
        invalidateStockCache();
        markChanged();
    }

    public void setRedstoneMode(BenchRedstoneMode mode) {
        if (mode != null) {
            redstoneMode = mode;
            invalidateStockCache();
            markChanged();
        }
    }

    public void setContinuous(boolean value) {
        continuous = value;
        invalidateStockCache();
        markChanged();
    }

    // --- Contenedores GUI e IItemHandler -------------------------------------

    private final class InputContainer implements Container {
        @Override
        public int getContainerSize() {
            return input.size();
        }

        @Override
        public boolean isEmpty() {
            for (ItemStack stack : input) {
                if (!stack.isEmpty()) {
                    return false;
                }
            }
            return true;
        }

        @Override
        public ItemStack getItem(int slot) {
            if (slot < 0 || slot >= input.size()) {
                return ItemStack.EMPTY;
            }
            return input.get(slot).copy();
        }

        @Override
        public ItemStack removeItem(int slot, int amount) {
            if (slot < 0 || slot >= input.size() || amount <= 0) {
                return ItemStack.EMPTY;
            }
            ItemStack stack = input.get(slot);
            if (stack.isEmpty()) {
                return ItemStack.EMPTY;
            }
            int take = Math.min(amount, stack.getCount());
            ItemStack removed = stack.split(take);
            if (stack.isEmpty()) {
                input.set(slot, ItemStack.EMPTY);
            }
            markChanged();
            return removed;
        }

        @Override
        public ItemStack removeItemNoUpdate(int slot) {
            if (slot < 0 || slot >= input.size()) {
                return ItemStack.EMPTY;
            }
            ItemStack removed = input.get(slot);
            input.set(slot, ItemStack.EMPTY);
            return removed;
        }

        @Override
        public void setItem(int slot, ItemStack stack) {
            if (slot < 0 || slot >= input.size()) {
                return;
            }
            if (stack == null || stack.isEmpty()) {
                input.set(slot, ItemStack.EMPTY);
                markChanged();
                return;
            }
            if (!acceptsIngredient(stack)) {
                return;
            }
            int others = 0;
            for (int i = 0; i < input.size(); i++) {
                if (i != slot) {
                    ItemStack other = input.get(i);
                    if (!other.isEmpty() && ItemStack.isSameItemSameTags(other, stack)) {
                        others += other.getCount();
                    }
                }
            }
            int allowed = Math.min(stack.getCount(), definition.ingredientCapacity() - others);
            if (allowed <= 0) {
                return;
            }
            allowed = Math.min(allowed, Math.min(64, stack.getMaxStackSize()));
            input.set(slot, stack.copyWithCount(allowed));
            markChanged();
        }

        @Override
        public int getMaxStackSize() {
            return 64;
        }

        @Override
        public void setChanged() {
            markChanged();
        }

        @Override
        public boolean stillValid(Player player) {
            return true;
        }

        @Override
        public void clearContent() {
            for (int i = 0; i < input.size(); i++) {
                input.set(i, ItemStack.EMPTY);
            }
            markChanged();
        }
    }

    private final class OutputContainer implements Container {
        @Override
        public int getContainerSize() {
            return output.size();
        }

        @Override
        public boolean isEmpty() {
            for (ItemStack stack : output) {
                if (!stack.isEmpty()) {
                    return false;
                }
            }
            return true;
        }

        @Override
        public ItemStack getItem(int slot) {
            if (slot < 0 || slot >= output.size()) {
                return ItemStack.EMPTY;
            }
            return output.get(slot).copy();
        }

        @Override
        public ItemStack removeItem(int slot, int amount) {
            if (slot < 0 || slot >= output.size() || amount <= 0) {
                return ItemStack.EMPTY;
            }
            ItemStack stack = output.get(slot);
            if (stack.isEmpty()) {
                return ItemStack.EMPTY;
            }
            int take = Math.min(amount, stack.getCount());
            ItemStack removed = stack.split(take);
            if (stack.isEmpty()) {
                output.set(slot, ItemStack.EMPTY);
            }
            invalidateStockCache();
            markChanged();
            return removed;
        }

        @Override
        public ItemStack removeItemNoUpdate(int slot) {
            if (slot < 0 || slot >= output.size()) {
                return ItemStack.EMPTY;
            }
            ItemStack removed = output.get(slot);
            output.set(slot, ItemStack.EMPTY);
            return removed;
        }

        @Override
        public void setItem(int slot, ItemStack stack) {
            if (slot < 0 || slot >= output.size()) {
                return;
            }
            // La salida nunca recibe inserciones (solo el crafteo escribe en ella).
            if (stack == null || stack.isEmpty()) {
                output.set(slot, ItemStack.EMPTY);
                markChanged();
            }
        }

        @Override
        public int getMaxStackSize() {
            return 64;
        }

        @Override
        public void setChanged() {
            invalidateStockCache();
            markChanged();
        }

        @Override
        public boolean stillValid(Player player) {
            return true;
        }

        @Override
        public void clearContent() {
            for (int i = 0; i < output.size(); i++) {
                output.set(i, ItemStack.EMPTY);
            }
            invalidateStockCache();
            markChanged();
        }
    }

    private final InputContainer inputContainer = new InputContainer();
    private final OutputContainer outputContainer = new OutputContainer();

    public Container inputContainer() {
        return inputContainer;
    }

    public Container outputContainer() {
        return outputContainer;
    }

    public int inputSlotCount() {
        return input.size();
    }

    public int outputSlotCount() {
        return output.size();
    }

    public ItemStack inputSlot(int slot) {
        return slot >= 0 && slot < input.size() ? input.get(slot).copy() : ItemStack.EMPTY;
    }

    public ItemStack outputSlot(int slot) {
        return slot >= 0 && slot < output.size() ? output.get(slot).copy() : ItemStack.EMPTY;
    }

    /** Unidades de `target` en la entrada real de esta banca (destino de otra banca). */
    public int countInputItems(ItemStack target) {
        if (target == null || target.isEmpty()) {
            return 0;
        }
        int total = 0;
        for (ItemStack stack : input) {
            if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, target)) {
                total += stack.getCount();
            }
        }
        return total;
    }

    public int countOutputItems(ItemStack target) {
        if (target == null || target.isEmpty()) {
            return 0;
        }
        int total = 0;
        for (ItemStack stack : output) {
            if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, target)) {
                total += stack.getCount();
            }
        }
        return total;
    }

    public void clearRealContents() {
        for (int i = 0; i < input.size(); i++) {
            input.set(i, ItemStack.EMPTY);
        }
        for (int i = 0; i < output.size(); i++) {
            output.set(i, ItemStack.EMPTY);
        }
        pendingDrops.clear();
        invalidateStockCache();
        markChanged();
    }

    /** Puente para menús: escribir un fantasma en el patrón. */
    public void setPatternSlot(int slot, ItemStack stack) {
        pattern.setItem(slot, stack);
    }

    private final class BenchItemHandler implements IItemHandler {
        @Override
        public int getSlots() {
            return input.size() + output.size();
        }

        @Override
        public ItemStack getStackInSlot(int slot) {
            if (slot < 0 || slot >= input.size() + output.size()) {
                return ItemStack.EMPTY;
            }
            return slot < input.size() ? input.get(slot).copy()
                : output.get(slot - input.size()).copy();
        }

        @Override
        public ItemStack insertItem(int slot, ItemStack stack, boolean simulate) {
            if (slot < 0 || slot >= input.size()) {
                return stack;
            }
            int accepted = insertInputSlot(slot, stack, simulate);
            if (accepted <= 0) {
                return stack;
            }
            return stack.copyWithCount(stack.getCount() - accepted);
        }

        @Override
        public ItemStack extractItem(int slot, int amount, boolean simulate) {
            if (slot < input.size() || slot >= input.size() + output.size() || amount <= 0) {
                return ItemStack.EMPTY;
            }
            int index = slot - input.size();
            ItemStack current = output.get(index);
            if (current.isEmpty()) {
                return ItemStack.EMPTY;
            }
            int take = Math.min(amount, current.getCount());
            if (take <= 0) {
                return ItemStack.EMPTY;
            }
            if (!simulate) {
                ItemStack removed = current.split(take);
                if (current.isEmpty()) {
                    output.set(index, ItemStack.EMPTY);
                }
                invalidateStockCache();
                markChanged();
                return removed;
            }
            return current.copyWithCount(take);
        }

        @Override
        public int getSlotLimit(int slot) {
            return 64;
        }

        @Override
        public boolean isItemValid(int slot, ItemStack stack) {
            if (slot < 0 || slot >= input.size()) {
                return false;
            }
            if (!acceptsIngredient(stack)) {
                return false;
            }
            return countInput(stack) < definition.ingredientCapacity();
        }
    }

    /** Vista de solo lectura del patrón como CraftingContainer 3x3. */
    private final class PatternCraftingInput implements CraftingContainer {
        @Override
        public int getWidth() {
            return 3;
        }

        @Override
        public int getHeight() {
            return 3;
        }

        @Override
        public List<ItemStack> getItems() {
            List<ItemStack> list = new ArrayList<>(BenchPattern.SIZE);
            for (int i = 0; i < BenchPattern.SIZE; i++) {
                list.add(pattern.recipeItem(i));
            }
            return list;
        }

        @Override
        public int getContainerSize() {
            return BenchPattern.SIZE;
        }

        @Override
        public boolean isEmpty() {
            return pattern.isEmpty();
        }

        @Override
        public ItemStack getItem(int slot) {
            return pattern.recipeItem(slot);
        }

        @Override
        public ItemStack removeItem(int slot, int amount) {
            return ItemStack.EMPTY;
        }

        @Override
        public ItemStack removeItemNoUpdate(int slot) {
            return ItemStack.EMPTY;
        }

        @Override
        public void setItem(int slot, ItemStack stack) {
        }

        @Override
        public void setChanged() {
        }

        @Override
        public boolean stillValid(Player player) {
            return true;
        }

        @Override
        public void clearContent() {
        }

        @Override
        public void fillStackedContents(StackedContents contents) {
            for (int i = 0; i < BenchPattern.SIZE; i++) {
                ItemStack stack = pattern.recipeItem(i);
                if (!stack.isEmpty()) {
                    contents.accountSimpleStack(stack);
                }
            }
        }
    }

    // --- NBT y migracion 1.3.0 (9/18 -> 4/2) -------------------------------

    private record SlotStack(int slot, ItemStack stack) {
    }

    private static int stackLimit(ItemStack stack) {
        return Math.max(1, Math.min(64, stack.getMaxStackSize()));
    }

    /** Agrega una pila agrupando por tipo+NBT hasta el tope real de cada item. */
    private static void addMerged(List<ItemStack> out, ItemStack stack) {
        if (stack == null || stack.isEmpty()) {
            return;
        }
        ItemStack remaining = stack.copy();
        for (ItemStack existing : out) {
            if (remaining.isEmpty()) {
                break;
            }
            if (ItemStack.isSameItemSameTags(existing, remaining)) {
                int room = stackLimit(existing) - existing.getCount();
                if (room > 0) {
                    int move = Math.min(room, remaining.getCount());
                    existing.grow(move);
                    remaining.shrink(move);
                }
            }
        }
        while (!remaining.isEmpty()) {
            int take = Math.min(stackLimit(remaining), remaining.getCount());
            out.add(remaining.copyWithCount(take));
            remaining.shrink(take);
        }
    }

    private static List<ItemStack> collapse(List<SlotStack> entries) {
        List<SlotStack> sorted = new ArrayList<>(entries);
        sorted.sort(Comparator.comparingInt(SlotStack::slot));
        List<ItemStack> merged = new ArrayList<>();
        for (SlotStack entry : sorted) {
            addMerged(merged, entry.stack());
        }
        return merged;
    }

    /** Coloca en las ranuras agrupando con lo compatible; devuelve lo que no cupo. */
    private static ItemStack placeInSlots(NonNullList<ItemStack> slots, ItemStack stack) {
        ItemStack remaining = stack.copy();
        for (int i = 0; i < slots.size() && !remaining.isEmpty(); i++) {
            ItemStack current = slots.get(i);
            if (!current.isEmpty() && ItemStack.isSameItemSameTags(current, remaining)) {
                int room = stackLimit(current) - current.getCount();
                if (room > 0) {
                    int move = Math.min(room, remaining.getCount());
                    current.grow(move);
                    remaining.shrink(move);
                }
            }
        }
        for (int i = 0; i < slots.size() && !remaining.isEmpty(); i++) {
            if (slots.get(i).isEmpty()) {
                int move = Math.min(stackLimit(remaining), remaining.getCount());
                slots.set(i, remaining.copyWithCount(move));
                remaining.shrink(move);
            }
        }
        return remaining;
    }

    private static List<SlotStack> readEntries(CompoundTag parent, String key) {
        List<SlotStack> entries = new ArrayList<>();
        if (parent == null || !parent.contains(key, Tag.TAG_LIST)) {
            return entries;
        }
        ListTag list = parent.getList(key, Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size(); i++) {
            CompoundTag entry = list.getCompound(i);
            int slot = entry.contains("Slot", Tag.TAG_BYTE) ? entry.getByte("Slot") & 0xFF : i;
            ItemStack stack = ItemStack.of(entry);
            if (!stack.isEmpty()) {
                entries.add(new SlotStack(slot, stack));
            }
        }
        return entries;
    }

    private void migrateLegacy(List<SlotStack> rawInput, List<SlotStack> rawOutput,
                               List<ItemStack> overflow) {
        for (int i = 0; i < input.size(); i++) {
            input.set(i, ItemStack.EMPTY);
        }
        for (int i = 0; i < output.size(); i++) {
            output.set(i, ItemStack.EMPTY);
        }
        // Entrada: agrupa por tipo+NBT y respeta el tope de 64 por ingrediente y el de pila.
        for (ItemStack stack : collapse(rawInput)) {
            int total = countInput(stack);
            int allowed = Math.max(0, Math.min(stack.getCount(),
                definition.ingredientCapacity() - total));
            ItemStack left = stack;
            if (allowed > 0) {
                left = placeInSlots(input, stack.copyWithCount(allowed));
            }
            addMerged(overflow, left);
        }
        // Salida: agrupa por tipo+NBT en sus 2 ranuras; el resto queda pendiente.
        for (ItemStack stack : collapse(rawOutput)) {
            ItemStack left = placeInSlots(output, stack);
            addMerged(overflow, left);
        }
    }

    private void loadDirect(List<SlotStack> rawInput, List<SlotStack> rawOutput) {
        for (int i = 0; i < input.size(); i++) {
            input.set(i, ItemStack.EMPTY);
        }
        for (int i = 0; i < output.size(); i++) {
            output.set(i, ItemStack.EMPTY);
        }
        for (SlotStack entry : rawInput) {
            if (entry.slot() >= 0 && entry.slot() < input.size()) {
                input.set(entry.slot(), entry.stack().copy());
            }
        }
        for (SlotStack entry : rawOutput) {
            if (entry.slot() >= 0 && entry.slot() < output.size()) {
                output.set(entry.slot(), entry.stack().copy());
            }
        }
    }

    private static ListTag saveStacks(NonNullList<ItemStack> stacks) {
        ListTag list = new ListTag();
        for (int i = 0; i < stacks.size(); i++) {
            ItemStack stack = stacks.get(i);
            if (stack.isEmpty()) {
                continue;
            }
            CompoundTag entry = stack.save(new CompoundTag());
            entry.putByte("Slot", (byte) i);
            list.add(entry);
        }
        return list;
    }

    private static ListTag saveStackList(List<ItemStack> stacks) {
        ListTag list = new ListTag();
        for (ItemStack stack : stacks) {
            if (stack != null && !stack.isEmpty()) {
                list.add(stack.copy().save(new CompoundTag()));
            }
        }
        return list;
    }

    private static List<ItemStack> readStackList(CompoundTag parent, String key) {
        List<ItemStack> out = new ArrayList<>();
        if (parent == null || !parent.contains(key, Tag.TAG_LIST)) {
            return out;
        }
        ListTag list = parent.getList(key, Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size(); i++) {
            ItemStack stack = ItemStack.of(list.getCompound(i));
            if (!stack.isEmpty()) {
                out.add(stack);
            }
        }
        return out;
    }

    /** Suelta al suelo los sobrantes pendientes (solo servidor, una sola vez). */
    private void dropPending(ServerLevel level, BlockPos pos) {
        if (pendingDrops.isEmpty()) {
            return;
        }
        List<ItemStack> drops = takePendingDrops();
        for (ItemStack stack : drops) {
            Containers.dropItemStack(level, pos.getX() + 0.5, pos.getY() + 0.5,
                pos.getZ() + 0.5, stack);
        }
        markChanged();
    }

    /** Copia y vacia los pendientes; usado por tick y al romper la banca. */
    public List<ItemStack> takePendingDrops() {
        List<ItemStack> drops = new ArrayList<>(pendingDrops.size());
        for (ItemStack stack : pendingDrops) {
            if (stack != null && !stack.isEmpty()) {
                drops.add(stack.copy());
            }
        }
        pendingDrops.clear();
        return drops;
    }

    public boolean hasPendingDrops() {
        return !pendingDrops.isEmpty();
    }

    @Override
    protected void saveAdditional(CompoundTag tag) {
        super.saveAdditional(tag);
        tag.put("Pattern", pattern.save());
        tag.put("Input", saveStacks(input));
        tag.put("Output", saveStacks(output));
        tag.put("PendingDrops", saveStackList(pendingDrops));
        tag.putInt("StorageVersion", STORAGE_VERSION);
        tag.putInt("Progress", progress);
        tag.putInt("Target", target);
        tag.putBoolean("Continuous", continuous);
        tag.putString("RedstoneMode", redstoneMode().id());
    }

    @Override
    public void load(CompoundTag tag) {
        super.load(tag);
        pattern.load(tag.contains("Pattern", Tag.TAG_COMPOUND)
            ? tag.getCompound("Pattern") : null);
        List<SlotStack> rawInput = readEntries(tag, "Input");
        List<SlotStack> rawOutput = readEntries(tag, "Output");
        boolean legacy = tag.getInt("StorageVersion") < STORAGE_VERSION;
        boolean needsOverflow = false;
        for (SlotStack entry : rawInput) {
            if (entry.slot() < 0 || entry.slot() >= input.size()
                || entry.stack().getCount() > stackLimit(entry.stack())) {
                needsOverflow = true;
            }
        }
        for (SlotStack entry : rawOutput) {
            if (entry.slot() < 0 || entry.slot() >= output.size()
                || entry.stack().getCount() > stackLimit(entry.stack())) {
                needsOverflow = true;
            }
        }
        List<ItemStack> overflow = new ArrayList<>();
        if (legacy || needsOverflow) {
            migrateLegacy(rawInput, rawOutput, overflow);
        } else {
            loadDirect(rawInput, rawOutput);
        }
        pendingDrops.clear();
        for (ItemStack stack : overflow) {
            addMerged(pendingDrops, stack);
        }
        for (ItemStack stack : readStackList(tag, "PendingDrops")) {
            addMerged(pendingDrops, stack);
        }
        progress = Math.max(0, Math.min(definition.craftTicks() - 1, tag.getInt("Progress")));
        target = Math.max(TARGET_MIN, Math.min(TARGET_MAX,
            tag.contains("Target", Tag.TAG_INT) ? tag.getInt("Target") : 64));
        continuous = tag.getBoolean("Continuous");
        BenchRedstoneMode mode = BenchRedstoneMode.byName(tag.getString("RedstoneMode"));
        redstoneMode = mode == null ? BenchRedstoneMode.REQUIRE_ON : mode;
        patternDirty = true;
        recipeDirty = true;
        invalidateStockCache();
        if (legacy || needsOverflow || !pendingDrops.isEmpty()) {
            markChanged();
        }
    }

    @Override
    public CompoundTag getUpdateTag() {
        return saveWithoutMetadata();
    }
}
