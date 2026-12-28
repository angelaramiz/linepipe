package com.connie.linepipes;

import com.mojang.logging.LogUtils;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.SoundType;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.material.MapColor;
import net.minecraft.world.inventory.MenuType;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.common.extensions.IForgeMenuType;
import net.minecraftforge.event.RegisterCommandsEvent;
import net.minecraftforge.event.level.BlockEvent;
import net.minecraftforge.event.BuildCreativeModeTabContentsEvent;
import net.minecraftforge.eventbus.api.IEventBus;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;
import org.slf4j.Logger;

/**
 * LinePipes: item pipes that behave like a dispatcher for a multi-purpose
 * production line instead of a plain transport tube. Four material tiers
 * (copper, iron, gold, netherite) scale throughput and filter capacity.
 */
@Mod(LinePipes.MOD_ID)
public final class LinePipes {
    public static final String MOD_ID = "linepipes";
    public static final Logger LOGGER = LogUtils.getLogger();

    /** Ticks between dispatch cycles of a network (10 ticks = half a second). */
    public static final int TRANSFER_INTERVAL = 10;
    /** Copper base throughput; kept for compatibility with older code. */
    public static final int MAX_MOVES_PER_CYCLE = PipeTier.COPPER.itemsPerCycle();
    /** Copper base batch; kept for compatibility with older code. */
    public static final int MAX_BATCH = PipeTier.COPPER.itemsPerCycle();

    public static final DeferredRegister<Block> BLOCKS =
        DeferredRegister.create(ForgeRegistries.BLOCKS, MOD_ID);
    public static final DeferredRegister<Item> ITEMS =
        DeferredRegister.create(ForgeRegistries.ITEMS, MOD_ID);
    public static final DeferredRegister<BlockEntityType<?>> BLOCK_ENTITIES =
        DeferredRegister.create(ForgeRegistries.BLOCK_ENTITY_TYPES, MOD_ID);
    public static final DeferredRegister<MenuType<?>> MENUS =
        DeferredRegister.create(ForgeRegistries.MENU_TYPES, MOD_ID);
    public static final DeferredRegister<CreativeModeTab> TABS =
        DeferredRegister.create(Registries.CREATIVE_MODE_TAB, MOD_ID);

