package com.connie.linepipes;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Containers;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.AbstractFurnaceBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.items.IItemHandler;

/**
 * Autocrafter recipe engine with promises (H10-F9/F10).
 *
 * <p>Lifecycle of a batch: pick the highest-priority recipe whose exact
 * result is below its destination meta target, reserve destination slots for
 * the whole batch result, reserve every ingredient from the front channel's
 * extraction ports all-or-nothing (respecting extraction priority), extract
 * them into the internal input buffer within the tier traffic limit, insert
 * them into the real machine through the controller, let the machine craft,
 * and deliver each result into the reserved destination slots. Anything
 * invalidated is rerouted to the autocrafter output buffer or dropped next
 * to the pipe; items are never deleted. When no work remains the block
 * sleeps (ticker null).
 */
final class AutoCrafterEngine {
    private static final int STALL_LIMIT = 400;

    private AutoCrafterEngine() {
    }

    private enum StartStatus {
        STARTED, TARGET_MET, FAILED
    }

    private record StartOutcome(StartStatus status, String failStatus, String failDetail) {
        static StartOutcome started() {
            return new StartOutcome(StartStatus.STARTED, "", "");
        }

        static StartOutcome met() {
            return new StartOutcome(StartStatus.TARGET_MET, "", "");
        }

        static StartOutcome failed(String status, String detail) {
            return new StartOutcome(StartStatus.FAILED, status, detail == null ? "" : detail);
        }
    }

    private record SourceRef(ServerLevel level, BlockPos pipePos, Direction face,
                             CraftPromises.SourceKey key, int priority, PipeBlockEntity pipe,
                             PipeFilterView filter, IItemHandler handler) {
    }

    private interface PipeFilterView {
        boolean allows(ItemStack stack);
    }

    private record DestRef(ServerLevel level, BlockPos pipePos, Direction face,
                           TransitPromises.PortKey key, IItemHandler handler) {
    }

    // --- Main tick ----------------------------------------------------------

    static void tick(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be) {
        RecipeControllerBlockEntity controller = be.controller();
        if (controller == null) {
            be.setStatus("no_controller", "");
            be.setProgress(0, 0, 0);
            be.sleep(level);
            return;
        }
        if (controller.mode() == RecipeControllerBlockEntity.Mode.INVALID) {
            controller.refreshDetection();
        }
        if (controller.mode() == RecipeControllerBlockEntity.Mode.INVALID) {
            be.setStatus("controller_invalid", "");
            be.setProgress(0, 0, 0);
            be.sleep(level);
            return;
        }
        if (be.activeBatch() == null) {
            StartOutcome outcome = tryStartNext(level, pos, be, controller);
            if (outcome.status() == StartStatus.FAILED) {
                be.setStatus(outcome.failStatus(), outcome.failDetail());
                be.setProgress(0, 0, 0);
                be.sleep(level);
                return;
            }
            if (outcome.status() == StartStatus.TARGET_MET) {
                be.setStatus("idle", "");
                be.setProgress(0, 0, 0);
                be.sleep(level);
                return;
            }
            be.markBatchDirty();
        }
        CraftBatch batch = be.activeBatch();
        if (batch != null) {
            processBatch(level, pos, be, controller, batch);
        }
        if (be.activeBatch() == null) {
            StartOutcome next = tryStartNext(level, pos, be, controller);
            if (next.status() == StartStatus.FAILED) {
                be.setStatus(next.failStatus(), next.failDetail());
                be.setProgress(0, 0, 0);
                be.sleep(level);
            } else if (next.status() == StartStatus.TARGET_MET) {
                be.setStatus("idle", "");
                be.setProgress(0, 0, 0);
                be.sleep(level);
            } else {
                be.markBatchDirty();
            }
        } else if (be.activeBatch() != null) {
            // Stay awake while a batch is in progress.
        }
    }

    // --- Start batch --------------------------------------------------------

    private static StartOutcome tryStartNext(ServerLevel level, BlockPos pos,
                                             AutoCrafterPipeBlockEntity be,
                                             RecipeControllerBlockEntity controller) {
        List<Integer> indices = new ArrayList<>();
        for (int i = 0; i < be.recipeLimit(); i++) {
            AutoCrafterRecipe recipe = be.recipe(i);
            if (recipe != null && recipe.isConfigured() && recipe.enabled && recipe.targetCount > 0) {
                indices.add(i);
            }
        }
        if (indices.isEmpty()) {
            return StartOutcome.met();
        }
        indices.sort(Comparator
            .comparingInt((Integer index) -> be.recipe(index).priority)
            .thenComparingInt(index -> index));
        StartOutcome firstFailure = null;
        for (int index : indices) {
            AutoCrafterRecipe recipe = be.recipe(index);
            StartOutcome outcome = attemptStart(level, pos, be, controller, index, recipe);
            if (outcome.status() == StartStatus.STARTED) {
                return outcome;
            }
            if (outcome.status() == StartStatus.FAILED && firstFailure == null) {
                firstFailure = outcome;
            }
        }
        return firstFailure != null ? firstFailure : StartOutcome.met();
    }

