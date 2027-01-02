package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ClickType;
import net.minecraft.world.item.ItemStack;

/**
 * Read-only snapshot menu of the autocrafter pipe (H10-F8). The screen adapts
 * to what the recipe controller reports (3x3 bench pattern, furnace slots or
 * custom layout); all fields are serialized into the open-screen buffer.
 */
public class AutoCrafterMenu extends AbstractContainerMenu {
    public static final class IngredientView {
        public final ItemStack key;
        public final int count;

        IngredientView(ItemStack key, int count) {
            this.key = key;
            this.count = count;
        }
    }

    public static final class RecipeView {
        public boolean present;
        public ItemStack result = ItemStack.EMPTY;
        public boolean enabled = true;
        public int priority;
        public final List<ItemStack> pattern = new ArrayList<>();
        public final List<IngredientView> ingredients = new ArrayList<>();
        public ItemStack fuel = ItemStack.EMPTY;
        public int targetCount;
        public int timerTicks;
        public String condition = "none";
    }

    public static final class Snapshot {
        public BlockPos pos;
        public String tierId = "copper";
        public boolean validController;
        public String controllerMode = "invalid";
        public String controllerBlock = "";
        public String controllerRecipeType = "";
        public String statusId = "idle";
        public String statusDetail = "";
        public int progressA;
        public int progressB;
        public int waiting;
        public String facing = "north";
        public int throughput;
        public int recipeLimit;
        public final List<String> sideRoles = new ArrayList<>();
        public final List<RecipeView> recipes = new ArrayList<>();
        public int bufferInputItems;
        public int bufferOutputItems;

        public static Snapshot capture(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be) {
            Snapshot s = new Snapshot();
            s.pos = pos;
            s.tierId = be.tier().id();
            RecipeControllerBlockEntity controller = be.controller();
            s.validController = controller != null
                && controller.mode() != RecipeControllerBlockEntity.Mode.INVALID;
            s.controllerMode = controller == null ? "invalid" : controller.mode().id();
            s.controllerBlock = controller == null ? "" : controller.machineBlockId();
            s.controllerRecipeType = controller == null ? "" : controller.recipeTypeId();
            s.statusId = be.statusId();
            s.statusDetail = be.statusDetail();
            s.progressA = be.progressA();
            s.progressB = be.progressB();
            s.waiting = be.waitingCount();
            s.facing = be.facing().getName();
            s.throughput = be.tier().throughputPerCycle();
            s.recipeLimit = be.recipeLimit();
            s.bufferInputItems = be.inputItemCount();
            s.bufferOutputItems = be.outputItemCount();
            for (Direction dir : Direction.values()) {
                s.sideRoles.add(dir.getName() + "=" + be.sideRole(dir).id());
            }
            for (int i = 0; i < be.recipeLimit(); i++) {
                AutoCrafterRecipe recipe = be.recipe(i);
                RecipeView view = new RecipeView();
                if (recipe != null) {
                    view.present = recipe.isConfigured();
                    view.result = recipe.result.copy();
                    view.enabled = recipe.enabled;
                    view.priority = recipe.priority;
                    for (int p = 0; p < 9; p++) {
                        view.pattern.add(p < recipe.pattern.size() ? recipe.pattern.get(p).copy()
                            : ItemStack.EMPTY);
                    }
                    for (AutoCrafterRecipe.Ingredient ingredient : recipe.ingredients) {
                        view.ingredients.add(new IngredientView(ingredient.key.copy(), ingredient.count));
                    }
                    view.fuel = recipe.fuel.copy();
                    view.targetCount = recipe.targetCount;
                    view.timerTicks = recipe.timerTicks;
                    view.condition = recipe.conditionType == null ? "none" : recipe.conditionType;
                }
                s.recipes.add(view);
            }
            return s;
        }
    }

    private final BlockPos pos;
    private final Snapshot snapshot;

