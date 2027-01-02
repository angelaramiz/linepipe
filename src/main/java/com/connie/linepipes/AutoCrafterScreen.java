package com.connie.linepipes;

import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;

/**
 * Adaptive GUI of the autocrafter pipe (H10-F8/F9). It draws the recipe
 * layout reported by the controller: 3x3 bench pattern, furnace input/fuel/
 * output slots, or a custom list; shows recipe slots, side roles, tier
 * throughput and the live promise/status line.
 */
public class AutoCrafterScreen extends AbstractContainerScreen<AutoCrafterMenu> {
    private static final int TEXT = 0x404040;
    private static final int TITLE = 0x1F4E8C;
    private static final int OK = 0x1B6E20;
    private static final int WARN = 0x8A4B00;
    private static final int BAD = 0x9E1B1B;

    public AutoCrafterScreen(AutoCrafterMenu menu, Inventory inventory, Component title) {
        super(menu, inventory, title);
        this.imageWidth = 320;
        this.imageHeight = 236;
        this.titleLabelY = -1000;
        this.inventoryLabelY = -1000;
    }

    private AutoCrafterMenu.Snapshot snap() {
        return menu.snapshot();
    }

    private AutoCrafterMenu.RecipeView firstRecipe() {
        for (AutoCrafterMenu.RecipeView view : snap().recipes) {
            if (view.present) {
                return view;
            }
        }
        return snap().recipes.isEmpty() ? new AutoCrafterMenu.RecipeView() : snap().recipes.get(0);
    }

    private int configuredRecipes() {
        int count = 0;
        for (AutoCrafterMenu.RecipeView view : snap().recipes) {
            if (view.present) {
                count++;
            }
        }
        return count;
    }