    private static StartOutcome attemptStart(ServerLevel level, BlockPos pos,
                                             AutoCrafterPipeBlockEntity be,
                                             RecipeControllerBlockEntity controller,
                                             int recipeIndex, AutoCrafterRecipe recipe) {
        if (recipe.result.isEmpty() || recipe.ingredients.isEmpty()) {
            return StartOutcome.failed("recipe_invalid", "");
        }
        ItemStack result = recipe.result.copy();
        int resultPerCraft = Math.max(1, result.getCount());
        boolean destBuffer = !recipe.hasDestination();
        DestRef dest = null;
        if (!destBuffer) {
            dest = resolveDest(level, recipe.destDimension, recipe.destPipePos, recipe.destFace);
            if (dest == null) {
                return StartOutcome.failed("no_space_result", "");
            }
        }
        int stock = countStock(be, recipe, destBuffer, dest, result);
        if (stock >= recipe.targetCount) {
            return StartOutcome.met();
        }
        int deficit = recipe.targetCount - stock;
        int crafts = Math.max(1, (deficit + resultPerCraft - 1) / resultPerCraft);

        // Machine slot capacity per ingredient (and fuel).
        String modeId = controller.mode().id();
        int fuelItemsPerFuel = 0;
        if (controller.mode() == RecipeControllerBlockEntity.Mode.FURNACE) {
            if (recipe.fuel.isEmpty()) {
                return StartOutcome.failed("missing_ingredient", "fuel");
            }
            fuelItemsPerFuel = AutoCrafterResolver.itemsPerFuel(recipe.fuel,
                recipe.cookTicks <= 0 ? 200 : recipe.cookTicks);
            if (fuelItemsPerFuel <= 0) {
                return StartOutcome.failed("missing_ingredient",
                    AutoCrafterResolver.itemName(recipe.fuel));
            }
            int fuelCap = Math.min(64, Math.max(1, recipe.fuel.getMaxStackSize()));
            crafts = Math.min(crafts, fuelCap * fuelItemsPerFuel);
        }
        for (AutoCrafterRecipe.Ingredient ingredient : recipe.ingredients) {
            int perCraft = Math.max(1, ingredient.count);
            int cap = controller.mode() == RecipeControllerBlockEntity.Mode.BENCH ? 64
                : Math.min(64, Math.max(1, ingredient.key.getMaxStackSize()));
            crafts = Math.min(crafts, cap / perCraft);
        }
        if (crafts <= 0) {
            return StartOutcome.failed("recipe_invalid", "");
        }

        // Reserve destination result slots first.
        List<TransitPromises.Reservation> existingReservations = List.of();
        TransitPromises.PortKey destKey = null;
        if (!destBuffer) {
            destKey = dest.key();
            Map<TransitPromises.PortKey, List<TransitPromises.Reservation>> map =
                TransitPromises.reservations(dest.level(), dest.pipePos());
            existingReservations = map.getOrDefault(destKey, List.of());
        }
        int free;
        List<Integer> slots = new ArrayList<>();
        if (destBuffer) {
            int want = crafts * resultPerCraft;
            ItemStack remainder = be.insertOutput(result.copyWithCount(want), true);
            free = want - remainder.getCount();
        } else {
            free = freeResultCapacity(dest.handler(), result, existingReservations);
        }
        if (free < resultPerCraft) {
            return StartOutcome.failed("no_space_result", "");
        }
        crafts = Math.min(crafts, free / resultPerCraft);
        if (crafts <= 0) {
            return StartOutcome.failed("no_space_result", "");
        }
        int totalResult = crafts * resultPerCraft;
        if (!destBuffer) {
            slots = allocateResultSlots(dest.handler(), result, totalResult, existingReservations);
            if (slots == null) {
                return StartOutcome.failed("no_space_result", "");
            }
        }

        // Build demands.
        List<CraftBatch.Demand> demands = new ArrayList<>();
        for (AutoCrafterRecipe.Ingredient ingredient : recipe.ingredients) {
            demands.add(new CraftBatch.Demand(ingredient.key.copyWithCount(1),
                Math.max(1, ingredient.count) * crafts, false));
        }
        if (controller.mode() == RecipeControllerBlockEntity.Mode.FURNACE) {
            int fuelNeeded = Math.max(1, (crafts + fuelItemsPerFuel - 1) / fuelItemsPerFuel);
            demands.add(new CraftBatch.Demand(recipe.fuel.copyWithCount(1), fuelNeeded, true));
        }

        CraftBatch batch = new CraftBatch();
        batch.recipeIndex = recipeIndex;
        batch.totalCrafts = crafts;
        batch.totalResultCount = totalResult;
        batch.controllerMode = modeId;
        batch.recipeType = recipe.recipeType == null ? "" : recipe.recipeType;
        batch.result = result.copyWithCount(resultPerCraft);
        batch.cookTicks = recipe.cookTicks;
        batch.craftTicks = recipe.cookTicks > 0 ? Math.min(recipe.cookTicks, 200) : 20;
        batch.destBuffer = destBuffer;
        batch.destDim = destBuffer ? "" : recipe.destDimension;
        batch.destPipePos = destBuffer ? Long.MIN_VALUE : recipe.destPipePos;
        batch.destFace = destBuffer ? -1 : recipe.destFace;
        batch.reservedSlots.addAll(slots);
        for (CraftBatch.Demand demand : demands) {
            batch.demands.add(demand);
        }

        // Reserve destination globally (also visible to PipeTransit promises).
        if (!destBuffer) {
            CraftReservations.put(destKey, batch.id, result.copyWithCount(totalResult));
        }

        // Reserve ingredients all-or-nothing from the front extraction channel.
        List<SourceRef> sources = collectSources(level, pos, be.facing());
        String missing = reserveDemands(batch, sources);
        if (missing != null) {
            if (!destBuffer) {
                CraftReservations.remove(batch.id);
            }
            return StartOutcome.failed("missing_ingredient", missing);
        }
        be.setActiveBatch(batch);
        be.setStatus("waiting_delivery", "");
        be.setProgress(0, totalResult, batch.totalWaiting());
        be.markBatchDirty();
        return StartOutcome.started();
    }

