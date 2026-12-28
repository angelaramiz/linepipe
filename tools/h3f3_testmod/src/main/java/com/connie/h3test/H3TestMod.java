package com.connie.h3test;

import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.coordinates.BlockPosArgument;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.common.capabilities.Capability;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.common.util.LazyOptional;
import net.minecraftforge.event.RegisterCommandsEvent;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
import net.minecraftforge.items.IItemHandler;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

/** Mod auxiliar de pruebas H3-F3; no forma parte del jar de LinePipes. */
@Mod("h3test")
public final class H3TestMod {
    public static final String MOD_ID = "h3test";
    public static final DeferredRegister<Block> BLOCKS = DeferredRegister.create(ForgeRegistries.BLOCKS, MOD_ID);
    public static final DeferredRegister<Item> ITEMS = DeferredRegister.create(ForgeRegistries.ITEMS, MOD_ID);
    public static final DeferredRegister<BlockEntityType<?>> BLOCK_ENTITIES =
        DeferredRegister.create(ForgeRegistries.BLOCK_ENTITY_TYPES, MOD_ID);

    public static final RegistryObject<Block> BIG_BARREL = BLOCKS.register("big_barrel",
        () -> new BigBarrelBlock());
    public static final RegistryObject<Item> BIG_BARREL_ITEM = ITEMS.register("big_barrel",
        () -> new BlockItem(BIG_BARREL.get(), new Item.Properties()));
    public static final RegistryObject<Item> BIG_STACK = ITEMS.register("big_stack",
        () -> new Item(new Item.Properties().stacksTo(1024)));
    public static final RegistryObject<BlockEntityType<BigBarrelBlockEntity>> BIG_BARREL_ENTITY =
        BLOCK_ENTITIES.register("big_barrel", () -> BlockEntityType.Builder
            .of(BigBarrelBlockEntity::new, BIG_BARREL.get()).build(null));

    public H3TestMod() {
        IEventBus bus = FMLJavaModLoadingContext.get().getModEventBus();
        BLOCKS.register(bus);
        ITEMS.register(bus);
        BLOCK_ENTITIES.register(bus);
        MinecraftForge.EVENT_BUS.addListener(H3TestMod::onRegisterCommands);
    }

    public static final class BigBarrelBlock extends BaseEntityBlock {
        public BigBarrelBlock() {
            super(Properties.of().strength(1.0F).noOcclusion());
        }

        @Override
        public RenderShape getRenderShape(BlockState state) {
            return RenderShape.INVISIBLE;
        }

        @Nullable
        @Override
        public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
            return new BigBarrelBlockEntity(pos, state);
        }
    }

    public static final class BigBarrelBlockEntity extends BlockEntity {
        private final BigHandler handler = new BigHandler();
        private final LazyOptional<IItemHandler> capability = LazyOptional.of(() -> handler);

        public BigBarrelBlockEntity(BlockPos pos, BlockState state) {
            super(BIG_BARREL_ENTITY.get(), pos, state);
        }

        public BigHandler handler() {
            return handler;
        }

        @Override
        public <T> LazyOptional<T> getCapability(@NotNull Capability<T> cap, @Nullable Direction side) {
            if (cap == ForgeCapabilities.ITEM_HANDLER) {
                return capability.cast();
            }
            return super.getCapability(cap, side);
        }

        @Override
        public void invalidateCaps() {
            super.invalidateCaps();
            capability.invalidate();
        }
    }

    /** Handler de 27 slots con limite 1024 por slot. */
    public static final class BigHandler implements IItemHandler {
        public static final int SLOTS = 27;
        public static final int LIMIT = 1024;
        private final ItemStack[] stacks = new ItemStack[SLOTS];

        public BigHandler() {
            for (int i = 0; i < SLOTS; i++) {
                stacks[i] = ItemStack.EMPTY;
            }
        }

        public void setSlot(int slot, ItemStack stack) {
            stacks[slot] = stack;
        }

        @Override
        public int getSlots() {
            return SLOTS;
        }

        @Override
        public @NotNull ItemStack getStackInSlot(int slot) {
            return stacks[slot];
        }

        @Override
        public int getSlotLimit(int slot) {
            return LIMIT;
        }

        @Override
        public boolean isItemValid(int slot, @NotNull ItemStack stack) {
            return true;
        }

        @Override
        public @NotNull ItemStack insertItem(int slot, @NotNull ItemStack stack, boolean simulate) {
            if (stack.isEmpty()) {
                return stack;
            }
            ItemStack current = stacks[slot];
            int limit = Math.min(LIMIT, stack.getMaxStackSize());
            if (!current.isEmpty() && !ItemStack.isSameItemSameTags(current, stack)) {
                return stack;
            }
            int room = current.isEmpty() ? limit : limit - current.getCount();
            int accepted = Math.min(room, stack.getCount());
            if (accepted <= 0) {
                return stack;
            }
            if (!simulate) {
                if (current.isEmpty()) {
                    ItemStack copy = stack.copy();
                    copy.setCount(accepted);
                    stacks[slot] = copy;
                } else {
                    current.grow(accepted);
                }
            }
            ItemStack rejected = stack.copy();
            rejected.setCount(stack.getCount() - accepted);
            return rejected;
        }

        @Override
        public @NotNull ItemStack extractItem(int slot, int amount, boolean simulate) {
            ItemStack current = stacks[slot];
            if (current.isEmpty() || amount <= 0) {
                return ItemStack.EMPTY;
            }
            int taken = Math.min(amount, current.getCount());
            ItemStack result = current.copy();
            result.setCount(taken);
            if (!simulate) {
                current.shrink(taken);
                if (current.isEmpty()) {
                    stacks[slot] = ItemStack.EMPTY;
                }
            }
            return result;
        }
    }

    private static void onRegisterCommands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("h3test")
            .requires(source -> source.hasPermission(2))
            .then(Commands.literal("fill")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("count", IntegerArgumentType.integer(1, 1024))
                        .executes(context -> fill(context)))))
            .then(Commands.literal("clear")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .executes(context -> clear(context))))
            .then(Commands.literal("count")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .executes(context -> count(context)))));
    }

    private static BigBarrelBlockEntity barrel(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(context.getSource().getLevel().getBlockEntity(pos) instanceof BigBarrelBlockEntity barrel)) {
            throw new SimpleCommandExceptionType(
                Component.literal("No hay h3test:big_barrel en esa posicion")).create();
        }
        return barrel;
    }

    private static int fill(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BigBarrelBlockEntity barrel = barrel(context);
        int amount = IntegerArgumentType.getInteger(context, "count");
        barrel.handler().setSlot(0, new ItemStack(BIG_STACK.get(), amount));
        barrel.setChanged();
        context.getSource().sendSuccess(() -> Component.literal("h3test: "+amount+" big_stack en slot 0"), false);
        return amount;
    }

    private static int clear(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BigBarrelBlockEntity barrel = barrel(context);
        for (int i = 0; i < BigHandler.SLOTS; i++) {
            barrel.handler().setSlot(i, ItemStack.EMPTY);
        }
        barrel.setChanged();
        context.getSource().sendSuccess(() -> Component.literal("h3test: big_barrel vaciado"), false);
        return 1;
    }

    private static int count(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BigBarrelBlockEntity barrel = barrel(context);
        int total = 0;
        for (int i = 0; i < BigHandler.SLOTS; i++) {
            total += barrel.handler().getStackInSlot(i).getCount();
        }
        final int shown = total;
        context.getSource().sendSuccess(() -> Component.literal("h3test count="+shown), false);
        return total;
    }
}
