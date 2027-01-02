package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.world.item.ItemStack;

/**
 * Persistent active batch of an autocrafter (H10-F9). Stores the promise
 * reservations (source ports per ingredient and destination slots for the
 * result) so saving/reloading in the middle of a batch keeps everything
 * accounted without loss or duplication.
 */
final class CraftBatch {
    enum Phase {
        EXTRACTING("extracting"),
        INSERTING("inserting"),
        CRAFTING("crafting");

        final String id;

        Phase(String id) {
            this.id = id;
        }

        static Phase byId(String raw) {
            for (Phase phase : values()) {
                if (phase.id.equals(raw)) {
                    return phase;
                }
            }
            return EXTRACTING;
        }
    }

    static final class SourceReservation {
        String dim = "";
        long pipePos = Long.MIN_VALUE;
        int face = -1;
        int remaining;

        SourceReservation() {
        }

        SourceReservation(String dim, long pipePos, int face, int remaining) {
            this.dim = dim;
            this.pipePos = pipePos;
            this.face = face;
            this.remaining = remaining;
        }

        SourceReservation copy() {
            return new SourceReservation(dim, pipePos, face, remaining);
        }

        CompoundTag save() {
            CompoundTag tag = new CompoundTag();
            tag.putString("Dim", dim);
            tag.putLong("Pos", pipePos);
            tag.putInt("Face", face);
            tag.putInt("Remaining", remaining);
            return tag;
        }

        static SourceReservation load(CompoundTag tag) {
            return new SourceReservation(tag.getString("Dim"), tag.getLong("Pos"),
                tag.getInt("Face"), Math.max(0, tag.getInt("Remaining")));
        }
    }

    static final class Demand {
        ItemStack key = ItemStack.EMPTY;
        int needed;
        boolean fuel;
        int extracted;
        int inserted;
        final List<SourceReservation> reservations = new ArrayList<>();

        Demand() {
        }

        Demand(ItemStack key, int needed, boolean fuel) {
            this.key = key.copyWithCount(1);
            this.needed = needed;
            this.fuel = fuel;
        }

        int remainingToExtract() {
            return Math.max(0, needed - extracted);
        }

        CompoundTag save() {
            CompoundTag tag = new CompoundTag();
            tag.put("Key", key.save(new CompoundTag()));
            tag.putInt("Needed", needed);
            tag.putBoolean("Fuel", fuel);
            tag.putInt("Extracted", extracted);
            tag.putInt("Inserted", inserted);
            ListTag list = new ListTag();
            for (SourceReservation reservation : reservations) {
                list.add(reservation.save());
            }
            tag.put("Reservations", list);
            return tag;
        }

        static Demand load(CompoundTag tag) {
            Demand demand = new Demand();
            demand.key = ItemStack.of(tag.getCompound("Key"));
            demand.needed = Math.max(0, tag.getInt("Needed"));
            demand.fuel = tag.getBoolean("Fuel");
            demand.extracted = Math.max(0, tag.getInt("Extracted"));
            demand.inserted = Math.max(0, tag.getInt("Inserted"));
            ListTag list = tag.getList("Reservations", Tag.TAG_COMPOUND);
            for (int i = 0; i < list.size(); i++) {
                demand.reservations.add(SourceReservation.load(list.getCompound(i)));
            }
            return demand;
        }
    }

    UUID id = UUID.randomUUID();
    int recipeIndex;
    int totalCrafts;
    int doneCrafts;
    int totalResultCount;
    int producedResultCount;
    String controllerMode = "custom";
    String recipeType = "";
    ItemStack result = ItemStack.EMPTY;
    int cookTicks;
    int craftTicks = 20;
    int virtualProgress;
    int stallTicks;
    Phase phase = Phase.EXTRACTING;
    boolean destBuffer;
    String destDim = "";
    long destPipePos = Long.MIN_VALUE;
    int destFace = -1;
    final List<Demand> demands = new ArrayList<>();
    /** Reserved destination slot indices (only for pipe-port destinations). */
    final List<Integer> reservedSlots = new ArrayList<>();

    int totalWaiting() {
        int sum = 0;
        for (Demand demand : demands) {
            sum += Math.max(0, demand.needed - demand.extracted);
        }
        return sum;
    }