    private static String reserveDemands(CraftBatch batch, List<SourceRef> sources) {
        Map<String, Integer> localUsed = new HashMap<>();
        for (CraftBatch.Demand demand : batch.demands) {
            int remaining = demand.needed;
            String keyId = TerminalScanner.keyString(demand.key);
            for (SourceRef source : sources) {
                if (remaining <= 0) {
                    break;
                }
                if (!source.filter().allows(demand.key)) {
                    continue;
                }
                String usedKey = source.key().dim() + "|" + source.key().pipePos() + "|"
                    + source.key().face() + "|" + keyId;
                int available = countExtractable(source.handler(), demand.key)
                    - CraftPromises.reserved(source.key(), demand.key)
                    - localUsed.getOrDefault(usedKey, 0);
                if (available <= 0) {
                    continue;
                }
                int take = Math.min(available, remaining);
                demand.reservations.add(new CraftBatch.SourceReservation(source.key().dim(),
                    source.key().pipePos(), source.key().face(), take));
                localUsed.put(usedKey, localUsed.getOrDefault(usedKey, 0) + take);
                remaining -= take;
            }
            if (remaining > 0) {
                return AutoCrafterResolver.itemName(demand.key);
            }
        }
        // Commit reservations globally only after every demand was fulfilled.
        for (CraftBatch.Demand demand : batch.demands) {
            for (CraftBatch.SourceReservation reservation : demand.reservations) {
                CraftPromises.add(CraftPromises.SourceKey.of(reservation.dim, reservation.pipePos,
                    reservation.face), batch.id, demand.key, reservation.remaining);
            }
        }
        return null;
    }