    public static final RegistryObject<Block> LINE_PIPE = BLOCKS.register("line_pipe",
        () -> new PipeBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL)
            .strength(1.5F)
            .sound(SoundType.COPPER)
            .noOcclusion(), PipeTier.COPPER));

    public static final RegistryObject<Block> IRON_LINE_PIPE = BLOCKS.register("iron_line_pipe",
        () -> new PipeBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL)
            .strength(2.0F)
            .sound(SoundType.METAL)
            .noOcclusion(), PipeTier.IRON));

    public static final RegistryObject<Block> GOLD_LINE_PIPE = BLOCKS.register("gold_line_pipe",
        () -> new PipeBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.GOLD)
            .strength(1.2F)
            .sound(SoundType.METAL)
            .noOcclusion(), PipeTier.GOLD));

    public static final RegistryObject<Block> NETHERITE_LINE_PIPE = BLOCKS.register("netherite_line_pipe",
        () -> new PipeBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.COLOR_BLACK)
            .strength(2.5F, 1200.0F)
            .sound(SoundType.NETHERITE_BLOCK)
            .noOcclusion(), PipeTier.NETHERITE));

    public static final RegistryObject<Item> LINE_PIPE_ITEM = ITEMS.register("line_pipe",
        () -> new BlockItem(LINE_PIPE.get(), new Item.Properties()));

    public static final RegistryObject<Item> IRON_LINE_PIPE_ITEM = ITEMS.register("iron_line_pipe",
        () -> new BlockItem(IRON_LINE_PIPE.get(), new Item.Properties()));

    public static final RegistryObject<Item> GOLD_LINE_PIPE_ITEM = ITEMS.register("gold_line_pipe",
        () -> new BlockItem(GOLD_LINE_PIPE.get(), new Item.Properties()));

    public static final RegistryObject<Item> NETHERITE_LINE_PIPE_ITEM = ITEMS.register("netherite_line_pipe",
        () -> new BlockItem(NETHERITE_LINE_PIPE.get(), new Item.Properties()));

    public static final RegistryObject<Item> PORT = ITEMS.register("port",
        () -> new PortItem(new Item.Properties(), PipeTier.COPPER));

    public static final RegistryObject<Item> IRON_PORT = ITEMS.register("iron_port",
        () -> new PortItem(new Item.Properties(), PipeTier.IRON));

    public static final RegistryObject<Item> GOLD_PORT = ITEMS.register("gold_port",
        () -> new PortItem(new Item.Properties(), PipeTier.GOLD));

    public static final RegistryObject<Item> NETHERITE_PORT = ITEMS.register("netherite_port",
        () -> new PortItem(new Item.Properties(), PipeTier.NETHERITE));

    public static final RegistryObject<Item> PORT_MARKER = ITEMS.register("port_marker",
        () -> new PortMarkerItem(new Item.Properties().stacksTo(1)));

    public static final RegistryObject<Item> PIPE_WRENCH = ITEMS.register("pipe_wrench",
        () -> new PipeWrenchItem(new Item.Properties().stacksTo(1)));

    public static final RegistryObject<BlockEntityType<PipeBlockEntity>> PIPE_ENTITY =
        BLOCK_ENTITIES.register("line_pipe", () -> BlockEntityType.Builder
            .of(PipeBlockEntity::new, LINE_PIPE.get(), IRON_LINE_PIPE.get(),
                GOLD_LINE_PIPE.get(), NETHERITE_LINE_PIPE.get())
            .build(null));

    public static final RegistryObject<MenuType<PortMenu>> PORT_MENU =
        MENUS.register("port", () -> IForgeMenuType.create(PortMenu::new));

    public static final RegistryObject<CreativeModeTab> TAB = TABS.register("linepipes",
        () -> CreativeModeTab.builder()
            .title(Component.translatable("itemGroup.linepipes"))
            .icon(() -> new ItemStack(LINE_PIPE_ITEM.get()))
            .displayItems((params, output) -> {
                for (PipeTier tier : PipeTier.values()) {
                    output.accept(pipeItemFor(tier));
                }
                for (PipeTier tier : PipeTier.values()) {
                    output.accept(portItemFor(tier));
                }
                output.accept(PORT_MARKER.get());
                output.accept(PIPE_WRENCH.get());
            })
            .build());

    public LinePipes() {
        IEventBus bus = FMLJavaModLoadingContext.get().getModEventBus();
        BLOCKS.register(bus);
        ITEMS.register(bus);
        BLOCK_ENTITIES.register(bus);
        MENUS.register(bus);
        TABS.register(bus);
        MinecraftForge.EVENT_BUS.addListener(this::onRegisterCommands);
        MinecraftForge.EVENT_BUS.addListener(this::onBuildCreativeTab);
        MinecraftForge.EVENT_BUS.addListener(LineNetwork::onChunkLoad);
        MinecraftForge.EVENT_BUS.addListener(LineNetwork::onChunkUnload);
        MinecraftForge.EVENT_BUS.addListener(LineNetwork::onLevelUnload);
        MinecraftForge.EVENT_BUS.addListener(LineNetwork::onServerTick);
        MinecraftForge.EVENT_BUS.addListener(LinePipes::onBlockBreak);
        MinecraftForge.EVENT_BUS.addListener(LegacyRegistryAliases::onMissingMappings);
        LOGGER.info("LinePipes 0.9.0 listo: 4 tiers de tuberias y puertos cargados.");
    }

    /** Block item registered for a pipe tier. */
    public static Item pipeItemFor(PipeTier tier) {
        return switch (tier) {
            case COPPER -> LINE_PIPE_ITEM.get();
            case IRON -> IRON_LINE_PIPE_ITEM.get();
            case GOLD -> GOLD_LINE_PIPE_ITEM.get();
            case NETHERITE -> NETHERITE_LINE_PIPE_ITEM.get();
        };
    }

    /** Pipe block registered for a tier. */
    public static Block pipeBlockFor(PipeTier tier) {
        return switch (tier) {
            case COPPER -> LINE_PIPE.get();
            case IRON -> IRON_LINE_PIPE.get();
            case GOLD -> GOLD_LINE_PIPE.get();
            case NETHERITE -> NETHERITE_LINE_PIPE.get();
        };
    }

    /** Port item registered for a tier. */
    public static Item portItemFor(PipeTier tier) {
        return switch (tier) {
            case COPPER -> PORT.get();
            case IRON -> IRON_PORT.get();
            case GOLD -> GOLD_PORT.get();
            case NETHERITE -> NETHERITE_PORT.get();
        };
    }

    /**
     * Clears the port mark of a block the moment a player breaks it, so a new
     * inventory placed later on the same coordinates starts unmarked.
     */
    private static void onBlockBreak(BlockEvent.BreakEvent event) {
        if (!(event.getLevel() instanceof ServerLevel server)) {
            return;
        }
        BlockPos pos = event.getPos();
        PortMarks marks = PortMarks.get(server);
        if (marks.hasRole(pos)) {
            marks.clearOnRemoval(pos);
            PipeBlock.refreshVisualsAround(server, pos);
        }
    }

    private void onRegisterCommands(RegisterCommandsEvent event) {
        LinePipesCommand.register(event.getDispatcher(), event.getBuildContext());
    }

    /** Also lists the mod items in the vanilla creative tabs, next to similar blocks. */
    private void onBuildCreativeTab(BuildCreativeModeTabContentsEvent event) {
        if (event.getTabKey() == CreativeModeTabs.REDSTONE_BLOCKS) {
            for (PipeTier tier : PipeTier.values()) {
                event.accept(pipeItemFor(tier));
            }
        } else if (event.getTabKey() == CreativeModeTabs.TOOLS_AND_UTILITIES) {
            for (PipeTier tier : PipeTier.values()) {
                event.accept(portItemFor(tier));
            }
            event.accept(PORT_MARKER.get());
            event.accept(PIPE_WRENCH.get());
        }
    }
}
