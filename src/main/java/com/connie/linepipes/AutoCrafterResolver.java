package com.connie.linepipes;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.AbstractCookingRecipe;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraftforge.registries.ForgeRegistries;

/**
 * Resolves recipe slots of an autocrafter against the recipe controller
 * (H10-F8). Bench recipes mirror the bench 3x3 pattern; furnace and other
 * vanilla RecipeTypes resolve the first matching recipe from the recipe
 * manager; custom recipes keep explicitly configured ingredients.
 */
final class AutoCrafterResolver {
    private AutoCrafterResolver() {
    }

    /** Copies the bench machine pattern + preview result into a recipe slot. */
    static boolean syncBench(RecipeControllerBlockEntity controller, AutoCrafterRecipe recipe) {
        if (controller.mode() != RecipeControllerBlockEntity.Mode.BENCH) {
            return false;
        }
        ItemStack preview = controller.previewResult();
        if (preview.isEmpty()) {
            return false;
        }
        List<ItemStack> pattern = controller.pattern();
        recipe.result = preview.copy();
        recipe.ingredients.clear();
        recipe.pattern.clear();
        for (int i = 0; i < 9; i++) {
            ItemStack ghost = i < pattern.size() ? pattern.get(i).copy() : ItemStack.EMPTY;
            if (!ghost.isEmpty()) {
                ghost.setCount(1);
            }
            recipe.pattern.add(ghost);
            if (!ghost.isEmpty()) {
                recipe.addIngredient(ghost, 1);
            }
        }
        recipe.recipeType = controller.recipeTypeId();
        recipe.fuel = ItemStack.EMPTY;
        recipe.cookTicks = 0;
        return true;
    }

    /**
     * Resolves a result item against the controller's RecipeType. For bench
     * the preview result must match; for known recipe types the first recipe
     * with that result (sorted by id) provides ingredients/result/cook time;
     * for custom/unknown modes the result is stored as configured and the
     * caller keeps/sets explicit ingredients.
     */
    static boolean resolveResult(ServerLevel level, RecipeControllerBlockEntity controller,
                                 AutoCrafterRecipe recipe, ItemStack requested, int requestedCount) {
        if (requested == null || requested.isEmpty()) {
            return false;
        }
        RecipeControllerBlockEntity.Mode mode = controller.mode();
        if (mode == RecipeControllerBlockEntity.Mode.BENCH) {
            ItemStack preview = controller.previewResult();
            if (preview.isEmpty() || !ItemStack.isSameItem(requested, preview)) {
                return false;
            }
            return syncBench(controller, recipe);
        }
        if (mode == RecipeControllerBlockEntity.Mode.INVALID) {
            return false;
        }
        ResourceLocation typeId = controller.recipeTypeLocation();
        RecipeType<?> type = typeId == null ? null : ForgeRegistries.RECIPE_TYPES.getValue(typeId);
        if (type != null) {
            Recipe<?> found = findRecipe(level, type, requested);
            if (found != null) {
                ItemStack result = found.getResultItem(level.registryAccess());
                if (!result.isEmpty()) {
                    recipe.result = result.copy();
                    recipe.ingredients.clear();
                    recipe.pattern.clear();
                    for (int i = 0; i < 9; i++) {
                        recipe.pattern.add(ItemStack.EMPTY);
                    }
                    for (Ingredient ingredient : found.getIngredients()) {
                        if (ingredient.isEmpty()) {
                            continue;
                        }
                        ItemStack[] options = ingredient.getItems();
                        if (options.length == 0) {
                            continue;
                        }
                        ItemStack key = options[0].copyWithCount(1);
                        recipe.addIngredient(key, 1);
                    }
                    recipe.recipeType = typeId.toString();
                    recipe.cookTicks = found instanceof AbstractCookingRecipe cooking
                        ? Math.max(1, cooking.getCookingTime()) : 0;
                    if (!recipe.isConfigured()) {
                        return false;
                    }
                    return true;
                }
            }
            if (mode == RecipeControllerBlockEntity.Mode.FURNACE
                || mode == RecipeControllerBlockEntity.Mode.STONECUTTER
                || mode == RecipeControllerBlockEntity.Mode.SMITHING) {
                return false;
            }
        }
        // Custom or other mod without resolvable recipe manager entry.
        recipe.result = requested.copyWithCount(Math.max(1, Math.min(64, requestedCount)));
        recipe.pattern.clear();
        for (int i = 0; i < 9; i++) {
            recipe.pattern.add(ItemStack.EMPTY);
        }
        recipe.recipeType = controller.recipeTypeId();
        recipe.cookTicks = 0;
        return true;
    }

    private static Recipe<?> findRecipe(ServerLevel level, RecipeType<?> type, ItemStack wanted) {
        List<Recipe<?>> recipes = new ArrayList<>();
        @SuppressWarnings({"rawtypes", "unchecked"})
        List<Recipe<?>> all = (List) level.getRecipeManager().getAllRecipesFor((RecipeType) type);
        for (Recipe<?> candidate : all) {
            recipes.add(candidate);
        }
        recipes.sort(Comparator.comparing(recipe -> {
            ResourceLocation id = recipe.getId();
            return id == null ? "" : id.toString();
        }));
        Recipe<?> best = null;
        int bestScore = Integer.MIN_VALUE;
        for (Recipe<?> recipe : recipes) {
            ItemStack result = recipe.getResultItem(level.registryAccess());
            if (result.isEmpty() || !ItemStack.isSameItem(result, wanted)) {
                continue;
            }
            int score = 0;
            if (!recipe.getIngredients().isEmpty() && !recipe.getIngredients().get(0).isEmpty()) {
                ItemStack[] options = recipe.getIngredients().get(0).getItems();
                if (options.length > 0) {
                    ResourceLocation key = BuiltInRegistries.ITEM.getKey(options[0].getItem());
                    if (key != null && key.getPath().startsWith("raw_")) {
                        score += 10;
                    }
                    if (key != null && key.getPath().contains("deepslate")) {
                        score -= 5;
                    }
                }
            }
            if (score > bestScore) {
                bestScore = score;
                best = recipe;
            }
        }
        return best;
    }

    /** Items per fuel unit for a furnace recipe (at least 1). */
    static int itemsPerFuel(ItemStack fuel, int cookTicks) {
        if (fuel == null || fuel.isEmpty()) {
            return 0;
        }
        int burn = net.minecraftforge.common.ForgeHooks.getBurnTime(fuel, null);
        int cook = Math.max(1, cookTicks <= 0 ? 200 : cookTicks);
        if (burn <= 0) {
            return 0;
        }
        return Math.max(1, burn / cook);
    }

    static String itemName(ItemStack stack) {
        if (stack == null || stack.isEmpty()) {
            return "?";
        }
        ResourceLocation key = BuiltInRegistries.ITEM.getKey(stack.getItem());
        return key == null ? "?" : key.toString();
    }
}