    private static List<SourceRef> collectSources(ServerLevel server, BlockPos autoPos,
                                                  Direction front) {
        BlockPos frontPos = autoPos.relative(front);
        List<SourceRef> out = new ArrayList<>();
        if (!server.isLoaded(frontPos)) {
            return out;
        }
        BlockState frontState = server.getBlockState(frontPos);
        if (!(frontState.getBlock() instanceof PipeBlock)
            || frontState.getBlock() instanceof LiquidPipeBlock) {
            return out;
        }
        for (GlobalPos node : LineNetwork.allLoadedPipesInNetwork(server, frontPos)) {
            ServerLevel nodeLevel = server.getServer().getLevel(node.dimension());
            if (nodeLevel == null || !nodeLevel.isLoaded(node.pos())) {
                continue;
            }
            BlockPos pipePos = node.pos();
            if (!(nodeLevel.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
                continue;
            }
            BlockState state = nodeLevel.getBlockState(pipePos);
            if (!(state.getBlock() instanceof PipeBlock)) {
                continue;
            }
            for (Direction face : Direction.values()) {
                if (!PipeTransit.isSourcePort(nodeLevel, pipePos, pipe, state, face)) {
                    continue;
                }
                BlockPos neighbor = pipePos.relative(face);
                if (!nodeLevel.isLoaded(neighbor)) {
                    continue;
                }
                BlockEntity neighborBe = nodeLevel.getBlockEntity(neighbor);
                if (neighborBe == null) {
                    continue;
                }
                IItemHandler handler = neighborBe.getCapability(ForgeCapabilities.ITEM_HANDLER,
                    face.getOpposite()).orElse(null);
                if (handler == null) {
                    continue;
                }
                final PortFilter filter = pipe.extractFilter(face);
                out.add(new SourceRef(nodeLevel, pipePos.immutable(), face,
                    CraftPromises.SourceKey.of(nodeLevel, pipePos, face),
                    pipe.extractionPriority(face), pipe, filter::allows, handler));
            }
        }
        out.sort((a, b) -> {
            int cmp = Integer.compare(b.priority(), a.priority());
            if (cmp != 0) {
                return cmp;
            }
            cmp = a.key().dim().compareTo(b.key().dim());
            if (cmp != 0) {
                return cmp;
            }
            cmp = Long.compare(a.key().pipePos(), b.key().pipePos());
            if (cmp != 0) {
                return cmp;
            }
            return Integer.compare(a.key().face(), b.key().face());
        });
        return out;
    }

    // --- Process active batch ----------------------------------------------

    private static void processBatch(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be,
                                     RecipeControllerBlockEntity controller, CraftBatch batch) {
        if (batch.phase == CraftBatch.Phase.EXTRACTING) {
            extractTick(level, pos, be, batch);
            if (be.activeBatch() == null) {
                return;
            }
        }
        if (batch.phase == CraftBatch.Phase.INSERTING) {
            boolean allInserted = insertDemands(level, pos, be, controller, batch);
            if (!allInserted) {
                cancelBatch(level, pos, be, batch, "recipe_invalid", "");
                return;
            }
            batch.phase = CraftBatch.Phase.CRAFTING;
            batch.virtualProgress = 0;
            be.markBatchDirty();
        }
        if (batch.phase == CraftBatch.Phase.CRAFTING) {
            craftTick(level, pos, be, controller, batch);
        }
    }

    private static void extractTick(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be,
                                    CraftBatch batch) {
        long now = level.getGameTime();
        if (be.trafficCycleStart < 0 || now - be.trafficCycleStart >= 10) {
            be.trafficCycleStart = now;
            be.trafficMoved = 0;
        }
        int budget = Math.max(0, be.tier().throughputPerCycle() - be.trafficMoved);
        boolean changed = false;
        for (CraftBatch.Demand demand : batch.demands) {
            while (budget > 0 && demand.extracted < demand.needed) {
                CraftBatch.SourceReservation reservation = firstReservation(demand);
                if (reservation == null) {
                    cancelBatch(level, pos, be, batch, "missing_ingredient",
                        AutoCrafterResolver.itemName(demand.key));
                    return;
                }
                ServerLevel sourceLevel = level.getServer().getLevel(
                    ResourceKey.create(Registries.DIMENSION,
                        ResourceLocation.tryParse(reservation.dim)));
                boolean sourceValid = sourceLevel != null && sourceLevel.isLoaded(BlockPos.of(reservation.pipePos));
                IItemHandler handler = null;
                if (sourceValid) {
                    BlockPos pipePos = BlockPos.of(reservation.pipePos);
                    Direction face = Direction.from3DDataValue(reservation.face);
                    if (sourceLevel.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe) {
                        BlockState state = sourceLevel.getBlockState(pipePos);
                        if (state.getBlock() instanceof PipeBlock
                            && PipeTransit.isSourcePort(sourceLevel, pipePos, pipe, state, face)) {
                            BlockPos neighbor = pipePos.relative(face);
                            BlockEntity neighborBe = sourceLevel.getBlockEntity(neighbor);
                            if (neighborBe != null) {
                                handler = neighborBe.getCapability(ForgeCapabilities.ITEM_HANDLER,
                                    face.getOpposite()).orElse(null);
                            }
                        }
                    }
                }
                int available = handler == null ? 0 : countExtractable(handler, demand.key);
                int amount = Math.min(Math.min(available, reservation.remaining),
                    Math.min(demand.needed - demand.extracted, budget));
                if (amount > 0) {
                    // Cap by input buffer free room.
                    ItemStack sim = be.insertInput(demand.key.copyWithCount(amount), true);
                    amount -= sim.getCount();
                }
                if (amount > 0 && handler != null) {
                    CraftPromises.SourceKey sourceKey = CraftPromises.SourceKey.of(
                        reservation.dim, reservation.pipePos, reservation.face);
                    int taken = extractIntoBuffer(be, handler, demand.key, amount);
                    if (taken > 0) {
                        demand.extracted += taken;
                        reservation.remaining -= taken;
                        budget -= taken;
                        be.trafficMoved += taken;
                        CraftPromises.consume(sourceKey, batch.id, demand.key, taken);
                        if (reservation.remaining <= 0) {
                            demand.reservations.remove(reservation);
                        }
                        changed = true;
                        continue;
                    }
                }
                // Source ran dry or invalid: relocate remaining reservation or cancel.
                int remaining = reservation.remaining;
                demand.reservations.remove(reservation);
                if (remaining > 0) {
                    CraftPromises.consume(CraftPromises.SourceKey.of(reservation.dim,
                        reservation.pipePos, reservation.face), batch.id, demand.key, remaining);
                }
                if (remaining > 0) {
                    List<SourceRef> sources = collectSources(level, pos, be.facing());
                    boolean relocated = false;
                    for (SourceRef source : sources) {
                        if (source.key().equals(CraftPromises.SourceKey.of(reservation.dim,
                            reservation.pipePos, reservation.face))) {
                            continue;
                        }
                        if (!source.filter().allows(demand.key)) {
                            continue;
                        }
                        int avail = countExtractable(source.handler(), demand.key)
                            - CraftPromises.reserved(source.key(), demand.key);
                        if (avail <= 0) {
                            continue;
                        }
                        int take = Math.min(avail, remaining);
                        demand.reservations.add(new CraftBatch.SourceReservation(source.key().dim(),
                            source.key().pipePos(), source.key().face(), take));
                        CraftPromises.add(source.key(), batch.id, demand.key, take);
                        remaining -= take;
                        relocated = true;
                        if (remaining <= 0) {
                            break;
                        }
                    }
                    if (remaining > 0 || !relocated && demand.extracted < demand.needed) {
                        cancelBatch(level, pos, be, batch, "missing_ingredient",
                            AutoCrafterResolver.itemName(demand.key));
                        return;
                    }
                }
            }
        }
        if (changed) {
            be.markBatchDirty();
        }
        if (batch.allExtracted()) {
            batch.phase = CraftBatch.Phase.INSERTING;
            be.markBatchDirty();
            be.setStatus("waiting_delivery", "");
            be.setProgress(0, batch.totalResultCount, 0);
        } else {
            be.setStatus("waiting_delivery", "");
            be.setProgress(batch.producedResultCount, batch.totalResultCount, batch.totalWaiting());
        }
    }

    @Nullable
    private static CraftBatch.SourceReservation firstReservation(CraftBatch.Demand demand) {
        for (CraftBatch.SourceReservation reservation : demand.reservations) {
            if (reservation.remaining > 0) {
                return reservation;
            }
        }
        return null;
    }

    private static int extractIntoBuffer(AutoCrafterPipeBlockEntity be, IItemHandler handler,
                                         ItemStack key, int max) {
        int left = max;
        int taken = 0;
        for (int slot = 0; slot < handler.getSlots() && left > 0; slot++) {
            ItemStack current = handler.getStackInSlot(slot);
            if (current.isEmpty() || !ItemStack.isSameItemSameTags(current, key)) {
                continue;
            }
            int want = Math.min(left, current.getCount());
            ItemStack simulated = handler.extractItem(slot, want, true);
            if (simulated == null || simulated.isEmpty()) {
                continue;
            }
            int amount = Math.min(want, simulated.getCount());
            ItemStack extracted = handler.extractItem(slot, amount, false);
            if (extracted == null || extracted.isEmpty()) {
                continue;
            }
            ItemStack rejected = be.insertInput(extracted, false);
            if (!rejected.isEmpty()) {
                // Should not happen after buffer simulation; never delete: drop safely.
                Containers.dropItemStack(be.getLevel(), be.getBlockPos().getX() + 0.5,
                    be.getBlockPos().getY() + 0.5, be.getBlockPos().getZ() + 0.5, rejected.copy());
                left -= extracted.getCount() - rejected.getCount();
                taken += extracted.getCount() - rejected.getCount();
                continue;
            }
            left -= extracted.getCount();
            taken += extracted.getCount();
        }
        return taken;
    }

    private static boolean insertDemands(ServerLevel level, BlockPos pos,
                                         AutoCrafterPipeBlockEntity be,
                                         RecipeControllerBlockEntity controller,
                                         CraftBatch batch) {
        boolean virtual = !batch.controllerMode.equals("bench")
            && !batch.controllerMode.equals("furnace");
        boolean changed = false;
        for (CraftBatch.Demand demand : batch.demands) {
            while (demand.inserted < demand.needed) {
                int remaining = demand.needed - demand.inserted;
                ItemStack available = extractFromInputBuffer(be, demand.key, remaining, true);
                if (available.isEmpty()) {
                    break;
                }
                int amount = Math.min(available.getCount(), remaining);
                ItemStack moving = available.copyWithCount(amount);
                // Remove from input buffer.
                ItemStack removed = extractFromInputBuffer(be, demand.key, amount, false);
                if (removed.isEmpty()) {
                    break;
                }
                ItemStack leftover;
                if (virtual) {
                    leftover = controller.insertVirtual(moving, false);
                } else {
                    leftover = insertIntoMachine(controller, batch.controllerMode, demand, moving);
                }
                int accepted = moving.getCount() - leftover.getCount();
                if (!leftover.isEmpty()) {
                    be.insertInput(leftover, false);
                }
                if (accepted <= 0) {
                    if (!leftover.isEmpty() && !virtual) {
                        // Machine refused this ingredient: cancel safely.
                        return false;
                    }
                    break;
                }
                demand.inserted += accepted;
                changed = true;
            }
        }
        if (changed) {
            be.markBatchDirty();
        }
        return batch.allInserted();
    }

    private static ItemStack insertIntoMachine(RecipeControllerBlockEntity controller, String mode,
                                               CraftBatch.Demand demand, ItemStack stack) {
        ItemStack remaining = stack.copy();
        if (mode.equals("furnace")) {
            for (ControllerSlot slot : controller.slots()) {
                if (remaining.isEmpty()) {
                    break;
                }
                if (demand.fuel && slot.role() == ControllerSlot.Role.FUEL
                    || !demand.fuel && slot.role() == ControllerSlot.Role.INPUT) {
                    remaining = controller.insertInto(slot, remaining, false);
                }
            }
            return remaining;
        }
        // Bench: try its 4 real input slots in order.
        for (ControllerSlot slot : controller.slots()) {
            if (remaining.isEmpty()) {
                break;
            }
            if (slot.role() != ControllerSlot.Role.INPUT) {
                continue;
            }
            ItemStack simulated = controller.insertInto(slot, remaining, true);
            if (simulated.getCount() == remaining.getCount()) {
                continue;
            }
            remaining = controller.insertInto(slot, remaining, false);
        }
        return remaining;
    }

    private static void craftTick(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be,
                                  RecipeControllerBlockEntity controller, CraftBatch batch) {
        int producedBefore = batch.producedResultCount;
        switch (batch.controllerMode) {
            case "bench" -> {
                drainMachineOutputs(be, controller, batch);
            }
            case "furnace" -> {
                accelerateFurnace(level, controller);
                drainMachineOutputs(be, controller, batch);
            }
            default -> {
                virtualCraftTick(be, controller, batch);
            }
        }
        if (be.activeBatch() != batch) {
            return;
        }
        if (batch.producedResultCount >= batch.totalResultCount) {
            completeBatch(be, batch);
            return;
        }
        if (batch.producedResultCount > producedBefore) {
            batch.stallTicks = 0;
        } else {
            batch.stallTicks++;
        }
        if (batch.stallTicks > STALL_LIMIT) {
            cancelBatch(level, pos, be, batch, "recipe_invalid", "");
            return;
        }
        be.setStatus("crafting", "");
        be.setProgress(batch.producedResultCount, batch.totalResultCount, 0);
    }

    private static void accelerateFurnace(ServerLevel level, RecipeControllerBlockEntity controller) {
        BlockPos machinePos = controller.machinePos();
        if (!level.isLoaded(machinePos)) {
            return;
        }
        BlockState state = level.getBlockState(machinePos);
        if (!(state.getBlock() instanceof AbstractFurnaceBlock)
            || !(level.getBlockEntity(machinePos) instanceof AbstractFurnaceBlockEntity furnace)) {
            return;
        }
        int extra = Math.max(0, LinePipesConfig.autoCrafterFurnaceSpeed() - 1);
        for (int i = 0; i < extra; i++) {
            AbstractFurnaceBlockEntity.serverTick(level, machinePos, state, furnace);
        }
    }

    private static void drainMachineOutputs(AutoCrafterPipeBlockEntity be,
                                            RecipeControllerBlockEntity controller,
                                            CraftBatch batch) {
        List<ControllerSlot> slots = controller.slots();
        for (ControllerSlot slot : slots) {
            if (slot.role() != ControllerSlot.Role.OUTPUT) {
                continue;
            }
            ItemStack peek = controller.displayStack(slot);
            if (peek.isEmpty()) {
                continue;
            }
            if (ItemStack.isSameItemSameTags(peek, batch.result)) {
                int needed = batch.totalResultCount - batch.producedResultCount;
                if (needed <= 0) {
                    continue;
                }
                int take = Math.min(needed, peek.getCount());
                ItemStack extracted = controller.extractFrom(slot, take, false);
                if (!extracted.isEmpty()) {
                    int handled = deliverResult(be, batch, extracted);
                    batch.producedResultCount += handled;
                    be.markBatchDirty();
                }
            } else {
                // Remaining container items from crafting (e.g. buckets): keep them safe.
                ItemStack extracted = controller.extractFrom(slot, peek.getCount(), false);
                if (!extracted.isEmpty()) {
                    ItemStack rejected = be.insertOutput(extracted, false);
                    if (!rejected.isEmpty()) {
                        Containers.dropItemStack(be.getLevel(), be.getBlockPos().getX() + 0.5,
                            be.getBlockPos().getY() + 0.5, be.getBlockPos().getZ() + 0.5,
                            rejected.copy());
                    }
                }
            }
        }
    }

    private static void virtualCraftTick(AutoCrafterPipeBlockEntity be,
                                        RecipeControllerBlockEntity controller,
                                        CraftBatch batch) {
        batch.virtualProgress++;
        if (batch.virtualProgress < Math.max(1, batch.craftTicks)) {
            be.markBatchDirty();
            return;
        }
        // Verify and consume one craft worth of each non-fuel ingredient.
        for (CraftBatch.Demand demand : batch.demands) {
            if (demand.fuel) {
                continue;
            }
            int perCraft = Math.max(1, demand.needed / Math.max(1, batch.totalCrafts));
            ItemStack extracted = controller.extractVirtual(demand.key, perCraft, false);
            if (extracted.getCount() < perCraft) {
                // Return what we took and cancel; never delete.
                if (!extracted.isEmpty()) {
                    controller.insertVirtual(extracted, false);
                }
                cancelBatch(be.getLevel() instanceof ServerLevel server ? server : null,
                    be.getBlockPos(), be, batch, "recipe_invalid", "");
                return;
            }
        }
        batch.virtualProgress = 0;
        batch.doneCrafts++;
        ItemStack produced = batch.result.copy();
        int handled = deliverResult(be, batch, produced);
        batch.producedResultCount += handled;
        be.markBatchDirty();
        if (batch.doneCrafts >= batch.totalCrafts || batch.producedResultCount >= batch.totalResultCount) {
            completeBatch(be, batch);
        }
    }

    // --- Delivery / completion ---------------------------------------------

    private static int deliverResult(AutoCrafterPipeBlockEntity be, CraftBatch batch, ItemStack stack) {
        if (stack == null || stack.isEmpty()) {
            return 0;
        }
        int original = stack.getCount();
        if (batch.destBuffer) {
            ItemStack rejected = be.insertOutput(stack.copy(), false);
            if (!rejected.isEmpty()) {
                dropAt(be, be.getBlockPos(), rejected);
            }
            updateReservation(batch);
            return original;
        }
        DestRef dest = resolveDest(be.getLevel() instanceof ServerLevel server ? server : null,
            batch.destDim, batch.destPipePos, batch.destFace);
        ItemStack remaining = stack.copy();
        if (dest != null) {
            IItemHandler handler = dest.handler();
            for (int slot : batch.reservedSlots) {
                if (remaining.isEmpty()) {
                    break;
                }
                if (slot < 0 || slot >= handler.getSlots()) {
                    continue;
                }
                ItemStack rejected = handler.insertItem(slot, remaining.copy(), false);
                if (rejected.getCount() < remaining.getCount()) {
                    remaining = rejected;
                }
            }
            if (!remaining.isEmpty()) {
                for (int slot = 0; slot < handler.getSlots() && !remaining.isEmpty(); slot++) {
                    ItemStack rejected = handler.insertItem(slot, remaining.copy(), false);
                    if (rejected.getCount() < remaining.getCount()) {
                        remaining = rejected;
                    }
                }
            }
        }
        if (!remaining.isEmpty()) {
            ItemStack rejected = be.insertOutput(remaining.copy(), false);
            if (!rejected.isEmpty()) {
                BlockPos dropPos = dest != null ? dest.pipePos() : be.getBlockPos();
                dropAt(be, dropPos, rejected);
            }
        }
        updateReservation(batch);
        return original;
    }

    private static void updateReservation(CraftBatch batch) {
        if (batch.destBuffer) {
            return;
        }
        int remaining = Math.max(0, batch.totalResultCount - batch.producedResultCount);
        TransitPromises.PortKey key = TransitPromises.PortKey.of(batch.destDim,
            batch.destPipePos, batch.destFace);
        if (remaining > 0) {
            CraftReservations.put(key, batch.id, batch.result.copyWithCount(remaining));
        } else {
            CraftReservations.remove(batch.id);
        }
    }

    private static void completeBatch(AutoCrafterPipeBlockEntity be, CraftBatch batch) {
        CraftPromises.releaseBatch(batch.id);
        CraftReservations.remove(batch.id);
        be.setActiveBatch(null);
        be.setProgress(0, 0, 0);
        be.markBatchDirty();
    }

    private static void cancelBatch(@Nullable ServerLevel server, BlockPos pos,
                                    AutoCrafterPipeBlockEntity be, CraftBatch batch,
                                    String status, String detail) {
        CraftPromises.releaseBatch(batch.id);
        CraftReservations.remove(batch.id);
        if (server != null) {
            // Never delete extracted ingredients still in the input buffer: drop next to the block.
            for (int i = 0; i < AutoCrafterPipeBlockEntity.BUFFER_SLOTS; i++) {
                ItemStack stack = be.inputAt(i);
                if (!stack.isEmpty()) {
                    dropAt(be, pos, stack);
                }
            }
            be.inputSlots().clear();
            for (int i = 0; i < AutoCrafterPipeBlockEntity.BUFFER_SLOTS; i++) {
                be.inputSlots().add(ItemStack.EMPTY);
            }
        }
        be.setActiveBatch(null);
        be.setStatus(status, detail);
        be.setProgress(0, 0, 0);
        be.markBatchDirty();
    }

    private static void dropAt(AutoCrafterPipeBlockEntity be, BlockPos pos, ItemStack stack) {
        if (stack == null || stack.isEmpty() || be.getLevel() == null) {
            return;
        }
        Containers.dropItemStack(be.getLevel(), pos.getX() + 0.5, pos.getY() + 0.7,
            pos.getZ() + 0.5, stack.copy());
    }

    // --- Destination helpers ------------------------------------------------

    @Nullable
    private static DestRef resolveDest(@Nullable ServerLevel server, String dim, long pipePos,
                                       int face) {
        if (server == null || dim == null || dim.isEmpty() || face < 0) {
            return null;
        }
        ServerLevel destLevel;
        if (dim.equals(server.dimension().location().toString())) {
            destLevel = server;
        } else {
            ResourceLocation id = ResourceLocation.tryParse(dim);
            if (id == null) {
                return null;
            }
            destLevel = server.getServer().getLevel(ResourceKey.create(Registries.DIMENSION, id));
        }
        if (destLevel == null || !destLevel.isLoaded(BlockPos.of(pipePos))) {
            return null;
        }
        BlockPos pos = BlockPos.of(pipePos);
        BlockState state = destLevel.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock) || state.getBlock() instanceof LiquidPipeBlock) {
            return null;
        }
        if (!(destLevel.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            return null;
        }
        Direction dir = Direction.from3DDataValue(face);
        if (!pipe.hasPort(dir) || pipe.isDisconnected(dir)
            || !state.getValue(PipeBlock.CONNECTIONS.get(dir))) {
            return null;
        }
        BlockPos neighbor = pos.relative(dir);
        if (!destLevel.isLoaded(neighbor)) {
            return null;
        }
        BlockEntity entity = destLevel.getBlockEntity(neighbor);
        if (entity == null) {
            return null;
        }
        IItemHandler handler = entity.getCapability(ForgeCapabilities.ITEM_HANDLER,
            dir.getOpposite()).orElse(null);
        if (handler == null) {
            return null;
        }
        return new DestRef(destLevel, pos, dir, TransitPromises.PortKey.of(destLevel, pos, dir),
            handler);
    }

