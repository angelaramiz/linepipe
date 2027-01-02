package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.world.item.ItemStack;

/**
 * One recipe slot stored in an autocrafter pipe (H10-F8/F9/F10).
 * Ingredients are flattened (item + count per craft); pattern keeps the 3x3
 * ghost layout for display on bench controllers. Fuel, timer, priority,
 * condition and link hooks are persisted for the engine.
 */
public final class AutoCrafterRecipe {
    public static final class Ingredient {
        public ItemStack key = ItemStack.EMPTY;
        public int count;

        public Ingredient() {
        }

        public Ingredient(ItemStack key, int count) {
            this.key = key == null ? ItemStack.EMPTY : key.copyWithCount(1);
            this.count = Math.max(1, count);
        }

        public CompoundTag save() {
            CompoundTag tag = new CompoundTag();
            tag.put("Item", key.save(new CompoundTag()));
            tag.putInt("Count", count);
            return tag;
        }

        public static Ingredient load(CompoundTag tag) {
            Ingredient ingredient = new Ingredient();
            ingredient.key = ItemStack.of(tag.getCompound("Item"));
            ingredient.count = Math.max(1, tag.getInt("Count"));
            return ingredient;
        }
    }

    /** Result per craft; count is the recipe output count. */
    public ItemStack result = ItemStack.EMPTY;
    public final List<Ingredient> ingredients = new ArrayList<>();
    /** 9 ghost slots for 3x3 bench display (empty for other modes). */
    public final List<ItemStack> pattern = new ArrayList<>();
    /** Fuel item for furnace-like controllers (empty if not applicable). */
    public ItemStack fuel = ItemStack.EMPTY;
    /** Cooking time in ticks for furnace recipes (0 if not applicable). */
    public int cookTicks;
    public boolean enabled = true;
    public int priority;
    public String recipeType = "";
    /** F9 meta stock target count and destination (pipe insertion port). */
    public int targetCount;
    public String destDimension = "";
    public long destPipePos = Long.MIN_VALUE;
    public int destFace = -1;
    /** F9/F10: minimum timer interval between batches (ticks, 0=off). */
    public int timerTicks;
    /** F10 condition hook: none, redstone, gate, item_below, signal. */
    public String conditionType = "none";
    public String conditionItem = "";
    public int conditionThreshold;
    public int conditionX;
    public int conditionY;
    public int conditionZ;
    public int conditionFace = -1;
    /** F10 netherite link target (autocrafter pos+dim). */
    public String linkDimension = "";
    public long linkPos = Long.MIN_VALUE;

    public AutoCrafterRecipe() {
        for (int i = 0; i < 9; i++) {
            pattern.add(ItemStack.EMPTY);
        }
    }

    public boolean isConfigured() {
        return !result.isEmpty() && !ingredients.isEmpty();
    }

    public boolean hasDestination() {
        return !destDimension.isEmpty() && destPipePos != Long.MIN_VALUE && destFace >= 0;
    }

    public boolean hasLink() {
        return !linkDimension.isEmpty() && linkPos != Long.MIN_VALUE;
    }

    public AutoCrafterRecipe copy() {
        return load(save());
    }