    private Component statusLine() {
        AutoCrafterMenu.Snapshot s = snap();
        String id = s.statusId == null ? "idle" : s.statusId;
        return switch (id) {
            case "missing_ingredient" -> Component.translatable("linepipes.autocrafter.status.missing_ingredient",
                s.statusDetail);
            case "no_space_result" -> Component.translatable("linepipes.autocrafter.status.no_space_result");
            case "waiting_delivery" -> Component.translatable("linepipes.autocrafter.status.waiting_delivery",
                s.waiting);
            case "crafting" -> Component.translatable("linepipes.autocrafter.status.crafting",
                s.progressA, s.progressB);
            case "no_controller" -> Component.translatable("linepipes.autocrafter.status.no_controller");
            case "no_recipe" -> Component.translatable("linepipes.autocrafter.status.no_recipe");
            case "recipe_invalid" -> Component.translatable("linepipes.autocrafter.status.recipe_invalid");
            case "controller_invalid" -> Component.translatable("linepipes.autocrafter.status.controller_invalid");
            case "condition_false" -> Component.translatable("linepipes.autocrafter.status.condition_false");
            case "timer_wait" -> Component.translatable("linepipes.autocrafter.status.timer_wait");
            default -> Component.translatable("linepipes.autocrafter.status.idle");
        };
    }

    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        this.renderBackground(graphics);
        super.render(graphics, mouseX, mouseY, partialTick);
    }

    @Override
    protected void renderLabels(GuiGraphics graphics, int mouseX, int mouseY) {
    }

    private static void slotBox(GuiGraphics graphics, int x, int y) {
        graphics.fill(x - 1, y - 1, x + 17, y + 17, 0xFF373737);
        graphics.fill(x, y, x + 16, y + 16, 0xFF8B8B8B);
    }

    private void drawStack(GuiGraphics graphics, ItemStack stack, int x, int y, int count) {
        slotBox(graphics, x, y);
        if (stack != null && !stack.isEmpty()) {
            graphics.renderItem(stack, x, y);
            if (count > 1) {
                graphics.drawString(font, Integer.toString(count), x + 10, y + 9, 0xFFFFFF, true);
            }
        }
    }

    @Override
    protected void renderBg(GuiGraphics graphics, float partialTick, int mouseX, int mouseY) {
        int x = leftPos;
        int y = topPos;
        AutoCrafterMenu.Snapshot s = snap();
        AutoCrafterTier tier = AutoCrafterTier.byName(s.tierId);
        AutoCrafterMenu.RecipeView recipe = firstRecipe();

        graphics.fill(x - 1, y - 1, x + imageWidth + 1, y + imageHeight + 1, 0xFF373737);
        graphics.fill(x, y, x + imageWidth, y + imageHeight, 0xFFC6C6C6);
        graphics.fill(x, y, x + imageWidth - 1, y + 1, 0xFFFFFFFF);
        graphics.fill(x, y, x + 1, y + imageHeight - 1, 0xFFFFFFFF);
        graphics.fill(x + 1, y + imageHeight - 1, x + imageWidth, y + imageHeight, 0xFF555555);
        graphics.fill(x + imageWidth - 1, y + 1, x + imageWidth, y + imageHeight - 1, 0xFF555555);

        String title = Component.translatable("linepipes.autocrafter.title",
            tier == null ? Component.literal(s.tierId) : tier.label()).getString();
        graphics.drawString(font, title, x + 8, y + 7, TITLE, false);
        String recipesLabel = Component.translatable("linepipes.autocrafter.recipes",
            configuredRecipes(), s.recipeLimit).getString();
        graphics.drawString(font, recipesLabel, x + imageWidth - 8 - font.width(recipesLabel), y + 7, TEXT, false);

        String controller = Component.translatable("linepipes.autocrafter.controller",
            s.controllerMode, s.controllerBlock.isEmpty() ? "-" : s.controllerBlock,
            s.controllerRecipeType.isEmpty() ? "-" : s.controllerRecipeType).getString();
        graphics.drawString(font, controller, x + 8, y + 19, TEXT, false);

        Component status = statusLine();
        int statusColor = switch (s.statusId) {
            case "crafting", "waiting_delivery", "idle" -> OK;
            case "missing_ingredient", "no_space_result", "condition_false", "timer_wait" -> WARN;
            default -> BAD;
        };
        graphics.drawString(font, status, x + 8, y + 31, statusColor, false);

        // Adaptive recipe area.
        int areaX = x + 8;
        int areaY = y + 44;
        int areaW = imageWidth - 16;
        int areaH = 108;
        graphics.fill(areaX, areaY, areaX + areaW, areaY + areaH, 0xFFB8B8B8);
        graphics.fill(areaX + 1, areaY + 1, areaX + areaW - 1, areaY + areaH - 1, 0xFFD6D6D6);

        if (!recipe.present) {
            String none = Component.translatable("linepipes.autocrafter.no_recipe_slot").getString();
            graphics.drawCenteredString(font, none, x + imageWidth / 2, areaY + 46, TEXT);
        } else if ("bench".equals(s.controllerMode)) {
            int gridX = areaX + 12;
            int gridY = areaY + 8;
            for (int i = 0; i < 9; i++) {
                int col = i % 3;
                int row = i / 3;
                ItemStack stack = i < recipe.pattern.size() ? recipe.pattern.get(i) : ItemStack.EMPTY;
                drawStack(graphics, stack, gridX + col * 20, gridY + row * 20, 1);
            }
            int arrowX = gridX + 3 * 20 + 10;
            graphics.drawString(font, "->", arrowX, gridY + 24, TEXT, false);
            drawStack(graphics, recipe.result, arrowX + 20, gridY + 18, recipe.result.getCount());
            graphics.drawString(font, Component.translatable("linepipes.autocrafter.pattern_3x3")
                .getString(), gridX, areaY + areaH - 14, TEXT, false);
        } else if ("furnace".equals(s.controllerMode)) {
            ItemStack input = recipe.ingredients.isEmpty() ? ItemStack.EMPTY : recipe.ingredients.get(0).key;
            int inCount = recipe.ingredients.isEmpty() ? 0 : recipe.ingredients.get(0).count;
            drawStack(graphics, input, areaX + 56, areaY + 8, inCount);
            graphics.drawString(font, Component.translatable("linepipes.controller.slot.input").getString(),
                areaX + 80, areaY + 12, TEXT, false);
            drawStack(graphics, recipe.fuel, areaX + 20, areaY + 54, 1);
            graphics.drawString(font, Component.translatable("linepipes.controller.slot.fuel").getString(),
                areaX + 44, areaY + 58, TEXT, false);
            graphics.drawString(font, "->", areaX + 70, areaY + 58, TEXT, false);
            drawStack(graphics, recipe.result, areaX + 98, areaY + 54, recipe.result.getCount());
            graphics.drawString(font, Component.translatable("linepipes.controller.slot.output").getString(),
                areaX + 122, areaY + 58, TEXT, false);
            graphics.drawString(font, Component.translatable("linepipes.autocrafter.furnace_layout")
                .getString(), areaX + 20, areaY + 90, TEXT, false);
        } else {
            int listX = areaX + 12;
            int listY = areaY + 8;
            for (int i = 0; i < Math.min(3, recipe.ingredients.size()); i++) {
                AutoCrafterMenu.IngredientView ingredient = recipe.ingredients.get(i);
                drawStack(graphics, ingredient.key, listX, listY + i * 20, ingredient.count);
            }
            int arrowX = listX + 84;
            graphics.drawString(font, "->", arrowX, areaY + 46, TEXT, false);
            drawStack(graphics, recipe.result, arrowX + 22, areaY + 38, recipe.result.getCount());
            graphics.drawString(font, Component.translatable("linepipes.autocrafter.custom_layout")
                .getString(), areaX + 12, areaY + 90, TEXT, false);
        }

        // Recipe slots strip.
        int stripY = y + 160;
        int slotX = x + 12;
        for (int i = 0; i < s.recipes.size(); i++) {
            AutoCrafterMenu.RecipeView view = s.recipes.get(i);
            if (view.present) {
                drawStack(graphics, view.result, slotX + i * 22, stripY, view.result.getCount());
                graphics.drawString(font, Integer.toString(view.priority), slotX + i * 22 + 1,
                    stripY + 19, TEXT, false);
            } else {
                slotBox(graphics, slotX + i * 22, stripY);
            }
        }
        String sides = Component.translatable("linepipes.autocrafter.sides",
            s.facing, sideSummary(s)).getString();
        graphics.drawString(font, sides, x + 12, stripY + 28, TEXT, false);

        String traffic = Component.translatable("linepipes.autocrafter.traffic",
            s.throughput, s.throughput * 2).getString();
        graphics.drawString(font, traffic, x + 12, stripY + 40, TEXT, false);
        String buffers = Component.translatable("linepipes.autocrafter.buffers",
            s.bufferInputItems, s.bufferOutputItems).getString();
        graphics.drawString(font, buffers, x + 170, stripY + 40, TEXT, false);
    }

    private static String sideSummary(AutoCrafterMenu.Snapshot s) {
        StringBuilder out = new StringBuilder();
        for (String entry : s.sideRoles) {
            int eq = entry.indexOf('=');
            String dir = eq >= 0 ? entry.substring(0, eq) : entry;
            String role = eq >= 0 ? entry.substring(eq + 1) : "";
            if (dir.equals(s.facing) || role.equals("off")) {
                continue;
            }
            if (out.length() > 0) {
                out.append(' ');
            }
            out.append(dir, 0, Math.min(1, dir.length())).append(':').append(role);
        }
        return out.length() == 0 ? "-" : out.toString();
    }
}
