package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.items.IItemHandler;

/**
 * Requester port configuration (H10-F5): keeps {@code target} units of one
 * item in the adjacent inventory, taking from the network only what is
 * missing. Stored per pipe face and persisted in NBT.
 */
public final class RequesterConfig {
    public static final int MAX_TARGET = 1_000_000;

    private boolean enabled;
    private String itemId = "";
    private int target;
    /** Cached stack used for comparisons; never consumed. */
    private ItemStack reference = ItemStack.EMPTY;

    public RequesterConfig() {
    }

    public boolean enabled() {
        return enabled && !itemId.isEmpty() && target > 0;
    }

    public boolean enabledRaw() {
        return enabled;
    }

    public String itemId() {
        return itemId;
    }

    public int target() {
        return target;
    }

    public void configure(String id, int target) {
        this.itemId = id == null ? "" : id;
        this.target = Math.max(0, Math.min(MAX_TARGET, target));
        this.enabled = !this.itemId.isEmpty() && this.target > 0;
        this.reference = stackOf(this.itemId);
    }

    public void disable() {
        this.enabled = false;
        this.target = 0;
    }

    @Nullable
    private static ItemStack stackOf(String id) {
        ResourceLocation key = ResourceLocation.tryParse(id);
        if (key == null) {
            return ItemStack.EMPTY;
        }
        Item item = BuiltInRegistries.ITEM.get(key);
        if (item == null || item == net.minecraft.world.item.Items.AIR) {
            return ItemStack.EMPTY;
        }
        return new ItemStack(item);
    }

    public ItemStack reference() {
        if (reference == null) {
            reference = stackOf(itemId);
        }
        return reference;
    }

    public boolean matches(ItemStack stack) {
        if (!enabled() || stack == null || stack.isEmpty()) {
            return false;
        }
        ItemStack ref = reference();
        return !ref.isEmpty() && ItemStack.isSameItemSameTags(ref, stack);
    }

    /** Counts matching units currently in the handler. */
    public int countIn(@Nullable IItemHandler handler) {
        if (handler == null || !enabled()) {
            return 0;
        }
        int total = 0;
        ItemStack ref = reference();
        if (ref.isEmpty()) {
            return 0;
        }
        for (int slot = 0; slot < handler.getSlots(); slot++) {
            ItemStack current = handler.getStackInSlot(slot);
            if (!current.isEmpty() && ItemStack.isSameItemSameTags(current, ref)) {
                total += current.getCount();
            }
        }
        return total;
    }

    public CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        tag.putBoolean("Enabled", enabled);
        tag.putString("Item", itemId);
        tag.putInt("Count", target);
        return tag;
    }

    public void load(CompoundTag tag) {
        String loaded = tag.getString("Item");
        int count = Math.max(0, Math.min(MAX_TARGET, tag.getInt("Count")));
        this.itemId = loaded;
        this.target = count;
        this.enabled = tag.getBoolean("Enabled") && !loaded.isEmpty() && count > 0;
        this.reference = stackOf(loaded);
    }

    public String describe() {
        if (!enabled()) {
            return "off";
        }
        return itemId + " x" + target;
    }
}