    public CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        tag.put("Result", result.save(new CompoundTag()));
        ListTag list = new ListTag();
        for (Ingredient ingredient : ingredients) {
            if (!ingredient.key.isEmpty() && ingredient.count > 0) {
                list.add(ingredient.save());
            }
        }
        tag.put("Ingredients", list);
        ListTag pat = new ListTag();
        for (int i = 0; i < 9; i++) {
            ItemStack stack = i < pattern.size() ? pattern.get(i) : ItemStack.EMPTY;
            CompoundTag entry = stack.save(new CompoundTag());
            entry.putByte("Slot", (byte) i);
            pat.add(entry);
        }
        tag.put("Pattern", pat);
        if (!fuel.isEmpty()) {
            tag.put("Fuel", fuel.save(new CompoundTag()));
        }
        tag.putInt("CookTicks", cookTicks);
        tag.putBoolean("Enabled", enabled);
        tag.putInt("Priority", priority);
        tag.putString("RecipeType", recipeType == null ? "" : recipeType);
        tag.putInt("TargetCount", targetCount);
        tag.putString("DestDimension", destDimension == null ? "" : destDimension);
        tag.putLong("DestPipePos", destPipePos);
        tag.putInt("DestFace", destFace);
        tag.putInt("TimerTicks", timerTicks);
        tag.putString("ConditionType", conditionType == null ? "none" : conditionType);
        tag.putString("ConditionItem", conditionItem == null ? "" : conditionItem);
        tag.putInt("ConditionThreshold", conditionThreshold);
        tag.putInt("ConditionX", conditionX);
        tag.putInt("ConditionY", conditionY);
        tag.putInt("ConditionZ", conditionZ);
        tag.putInt("ConditionFace", conditionFace);
        tag.putString("LinkDimension", linkDimension == null ? "" : linkDimension);
        tag.putLong("LinkPos", linkPos);
        return tag;
    }

    public static AutoCrafterRecipe load(CompoundTag tag) {
        AutoCrafterRecipe recipe = new AutoCrafterRecipe();
        recipe.result = ItemStack.of(tag.getCompound("Result"));
        ListTag list = tag.getList("Ingredients", Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size(); i++) {
            Ingredient ingredient = Ingredient.load(list.getCompound(i));
            if (!ingredient.key.isEmpty()) {
                recipe.ingredients.add(ingredient);
            }
        }
        ListTag pat = tag.getList("Pattern", Tag.TAG_COMPOUND);
        for (int i = 0; i < pat.size(); i++) {
            CompoundTag entry = pat.getCompound(i);
            int slot = entry.getByte("Slot") & 0xFF;
            if (slot >= 0 && slot < 9) {
                recipe.pattern.set(slot, ItemStack.of(entry));
            }
        }
        if (tag.contains("Fuel", Tag.TAG_COMPOUND)) {
            recipe.fuel = ItemStack.of(tag.getCompound("Fuel"));
        }
        recipe.cookTicks = Math.max(0, tag.getInt("CookTicks"));
        recipe.enabled = !tag.contains("Enabled") || tag.getBoolean("Enabled");
        recipe.priority = Math.max(0, tag.getInt("Priority"));
        recipe.recipeType = tag.getString("RecipeType");
        recipe.targetCount = Math.max(0, tag.getInt("TargetCount"));
        recipe.destDimension = tag.getString("DestDimension");
        recipe.destPipePos = tag.contains("DestPipePos", Tag.TAG_LONG)
            ? tag.getLong("DestPipePos") : Long.MIN_VALUE;
        recipe.destFace = tag.contains("DestFace", Tag.TAG_INT) ? tag.getInt("DestFace") : -1;
        recipe.timerTicks = Math.max(0, tag.getInt("TimerTicks"));
        recipe.conditionType = tag.contains("ConditionType", Tag.TAG_STRING)
            ? tag.getString("ConditionType") : "none";
        recipe.conditionItem = tag.getString("ConditionItem");
        recipe.conditionThreshold = tag.getInt("ConditionThreshold");
        recipe.conditionX = tag.getInt("ConditionX");
        recipe.conditionY = tag.getInt("ConditionY");
        recipe.conditionZ = tag.getInt("ConditionZ");
        recipe.conditionFace = tag.contains("ConditionFace", Tag.TAG_INT)
            ? tag.getInt("ConditionFace") : -1;
        recipe.linkDimension = tag.getString("LinkDimension");
        recipe.linkPos = tag.contains("LinkPos", Tag.TAG_LONG) ? tag.getLong("LinkPos") : Long.MIN_VALUE;
        return recipe;
    }

    /** Adds count to an existing ingredient key or appends a new one. */
    public void addIngredient(ItemStack key, int count) {
        if (key == null || key.isEmpty() || count <= 0) {
            return;
        }
        for (Ingredient ingredient : ingredients) {
            if (ItemStack.isSameItemSameTags(ingredient.key, key)) {
                ingredient.count += count;
                return;
            }
        }
        ingredients.add(new Ingredient(key, count));
    }

    public AutoCrafterRecipe withIngredient(ItemStack key, int count) {
        ingredients.clear();
        if (key != null && !key.isEmpty() && count > 0) {
            ingredients.add(new Ingredient(key, count));
        }
        return this;
    }

    public String describe() {
        StringBuilder out = new StringBuilder();
        out.append("priority=").append(priority);
        out.append(" enabled=").append(enabled);
        out.append(" result=").append(result.isEmpty() ? "-" : result.getCount() + "x"
            + net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(result.getItem()));
        out.append(" ingredients=");
        for (int i = 0; i < ingredients.size(); i++) {
            Ingredient ingredient = ingredients.get(i);
            if (i > 0) {
                out.append(',');
            }
            out.append(ingredient.count).append("x")
                .append(net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(ingredient.key.getItem()));
        }
        if (!fuel.isEmpty()) {
            out.append(" fuel=").append(net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(fuel.getItem()));
        }
        if (targetCount > 0) {
            out.append(" target=").append(targetCount);
        }
        if (hasDestination()) {
            out.append(" dest=").append(destDimension).append('@').append(destPipePos)
                .append(':').append(destFace);
        }
        if (conditionType != null && !conditionType.equals("none")) {
            out.append(" condition=").append(conditionType).append(':').append(conditionThreshold);
        }
        if (timerTicks > 0) {
            out.append(" timer=").append(timerTicks);
        }
        if (hasLink()) {
            out.append(" link=").append(linkDimension).append('@').append(linkPos);
        }
        return out.toString();
    }
}