    public AutoCrafterMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        super(LinePipes.AUTO_CRAFTER_MENU.get(), id);
        this.pos = buffer.readBlockPos();
        this.snapshot = readSnapshot(buffer);
    }

    public AutoCrafterMenu(int id, Inventory inventory, BlockPos pos) {
        super(LinePipes.AUTO_CRAFTER_MENU.get(), id);
        this.pos = pos;
        Snapshot built = new Snapshot();
        built.pos = pos;
        if (inventory.player.level() instanceof ServerLevel server
            && server.getBlockEntity(pos) instanceof AutoCrafterPipeBlockEntity be) {
            built = Snapshot.capture(server, pos, be);
        }
        this.snapshot = built;
    }

    public static void writeSnapshot(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be,
                                     FriendlyByteBuf buffer) {
        Snapshot s = Snapshot.capture(level, pos, be);
        buffer.writeBlockPos(pos);
        buffer.writeUtf(s.tierId);
        buffer.writeBoolean(s.validController);
        buffer.writeUtf(s.controllerMode);
        buffer.writeUtf(s.controllerBlock);
        buffer.writeUtf(s.controllerRecipeType);
        buffer.writeUtf(s.statusId);
        buffer.writeUtf(s.statusDetail);
        buffer.writeVarInt(s.progressA);
        buffer.writeVarInt(s.progressB);
        buffer.writeVarInt(s.waiting);
        buffer.writeUtf(s.facing);
        buffer.writeVarInt(s.throughput);
        buffer.writeVarInt(s.recipeLimit);
        buffer.writeVarInt(s.bufferInputItems);
        buffer.writeVarInt(s.bufferOutputItems);
        buffer.writeVarInt(s.sideRoles.size());
        for (String role : s.sideRoles) {
            buffer.writeUtf(role);
        }
        buffer.writeVarInt(s.recipes.size());
        for (RecipeView view : s.recipes) {
            buffer.writeBoolean(view.present);
            buffer.writeItem(view.result);
            buffer.writeBoolean(view.enabled);
            buffer.writeVarInt(view.priority);
            buffer.writeVarInt(view.pattern.size());
            for (ItemStack stack : view.pattern) {
                buffer.writeItem(stack);
            }
            buffer.writeVarInt(view.ingredients.size());
            for (IngredientView ingredient : view.ingredients) {
                buffer.writeItem(ingredient.key);
                buffer.writeVarInt(ingredient.count);
            }
            buffer.writeItem(view.fuel);
            buffer.writeVarInt(view.targetCount);
            buffer.writeVarInt(view.timerTicks);
            buffer.writeUtf(view.condition == null ? "none" : view.condition);
        }
    }

    private static Snapshot readSnapshot(FriendlyByteBuf buffer) {
        Snapshot s = new Snapshot();
        s.tierId = buffer.readUtf();
        s.validController = buffer.readBoolean();
        s.controllerMode = buffer.readUtf();
        s.controllerBlock = buffer.readUtf();
        s.controllerRecipeType = buffer.readUtf();
        s.statusId = buffer.readUtf();
        s.statusDetail = buffer.readUtf();
        s.progressA = buffer.readVarInt();
        s.progressB = buffer.readVarInt();
        s.waiting = buffer.readVarInt();
        s.facing = buffer.readUtf();
        s.throughput = buffer.readVarInt();
        s.recipeLimit = buffer.readVarInt();
        s.bufferInputItems = buffer.readVarInt();
        s.bufferOutputItems = buffer.readVarInt();
        int roles = buffer.readVarInt();
        for (int i = 0; i < roles; i++) {
            s.sideRoles.add(buffer.readUtf());
        }
        int count = buffer.readVarInt();
        for (int i = 0; i < count; i++) {
            RecipeView view = new RecipeView();
            view.present = buffer.readBoolean();
            view.result = buffer.readItem();
            view.enabled = buffer.readBoolean();
            view.priority = buffer.readVarInt();
            int pattern = buffer.readVarInt();
            for (int p = 0; p < pattern; p++) {
                view.pattern.add(buffer.readItem());
            }
            int ingredients = buffer.readVarInt();
            for (int g = 0; g < ingredients; g++) {
                ItemStack key = buffer.readItem();
                int amount = buffer.readVarInt();
                view.ingredients.add(new IngredientView(key, amount));
            }
            view.fuel = buffer.readItem();
            view.targetCount = buffer.readVarInt();
            view.timerTicks = buffer.readVarInt();
            view.condition = buffer.readUtf();
            s.recipes.add(view);
        }
        return s;
    }

    public Snapshot snapshot() {
        return snapshot;
    }

    public BlockPos pos() {
        return pos;
    }

    @Override
    public void clicked(int slotId, int button, ClickType clickType, Player player) {
        // Read-only snapshot GUI: no item slots exist.
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        return ItemStack.EMPTY;
    }

    @Override
    public boolean stillValid(Player player) {
        return player.level().getBlockState(pos).getBlock() instanceof AutoCrafterPipeBlock
            && player.distanceToSqr(pos.getX() + 0.5, pos.getY() + 0.5, pos.getZ() + 0.5) <= 64.0;
    }
}