    private static int countStock(AutoCrafterPipeBlockEntity be, AutoCrafterRecipe recipe,
                                  boolean destBuffer, @Nullable DestRef dest, ItemStack result) {
        int total = 0;
        if (destBuffer) {
            total += be.countOutput(result);
        } else if (dest != null) {
            total += countInHandler(dest.handler(), result);
            Map<TransitPromises.PortKey, List<TransitPromises.Reservation>> reservations =
                TransitPromises.reservations(dest.level(), dest.pipePos());
            List<TransitPromises.Reservation> list = reservations.get(dest.key());
            if (list != null) {
                for (TransitPromises.Reservation reservation : list) {
                    if (ItemStack.isSameItemSameTags(reservation.stack(), result)) {
                        total += reservation.stack().getCount();
                    }
                }
            }
        }
        return total;
    }

    private static int countInHandler(IItemHandler handler, ItemStack key) {
        int total = 0;
        for (int i = 0; i < handler.getSlots(); i++) {
            ItemStack stack = handler.getStackInSlot(i);
            if (!stack.isEmpty() && ItemStack.isSameItemSameTags(stack, key)) {
                total += stack.getCount();
            }
        }
        return total;
    }

    private static int countExtractable(IItemHandler handler, ItemStack key) {
        int total = 0;
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            ItemStack stack = handler.getStackInSlot(slot);
            if (stack.isEmpty() || !ItemStack.isSameItemSameTags(stack, key)) {
                continue;
            }
            ItemStack sim = handler.extractItem(slot, stack.getCount(), true);
            if (sim != null && !sim.isEmpty()) {
                total += sim.getCount();
            }
        }
        return total;
    }

    private static void allocateVirtual(IItemHandler handler, List<ItemStack> virtual,
                                        ItemStack reservation) {
        ItemStack remaining = reservation.copy();
        for (int slot = 0; slot < handler.getSlots() && !remaining.isEmpty(); slot++) {
            if (!handler.isItemValid(slot, remaining)) {
                continue;
            }
            int limit = Math.max(1, Math.min(handler.getSlotLimit(slot), remaining.getMaxStackSize()));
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

    private static int roomForSlot(IItemHandler handler, int slot, ItemStack virtualStack,
                                   ItemStack result) {
        if (!handler.isItemValid(slot, result)) {
            return 0;
        }
        int limit = Math.max(1, Math.min(handler.getSlotLimit(slot), result.getMaxStackSize()));
        int virtualRoom;
        if (virtualStack.isEmpty()) {
            virtualRoom = limit;
        } else if (ItemStack.isSameItemSameTags(virtualStack, result)) {
            virtualRoom = Math.max(0, limit - virtualStack.getCount());
        } else {
            virtualRoom = 0;
        }
        if (virtualRoom <= 0) {
            return 0;
        }
        ItemStack actual = handler.getStackInSlot(slot);
        int actualRoom;
        if (actual.isEmpty()) {
            actualRoom = limit;
        } else if (ItemStack.isSameItemSameTags(actual, result)) {
            actualRoom = Math.max(0, limit - actual.getCount());
        } else {
            actualRoom = 0;
        }
        int probe = Math.min(virtualRoom, actualRoom);
        if (probe <= 0) {
            return 0;
        }
        ItemStack rejected = handler.insertItem(slot, result.copyWithCount(probe), true);
        int accepted = probe - (rejected == null ? probe : rejected.getCount());
        return Math.max(0, Math.min(virtualRoom, accepted));
    }

    private static List<ItemStack> virtualStacks(IItemHandler handler,
                                                 List<TransitPromises.Reservation> reservations) {
        List<ItemStack> virtual = new ArrayList<>(handler.getSlots());
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            virtual.add(handler.getStackInSlot(slot).copy());
        }
        for (TransitPromises.Reservation reservation : reservations) {
            allocateVirtual(handler, virtual, reservation.stack());
        }
        return virtual;
    }

    private static int freeResultCapacity(IItemHandler handler, ItemStack result,
                                          List<TransitPromises.Reservation> reservations) {
        List<ItemStack> virtual = virtualStacks(handler, reservations);
        int free = 0;
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            free += roomForSlot(handler, slot, virtual.get(slot), result);
        }
        return free;
    }

    @Nullable
    private static List<Integer> allocateResultSlots(IItemHandler handler, ItemStack result,
                                                     int amount,
                                                     List<TransitPromises.Reservation> reservations) {
        List<ItemStack> virtual = virtualStacks(handler, reservations);
        int remaining = amount;
        List<Integer> slots = new ArrayList<>();
        for (int slot = 0; slot < handler.getSlots() && remaining > 0; slot++) {
            int room = roomForSlot(handler, slot, virtual.get(slot), result);
            if (room <= 0) {
                continue;
            }
            slots.add(slot);
            remaining -= Math.min(room, remaining);
        }
        return remaining <= 0 ? slots : null;
    }

    private static ItemStack extractFromInputBuffer(AutoCrafterPipeBlockEntity be, ItemStack key,
                                                    int max, boolean simulate) {
        int left = max;
        ItemStack out = ItemStack.EMPTY;
        for (int i = 0; i < AutoCrafterPipeBlockEntity.BUFFER_SLOTS && left > 0; i++) {
            ItemStack current = be.inputAt(i);
            if (current.isEmpty() || !ItemStack.isSameItemSameTags(current, key)) {
                continue;
            }
            int take = Math.min(left, current.getCount());
            if (simulate) {
                if (out.isEmpty()) {
                    out = current.copyWithCount(take);
                } else {
                    out.grow(take);
                }
            } else {
                ItemStack live = be.inputSlots().get(i);
                ItemStack piece = live.split(take);
                if (live.isEmpty()) {
                    be.inputSlots().set(i, ItemStack.EMPTY);
                }
                if (out.isEmpty()) {
                    out = piece;
                } else {
                    out.grow(piece.getCount());
                }
            }
            left -= take;
        }
        return out;
    }

    // --- Lifecycle / polling ------------------------------------------------

    static void onBlockRemoved(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be) {
        AutoCrafterEvents.unregister(level, pos);
        CraftBatch batch = be.activeBatch();
        if (batch != null) {
            CraftPromises.releaseBatch(batch.id);
            CraftReservations.remove(batch.id);
            be.setActiveBatch(null);
        }
    }

    static void onBlockLoaded(AutoCrafterPipeBlockEntity be) {
        if (!(be.getLevel() instanceof ServerLevel server)) {
            return;
        }
        BlockPos pos = be.getBlockPos();
        CraftBatch batch = be.activeBatch();
        if (batch != null) {
            if (!batch.destBuffer) {
                int remaining = Math.max(0, batch.totalResultCount - batch.producedResultCount);
                if (remaining > 0) {
                    CraftReservations.put(TransitPromises.PortKey.of(batch.destDim,
                        batch.destPipePos, batch.destFace), batch.id,
                        batch.result.copyWithCount(remaining));
                }
            }
            for (CraftBatch.Demand demand : batch.demands) {
                for (CraftBatch.SourceReservation reservation : demand.reservations) {
                    if (reservation.remaining > 0) {
                        CraftPromises.add(CraftPromises.SourceKey.of(reservation.dim,
                            reservation.pipePos, reservation.face), batch.id, demand.key,
                            reservation.remaining);
                    }
                }
            }
            AutoCrafterEvents.requestWake(server, pos);
        } else if (!be.isAwake()) {
            AutoCrafterEvents.registerSleeping(server, pos);
        }
    }

    static boolean pollNeedsWake(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be) {
        if (be.activeBatch() != null) {
            return true;
        }
        RecipeControllerBlockEntity controller = be.controller();
        if (controller == null || controller.mode() == RecipeControllerBlockEntity.Mode.INVALID) {
            return false;
        }
        for (int i = 0; i < be.recipeLimit(); i++) {
            AutoCrafterRecipe recipe = be.recipe(i);
            if (recipe == null || !recipe.isConfigured() || !recipe.enabled
                || recipe.targetCount <= 0) {
                continue;
            }
            boolean destBuffer = !recipe.hasDestination();
            DestRef dest = null;
            if (!destBuffer) {
                dest = resolveDest(level, recipe.destDimension, recipe.destPipePos,
                    recipe.destFace);
                if (dest == null) {
                    return true;
                }
            }
            int stock = countStock(be, recipe, destBuffer, dest, recipe.result);
            if (stock < recipe.targetCount) {
                return true;
            }
        }
        return false;
    }
}