    int totalNeededUnits() {
        int sum = 0;
        for (Demand demand : demands) {
            sum += demand.needed;
        }
        return sum;
    }

    int totalExtractedUnits() {
        int sum = 0;
        for (Demand demand : demands) {
            sum += demand.extracted;
        }
        return sum;
    }

    boolean allExtracted() {
        for (Demand demand : demands) {
            if (demand.extracted < demand.needed) {
                return false;
            }
        }
        return true;
    }

    boolean allInserted() {
        for (Demand demand : demands) {
            if (demand.inserted < demand.needed) {
                return false;
            }
        }
        return true;
    }

    CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        tag.putLong("IdMost", id.getMostSignificantBits());
        tag.putLong("IdLeast", id.getLeastSignificantBits());
        tag.putInt("RecipeIndex", recipeIndex);
        tag.putInt("TotalCrafts", totalCrafts);
        tag.putInt("DoneCrafts", doneCrafts);
        tag.putInt("TotalResult", totalResultCount);
        tag.putInt("ProducedResult", producedResultCount);
        tag.putString("ControllerMode", controllerMode);
        tag.putString("RecipeType", recipeType == null ? "" : recipeType);
        tag.put("Result", result.save(new CompoundTag()));
        tag.putInt("CookTicks", cookTicks);
        tag.putInt("CraftTicks", craftTicks);
        tag.putInt("VirtualProgress", virtualProgress);
        tag.putInt("StallTicks", stallTicks);
        tag.putString("Phase", phase.id);
        tag.putBoolean("DestBuffer", destBuffer);
        tag.putString("DestDim", destDim == null ? "" : destDim);
        tag.putLong("DestPipePos", destPipePos);
        tag.putInt("DestFace", destFace);
        ListTag demandList = new ListTag();
        for (Demand demand : demands) {
            demandList.add(demand.save());
        }
        tag.put("Demands", demandList);
        ListTag slots = new ListTag();
        for (int slot : reservedSlots) {
            CompoundTag entry = new CompoundTag();
            entry.putInt("Slot", slot);
            slots.add(entry);
        }
        tag.put("ReservedSlots", slots);
        return tag;
    }

    @Nullable
    static CraftBatch load(CompoundTag tag) {
        if (!tag.contains("Result", Tag.TAG_COMPOUND)) {
            return null;
        }
        CraftBatch batch = new CraftBatch();
        batch.id = new UUID(tag.getLong("IdMost"), tag.getLong("IdLeast"));
        batch.recipeIndex = tag.getInt("RecipeIndex");
        batch.totalCrafts = Math.max(1, tag.getInt("TotalCrafts"));
        batch.doneCrafts = Math.max(0, tag.getInt("DoneCrafts"));
        batch.totalResultCount = Math.max(1, tag.getInt("TotalResult"));
        batch.producedResultCount = Math.max(0, tag.getInt("ProducedResult"));
        batch.controllerMode = tag.getString("ControllerMode");
        batch.recipeType = tag.getString("RecipeType");
        batch.result = ItemStack.of(tag.getCompound("Result"));
        batch.cookTicks = Math.max(0, tag.getInt("CookTicks"));
        batch.craftTicks = Math.max(1, tag.getInt("CraftTicks"));
        batch.virtualProgress = Math.max(0, tag.getInt("VirtualProgress"));
        batch.stallTicks = Math.max(0, tag.getInt("StallTicks"));
        batch.phase = Phase.byId(tag.getString("Phase"));
        batch.destBuffer = tag.getBoolean("DestBuffer");
        batch.destDim = tag.getString("DestDim");
        batch.destPipePos = tag.getLong("DestPipePos");
        batch.destFace = tag.getInt("DestFace");
        ListTag demands = tag.getList("Demands", Tag.TAG_COMPOUND);
        for (int i = 0; i < demands.size(); i++) {
            batch.demands.add(Demand.load(demands.getCompound(i)));
        }
        ListTag slots = tag.getList("ReservedSlots", Tag.TAG_COMPOUND);
        for (int i = 0; i < slots.size(); i++) {
            batch.reservedSlots.add(slots.getCompound(i).getInt("Slot"));
        }
        return batch;
    }
}
