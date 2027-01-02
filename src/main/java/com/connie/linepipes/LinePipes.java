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
import net.minecraftforge.fml.ModLoadingContext;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.config.ModConfig;
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext;
import net.minecraftforge.registries.DeferredRegister;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.RegistryObject;
import org.slf4j.Logger;

/**
 * LinePipes: item pipes that behave like a dispatcher for a multi-purpose
 * production line instead of a plain transport tube. Four material tiers
 * (copper, iron, gold, netherite) and four exponential thicknesses
 * (1x normal, 2x wide, 4x huge, 8x colossal) scale throughput, capacity,
 * internal buffer and filter capacity.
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

    // --- Cobre: 1x conserva el id original line_pipe -------------------------
    public static final RegistryObject<Block> LINE_PIPE =
        pipeBlock("line_pipe", PipeTier.COPPER, PipeThickness.NORMAL);
    public static final RegistryObject<Block> LINE_PIPE_2X =
        pipeBlock("line_pipe_2x", PipeTier.COPPER, PipeThickness.WIDE);
    public static final RegistryObject<Block> LINE_PIPE_4X =
        pipeBlock("line_pipe_4x", PipeTier.COPPER, PipeThickness.HUGE);
    public static final RegistryObject<Block> LINE_PIPE_8X =
        pipeBlock("line_pipe_8x", PipeTier.COPPER, PipeThickness.COLOSSAL);

    // --- Hierro --------------------------------------------------------------
    public static final RegistryObject<Block> IRON_LINE_PIPE =
        pipeBlock("iron_line_pipe", PipeTier.IRON, PipeThickness.NORMAL);
    public static final RegistryObject<Block> IRON_LINE_PIPE_2X =
        pipeBlock("iron_line_pipe_2x", PipeTier.IRON, PipeThickness.WIDE);
    public static final RegistryObject<Block> IRON_LINE_PIPE_4X =
        pipeBlock("iron_line_pipe_4x", PipeTier.IRON, PipeThickness.HUGE);
    public static final RegistryObject<Block> IRON_LINE_PIPE_8X =
        pipeBlock("iron_line_pipe_8x", PipeTier.IRON, PipeThickness.COLOSSAL);

    // --- Oro -----------------------------------------------------------------
    public static final RegistryObject<Block> GOLD_LINE_PIPE =
        pipeBlock("gold_line_pipe", PipeTier.GOLD, PipeThickness.NORMAL);
    public static final RegistryObject<Block> GOLD_LINE_PIPE_2X =
        pipeBlock("gold_line_pipe_2x", PipeTier.GOLD, PipeThickness.WIDE);
    public static final RegistryObject<Block> GOLD_LINE_PIPE_4X =
        pipeBlock("gold_line_pipe_4x", PipeTier.GOLD, PipeThickness.HUGE);
    public static final RegistryObject<Block> GOLD_LINE_PIPE_8X =
        pipeBlock("gold_line_pipe_8x", PipeTier.GOLD, PipeThickness.COLOSSAL);

    // --- Netherite -----------------------------------------------------------
    public static final RegistryObject<Block> NETHERITE_LINE_PIPE =
        pipeBlock("netherite_line_pipe", PipeTier.NETHERITE, PipeThickness.NORMAL);
    public static final RegistryObject<Block> NETHERITE_LINE_PIPE_2X =
        pipeBlock("netherite_line_pipe_2x", PipeTier.NETHERITE, PipeThickness.WIDE);
    public static final RegistryObject<Block> NETHERITE_LINE_PIPE_4X =
        pipeBlock("netherite_line_pipe_4x", PipeTier.NETHERITE, PipeThickness.HUGE);
    public static final RegistryObject<Block> NETHERITE_LINE_PIPE_8X =
        pipeBlock("netherite_line_pipe_8x", PipeTier.NETHERITE, PipeThickness.COLOSSAL);

    public static final RegistryObject<Item> LINE_PIPE_ITEM =
        pipeItem("line_pipe", LINE_PIPE);
    public static final RegistryObject<Item> LINE_PIPE_2X_ITEM =
        pipeItem("line_pipe_2x", LINE_PIPE_2X);
    public static final RegistryObject<Item> LINE_PIPE_4X_ITEM =
        pipeItem("line_pipe_4x", LINE_PIPE_4X);
    public static final RegistryObject<Item> LINE_PIPE_8X_ITEM =
        pipeItem("line_pipe_8x", LINE_PIPE_8X);

    public static final RegistryObject<Item> IRON_LINE_PIPE_ITEM =
        pipeItem("iron_line_pipe", IRON_LINE_PIPE);
    public static final RegistryObject<Item> IRON_LINE_PIPE_2X_ITEM =
        pipeItem("iron_line_pipe_2x", IRON_LINE_PIPE_2X);
    public static final RegistryObject<Item> IRON_LINE_PIPE_4X_ITEM =
        pipeItem("iron_line_pipe_4x", IRON_LINE_PIPE_4X);
    public static final RegistryObject<Item> IRON_LINE_PIPE_8X_ITEM =
        pipeItem("iron_line_pipe_8x", IRON_LINE_PIPE_8X);

    public static final RegistryObject<Item> GOLD_LINE_PIPE_ITEM =
        pipeItem("gold_line_pipe", GOLD_LINE_PIPE);
    public static final RegistryObject<Item> GOLD_LINE_PIPE_2X_ITEM =
        pipeItem("gold_line_pipe_2x", GOLD_LINE_PIPE_2X);
    public static final RegistryObject<Item> GOLD_LINE_PIPE_4X_ITEM =
        pipeItem("gold_line_pipe_4x", GOLD_LINE_PIPE_4X);
    public static final RegistryObject<Item> GOLD_LINE_PIPE_8X_ITEM =
        pipeItem("gold_line_pipe_8x", GOLD_LINE_PIPE_8X);

    public static final RegistryObject<Item> NETHERITE_LINE_PIPE_ITEM =
        pipeItem("netherite_line_pipe", NETHERITE_LINE_PIPE);
    public static final RegistryObject<Item> NETHERITE_LINE_PIPE_2X_ITEM =
        pipeItem("netherite_line_pipe_2x", NETHERITE_LINE_PIPE_2X);
    public static final RegistryObject<Item> NETHERITE_LINE_PIPE_4X_ITEM =
        pipeItem("netherite_line_pipe_4x", NETHERITE_LINE_PIPE_4X);
    public static final RegistryObject<Item> NETHERITE_LINE_PIPE_8X_ITEM =
        pipeItem("netherite_line_pipe_8x", NETHERITE_LINE_PIPE_8X);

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

    // --- Compuertas logicas H10-F1 (H9-F1): 4 tiers --------------------------
    public static final RegistryObject<Item> COPPER_GATE = ITEMS.register("copper_gate",
        () -> new GateItem(new Item.Properties().stacksTo(16), GateTier.COPPER));
    public static final RegistryObject<Item> IRON_GATE = ITEMS.register("iron_gate",
        () -> new GateItem(new Item.Properties().stacksTo(16), GateTier.IRON));
    public static final RegistryObject<Item> GOLD_GATE = ITEMS.register("gold_gate",
        () -> new GateItem(new Item.Properties().stacksTo(16), GateTier.GOLD));
    public static final RegistryObject<Item> NETHERITE_GATE = ITEMS.register("netherite_gate",
        () -> new GateItem(new Item.Properties().stacksTo(16), GateTier.NETHERITE));

    /** Cable de senal entre compuertas Netherite (H10-F3). */
    public static final RegistryObject<Block> SIGNAL_CABLE = BLOCKS.register("signal_cable",
        () -> new SignalCableBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.COLOR_BLACK).strength(1.0F).sound(SoundType.METAL).noOcclusion()));
    public static final RegistryObject<Item> SIGNAL_CABLE_ITEM = ITEMS.register("signal_cable",
        () -> new BlockItem(SIGNAL_CABLE.get(), new Item.Properties()));

    /** Terminal de red de solo lectura H10-F6 (H9-F6). */
    public static final RegistryObject<Block> NETWORK_TERMINAL = BLOCKS.register("network_terminal",
        () -> new NetworkTerminalBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL).strength(2.0F).sound(SoundType.METAL).noOcclusion()));
    public static final RegistryObject<Item> NETWORK_TERMINAL_ITEM = ITEMS.register("network_terminal",
        () -> new BlockItem(NETWORK_TERMINAL.get(), new Item.Properties()));

    /** Tuberias autocrafter H10-F8 en 4 tiers. */
    public static final RegistryObject<Block> COPPER_AUTOCRAFTER_PIPE = autoCrafterBlock("copper_autocrafter_pipe", AutoCrafterTier.COPPER);
    public static final RegistryObject<Block> IRON_AUTOCRAFTER_PIPE = autoCrafterBlock("iron_autocrafter_pipe", AutoCrafterTier.IRON);
    public static final RegistryObject<Block> GOLD_AUTOCRAFTER_PIPE = autoCrafterBlock("gold_autocrafter_pipe", AutoCrafterTier.GOLD);
    public static final RegistryObject<Block> NETHERITE_AUTOCRAFTER_PIPE = autoCrafterBlock("netherite_autocrafter_pipe", AutoCrafterTier.NETHERITE);
    public static final RegistryObject<Item> COPPER_AUTOCRAFTER_PIPE_ITEM = autoCrafterItem("copper_autocrafter_pipe", COPPER_AUTOCRAFTER_PIPE);
    public static final RegistryObject<Item> IRON_AUTOCRAFTER_PIPE_ITEM = autoCrafterItem("iron_autocrafter_pipe", IRON_AUTOCRAFTER_PIPE);
    public static final RegistryObject<Item> GOLD_AUTOCRAFTER_PIPE_ITEM = autoCrafterItem("gold_autocrafter_pipe", GOLD_AUTOCRAFTER_PIPE);
    public static final RegistryObject<Item> NETHERITE_AUTOCRAFTER_PIPE_ITEM = autoCrafterItem("netherite_autocrafter_pipe", NETHERITE_AUTOCRAFTER_PIPE);

    /** Puerto controlador de recetas H10-F7. */
    public static final RegistryObject<Block> RECIPE_CONTROLLER = BLOCKS.register("recipe_controller",
        () -> new RecipeControllerBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL).strength(2.0F).sound(SoundType.METAL).noOcclusion()));
    public static final RegistryObject<Item> RECIPE_CONTROLLER_ITEM = ITEMS.register("recipe_controller",
        () -> new RecipeControllerItem(RECIPE_CONTROLLER.get(), new Item.Properties()));

    // --- Acoples de items H8-F1: T1 hasta 2x, T2 hasta 4x, T3 hasta 8x ------
    public static final RegistryObject<Item> ITEM_COUPLING_T1 = ITEMS.register("item_coupling_t1",
        () -> new CouplingItem(new Item.Properties(), false, 1));
    public static final RegistryObject<Item> ITEM_COUPLING_T2 = ITEMS.register("item_coupling_t2",
        () -> new CouplingItem(new Item.Properties(), false, 2));
    public static final RegistryObject<Item> ITEM_COUPLING_T3 = ITEMS.register("item_coupling_t3",
        () -> new CouplingItem(new Item.Properties(), false, 3));

    // --- Acoples de liquidos H8-F2: T1 2x, T2 4x, T3 8x, T4 16x --------
    public static final RegistryObject<Item> LIQUID_COUPLING_T1 = ITEMS.register("liquid_coupling_t1",
        () -> new CouplingItem(new Item.Properties(), true, 1));
    public static final RegistryObject<Item> LIQUID_COUPLING_T2 = ITEMS.register("liquid_coupling_t2",
        () -> new CouplingItem(new Item.Properties(), true, 2));
    public static final RegistryObject<Item> LIQUID_COUPLING_T3 = ITEMS.register("liquid_coupling_t3",
        () -> new CouplingItem(new Item.Properties(), true, 3));
    public static final RegistryObject<Item> LIQUID_COUPLING_T4 = ITEMS.register("liquid_coupling_t4",
        () -> new CouplingItem(new Item.Properties(), true, 4));

    /** Bloque ligero para puertos/acoples que quedan sin tuberia (H8-F5/F6). */
    public static final RegistryObject<Block> LOOSE_ATTACHMENT = BLOCKS.register("loose_attachment",
        () -> new LooseAttachmentBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL)
            .strength(0.3F)
            .sound(SoundType.METAL)
            .noOcclusion()
            .dynamicShape()));

    /** Adaptador universal entre grosores del mismo metal (H4-F3). */
    public static final RegistryObject<Block> ADAPTER = BLOCKS.register("adapter",
        () -> new AdapterBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL)
            .strength(2.0F)
            .sound(SoundType.METAL)
            .noOcclusion()));

    public static final RegistryObject<Item> ADAPTER_ITEM = ITEMS.register("adapter",
        () -> new BlockItem(ADAPTER.get(), new Item.Properties()));


    // --- Tuberias Ender H7-F1: una sola familia sin metal, 5 tiers de alcance -
    public static final RegistryObject<Block> WIRELESS_LINE_PIPE_T1 =
        wirelessPipeBlock("wireless_line_pipe_t1", WirelessRange.T1);
    public static final RegistryObject<Block> WIRELESS_LINE_PIPE_T2 =
        wirelessPipeBlock("wireless_line_pipe_t2", WirelessRange.T2);
    public static final RegistryObject<Block> WIRELESS_LINE_PIPE_T3 =
        wirelessPipeBlock("wireless_line_pipe_t3", WirelessRange.T3);
    public static final RegistryObject<Block> WIRELESS_LINE_PIPE_T4 =
        wirelessPipeBlock("wireless_line_pipe_t4", WirelessRange.T4);
    public static final RegistryObject<Block> WIRELESS_LINE_PIPE_T5 =
        wirelessPipeBlock("wireless_line_pipe_t5", WirelessRange.T5);
    public static final RegistryObject<Item> WIRELESS_LINE_PIPE_T1_ITEM =
        wirelessPipeItem("wireless_line_pipe_t1", WIRELESS_LINE_PIPE_T1, WirelessRange.T1);
    public static final RegistryObject<Item> WIRELESS_LINE_PIPE_T2_ITEM =
        wirelessPipeItem("wireless_line_pipe_t2", WIRELESS_LINE_PIPE_T2, WirelessRange.T2);
    public static final RegistryObject<Item> WIRELESS_LINE_PIPE_T3_ITEM =
        wirelessPipeItem("wireless_line_pipe_t3", WIRELESS_LINE_PIPE_T3, WirelessRange.T3);
    public static final RegistryObject<Item> WIRELESS_LINE_PIPE_T4_ITEM =
        wirelessPipeItem("wireless_line_pipe_t4", WIRELESS_LINE_PIPE_T4, WirelessRange.T4);
    public static final RegistryObject<Item> WIRELESS_LINE_PIPE_T5_ITEM =
        wirelessPipeItem("wireless_line_pipe_t5", WIRELESS_LINE_PIPE_T5, WirelessRange.T5);

    // --- Tuberias de liquidos multi-canal H6-F1: 4 metales x 5 grosores ----
    public static final RegistryObject<Block> LIQUID_LINE_PIPE =
        liquidPipeBlock("liquid_line_pipe", PipeTier.COPPER, PipeThickness.NORMAL);
    public static final RegistryObject<Block> LIQUID_LINE_PIPE_2X =
        liquidPipeBlock("liquid_line_pipe_2x", PipeTier.COPPER, PipeThickness.WIDE);
    public static final RegistryObject<Block> LIQUID_LINE_PIPE_4X =
        liquidPipeBlock("liquid_line_pipe_4x", PipeTier.COPPER, PipeThickness.HUGE);
    public static final RegistryObject<Block> LIQUID_LINE_PIPE_8X =
        liquidPipeBlock("liquid_line_pipe_8x", PipeTier.COPPER, PipeThickness.COLOSSAL);
    public static final RegistryObject<Block> LIQUID_LINE_PIPE_16X =
        liquidPipeBlock("liquid_line_pipe_16x", PipeTier.COPPER, PipeThickness.TITANIC);
    public static final RegistryObject<Block> IRON_LIQUID_LINE_PIPE =
        liquidPipeBlock("iron_liquid_line_pipe", PipeTier.IRON, PipeThickness.NORMAL);
    public static final RegistryObject<Block> IRON_LIQUID_LINE_PIPE_2X =
        liquidPipeBlock("iron_liquid_line_pipe_2x", PipeTier.IRON, PipeThickness.WIDE);
    public static final RegistryObject<Block> IRON_LIQUID_LINE_PIPE_4X =
        liquidPipeBlock("iron_liquid_line_pipe_4x", PipeTier.IRON, PipeThickness.HUGE);
    public static final RegistryObject<Block> IRON_LIQUID_LINE_PIPE_8X =
        liquidPipeBlock("iron_liquid_line_pipe_8x", PipeTier.IRON, PipeThickness.COLOSSAL);
    public static final RegistryObject<Block> IRON_LIQUID_LINE_PIPE_16X =
        liquidPipeBlock("iron_liquid_line_pipe_16x", PipeTier.IRON, PipeThickness.TITANIC);
    public static final RegistryObject<Block> GOLD_LIQUID_LINE_PIPE =
        liquidPipeBlock("gold_liquid_line_pipe", PipeTier.GOLD, PipeThickness.NORMAL);
    public static final RegistryObject<Block> GOLD_LIQUID_LINE_PIPE_2X =
        liquidPipeBlock("gold_liquid_line_pipe_2x", PipeTier.GOLD, PipeThickness.WIDE);
    public static final RegistryObject<Block> GOLD_LIQUID_LINE_PIPE_4X =
        liquidPipeBlock("gold_liquid_line_pipe_4x", PipeTier.GOLD, PipeThickness.HUGE);
    public static final RegistryObject<Block> GOLD_LIQUID_LINE_PIPE_8X =
        liquidPipeBlock("gold_liquid_line_pipe_8x", PipeTier.GOLD, PipeThickness.COLOSSAL);
    public static final RegistryObject<Block> GOLD_LIQUID_LINE_PIPE_16X =
        liquidPipeBlock("gold_liquid_line_pipe_16x", PipeTier.GOLD, PipeThickness.TITANIC);
    public static final RegistryObject<Block> NETHERITE_LIQUID_LINE_PIPE =
        liquidPipeBlock("netherite_liquid_line_pipe", PipeTier.NETHERITE, PipeThickness.NORMAL);
    public static final RegistryObject<Block> NETHERITE_LIQUID_LINE_PIPE_2X =
        liquidPipeBlock("netherite_liquid_line_pipe_2x", PipeTier.NETHERITE, PipeThickness.WIDE);
    public static final RegistryObject<Block> NETHERITE_LIQUID_LINE_PIPE_4X =
        liquidPipeBlock("netherite_liquid_line_pipe_4x", PipeTier.NETHERITE, PipeThickness.HUGE);
    public static final RegistryObject<Block> NETHERITE_LIQUID_LINE_PIPE_8X =
        liquidPipeBlock("netherite_liquid_line_pipe_8x", PipeTier.NETHERITE, PipeThickness.COLOSSAL);
    public static final RegistryObject<Block> NETHERITE_LIQUID_LINE_PIPE_16X =
        liquidPipeBlock("netherite_liquid_line_pipe_16x", PipeTier.NETHERITE, PipeThickness.TITANIC);

    public static final RegistryObject<Item> LIQUID_LINE_PIPE_ITEM =
        liquidPipeItem("liquid_line_pipe", LIQUID_LINE_PIPE);
    public static final RegistryObject<Item> LIQUID_LINE_PIPE_2X_ITEM =
        liquidPipeItem("liquid_line_pipe_2x", LIQUID_LINE_PIPE_2X);
    public static final RegistryObject<Item> LIQUID_LINE_PIPE_4X_ITEM =
        liquidPipeItem("liquid_line_pipe_4x", LIQUID_LINE_PIPE_4X);
    public static final RegistryObject<Item> LIQUID_LINE_PIPE_8X_ITEM =
        liquidPipeItem("liquid_line_pipe_8x", LIQUID_LINE_PIPE_8X);
    public static final RegistryObject<Item> LIQUID_LINE_PIPE_16X_ITEM =
        liquidPipeItem("liquid_line_pipe_16x", LIQUID_LINE_PIPE_16X);
    public static final RegistryObject<Item> IRON_LIQUID_LINE_PIPE_ITEM =
        liquidPipeItem("iron_liquid_line_pipe", IRON_LIQUID_LINE_PIPE);
    public static final RegistryObject<Item> IRON_LIQUID_LINE_PIPE_2X_ITEM =
        liquidPipeItem("iron_liquid_line_pipe_2x", IRON_LIQUID_LINE_PIPE_2X);
    public static final RegistryObject<Item> IRON_LIQUID_LINE_PIPE_4X_ITEM =
        liquidPipeItem("iron_liquid_line_pipe_4x", IRON_LIQUID_LINE_PIPE_4X);
    public static final RegistryObject<Item> IRON_LIQUID_LINE_PIPE_8X_ITEM =
        liquidPipeItem("iron_liquid_line_pipe_8x", IRON_LIQUID_LINE_PIPE_8X);
    public static final RegistryObject<Item> IRON_LIQUID_LINE_PIPE_16X_ITEM =
        liquidPipeItem("iron_liquid_line_pipe_16x", IRON_LIQUID_LINE_PIPE_16X);
    public static final RegistryObject<Item> GOLD_LIQUID_LINE_PIPE_ITEM =
        liquidPipeItem("gold_liquid_line_pipe", GOLD_LIQUID_LINE_PIPE);
    public static final RegistryObject<Item> GOLD_LIQUID_LINE_PIPE_2X_ITEM =
        liquidPipeItem("gold_liquid_line_pipe_2x", GOLD_LIQUID_LINE_PIPE_2X);
    public static final RegistryObject<Item> GOLD_LIQUID_LINE_PIPE_4X_ITEM =
        liquidPipeItem("gold_liquid_line_pipe_4x", GOLD_LIQUID_LINE_PIPE_4X);
    public static final RegistryObject<Item> GOLD_LIQUID_LINE_PIPE_8X_ITEM =
        liquidPipeItem("gold_liquid_line_pipe_8x", GOLD_LIQUID_LINE_PIPE_8X);
    public static final RegistryObject<Item> GOLD_LIQUID_LINE_PIPE_16X_ITEM =
        liquidPipeItem("gold_liquid_line_pipe_16x", GOLD_LIQUID_LINE_PIPE_16X);
    public static final RegistryObject<Item> NETHERITE_LIQUID_LINE_PIPE_ITEM =
        liquidPipeItem("netherite_liquid_line_pipe", NETHERITE_LIQUID_LINE_PIPE);
    public static final RegistryObject<Item> NETHERITE_LIQUID_LINE_PIPE_2X_ITEM =
        liquidPipeItem("netherite_liquid_line_pipe_2x", NETHERITE_LIQUID_LINE_PIPE_2X);
    public static final RegistryObject<Item> NETHERITE_LIQUID_LINE_PIPE_4X_ITEM =
        liquidPipeItem("netherite_liquid_line_pipe_4x", NETHERITE_LIQUID_LINE_PIPE_4X);
    public static final RegistryObject<Item> NETHERITE_LIQUID_LINE_PIPE_8X_ITEM =
        liquidPipeItem("netherite_liquid_line_pipe_8x", NETHERITE_LIQUID_LINE_PIPE_8X);
    public static final RegistryObject<Item> NETHERITE_LIQUID_LINE_PIPE_16X_ITEM =
        liquidPipeItem("netherite_liquid_line_pipe_16x", NETHERITE_LIQUID_LINE_PIPE_16X);

    /** Tanque de prueba H6-F1 con 4 tanques de 16 000 mB y FLUID_HANDLER. */
    public static final RegistryObject<Block> TEST_TANK = BLOCKS.register("test_tank",
        () -> new TestTankBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL).strength(2.0F).sound(SoundType.METAL).noOcclusion()));
    public static final RegistryObject<Item> TEST_TANK_ITEM = ITEMS.register("test_tank",
        () -> new BlockItem(TEST_TANK.get(), new Item.Properties()));

    /** Banca automática fisica H9-F1: una sola variante, sin tiers. */
    public static final RegistryObject<Block> AUTO_CRAFTING_BENCH = BLOCKS.register("auto_crafting_bench",
        () -> new AutoCraftingBenchBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.WOOD).strength(2.5F).sound(SoundType.WOOD)));
    public static final RegistryObject<Item> AUTO_CRAFTING_BENCH_ITEM =
        ITEMS.register("auto_crafting_bench", () -> new BlockItem(AUTO_CRAFTING_BENCH.get(),
            new Item.Properties()));

    public static final RegistryObject<BlockEntityType<LiquidPipeBlockEntity>> LIQUID_PIPE_ENTITY =
        BLOCK_ENTITIES.register("liquid_line_pipe", () -> BlockEntityType.Builder
            .of(LiquidPipeBlockEntity::new,
                LIQUID_LINE_PIPE.get(), LIQUID_LINE_PIPE_2X.get(), LIQUID_LINE_PIPE_4X.get(),
                LIQUID_LINE_PIPE_8X.get(), LIQUID_LINE_PIPE_16X.get(),
                IRON_LIQUID_LINE_PIPE.get(), IRON_LIQUID_LINE_PIPE_2X.get(),
                IRON_LIQUID_LINE_PIPE_4X.get(), IRON_LIQUID_LINE_PIPE_8X.get(),
                IRON_LIQUID_LINE_PIPE_16X.get(),
                GOLD_LIQUID_LINE_PIPE.get(), GOLD_LIQUID_LINE_PIPE_2X.get(),
                GOLD_LIQUID_LINE_PIPE_4X.get(), GOLD_LIQUID_LINE_PIPE_8X.get(),
                GOLD_LIQUID_LINE_PIPE_16X.get(),
                NETHERITE_LIQUID_LINE_PIPE.get(), NETHERITE_LIQUID_LINE_PIPE_2X.get(),
                NETHERITE_LIQUID_LINE_PIPE_4X.get(), NETHERITE_LIQUID_LINE_PIPE_8X.get(),
                NETHERITE_LIQUID_LINE_PIPE_16X.get())
            .build(null));

    public static final RegistryObject<BlockEntityType<LooseAttachmentBlockEntity>> LOOSE_ATTACHMENT_ENTITY =
        BLOCK_ENTITIES.register("loose_attachment", () -> BlockEntityType.Builder
            .of(LooseAttachmentBlockEntity::new, LOOSE_ATTACHMENT.get()).build(null));

    public static final RegistryObject<BlockEntityType<TestTankBlockEntity>> TEST_TANK_ENTITY =
        BLOCK_ENTITIES.register("test_tank", () -> BlockEntityType.Builder
            .of(TestTankBlockEntity::new, TEST_TANK.get()).build(null));

    public static final RegistryObject<BlockEntityType<AutoCraftingBenchBlockEntity>> AUTO_CRAFTING_BENCH_ENTITY =
        BLOCK_ENTITIES.register("auto_crafting_bench", () -> BlockEntityType.Builder
            .of(AutoCraftingBenchBlockEntity::new, AUTO_CRAFTING_BENCH.get()).build(null));

    public static final RegistryObject<BlockEntityType<RecipeControllerBlockEntity>> RECIPE_CONTROLLER_ENTITY =
        BLOCK_ENTITIES.register("recipe_controller", () -> BlockEntityType.Builder
            .of(RecipeControllerBlockEntity::new, RECIPE_CONTROLLER.get()).build(null));

    public static final RegistryObject<BlockEntityType<AutoCrafterPipeBlockEntity>> AUTOCRAFTER_PIPE_ENTITY =
        BLOCK_ENTITIES.register("autocrafter_pipe", () -> BlockEntityType.Builder
            .of(AutoCrafterPipeBlockEntity::new, COPPER_AUTOCRAFTER_PIPE.get(), IRON_AUTOCRAFTER_PIPE.get(),
                GOLD_AUTOCRAFTER_PIPE.get(), NETHERITE_AUTOCRAFTER_PIPE.get()).build(null));

    public static final RegistryObject<BlockEntityType<PipeBlockEntity>> PIPE_ENTITY =
        BLOCK_ENTITIES.register("line_pipe", () -> BlockEntityType.Builder
            .of(PipeBlockEntity::new, LINE_PIPE.get(), IRON_LINE_PIPE.get(),
                GOLD_LINE_PIPE.get(), NETHERITE_LINE_PIPE.get(),
                LINE_PIPE_2X.get(), LINE_PIPE_4X.get(), LINE_PIPE_8X.get(),
                IRON_LINE_PIPE_2X.get(), IRON_LINE_PIPE_4X.get(), IRON_LINE_PIPE_8X.get(),
                GOLD_LINE_PIPE_2X.get(), GOLD_LINE_PIPE_4X.get(), GOLD_LINE_PIPE_8X.get(),
                NETHERITE_LINE_PIPE_2X.get(), NETHERITE_LINE_PIPE_4X.get(), NETHERITE_LINE_PIPE_8X.get(),
                WIRELESS_LINE_PIPE_T1.get(),
                WIRELESS_LINE_PIPE_T2.get(),
                WIRELESS_LINE_PIPE_T3.get(),
                WIRELESS_LINE_PIPE_T4.get(),
                WIRELESS_LINE_PIPE_T5.get())
            .build(null));

    public static final RegistryObject<MenuType<PortMenu>> PORT_MENU =
        MENUS.register("port", () -> IForgeMenuType.create(PortMenu::new));

    public static final RegistryObject<MenuType<EnderMenu>> ENDER_MENU =
        MENUS.register("ender", () -> IForgeMenuType.create(EnderMenu::new));

    public static final RegistryObject<MenuType<AutoCraftingBenchMenu>> AUTO_CRAFTING_BENCH_MENU =
        MENUS.register("auto_crafting_bench", () -> IForgeMenuType.create(AutoCraftingBenchMenu::new));

    public static final RegistryObject<MenuType<GateMenu>> GATE_MENU =
        MENUS.register("gate", () -> IForgeMenuType.create(GateMenu::new));

    public static final RegistryObject<MenuType<TerminalMenu>> TERMINAL_MENU =
        MENUS.register("terminal", () -> IForgeMenuType.create(TerminalMenu::new));

    public static final RegistryObject<MenuType<AutoCrafterMenu>> AUTO_CRAFTER_MENU =
        MENUS.register("autocrafter", () -> IForgeMenuType.create(AutoCrafterMenu::new));

    public static final RegistryObject<CreativeModeTab> TAB = TABS.register("linepipes",
        () -> CreativeModeTab.builder()
            .title(Component.translatable("itemGroup.linepipes"))
            .icon(() -> new ItemStack(LINE_PIPE_ITEM.get()))
            .displayItems((params, output) -> {
                for (PipeTier tier : PipeTier.values()) {
                    for (PipeThickness thickness : PipeThickness.ITEM_VALUES) {
                        output.accept(pipeItemFor(tier, thickness));
                    }
                }
                for (PipeTier tier : PipeTier.values()) {
                    output.accept(portItemFor(tier));
                }
                output.accept(PORT_MARKER.get());
                output.accept(PIPE_WRENCH.get());
                output.accept(ITEM_COUPLING_T1.get());
                output.accept(ITEM_COUPLING_T2.get());
                output.accept(ITEM_COUPLING_T3.get());
                output.accept(LIQUID_COUPLING_T1.get());
                output.accept(LIQUID_COUPLING_T2.get());
                output.accept(LIQUID_COUPLING_T3.get());
                output.accept(LIQUID_COUPLING_T4.get());
                output.accept(ADAPTER_ITEM.get());
                for (WirelessRange range : WirelessRange.values()) {
                    output.accept(wirelessItemFor(range));
                }
                for (PipeTier tier : PipeTier.values()) {
                    for (PipeThickness thickness : PipeThickness.LIQUID_VALUES) {
                        output.accept(liquidPipeItemFor(tier, thickness));
                    }
                }
                output.accept(TEST_TANK_ITEM.get());
                output.accept(AUTO_CRAFTING_BENCH_ITEM.get());
                for (GateTier gateTier : GateTier.values()) {
                    output.accept(gateItemFor(gateTier));
                }
                output.accept(SIGNAL_CABLE_ITEM.get());
                output.accept(NETWORK_TERMINAL_ITEM.get());
                output.accept(RECIPE_CONTROLLER_ITEM.get());
                for (AutoCrafterTier autoTier : AutoCrafterTier.values()) {
                    output.accept(autoCrafterItemFor(autoTier));
                }
            })
            .build());

    private static RegistryObject<Block> autoCrafterBlock(String id, AutoCrafterTier tier) {
        return BLOCKS.register(id, () -> new AutoCrafterPipeBlock(BlockBehaviour.Properties.of()
            .mapColor(MapColor.METAL).strength(2.0F).sound(SoundType.METAL).noOcclusion()
            .lightLevel(state -> state.hasProperty(AutoCrafterPipeBlock.ACTIVE)
                && state.getValue(AutoCrafterPipeBlock.ACTIVE) ? 4 : 0), tier));
    }

    private static RegistryObject<Item> autoCrafterItem(String id, RegistryObject<Block> block) {
        return ITEMS.register(id, () -> new BlockItem(block.get(), new Item.Properties()));
    }

    /** Block registered for an autocrafter tier. */
    public static Block autoCrafterBlockFor(AutoCrafterTier tier) {
        AutoCrafterTier normalized = tier == null ? AutoCrafterTier.COPPER : tier;
        return switch (normalized) {
            case COPPER -> COPPER_AUTOCRAFTER_PIPE.get();
            case IRON -> IRON_AUTOCRAFTER_PIPE.get();
            case GOLD -> GOLD_AUTOCRAFTER_PIPE.get();
            case NETHERITE -> NETHERITE_AUTOCRAFTER_PIPE.get();
        };
    }

    /** Item registered for an autocrafter tier. */
    public static Item autoCrafterItemFor(AutoCrafterTier tier) {
        AutoCrafterTier normalized = tier == null ? AutoCrafterTier.COPPER : tier;
        return switch (normalized) {
            case COPPER -> COPPER_AUTOCRAFTER_PIPE_ITEM.get();
            case IRON -> IRON_AUTOCRAFTER_PIPE_ITEM.get();
            case GOLD -> GOLD_AUTOCRAFTER_PIPE_ITEM.get();
            case NETHERITE -> NETHERITE_AUTOCRAFTER_PIPE_ITEM.get();
        };
    }

    private static RegistryObject<Block> pipeBlock(String id, PipeTier tier, PipeThickness thickness) {
        return BLOCKS.register(id, () -> switch (tier) {
            case COPPER -> new CopperPipeBlock(pipeProperties(tier), tier, thickness);
            case IRON -> new IronPipeBlock(pipeProperties(tier), tier, thickness);
            case GOLD -> new GoldPipeBlock(pipeProperties(tier), tier, thickness);
            default -> new PipeBlock(pipeProperties(tier), tier, thickness);
        });
    }

    private static RegistryObject<Item> pipeItem(String id, RegistryObject<Block> block) {
        return ITEMS.register(id, () -> new BlockItem(block.get(), new Item.Properties()));
    }

    private static RegistryObject<Block> wirelessPipeBlock(String id, WirelessRange range) {
        return BLOCKS.register(id, () -> new WirelessPipeBlock(
            pipeProperties(WirelessPipeBlock.ENDER_TIER), range));
    }

    private static RegistryObject<Item> wirelessPipeItem(String id, RegistryObject<Block> block,
                                                         WirelessRange range) {
        return ITEMS.register(id, () -> new WirelessPipeItem(block.get(), new Item.Properties(), range));
    }

    private static RegistryObject<Block> liquidPipeBlock(String id, PipeTier tier, PipeThickness thickness) {
        return BLOCKS.register(id, () -> switch (tier) {
            case COPPER -> new CopperLiquidPipeBlock(pipeProperties(tier), tier, thickness);
            case GOLD -> new GoldLiquidPipeBlock(pipeProperties(tier), tier, thickness);
            default -> new LiquidPipeBlock(pipeProperties(tier), tier, thickness);
        });
    }

    private static RegistryObject<Item> liquidPipeItem(String id, RegistryObject<Block> block) {
        return ITEMS.register(id, () -> new LiquidPipeItem(block.get(), new Item.Properties()));
    }

    private static BlockBehaviour.Properties pipeProperties(PipeTier tier) {
        // dynamicShape: la forma de colision/seleccion depende de los puertos
        // de la BlockEntity (H7-F2); sin el, Minecraft cachearia la forma base
        // sin puertos al registrar los estados.
        return switch (tier) {
            case COPPER -> BlockBehaviour.Properties.of()
                .mapColor(MapColor.METAL).strength(1.5F).sound(SoundType.COPPER).noOcclusion()
                .dynamicShape();
            case IRON -> BlockBehaviour.Properties.of()
                .mapColor(MapColor.METAL).strength(2.0F).sound(SoundType.METAL).noOcclusion()
                .dynamicShape();
            case GOLD -> BlockBehaviour.Properties.of()
                .mapColor(MapColor.GOLD).strength(1.2F).sound(SoundType.METAL).noOcclusion()
                .dynamicShape();
            case NETHERITE -> BlockBehaviour.Properties.of()
                .mapColor(MapColor.COLOR_BLACK).strength(2.5F, 1200.0F)
                .sound(SoundType.NETHERITE_BLOCK).noOcclusion().dynamicShape();
        };
    }

    public LinePipes() {
        ModLoadingContext.get().registerConfig(ModConfig.Type.SERVER, LinePipesConfig.SPEC);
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
        MinecraftForge.EVENT_BUS.addListener(LiquidNetwork::onChunkLoad);
        MinecraftForge.EVENT_BUS.addListener(LiquidNetwork::onChunkUnload);
        MinecraftForge.EVENT_BUS.addListener(LiquidNetwork::onLevelUnload);
        MinecraftForge.EVENT_BUS.addListener(LiquidNetwork::onServerTick);
        MinecraftForge.EVENT_BUS.addListener(LooseAdoption::onServerTick);
        MinecraftForge.EVENT_BUS.addListener(LinePipes::onBlockBreak);
        MinecraftForge.EVENT_BUS.addListener(AutoCrafterEvents::onServerTick);
        MinecraftForge.EVENT_BUS.addListener(PortBreak::onLeftClick);
        LinePipesNetwork.register();
        MinecraftForge.EVENT_BUS.addListener(LegacyRegistryAliases::onMissingMappings);
        LOGGER.info("LinePipes 1.3.2 listo: 4 tiers x 4 grosores, puertos con prioridad de extraccion e insercion separadas, buffer interno, adaptador, familia unica de tuberias Ender T1-T5 sin metal, tuberias de liquidos multi-canal 1x-16x (Tier 1-5, canales 1/2/4/6/9), tanque de prueba, banca automatica 3x3 (4 entrada / 2 salida) y Jade opcional cargados.");
    }

    /** Block item registered for a pipe tier at 1x. */
    public static Item pipeItemFor(PipeTier tier) {
        return pipeItemFor(tier, PipeThickness.NORMAL);
    }

    /** Block item registered for a pipe tier and thickness. */
    public static Item pipeItemFor(PipeTier tier, PipeThickness thickness) {
        return switch (tier) {
            case COPPER -> switch (thickness) {
                case NORMAL -> LINE_PIPE_ITEM.get();
                case WIDE -> LINE_PIPE_2X_ITEM.get();
                case HUGE -> LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> LINE_PIPE_8X_ITEM.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
            case IRON -> switch (thickness) {
                case NORMAL -> IRON_LINE_PIPE_ITEM.get();
                case WIDE -> IRON_LINE_PIPE_2X_ITEM.get();
                case HUGE -> IRON_LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> IRON_LINE_PIPE_8X_ITEM.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
            case GOLD -> switch (thickness) {
                case NORMAL -> GOLD_LINE_PIPE_ITEM.get();
                case WIDE -> GOLD_LINE_PIPE_2X_ITEM.get();
                case HUGE -> GOLD_LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> GOLD_LINE_PIPE_8X_ITEM.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
            case NETHERITE -> switch (thickness) {
                case NORMAL -> NETHERITE_LINE_PIPE_ITEM.get();
                case WIDE -> NETHERITE_LINE_PIPE_2X_ITEM.get();
                case HUGE -> NETHERITE_LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> NETHERITE_LINE_PIPE_8X_ITEM.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
        };
    }

    /** Pipe block registered for a pipe tier at 1x. */
    public static Block pipeBlockFor(PipeTier tier) {
        return pipeBlockFor(tier, PipeThickness.NORMAL);
    }

    /** Pipe block registered for a pipe tier and thickness. */
    public static Block pipeBlockFor(PipeTier tier, PipeThickness thickness) {
        return switch (tier) {
            case COPPER -> switch (thickness) {
                case NORMAL -> LINE_PIPE.get();
                case WIDE -> LINE_PIPE_2X.get();
                case HUGE -> LINE_PIPE_4X.get();
                case COLOSSAL -> LINE_PIPE_8X.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
            case IRON -> switch (thickness) {
                case NORMAL -> IRON_LINE_PIPE.get();
                case WIDE -> IRON_LINE_PIPE_2X.get();
                case HUGE -> IRON_LINE_PIPE_4X.get();
                case COLOSSAL -> IRON_LINE_PIPE_8X.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
            case GOLD -> switch (thickness) {
                case NORMAL -> GOLD_LINE_PIPE.get();
                case WIDE -> GOLD_LINE_PIPE_2X.get();
                case HUGE -> GOLD_LINE_PIPE_4X.get();
                case COLOSSAL -> GOLD_LINE_PIPE_8X.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
            case NETHERITE -> switch (thickness) {
                case NORMAL -> NETHERITE_LINE_PIPE.get();
                case WIDE -> NETHERITE_LINE_PIPE_2X.get();
                case HUGE -> NETHERITE_LINE_PIPE_4X.get();
                case COLOSSAL -> NETHERITE_LINE_PIPE_8X.get();
                case TITANIC -> throw new IllegalArgumentException("Item pipes have no 16x thickness");
            };
        };
    }

    /** Bloque Ender para un tier de alcance (familia unica sin metal, H7-F1). */
    public static Block wirelessBlockFor(WirelessRange range) {
        if (range == null) {
            return WIRELESS_LINE_PIPE_T1.get();
        }
        return switch (range) {
            case T1 -> WIRELESS_LINE_PIPE_T1.get();
            case T2 -> WIRELESS_LINE_PIPE_T2.get();
            case T3 -> WIRELESS_LINE_PIPE_T3.get();
            case T4 -> WIRELESS_LINE_PIPE_T4.get();
            case T5 -> WIRELESS_LINE_PIPE_T5.get();
        };
    }

    /** Item de bloque Ender para un tier de alcance (familia unica sin metal). */
    public static Item wirelessItemFor(WirelessRange range) {
        if (range == null) {
            return WIRELESS_LINE_PIPE_T1_ITEM.get();
        }
        return switch (range) {
            case T1 -> WIRELESS_LINE_PIPE_T1_ITEM.get();
            case T2 -> WIRELESS_LINE_PIPE_T2_ITEM.get();
            case T3 -> WIRELESS_LINE_PIPE_T3_ITEM.get();
            case T4 -> WIRELESS_LINE_PIPE_T4_ITEM.get();
            case T5 -> WIRELESS_LINE_PIPE_T5_ITEM.get();
        };
    }

    /** Bloque de tuberia de liquidos para un metal y grosor (H6-F1). */
    public static Block liquidPipeBlockFor(PipeTier tier, PipeThickness thickness) {
        return switch (tier) {
            case COPPER -> switch (thickness) {
                case NORMAL -> LIQUID_LINE_PIPE.get();
                case WIDE -> LIQUID_LINE_PIPE_2X.get();
                case HUGE -> LIQUID_LINE_PIPE_4X.get();
                case COLOSSAL -> LIQUID_LINE_PIPE_8X.get();
                case TITANIC -> LIQUID_LINE_PIPE_16X.get();
            };
            case IRON -> switch (thickness) {
                case NORMAL -> IRON_LIQUID_LINE_PIPE.get();
                case WIDE -> IRON_LIQUID_LINE_PIPE_2X.get();
                case HUGE -> IRON_LIQUID_LINE_PIPE_4X.get();
                case COLOSSAL -> IRON_LIQUID_LINE_PIPE_8X.get();
                case TITANIC -> IRON_LIQUID_LINE_PIPE_16X.get();
            };
            case GOLD -> switch (thickness) {
                case NORMAL -> GOLD_LIQUID_LINE_PIPE.get();
                case WIDE -> GOLD_LIQUID_LINE_PIPE_2X.get();
                case HUGE -> GOLD_LIQUID_LINE_PIPE_4X.get();
                case COLOSSAL -> GOLD_LIQUID_LINE_PIPE_8X.get();
                case TITANIC -> GOLD_LIQUID_LINE_PIPE_16X.get();
            };
            case NETHERITE -> switch (thickness) {
                case NORMAL -> NETHERITE_LIQUID_LINE_PIPE.get();
                case WIDE -> NETHERITE_LIQUID_LINE_PIPE_2X.get();
                case HUGE -> NETHERITE_LIQUID_LINE_PIPE_4X.get();
                case COLOSSAL -> NETHERITE_LIQUID_LINE_PIPE_8X.get();
                case TITANIC -> NETHERITE_LIQUID_LINE_PIPE_16X.get();
            };
        };
    }

    /** Item de bloque de tuberia de liquidos para un metal y grosor (H6-F1). */
    public static Item liquidPipeItemFor(PipeTier tier, PipeThickness thickness) {
        return switch (tier) {
            case COPPER -> switch (thickness) {
                case NORMAL -> LIQUID_LINE_PIPE_ITEM.get();
                case WIDE -> LIQUID_LINE_PIPE_2X_ITEM.get();
                case HUGE -> LIQUID_LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> LIQUID_LINE_PIPE_8X_ITEM.get();
                case TITANIC -> LIQUID_LINE_PIPE_16X_ITEM.get();
            };
            case IRON -> switch (thickness) {
                case NORMAL -> IRON_LIQUID_LINE_PIPE_ITEM.get();
                case WIDE -> IRON_LIQUID_LINE_PIPE_2X_ITEM.get();
                case HUGE -> IRON_LIQUID_LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> IRON_LIQUID_LINE_PIPE_8X_ITEM.get();
                case TITANIC -> IRON_LIQUID_LINE_PIPE_16X_ITEM.get();
            };
            case GOLD -> switch (thickness) {
                case NORMAL -> GOLD_LIQUID_LINE_PIPE_ITEM.get();
                case WIDE -> GOLD_LIQUID_LINE_PIPE_2X_ITEM.get();
                case HUGE -> GOLD_LIQUID_LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> GOLD_LIQUID_LINE_PIPE_8X_ITEM.get();
                case TITANIC -> GOLD_LIQUID_LINE_PIPE_16X_ITEM.get();
            };
            case NETHERITE -> switch (thickness) {
                case NORMAL -> NETHERITE_LIQUID_LINE_PIPE_ITEM.get();
                case WIDE -> NETHERITE_LIQUID_LINE_PIPE_2X_ITEM.get();
                case HUGE -> NETHERITE_LIQUID_LINE_PIPE_4X_ITEM.get();
                case COLOSSAL -> NETHERITE_LIQUID_LINE_PIPE_8X_ITEM.get();
                case TITANIC -> NETHERITE_LIQUID_LINE_PIPE_16X_ITEM.get();
            };
        };
    }

    /** Item de acople de items para un tier 1..3 (H8-F1). */
    public static Item itemCouplingFor(int tier) {
        return switch (tier) {
            case 1 -> ITEM_COUPLING_T1.get();
            case 2 -> ITEM_COUPLING_T2.get();
            default -> ITEM_COUPLING_T3.get();
        };
    }

    /** Item de acople de liquidos para un tier 1..4 (H8-F2). */
    public static Item liquidCouplingFor(int tier) {
        return switch (tier) {
            case 1 -> LIQUID_COUPLING_T1.get();
            case 2 -> LIQUID_COUPLING_T2.get();
            case 3 -> LIQUID_COUPLING_T3.get();
            default -> LIQUID_COUPLING_T4.get();
        };
    }

    /** Gate item registered for a gate tier (H10-F1). */
    public static Item gateItemFor(GateTier tier) {
        GateTier normalized = tier == null ? GateTier.COPPER : tier;
        return switch (normalized) {
            case COPPER -> COPPER_GATE.get();
            case IRON -> IRON_GATE.get();
            case GOLD -> GOLD_GATE.get();
            case NETHERITE -> NETHERITE_GATE.get();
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
                for (PipeThickness thickness : PipeThickness.ITEM_VALUES) {
                    event.accept(pipeItemFor(tier, thickness));
                }
            }
            event.accept(ADAPTER_ITEM.get());
            for (WirelessRange range : WirelessRange.values()) {
                event.accept(wirelessItemFor(range));
            }
            for (PipeTier tier : PipeTier.values()) {
                for (PipeThickness thickness : PipeThickness.LIQUID_VALUES) {
                    event.accept(liquidPipeItemFor(tier, thickness));
                }
            }
            for (GateTier gateTier : GateTier.values()) {
                event.accept(gateItemFor(gateTier));
            }
            event.accept(SIGNAL_CABLE_ITEM.get());
            event.accept(NETWORK_TERMINAL_ITEM.get());
            event.accept(RECIPE_CONTROLLER_ITEM.get());
            for (AutoCrafterTier autoTier : AutoCrafterTier.values()) {
                event.accept(autoCrafterItemFor(autoTier));
            }
        } else if (event.getTabKey() == CreativeModeTabs.TOOLS_AND_UTILITIES) {
            for (PipeTier tier : PipeTier.values()) {
                event.accept(portItemFor(tier));
            }
            event.accept(PORT_MARKER.get());
            event.accept(PIPE_WRENCH.get());
            event.accept(ITEM_COUPLING_T1.get());
            event.accept(ITEM_COUPLING_T2.get());
            event.accept(ITEM_COUPLING_T3.get());
            event.accept(LIQUID_COUPLING_T1.get());
            event.accept(LIQUID_COUPLING_T2.get());
            event.accept(LIQUID_COUPLING_T3.get());
            event.accept(LIQUID_COUPLING_T4.get());
            event.accept(TEST_TANK_ITEM.get());
            event.accept(AUTO_CRAFTING_BENCH_ITEM.get());
        }
    }
}
