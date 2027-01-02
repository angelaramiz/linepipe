package com.connie.linepipes;

import java.util.Optional;
import javax.annotation.Nullable;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.BoolArgumentType;
import com.mojang.brigadier.arguments.DoubleArgumentType;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import net.minecraft.commands.CommandBuildContext;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.SharedSuggestionProvider;
import net.minecraft.commands.arguments.ResourceLocationArgument;
import net.minecraft.commands.arguments.coordinates.BlockPosArgument;
import net.minecraft.commands.arguments.item.ItemArgument;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.GlobalPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.crafting.RecipeManager;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.material.Fluid;
import net.minecraft.world.level.material.Fluids;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.minecraftforge.fluids.FluidStack;
import net.minecraftforge.fml.ModList;

/** Operator commands to configure and inspect a line. */
public final class LinePipesCommand {
    private static final SimpleCommandExceptionType NOT_A_PIPE =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene una tuberia LinePipes."));
    private static final SimpleCommandExceptionType NO_FACE =
        new SimpleCommandExceptionType(Component.literal("Cara invalida: usa north, south, east, west, up o down."));
    private static final SimpleCommandExceptionType BAD_MODE =
        new SimpleCommandExceptionType(Component.literal("Modo invalido: auto, pull, push u off."));
    private static final SimpleCommandExceptionType NOT_INVENTORY =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene un inventario."));
    private static final SimpleCommandExceptionType BAD_ROLE =
        new SimpleCommandExceptionType(Component.literal("Marca invalida: input/entrada, output/salida o clear."));
    private static final SimpleCommandExceptionType BAD_ARROW =
        new SimpleCommandExceptionType(Component.literal("Direccion invalida: out/fuera, in/dentro o toggle/girar."));
    private static final SimpleCommandExceptionType PORT_NEEDS_INVENTORY =
        new SimpleCommandExceptionType(Component.literal("Esa cara del tubo no toca ningun inventario."));
    private static final SimpleCommandExceptionType BAD_TIER =
        new SimpleCommandExceptionType(Component.literal(
            "Tier invalido: usa copper/cobre, iron/hierro, gold/oro o netherite/netherita."));
    private static final SimpleCommandExceptionType NO_INSTALLED_PORT =
        new SimpleCommandExceptionType(Component.literal(
            "Esa cara no tiene un puerto instalado. Usa el item Puerto de conexion o /linepipes port <pos> <cara> install."));
    private static final SimpleCommandExceptionType NOT_WIRELESS =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene una tuberia inalambrica."));
    private static final SimpleCommandExceptionType BAD_DIMENSION =
        new SimpleCommandExceptionType(Component.literal("Dimension invalida: usa minecraft:overworld, minecraft:the_nether o minecraft:the_end."));
    private static final SimpleCommandExceptionType NOT_LIQUID_PIPE =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene una tuberia de liquidos."));
    private static final SimpleCommandExceptionType PORT_NEEDS_FLUID_TANK =
        new SimpleCommandExceptionType(Component.literal("Esa cara del tubo de liquidos no toca ningun tanque o contenedor de fluidos."));
    private static final SimpleCommandExceptionType BAD_FLUID =
        new SimpleCommandExceptionType(Component.literal(
            "Fluido invalido: usa un id de fluido (minecraft:water, minecraft:lava) o un contenedor (minecraft:water_bucket)."));
    private static final SimpleCommandExceptionType NOT_TANK =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene un tanque de prueba (linepipes:test_tank)."));
    private static final SimpleCommandExceptionType NOT_BENCH =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene una banca automatica (linepipes:auto_crafting_bench)."));
    private static final SimpleCommandExceptionType BAD_BENCH_TARGET =
        new SimpleCommandExceptionType(Component.literal("Objetivo invalido: usa un entero >= 1."));
    private static final SimpleCommandExceptionType BAD_BENCH_REDSTONE =
        new SimpleCommandExceptionType(Component.literal("Modo de redstone invalido: ignore, on u off."));
    private static final SimpleCommandExceptionType NOT_GATE =
        new SimpleCommandExceptionType(Component.literal("Esa cara de la tuberia no tiene una compuerta."));
    private static final SimpleCommandExceptionType GATE_EXISTS =
        new SimpleCommandExceptionType(Component.literal("Esa cara ya tiene una compuerta instalada."));
    private static final SimpleCommandExceptionType BAD_GATE_TIER =
        new SimpleCommandExceptionType(Component.literal("Tier de compuerta invalido: copper, iron, gold o netherite."));
    private static final SimpleCommandExceptionType BAD_GATE_CONDITION =
        new SimpleCommandExceptionType(Component.literal("Condicion invalida."));
    private static final SimpleCommandExceptionType BAD_GATE_INDEX =
        new SimpleCommandExceptionType(Component.literal("Indice de condicion fuera del limite del tier."));
    private static final SimpleCommandExceptionType BAD_GATE_ARG =
        new SimpleCommandExceptionType(Component.literal("Argumento invalido para la compuerta."));
    private static final SimpleCommandExceptionType BAD_ITEM_ID =
        new SimpleCommandExceptionType(Component.literal("Id de item invalido."));
    private static final SimpleCommandExceptionType BAD_REQUESTER_COUNT =
        new SimpleCommandExceptionType(Component.literal("Cantidad invalida para el puerto solicitante: usa 1..1000000."));
    private static final SimpleCommandExceptionType NOT_TERMINAL =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene una terminal de red (linepipes:network_terminal)."));
    private static final SimpleCommandExceptionType NOT_CONTROLLER =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene un controlador de recetas (linepipes:recipe_controller)."));
    private static final SimpleCommandExceptionType BAD_RECIPE_TYPE =
        new SimpleCommandExceptionType(Component.literal("Tipo de receta invalido: usa namespace:path."));
    private static final SimpleCommandExceptionType NOT_AUTOCRAFTER =
        new SimpleCommandExceptionType(Component.literal("Esa posicion no tiene una tuberia autocrafter de LinePipes."));
    private static final SimpleCommandExceptionType BAD_AUTOCRAFTER_INDEX =
        new SimpleCommandExceptionType(Component.literal("Indice de receta fuera del limite del tier del autocrafter."));
    private static final SimpleCommandExceptionType BAD_AUTOCRAFTER_ARG =
        new SimpleCommandExceptionType(Component.literal("Argumento invalido para el autocrafter."));

    private LinePipesCommand() {
    }

    public static void register(CommandDispatcher<CommandSourceStack> dispatcher,
                                CommandBuildContext buildContext) {
        LiteralArgumentBuilder<CommandSourceStack> root = Commands.literal("linepipes")
            .requires(source -> source.hasPermission(2));

        root.then(Commands.literal("info")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::info)));

        root.then(Commands.literal("bench")
            .then(Commands.literal("info")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .executes(LinePipesCommand::benchInfo)))
            .then(Commands.literal("target")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("value", IntegerArgumentType.integer())
                        .executes(LinePipesCommand::benchTarget))))
            .then(Commands.literal("redstone")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("mode", StringArgumentType.word())
                        .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                            new String[]{"ignore", "on", "off"}, builder))
                        .executes(LinePipesCommand::benchRedstone))))
            .then(Commands.literal("continuous")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("value", BoolArgumentType.bool())
                        .executes(LinePipesCommand::benchContinuous)))));

        root.then(Commands.literal("gate")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.literal("install")
                        .then(Commands.argument("tier", StringArgumentType.word())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"copper", "iron", "gold", "netherite"}, builder))
                            .executes(LinePipesCommand::gateInstall)))
                    .then(Commands.literal("remove").executes(LinePipesCommand::gateRemove))
                    .then(Commands.literal("info").executes(LinePipesCommand::gateInfo))
                    .then(Commands.literal("condition")
                        .then(Commands.argument("index", IntegerArgumentType.integer(0, 7))
                            .then(Commands.argument("type", StringArgumentType.word())
                                .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                    gateConditionNames(), builder))
                                .executes(context -> gateCondition(context, null))
                                .then(Commands.argument("value", IntegerArgumentType.integer(0))
                                    .executes(context -> gateCondition(context,
                                        IntegerArgumentType.getInteger(context, "value")))))))
                    .then(Commands.literal("threshold")
                        .then(Commands.argument("index", IntegerArgumentType.integer(0, 7))
                            .then(Commands.argument("value", IntegerArgumentType.integer(0))
                                .executes(LinePipesCommand::gateThreshold))))
                    .then(Commands.literal("toggle")
                        .then(Commands.argument("index", IntegerArgumentType.integer(0, 7))
                            .executes(LinePipesCommand::gateToggle)))
                    .then(Commands.literal("negate")
                        .then(Commands.argument("index", IntegerArgumentType.integer(0, 7))
                            .then(Commands.argument("value", BoolArgumentType.bool())
                                .executes(LinePipesCommand::gateNegate))))
                    .then(Commands.literal("logic")
                        .then(Commands.argument("mode", StringArgumentType.word())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"and", "or"}, builder))
                            .executes(LinePipesCommand::gateLogic)))
                    .then(Commands.literal("action")
                        .then(Commands.argument("type", StringArgumentType.word())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"emit_redstone", "disable_pipe", "enable_pipe", "set_port_mode"}, builder))
                            .executes(context -> gateAction(context, null))
                            .then(Commands.argument("param", StringArgumentType.word())
                                .executes(context -> gateAction(context,
                                    StringArgumentType.getString(context, "param"))))))
                    .then(Commands.literal("timer")
                        .then(Commands.argument("value", StringArgumentType.word())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"off", "20", "40", "100"}, builder))
                            .executes(LinePipesCommand::gateTimer)))
                    .then(Commands.literal("latch")
                        .then(Commands.argument("value", StringArgumentType.word())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"on", "off", "reset"}, builder))
                            .executes(LinePipesCommand::gateLatch)))
                    .then(Commands.literal("filter")
                        .then(Commands.literal("clear").executes(context -> gateFilter(context, null)))
                        .then(Commands.argument("item", ResourceLocationArgument.id())
                            .executes(context -> gateFilter(context,
                                ResourceLocationArgument.getId(context, "item").toString()))
                            .then(Commands.argument("slot", IntegerArgumentType.integer(0, 3))
                                .executes(context -> gateFilter(context,
                                    ResourceLocationArgument.getId(context, "item").toString()
                                        + "#" + IntegerArgumentType.getInteger(context, "slot")))))))));

        root.then(Commands.literal("autocrafter")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.literal("info").executes(LinePipesCommand::autocrafterInfo))
                .then(Commands.literal("side")
                    .then(Commands.argument("face", StringArgumentType.word())
                        .suggests(LinePipesCommand::suggestFaces)
                        .then(Commands.argument("role", StringArgumentType.word())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"input", "output", "both", "off"}, builder))
                            .executes(LinePipesCommand::autocrafterSide))))
                .then(Commands.literal("recipe")
                    .then(Commands.argument("index", IntegerArgumentType.integer(0, 99))
                        .then(Commands.literal("sync").executes(LinePipesCommand::autocrafterRecipeSync))
                        .then(Commands.literal("clear").executes(LinePipesCommand::autocrafterRecipeClear))
                        .then(Commands.literal("priority")
                            .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                                .executes(LinePipesCommand::autocrafterRecipePriority)))
                        .then(Commands.literal("enable")
                            .then(Commands.argument("value", BoolArgumentType.bool())
                                .executes(LinePipesCommand::autocrafterRecipeEnable)))
                        .then(Commands.literal("result")
                            .then(Commands.argument("item", ResourceLocationArgument.id())
                                .executes(context -> autocrafterRecipeResult(context, 1))
                                .then(Commands.argument("count", IntegerArgumentType.integer(1, 64))
                                    .executes(context -> autocrafterRecipeResult(context,
                                        IntegerArgumentType.getInteger(context, "count"))))))
                        .then(Commands.literal("ingredient")
                            .then(Commands.literal("clear").executes(LinePipesCommand::autocrafterRecipeIngredientClear))
                            .then(Commands.argument("item", ResourceLocationArgument.id())
                                .then(Commands.argument("count", IntegerArgumentType.integer(1, 64))
                                    .executes(LinePipesCommand::autocrafterRecipeIngredient))))
                        .then(Commands.literal("fuel")
                            .then(Commands.argument("item", ResourceLocationArgument.id())
                                .executes(context -> autocrafterRecipeFuel(context,
                                    ResourceLocationArgument.getId(context, "item").toString())))
                            .then(Commands.literal("clear").executes(context -> autocrafterRecipeFuel(context, ""))))
                        .then(Commands.literal("target")
                            .then(Commands.argument("count", IntegerArgumentType.integer(0, 1_000_000))
                                .executes(LinePipesCommand::autocrafterRecipeTarget)))
                        .then(Commands.literal("dest")
                            .then(Commands.literal("buffer").executes(LinePipesCommand::autocrafterRecipeDestBuffer))
                            .then(Commands.argument("pipePos", BlockPosArgument.blockPos())
                                .then(Commands.argument("face", StringArgumentType.word())
                                    .suggests(LinePipesCommand::suggestFaces)
                                    .executes(LinePipesCommand::autocrafterRecipeDest))))))
                .then(Commands.literal("wake").executes(LinePipesCommand::autocrafterWake))
                .then(Commands.literal("resetstats").executes(LinePipesCommand::autocrafterResetStats))));

        root.then(Commands.literal("controller")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.literal("info").executes(LinePipesCommand::controllerInfo))
                .then(Commands.literal("refresh").executes(LinePipesCommand::controllerRefresh))
                .then(Commands.literal("cleartype").executes(LinePipesCommand::controllerClearType))
                .then(Commands.literal("settype")
                    .then(Commands.argument("type", ResourceLocationArgument.id())
                        .executes(LinePipesCommand::controllerSetType)))));

        root.then(Commands.literal("terminal")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::terminalInfo)));

        root.then(Commands.literal("requester")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.literal("off").executes(LinePipesCommand::requesterOff))
                    .then(Commands.literal("info").executes(LinePipesCommand::requesterInfo))
                    .then(Commands.argument("item", ResourceLocationArgument.id())
                        .then(Commands.argument("count", IntegerArgumentType.integer(1, 1_000_000))
                            .executes(LinePipesCommand::requesterSet))))));

        root.then(Commands.literal("run")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::run)));

        root.then(Commands.literal("oxidation")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("ticks", IntegerArgumentType.integer(0, 1_000_000))
                    .executes(LinePipesCommand::setOxidationTicks))));

        root.then(Commands.literal("jade")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::jadeInfo)
                .then(Commands.argument("x", DoubleArgumentType.doubleArg())
                    .then(Commands.argument("y", DoubleArgumentType.doubleArg())
                        .then(Commands.argument("z", DoubleArgumentType.doubleArg())
                            .then(Commands.argument("face", StringArgumentType.word())
                                .suggests(LinePipesCommand::suggestFaces)
                                .executes(LinePipesCommand::jadeInfo)))))));

        root.then(Commands.literal("shape")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::shapeInfo)));

        root.then(Commands.literal("links")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::linksInfo)));

        root.then(Commands.literal("hit")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("x", DoubleArgumentType.doubleArg())
                    .then(Commands.argument("y", DoubleArgumentType.doubleArg())
                        .then(Commands.argument("z", DoubleArgumentType.doubleArg())
                            .then(Commands.argument("face", StringArgumentType.word())
                                .suggests(LinePipesCommand::suggestFaces)
                                .executes(LinePipesCommand::hitInfo)))))));

        root.then(Commands.literal("wireless")
            .then(Commands.literal("link")
                .then(Commands.argument("posA", BlockPosArgument.blockPos())
                    .then(Commands.argument("posB", BlockPosArgument.blockPos())
                        .executes(context -> wirelessLink(context, null))
                        .then(Commands.argument("dimB", StringArgumentType.greedyString())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"minecraft:overworld", "minecraft:the_nether", "minecraft:the_end"}, builder))
                            .executes(context -> wirelessLink(context,
                                StringArgumentType.getString(context, "dimB")))))))
            .then(Commands.literal("unlink")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .executes(LinePipesCommand::wirelessUnlink)))
            .then(Commands.literal("info")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .executes(LinePipesCommand::wirelessInfo)))
            .then(Commands.literal("channel")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("channel", StringArgumentType.word())
                        .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                            channelNames(), builder))
                        .executes(context -> wirelessChannel(context, null))
                        .then(Commands.literal("public")
                            .executes(context -> wirelessChannel(context, true)))
                        .then(Commands.literal("private")
                            .executes(context -> wirelessChannel(context, false)))))));

        root.then(Commands.literal("recipes").executes(LinePipesCommand::recipes));

        root.then(Commands.literal("capacity")
            .then(Commands.argument("tier", StringArgumentType.word())
                .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                    new String[]{"copper", "iron", "gold", "netherite"}, builder))
                .then(Commands.argument("thickness", IntegerArgumentType.integer(1, 8))
                    .executes(LinePipesCommand::capacity))));

        root.then(Commands.literal("capacityfluid")
            .then(Commands.argument("tier", StringArgumentType.word())
                .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                    new String[]{"copper", "iron", "gold", "netherite"}, builder))
                .then(Commands.argument("thickness", IntegerArgumentType.integer(1, 16))
                    .executes(LinePipesCommand::fluidCapacity))));

        root.then(Commands.literal("fluidfilter")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(fluidFilterBranch("extract", true))
                    .then(fluidFilterBranch("insert", false)))));

        root.then(Commands.literal("tank")
            .then(Commands.literal("fill")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("fluid", ResourceLocationArgument.id())
                        .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                            FluidFilter.commonFluidIds(), builder))
                        .then(Commands.argument("mb", IntegerArgumentType.integer(1, 64000))
                            .executes(LinePipesCommand::tankFill)))))
            .then(Commands.literal("empty")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .executes(LinePipesCommand::tankEmpty)))
            .then(Commands.literal("info")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .executes(LinePipesCommand::tankInfo)))
            .then(Commands.literal("get")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("fluid", ResourceLocationArgument.id())
                        .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                            FluidFilter.commonFluidIds(), builder))
                        .executes(LinePipesCommand::tankGet)))));

        root.then(Commands.literal("mode")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.argument("mode", StringArgumentType.word())
                        .suggests((context, builder) -> SharedSuggestionProvider
                            .suggest(new String[]{"auto", "pull", "push", "off"}, builder))
                        .executes(LinePipesCommand::setMode)))));

        root.then(Commands.literal("mark")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("role", StringArgumentType.word())
                    .suggests((context, builder) -> SharedSuggestionProvider
                        .suggest(new String[]{"input", "output", "clear"}, builder))
                    .executes(LinePipesCommand::setMark))));

        root.then(Commands.literal("arrow")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.argument("direction", StringArgumentType.word())
                        .suggests((context, builder) -> SharedSuggestionProvider
                            .suggest(new String[]{"out", "in", "toggle", "fuera", "dentro", "girar"}, builder))
                        .executes(LinePipesCommand::setArrow)))));

        root.then(Commands.literal("port")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.literal("install")
                        .executes(context -> installPort(context, PipeTier.COPPER))
                        .then(Commands.argument("tier", StringArgumentType.word())
                            .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                                new String[]{"copper", "iron", "gold", "netherite"}, builder))
                            .executes(context -> installPort(context,
                                parseTier(StringArgumentType.getString(context, "tier"))))))
                    .then(Commands.literal("remove")
                        .executes(LinePipesCommand::removePort))
                    .then(portFilterBranch("extract", true, buildContext))
                    .then(portFilterBranch("insert", false, buildContext)))));

        root.then(Commands.literal("priority")
            // Formas explicitas: /linepipes priority extract|insert <pos> <face> <valor>
            .then(Commands.literal("extract")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("face", StringArgumentType.word())
                        .suggests(LinePipesCommand::suggestFaces)
                        .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                            .executes(context -> setPriority(context, true))))))
            .then(Commands.literal("insert")
                .then(Commands.argument("pos", BlockPosArgument.blockPos())
                    .then(Commands.argument("face", StringArgumentType.word())
                        .suggests(LinePipesCommand::suggestFaces)
                        .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                            .executes(context -> setPriority(context, false))))))
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.literal("extract")
                        .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                            .executes(context -> setPriority(context, true))))
                    .then(Commands.literal("insert")
                        .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                            .executes(context -> setPriority(context, false))))
                    .then(Commands.literal("extraccion")
                        .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                            .executes(context -> setPriority(context, true))))
                    .then(Commands.literal("insercion")
                        .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                            .executes(context -> setPriority(context, false))))
                    // Compatibilidad 1.3.1: valor directo = prioridad de insercion;
                    // tambien se acepta el sufijo extract/insert tras el valor.
                    .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                        .executes(context -> setPriority(context, false))
                        .then(Commands.literal("extract")
                            .executes(context -> setPriority(context, true)))
                        .then(Commands.literal("insert")
                            .executes(context -> setPriority(context, false)))))));

        root.then(Commands.literal("order")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                        .executes(LinePipesCommand::setOrder)))));

        root.then(Commands.literal("filter")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.literal("clear")
                        .executes(LinePipesCommand::clearRules))
                    .then(Commands.literal("list")
                        .executes(LinePipesCommand::listRules))
                    .then(Commands.literal("add")
                        .then(Commands.argument("pattern", StringArgumentType.greedyString())
                            .executes(LinePipesCommand::addRulePattern))))));

        dispatcher.register(root);
    }

    private static java.util.concurrent.CompletableFuture<com.mojang.brigadier.suggestion.Suggestions> suggestFaces(
        CommandContext<CommandSourceStack> context,
        com.mojang.brigadier.suggestion.SuggestionsBuilder builder) {
        return SharedSuggestionProvider.suggest(
            new String[]{"north", "south", "east", "west", "up", "down"}, builder);
    }

    private static PipeBlockEntity pipe(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(context.getSource().getLevel().getBlockEntity(pos) instanceof PipeBlockEntity be)) {
            throw NOT_A_PIPE.create();
        }
        return be;
    }

    private static LiquidPipeBlockEntity liquidPipe(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(context.getSource().getLevel().getBlockEntity(pos) instanceof LiquidPipeBlockEntity be)) {
            throw NOT_LIQUID_PIPE.create();
        }
        return be;
    }

    private static TestTankBlockEntity tank(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(context.getSource().getLevel().getBlockEntity(pos) instanceof TestTankBlockEntity be)) {
            throw NOT_TANK.create();
        }
        return be;
    }

    /** Resuelve un argumento de fluido: id de fluido o item contenedor (cubeta). */
    private static FluidStack parseFluidArgument(String raw, int amount) throws CommandSyntaxException {
        String text = raw == null ? "" : raw.trim();
        ResourceLocation key = ResourceLocation.tryParse(text);
        if (key == null) {
            throw BAD_FLUID.create();
        }
        Fluid fluid = BuiltInRegistries.FLUID.get(key);
        if (fluid != null && fluid != Fluids.EMPTY) {
            return new FluidStack(fluid, amount);
        }
        net.minecraft.world.item.Item item = BuiltInRegistries.ITEM.get(key);
        if (item != null) {
            ItemStack stack = new ItemStack(item);
            Fluid contained = FluidFilter.fluidFromContainer(stack);
            if (contained != null && contained != Fluids.EMPTY) {
                return new FluidStack(contained, amount);
            }
        }
        throw BAD_FLUID.create();
    }

    private static Direction face(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        Direction direction = Direction.byName(StringArgumentType.getString(context, "face"));
        if (direction == null) {
            throw NO_FACE.create();
        }
        return direction;
    }

    private static String shapeText(VoxelShape shape) {
        StringBuilder out = new StringBuilder();
        java.util.List<AABB> boxes = shape.toAabbs();
        for (int i = 0; i < boxes.size(); i++) {
            if (i > 0) {
                out.append(' ');
            }
            AABB box = boxes.get(i);
            out.append(String.format(java.util.Locale.ROOT,
                "[%.4f,%.4f,%.4f..%.4f,%.4f,%.4f]",
                box.minX, box.minY, box.minZ, box.maxX, box.maxY, box.maxZ));
        }
        return out.length() == 0 ? "vacia" : out.toString();
    }

    /** Diagnostico de formas de seleccion/colision y puertos (H7-F2/F5). */
    private static int shapeInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        BlockState state = level.getBlockState(pos);
        VoxelShape selection = state.getShape(level, pos, CollisionContext.empty());
        VoxelShape collision = state.getCollisionShape(level, pos, CollisionContext.empty());
        int ports = PipeHitTest.portMask(level, pos);
        int couplings = 0;
        if (level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            couplings = pipe.couplingMask();
        } else if (level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity liquid) {
            couplings = 0;
        }
        String line = "Forma: " + shapeText(selection) + " | Colision: " + shapeText(collision)
            + " | Puertos: " + ports + " | Acoples: " + couplings
            + " | dynamicShape: " + state.getBlock().hasDynamicShape();
        context.getSource().sendSuccess(() -> Component.literal(line), false);
        return 1;
    }

    /** Diagnostico del hit-test comun de nucleo/brazo/puerto (H7-F2). */
    private static int hitInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        double x = DoubleArgumentType.getDouble(context, "x");
        double y = DoubleArgumentType.getDouble(context, "y");
        double z = DoubleArgumentType.getDouble(context, "z");
        Direction clicked = face(context);
        BlockState state = level.getBlockState(pos);
        PipeHitTest.Hit hit = PipeHitTest.test(state, level, pos, new Vec3(x, y, z), clicked);
        String line = "Hit: " + hit.part() + " "
            + (hit.direction() == null ? "none" : hit.direction().getName());
        context.getSource().sendSuccess(() -> Component.literal(line), false);
        return 1;
    }

    private static int info(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        java.util.List<String> lines = level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity
            ? LiquidNetwork.describe(level, pos)
            : LineNetwork.describe(level, pos);
        for (String line : lines) {
            context.getSource().sendSuccess(() -> Component.literal(line), false);
        }
        return 1;
    }

    private static int linksInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            throw NOT_A_PIPE.create();
        }
        StringBuilder out = new StringBuilder("Enlaces locales:");
        for (Direction direction : Direction.values()) {
            out.append(' ').append(direction.getName()).append('=')
                .append(pipe.faceLink(direction).name().toLowerCase(java.util.Locale.ROOT));
        }
        context.getSource().sendSuccess(() -> Component.literal(out.toString()), false);
        return 1;
    }

    /** Comando de prueba: fija OxidationTicks de una tuberia para acelerar etapas. */
    private static int setOxidationTicks(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        int ticks = IntegerArgumentType.getInteger(context, "ticks");
        BlockState state = level.getBlockState(pos);
        if (!(state.getBlock() instanceof PipeBlock)
            || !(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            throw NOT_A_PIPE.create();
        }
        pipe.setOxidationTicks(ticks);
        context.getSource().sendSuccess(() -> Component.literal(
            "Oxidacion de " + pos.toShortString() + ": " + ticks + " ticks."), false);
        return ticks;
    }

    private static int run(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity) {
            int moved = LiquidNetwork.force(level, pos);
            context.getSource().sendSuccess(
                () -> Component.literal("Ciclo de liquidos: " + moved + " mB movidos."), false);
            return moved;
        }
        int moved = LineNetwork.force(level, pos);
        context.getSource().sendSuccess(
            () -> Component.literal("Ciclo de despacho: " + moved + " items movidos."), false);
        return moved;
    }

    /** Diagnostico del contrato de datos de Jade, con o sin Jade instalado. */
    private static int jadeInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        boolean loaded = ModList.get().isLoaded("jade");
        BlockEntity entity = level.getBlockEntity(pos);
        boolean hasHit = false;
        double hx = 0.0D;
        double hy = 0.0D;
        double hz = 0.0D;
        Direction hface = null;
        try {
            hx = DoubleArgumentType.getDouble(context, "x");
            hy = DoubleArgumentType.getDouble(context, "y");
            hz = DoubleArgumentType.getDouble(context, "z");
            hface = face(context);
            hasHit = true;
        } catch (IllegalArgumentException ignored) {
            hasHit = false;
        }
        String summary;
        if (entity instanceof LooseAttachmentBlockEntity loose) {
            Vec3 point = hasHit ? new Vec3(hx, hy, hz) : Vec3.atCenterOf(pos);
            summary = PipeDisplayData.summaryLoose(loose, point, hface, loaded);
        } else if (entity instanceof LiquidPipeBlockEntity liquid) {
            summary = hasHit
                ? PipeDisplayData.summaryAt(liquid, level.getBlockState(pos), level, pos,
                    new Vec3(hx, hy, hz), hface, loaded)
                : PipeDisplayData.summary(liquid, level.getBlockState(pos), loaded);
        } else if (entity instanceof AutoCrafterPipeBlockEntity autoCrafter) {
            summary = PipeDisplayData.summaryAutoCrafter(autoCrafter, loaded);
        } else if (entity instanceof PipeBlockEntity pipe) {
            summary = hasHit
                ? PipeDisplayData.summaryAt(pipe, level.getBlockState(pos), level, pos,
                    new Vec3(hx, hy, hz), hface, loaded)
                : PipeDisplayData.summary(pipe, level.getBlockState(pos), loaded);
        } else {
            throw NOT_A_PIPE.create();
        }
        for (String line : summary.split("\n")) {
            context.getSource().sendSuccess(() -> Component.literal(line), false);
        }
        return 1;
    }

    private static int wirelessLink(CommandContext<CommandSourceStack> context, @Nullable String dimB)
        throws CommandSyntaxException {
        ServerLevel aLevel = context.getSource().getLevel();
        BlockPos aPos = BlockPosArgument.getLoadedBlockPos(context, "posA");
        ServerLevel bLevel = aLevel;
        if (dimB != null) {
            ResourceLocation dimensionId = ResourceLocation.tryParse(dimB);
            if (dimensionId == null) {
                throw BAD_DIMENSION.create();
            }
            bLevel = context.getSource().getServer().getLevel(
                ResourceKey.create(Registries.DIMENSION, dimensionId));
            if (bLevel == null) {
                throw new SimpleCommandExceptionType(Component.literal(
                    "La dimension " + dimB + " no existe en este servidor.")).create();
            }
        }
        BlockPos bPos = BlockPosArgument.getBlockPos(context, "posB");
        if (!bLevel.isLoaded(bPos)) {
            throw new SimpleCommandExceptionType(Component.literal(
                "El chunk del extremo B no esta cargado; no se fuerza la carga.")).create();
        }
        WirelessLinks.PairResult result = WirelessLinks.pair(aLevel, aPos, bLevel, bPos);
        if (result != WirelessLinks.PairResult.LINKED) {
            String reason = switch (result) {
                case NOT_WIRELESS -> "ambos extremos deben ser tuberias inalambricas";
                case DIFFERENT_METAL -> "ambos extremos deben ser de la familia Ender";
                case SAME_POS -> "una tuberia no puede enlazarse consigo misma";
                case NOT_LOADED -> "ambos chunks extremos deben estar cargados";
                default -> "enlace rechazado";
            };
            throw new SimpleCommandExceptionType(Component.literal("No se pudo enlazar: " + reason + ".")).create();
        }
        final ServerLevel targetLevel = bLevel;
        final BlockPos targetPos = bPos;
        context.getSource().sendSuccess(() -> Component.literal(
            "Enlace inalambrico creado: " + posLabel(aLevel, aPos) + " <-> "
                + posLabel(targetLevel, targetPos) + "."), false);
        return 1;
    }

    private static String posLabel(ServerLevel level, BlockPos pos) {
        return level.dimension().location() + " " + pos.getX() + ", " + pos.getY() + ", " + pos.getZ();
    }

    private static int wirelessUnlink(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockState(pos).getBlock() instanceof WirelessPipeBlock)) {
            throw NOT_WIRELESS.create();
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            throw NOT_WIRELESS.create();
        }
        boolean removed = WirelessLinks.unlink(level, pos, pipe);
        context.getSource().sendSuccess(() -> Component.literal(removed
            ? "Enlace inalambrico eliminado." : "Esa tuberia inalambrica no tenia enlace."), false);
        return removed ? 1 : 0;
    }

    private static String[] channelNames() {
        DyeColor[] colors = DyeColor.values();
        String[] names = new String[colors.length];
        for (int i = 0; i < colors.length; i++) {
            names[i] = colors[i].getName();
        }
        return names;
    }

    private static int wirelessChannel(CommandContext<CommandSourceStack> context, @Nullable Boolean visibility)
        throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockState(pos).getBlock() instanceof WirelessPipeBlock)) {
            throw NOT_WIRELESS.create();
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            throw NOT_WIRELESS.create();
        }
        String raw = StringArgumentType.getString(context, "channel").toLowerCase(java.util.Locale.ROOT)
            .replace(' ', '_');
        DyeColor color = DyeColor.byName(raw, null);
        if (color == null) {
            throw new SimpleCommandExceptionType(Component.literal(
                "Color invalido. Usa white, orange, magenta, light_blue, yellow, lime, pink, gray, "
                    + "light_gray, cyan, purple, blue, brown, green, red o black.")).create();
        }
        pipe.setWirelessChannel(color);
        if (visibility != null) {
            pipe.setWirelessPublic(visibility);
        }
        boolean isPublic = pipe.wirelessPublic();
        context.getSource().sendSuccess(() -> Component.literal(
            "Frecuencia Ender: " + color.getName() + " (" + (isPublic ? "publica" : "privada")
                + ")."), false);
        return 1;
    }

    private static int wirelessInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockState(pos).getBlock() instanceof WirelessPipeBlock wireless)) {
            throw NOT_WIRELESS.create();
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            throw NOT_WIRELESS.create();
        }
        WirelessLinks.LinkReport report = WirelessLinks.report(level, pos, pipe);
        WirelessLinks.LinkStatus status = report.status();
        WirelessRange effective = WirelessLinks.effectiveRange(wireless, pipe);
        GlobalPos peer = report.firstPeer();
        String peerText = peer == null ? "sin pareja" : WirelessLinks.formatPos(peer);
        String[] lines = {
            "Tuberia Ender: alcance " + wireless.range().id()
                + " (" + wireless.range().rangeTextEs() + ")",
            "Alcance efectivo: " + effective.id() + " (" + effective.rangeTextEs() + ")",
            "Frecuencia: " + pipe.wirelessChannel() + " (" + (pipe.wirelessPublic() ? "publica" : "privada") + ")",
            "Enlace: " + peerText,
            "Estado del enlace: " + status.id(),
            "Parejas en la frecuencia: " + report.linked() + " enlazadas, " + report.outOfRange()
                + " fuera de alcance, " + report.total() + " en total",
        };
        for (String line : lines) {
            context.getSource().sendSuccess(() -> Component.literal(line), false);
        }
        if (report.hasReason()) {
            String motivo = WirelessLinks.reasonTextEs(report.reasonCode(), report.reasonRange());
            String key = WirelessLinks.reasonKey(report.reasonCode());
            context.getSource().sendSuccess(() -> Component.literal(
                "Motivo: " + motivo + " [" + key + "]"), false);
        }
        return 1;
    }

    /** Consulta la capacidad preparada para H4: tier, grosor 1x/2x/4x/8x. */
    private static int capacity(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        PipeTier tier = parseTier(StringArgumentType.getString(context, "tier"));
        int thickness = PipeTier.normalizeThickness(IntegerArgumentType.getInteger(context, "thickness"));
        int perCycle = tier.itemsPerCycleAtThickness(thickness);
        int perSecond = tier.itemsPerSecondAtThickness(thickness);
        context.getSource().sendSuccess(() -> Component.literal(
            "Capacidad " + tier.id() + " " + thickness + "x: " + perCycle + " items/ciclo, "
                + perSecond + " items/s efectivos en regimen natural."), false);
        return 1;
    }

    /** Capacidad de liquido por canal de un tier y grosor (H6-F1). */
    private static int fluidCapacity(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        PipeTier tier = parseTier(StringArgumentType.getString(context, "tier"));
        int thickness = PipeTier.normalizeThickness(IntegerArgumentType.getInteger(context, "thickness"));
        int perCycle = tier.fluidPerCycleAtThickness(thickness);
        int perSecond = tier.fluidPerSecondAtThickness(thickness);
        int buffer = tier.fluidBufferAtThickness(thickness);
        context.getSource().sendSuccess(() -> Component.literal(
            "Capacidad de liquido " + tier.id() + " " + thickness + "x: " + perCycle
                + " mB/ciclo por canal, " + perSecond + " mB/s efectivos por canal, "
                + PipeTier.liquidChannelsForThickness(thickness) + " canales, buffer "
                + buffer + " mB/canal."), false);
        return 1;
    }

    /** Tells whether the mod recipes are loaded, for JEI and crafting checks. */
    private static int recipes(CommandContext<CommandSourceStack> context) {
        RecipeManager manager = context.getSource().getServer().getRecipeManager();
        String[] ids = {
            "linepipes:line_pipe", "linepipes:iron_line_pipe", "linepipes:gold_line_pipe",
            "linepipes:netherite_line_pipe", "linepipes:port", "linepipes:iron_port",
            "linepipes:gold_port", "linepipes:netherite_port", "linepipes:port_marker",
            "linepipes:pipe_wrench"
        };
        int found = 0;
        for (String id : ids) {
            Optional<? extends Recipe<?>> recipe = manager.byKey(new ResourceLocation(id));
            if (recipe.isPresent()) {
                found++;
            }
            String state = recipe.isPresent() ? "cargada" : "FALTA";
            context.getSource().sendSuccess(() -> Component.literal("Receta " + id + ": " + state), false);
        }
        return found;
    }

    private static int setMode(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        PortMode mode = PortMode.byName(StringArgumentType.getString(context, "mode"));
        if (mode == null) {
            throw BAD_MODE.create();
        }
        ServerLevel level = context.getSource().getLevel();
        Direction direction = face(context);
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        BlockEntity entity = level.getBlockEntity(pos);
        boolean extracting;
        if (entity instanceof LiquidPipeBlockEntity liquid) {
            if (mode == PortMode.PULL) {
                LiquidPipeBlock.setArrow(level, pos, direction, FlowArrow.IN);
            } else if (mode == PortMode.PUSH) {
                LiquidPipeBlock.setArrow(level, pos, direction, FlowArrow.OUT);
            }
            liquid.setMode(direction, mode);
            extracting = liquid.extracting(direction);
        } else if (entity instanceof PipeBlockEntity be) {
            // pull/push turn the arm arrow too: the arrow is the face mode now.
            if (mode == PortMode.PULL) {
                PipeBlock.setArrow(level, pos, direction, FlowArrow.IN);
            } else if (mode == PortMode.PUSH) {
                PipeBlock.setArrow(level, pos, direction, FlowArrow.OUT);
            }
            be.setMode(direction, mode);
            extracting = be.extracting(direction);
        } else {
            throw NOT_A_PIPE.create();
        }
        String detail = mode == PortMode.AUTO
            ? mode.id() + (extracting ? " (extraccion)" : " (insercion)")
            : mode.id();
        context.getSource().sendSuccess(() -> Component.literal(
            "Cara " + direction.getName() + " ahora en modo " + detail + "."), false);
        return 1;
    }

    private static int setMark(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!PortMarkerItem.hasItemHandler(level.getBlockEntity(pos))) {
            throw NOT_INVENTORY.create();
        }
        String raw = StringArgumentType.getString(context, "role");
        boolean clear = raw.equalsIgnoreCase("clear") || raw.equalsIgnoreCase("none")
            || raw.equalsIgnoreCase("quitar");
        PortRole role = PortRole.byName(raw);
        if (role == null && !clear) {
            throw BAD_ROLE.create();
        }
        PortMarks.get(level).setRole(pos, role);
        PipeBlock.refreshVisualsAround(level, pos);
        String message;
        if (role == PortRole.INPUT) {
            message = "Marcado como ENTRADA: la red solo saca items de ahi.";
        } else if (role == PortRole.OUTPUT) {
            message = "Marcado como SALIDA: la red solo mete items ahi.";
        } else {
            message = "Marca quitada: vuelve a mandar el modo de la cara.";
        }
        context.getSource().sendSuccess(() -> Component.literal(message), false);
        return 1;
    }

    /** Turns the arrow of one arm, like the wrench does in game. */
    private static int setArrow(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        BlockState state = level.getBlockState(pos);
        boolean liquid = state.getBlock() instanceof LiquidPipeBlock;
        if (!(state.getBlock() instanceof PipeBlock) && !liquid) {
            throw NOT_A_PIPE.create();
        }
        Direction direction = face(context);
        String raw = StringArgumentType.getString(context, "direction");
        EnumProperty<FlowArrow> property = PipeBlock.ARROWS.get(direction);
        FlowArrow next;
        if (raw.equalsIgnoreCase("toggle") || raw.equalsIgnoreCase("girar")
            || raw.equalsIgnoreCase("invertir")) {
            FlowArrow currentArrow = liquid
                ? state.getValue(LiquidPipeBlock.ARMS.get(direction)).arrow()
                : state.getValue(property);
            next = currentArrow.next();
        } else {
            next = FlowArrow.byName(raw);
            if (next == null) {
                throw BAD_ARROW.create();
            }
        }
        if (liquid) {
            LiquidPipeBlock.setArrow(level, pos, direction, next);
        } else {
            PipeBlock.setArrow(level, pos, direction, next);
        }
        String message = "Flecha " + direction.getName() + ": " + next.getSerializedName()
            + (next == FlowArrow.IN ? " (entra al tubo)" : " (sale del tubo)") + ".";
        context.getSource().sendSuccess(() -> Component.literal(message), false);
        return 1;
    }

    private static PipeTier parseTier(String raw) throws CommandSyntaxException {
        PipeTier tier = PipeTier.byName(raw);
        if (tier == null) {
            throw BAD_TIER.create();
        }
        return tier;
    }

    private static int installPort(CommandContext<CommandSourceStack> context, PipeTier tier)
        throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        Direction direction = face(context);
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        BlockEntity entity = level.getBlockEntity(pos);
        if (entity instanceof LiquidPipeBlockEntity be) {
            if (!LiquidPipeBlock.hasFluidHandlerAt(level, pos, direction)) {
                throw PORT_NEEDS_FLUID_TANK.create();
            }
            if (be.hasPort(direction)) {
                context.getSource().sendSuccess(() -> Component.literal(
                    "La cara " + direction.getName() + " ya tiene un puerto instalado."), false);
                return 0;
            }
            be.installPort(direction, tier);
            context.getSource().sendSuccess(() -> Component.literal(
                "Puerto de liquido instalado en la cara " + direction.getName() + " del tubo "
                    + pos.toShortString() + " (tier " + tier.id() + ", " + tier.filterSlots()
                    + " slots, " + tier.fluidPerCycle() + " mB/ciclo por canal)."), false);
            return 1;
        }
        if (!(entity instanceof PipeBlockEntity be)) {
            throw NOT_A_PIPE.create();
        }
        if (!PipeBlock.hasInventoryAt(level, pos, direction)) {
            throw PORT_NEEDS_INVENTORY.create();
        }
        if (be.hasPort(direction)) {
            context.getSource().sendSuccess(() -> Component.literal(
                "La cara " + direction.getName() + " ya tiene un puerto instalado."), false);
            return 0;
        }
        be.installPort(direction, tier);
        context.getSource().sendSuccess(() -> Component.literal(
            "Puerto instalado en la cara " + direction.getName() + " del tubo "
                + pos.toShortString() + " (tier " + tier.id() + ", " + tier.filterSlots()
                + " slots, " + tier.itemsPerCycle() + " items/ciclo)."), false);
        return 1;
    }

    private static int removePort(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        Direction direction = face(context);
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        BlockEntity entity = level.getBlockEntity(pos);
        if (entity instanceof LiquidPipeBlockEntity be) {
            if (!be.hasPort(direction)) {
                context.getSource().sendSuccess(() -> Component.literal(
                    "La cara " + direction.getName() + " no tiene ningun puerto instalado."), false);
                return 0;
            }
            be.uninstallPort(level, direction);
            context.getSource().sendSuccess(() -> Component.literal(
                "Puerto quitado de la cara " + direction.getName() + "."), false);
            return 1;
        }
        if (!(entity instanceof PipeBlockEntity be)) {
            throw NOT_A_PIPE.create();
        }
        if (!be.hasPort(direction)) {
            context.getSource().sendSuccess(() -> Component.literal(
                "La cara " + direction.getName() + " no tiene ningun puerto instalado."), false);
            return 0;
        }
        be.uninstallPort(level, direction);
        context.getSource().sendSuccess(() -> Component.literal(
            "Puerto quitado de la cara " + direction.getName() + "."), false);
        return 1;
    }

    private static LiteralArgumentBuilder<CommandSourceStack> portFilterBranch(
        String side, boolean extract, CommandBuildContext buildContext) {
        return Commands.literal(side)
            .then(Commands.literal("add")
                .then(Commands.argument("item", ItemArgument.item(buildContext))
                    .executes(context -> addPortFilter(context, extract))))
            .then(Commands.literal("clear")
                .executes(context -> clearPortFilter(context, extract)))
            .then(Commands.literal("list")
                .executes(context -> listPortFilter(context, extract)))
            .then(Commands.literal("whitelist")
                .executes(context -> setPortWhitelist(context, extract, true)))
            .then(Commands.literal("blacklist")
                .executes(context -> setPortWhitelist(context, extract, false)))
            .then(Commands.literal("meta")
                .then(Commands.literal("on")
                    .executes(context -> setPortMeta(context, extract, true)))
                .then(Commands.literal("off")
                    .executes(context -> setPortMeta(context, extract, false))));
    }

    private static PortFilter portFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        if (!be.hasPort(direction)) {
            throw NO_INSTALLED_PORT.create();
        }
        return extract ? be.extractFilter(direction) : be.insertFilter(direction);
    }

    private static String sideName(boolean extract) {
        return extract ? "extraccion" : "insercion";
    }

    private static int addPortFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        PortFilter filter = portFilter(context, extract);
        ItemStack stack = ItemArgument.getItem(context, "item").createItemStack(1, false);
        String itemName = BuiltInRegistries.ITEM.getKey(stack.getItem()).toString();
        boolean added = filter.addEntry(stack);
        String message = added
            ? "Filtro de " + sideName(extract) + " (cara " + direction.getName() + "): anadido " + itemName + "."
            : "Filtro de " + sideName(extract) + " (cara " + direction.getName()
                + "): no se pudo anadir " + itemName + " (repetido o lista llena).";
        context.getSource().sendSuccess(() -> Component.literal(message), false);
        return added ? 1 : 0;
    }

    private static int clearPortFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        portFilter(context, extract);
        PipeBlockEntity be = pipe(context);
        // Clear the list without destroying the items it held: they fall at the pipe.
        be.dropPortFilter(context.getSource().getLevel(), be.getBlockPos(), direction, extract);
        String message = "Filtro de " + sideName(extract) + " (cara " + direction.getName()
            + "): borrado; sus objetos caen al suelo.";
        context.getSource().sendSuccess(() -> Component.literal(message), false);
        return 1;
    }

    private static int listPortFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        PortFilter filter = portFilter(context, extract);
        String head = "Filtro de " + sideName(extract) + " (cara " + direction.getName() + "): "
            + (filter.isWhitelist() ? "lista blanca" : "lista negra")
            + (filter.isMatchNbt() ? ", metadatos si" : ", metadatos no")
            + ", " + filter.entryCount() + "/" + filter.activeSlots() + ".";
        context.getSource().sendSuccess(() -> Component.literal(head), false);
        for (int slot = 0; slot < filter.activeSlots(); slot++) {
            ItemStack entry = filter.getItem(slot);
            if (entry.isEmpty()) {
                continue;
            }
            String entryLine = "  - " + BuiltInRegistries.ITEM.getKey(entry.getItem());
            if (entry.hasTag()) {
                entryLine += " " + entry.getTag();
            }
            final String shownLine = entryLine;
            context.getSource().sendSuccess(() -> Component.literal(shownLine), false);
        }
        return 1;
    }

    private static int setPortWhitelist(CommandContext<CommandSourceStack> context,
                                        boolean extract, boolean whitelist) throws CommandSyntaxException {
        Direction direction = face(context);
        portFilter(context, extract).setWhitelist(whitelist);
        String message = "Filtro de " + sideName(extract) + " (cara " + direction.getName() + "): lista "
            + (whitelist ? "blanca." : "negra.");
        context.getSource().sendSuccess(() -> Component.literal(message), false);
        return 1;
    }

    private static int setPortMeta(CommandContext<CommandSourceStack> context,
                                   boolean extract, boolean matchNbt) throws CommandSyntaxException {
        Direction direction = face(context);
        portFilter(context, extract).setMatchNbt(matchNbt);
        String message = "Metadatos del filtro de " + sideName(extract) + " (cara "
            + direction.getName() + "): " + (matchNbt ? "si." : "no.");
        context.getSource().sendSuccess(() -> Component.literal(message), false);
        return 1;
    }

    private static int setPriority(CommandContext<CommandSourceStack> context,
                                   boolean extraction) throws CommandSyntaxException {
        Direction direction = face(context);
        int value = Math.max(0, Math.min(99, IntegerArgumentType.getInteger(context, "value")));
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        BlockEntity entity = context.getSource().getLevel().getBlockEntity(pos);
        if (extraction) {
            if (!(entity instanceof PipeBlockEntity be)) {
                if (entity instanceof LiquidPipeBlockEntity) {
                    throw new SimpleCommandExceptionType(Component.literal(
                        "La prioridad de extraccion solo aplica a puertos de items/Ender.")).create();
                }
                throw NOT_A_PIPE.create();
            }
            be.setExtractionPriority(direction, value);
        } else if (entity instanceof LiquidPipeBlockEntity liquid) {
            liquid.setPriority(direction, value);
        } else if (entity instanceof PipeBlockEntity be) {
            be.setPriority(direction, value);
        } else {
            throw NOT_A_PIPE.create();
        }
        String kind = extraction ? "extraccion" : "insercion";
        context.getSource().sendSuccess(() -> Component.literal(
            "Prioridad de " + kind + " de " + direction.getName() + " = " + value + "."), false);
        return 1;
    }

    private static int setOrder(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        Direction direction = face(context);
        int value = IntegerArgumentType.getInteger(context, "value");
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        BlockEntity entity = context.getSource().getLevel().getBlockEntity(pos);
        if (entity instanceof LiquidPipeBlockEntity liquid) {
            liquid.setOrder(direction, value);
        } else if (entity instanceof PipeBlockEntity be) {
            be.setOrder(direction, value);
        } else {
            throw NOT_A_PIPE.create();
        }
        context.getSource().sendSuccess(() -> Component.literal(
            "Orden de " + direction.getName() + " = " + value + "."), false);
        return 1;
    }

    private static int clearRules(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        be.clearRules(direction);
        // H8-F8: add llena tambien PortFilters; clear deja ambos lados limpios
        // (sin soltar objetos; para eso esta /linepipes port ... clear).
        be.extractFilter(direction).clear();
        be.insertFilter(direction).clear();
        context.getSource().sendSuccess(
            () -> Component.literal("Reglas y filtros de " + direction.getName() + " borrados."), false);
        return 1;
    }

    private static int listRules(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        if (be.rules(direction).isEmpty()) {
            context.getSource().sendSuccess(
                () -> Component.literal("Sin reglas en " + direction.getName() + "."), false);
            return 0;
        }
        for (PortRule rule : be.rules(direction)) {
            context.getSource().sendSuccess(() -> Component.literal("  " + rule.describe()), false);
        }
        return 1;
    }

    private static int addRulePattern(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        String raw = StringArgumentType.getString(context, "pattern").trim();
        boolean deny = false;
        if (raw.endsWith(" true")) {
            raw = raw.substring(0, raw.length() - 5).trim();
            deny = true;
        } else if (raw.endsWith(" false")) {
            raw = raw.substring(0, raw.length() - 6).trim();
        }
        if (raw.length() >= 2 && raw.startsWith("\"") && raw.endsWith("\"")) {
            raw = raw.substring(1, raw.length() - 1);
        }
        return addRule(context, raw, deny);
    }

    private static int addRule(CommandContext<CommandSourceStack> context, String raw, boolean deny)
        throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        PortRule rule = PortRule.parse(raw, deny);
        be.addRule(direction, rule);
        // H8-F8: las reglas de item exacto tambien llenan PortFilters
        // (extraccion e insercion) para que la GUI y la red usen el mismo filtro.
        boolean filled = false;
        if (rule.kind() == PortRule.Kind.ITEM) {
            ResourceLocation id = ResourceLocation.tryParse(rule.pattern());
            if (id != null && BuiltInRegistries.ITEM.containsKey(id)) {
                ItemStack entry = new ItemStack(BuiltInRegistries.ITEM.get(id), 1);
                if (!entry.isEmpty()) {
                    be.extractFilter(direction).addEntry(entry);
                    be.insertFilter(direction).addEntry(entry);
                    be.extractFilter(direction).setWhitelist(!deny);
                    be.insertFilter(direction).setWhitelist(!deny);
                    filled = true;
                }
            }
        }
        boolean finalFilled = filled;
        context.getSource().sendSuccess(
            () -> Component.literal("Regla " + rule.describe() + " en " + direction.getName()
                + (finalFilled ? " (tambien en PortFilters extraer/insertar)." : ".")), false);
        return 1;
    }

    // --- Filtros de fluido y tanque de prueba (H6-F1) ------------------------

    private static LiteralArgumentBuilder<CommandSourceStack> fluidFilterBranch(String side, boolean extract) {
        return Commands.literal(side)
            .then(Commands.literal("add")
                .then(Commands.argument("fluid", ResourceLocationArgument.id())
                    .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                        FluidFilter.commonFluidIds(), builder))
                    .executes(context -> addFluidFilter(context, extract))))
            .then(Commands.literal("clear")
                .executes(context -> clearFluidFilter(context, extract)))
            .then(Commands.literal("list")
                .executes(context -> listFluidFilter(context, extract)))
            .then(Commands.literal("whitelist")
                .executes(context -> setFluidFilterWhitelist(context, extract, true)))
            .then(Commands.literal("blacklist")
                .executes(context -> setFluidFilterWhitelist(context, extract, false)));
    }

    private static FluidFilter fluidFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        LiquidPipeBlockEntity be = liquidPipe(context);
        if (!be.hasPort(direction)) {
            throw NO_INSTALLED_PORT.create();
        }
        return extract ? be.extractFilter(direction) : be.insertFilter(direction);
    }

    private static int addFluidFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        FluidFilter filter = fluidFilter(context, extract);
        FluidStack parsed = parseFluidArgument(ResourceLocationArgument.getId(context, "fluid").toString(), 1);
        boolean added = filter.addFluid(parsed.getFluid());
        String fluidId = FluidFilter.fluidId(parsed);
        String message = added
            ? "Filtro de fluido de " + sideName(extract) + " (cara " + direction.getName()
                + "): anadido " + fluidId + "."
            : "Filtro de fluido de " + sideName(extract) + " (cara " + direction.getName()
                + "): no se pudo anadir " + fluidId + " (repetido o lista llena).";
        context.getSource().sendSuccess(() -> Component.literal(message), false);
        LiquidNetwork.invalidate(context.getSource().getLevel());
        return added ? 1 : 0;
    }

    private static int clearFluidFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        fluidFilter(context, extract).clear();
        context.getSource().sendSuccess(() -> Component.literal(
            "Filtro de fluido de " + sideName(extract) + " (cara " + direction.getName()
                + "): borrado."), false);
        LiquidNetwork.invalidate(context.getSource().getLevel());
        return 1;
    }

    private static int listFluidFilter(CommandContext<CommandSourceStack> context, boolean extract)
        throws CommandSyntaxException {
        Direction direction = face(context);
        FluidFilter filter = fluidFilter(context, extract);
        String head = "Filtro de fluido de " + sideName(extract) + " (cara " + direction.getName()
            + "): " + (filter.isWhitelist() ? "lista blanca" : "lista negra")
            + ", " + filter.entryCount() + "/" + filter.activeSlots() + ".";
        context.getSource().sendSuccess(() -> Component.literal(head), false);
        for (String fluid : filter.entries()) {
            String line = "  - " + fluid + " (" + PipeDisplayData.fluidDisplayName(fluid) + ")";
            context.getSource().sendSuccess(() -> Component.literal(line), false);
        }
        return 1;
    }

    private static int setFluidFilterWhitelist(CommandContext<CommandSourceStack> context,
                                               boolean extract, boolean whitelist)
        throws CommandSyntaxException {
        Direction direction = face(context);
        fluidFilter(context, extract).setWhitelist(whitelist);
        context.getSource().sendSuccess(() -> Component.literal(
            "Filtro de fluido de " + sideName(extract) + " (cara " + direction.getName()
                + "): lista " + (whitelist ? "blanca." : "negra.")), false);
        LiquidNetwork.invalidate(context.getSource().getLevel());
        return 1;
    }

    private static int tankFill(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        TestTankBlockEntity tank = tank(context);
        int amount = IntegerArgumentType.getInteger(context, "mb");
        FluidStack parsed = parseFluidArgument(ResourceLocationArgument.getId(context, "fluid").toString(), amount);
        int accepted = tank.addFluid(parsed);
        String fluidId = FluidFilter.fluidId(parsed);
        context.getSource().sendSuccess(() -> Component.literal(
            "Tanque: +" + accepted + " mB de " + fluidId + " (total "
                + tank.countFluid(parsed.getFluid()) + " mB de ese fluido)."), false);
        return accepted;
    }

    private static int tankEmpty(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        TestTankBlockEntity tank = tank(context);
        tank.clearTanks();
        context.getSource().sendSuccess(() -> Component.literal("Tanque de prueba vaciado."), false);
        return 1;
    }

    private static int tankInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        TestTankBlockEntity tank = tank(context);
        context.getSource().sendSuccess(() -> Component.literal(
            "Tanque de prueba en " + tank.getBlockPos().toShortString() + " ("
                + TestTankBlockEntity.TANKS + " tanques x " + TestTankBlockEntity.CAPACITY
                + " mB):"), false);
        for (int i = 0; i < TestTankBlockEntity.TANKS; i++) {
            int index = i + 1;
            String line = "  Tanque " + index + ": " + tank.describeTank(i);
            context.getSource().sendSuccess(() -> Component.literal(line), false);
        }
        return 1;
    }

    private static int tankGet(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        TestTankBlockEntity tank = tank(context);
        FluidStack parsed = parseFluidArgument(ResourceLocationArgument.getId(context, "fluid").toString(), 1);
        int total = tank.countFluid(parsed.getFluid());
        String fluidId = FluidFilter.fluidId(parsed);
        context.getSource().sendSuccess(() -> Component.literal(
            "Tanque: " + total + " mB de " + fluidId + "."), false);
        return total;
    }

    private static AutoCraftingBenchBlockEntity benchAt(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(context.getSource().getLevel().getBlockEntity(pos) instanceof AutoCraftingBenchBlockEntity bench)) {
            throw NOT_BENCH.create();
        }
        return bench;
    }

    private static int benchInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        AutoCraftingBenchBlockEntity bench = benchAt(context);
        String line = String.format(java.util.Locale.ROOT,
            "Banca: estado=%s receta=%s progreso=%d/%d objetivo=%d existencias=%d completo=%s redstone=%s continuo=%s entradas=%d salidas=%d",
            bench.status().id(), bench.recipeId().isEmpty() ? "-" : bench.recipeId(),
            bench.progress(), bench.definition().craftTicks(), bench.target(), bench.stock(),
            bench.stockKnown() ? "si" : "no", bench.redstoneMode().id(),
            bench.continuous() ? "si" : "no", bench.inputSlotCount(), bench.outputSlotCount());
        context.getSource().sendSuccess(() -> Component.literal(line), false);
        return 1;
    }

    private static int benchTarget(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        AutoCraftingBenchBlockEntity bench = benchAt(context);
        int value = IntegerArgumentType.getInteger(context, "value");
        if (!bench.setTarget(value)) {
            throw BAD_BENCH_TARGET.create();
        }
        context.getSource().sendSuccess(() -> Component.literal(
            Component.translatable("linepipes.message.bench_target_set", value).getString()), false);
        return 1;
    }

    private static int benchRedstone(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        AutoCraftingBenchBlockEntity bench = benchAt(context);
        String raw = StringArgumentType.getString(context, "mode");
        BenchRedstoneMode mode;
        if (raw.equalsIgnoreCase("ignore")) {
            mode = BenchRedstoneMode.IGNORE;
        } else if (raw.equalsIgnoreCase("on")) {
            mode = BenchRedstoneMode.REQUIRE_ON;
        } else if (raw.equalsIgnoreCase("off")) {
            mode = BenchRedstoneMode.REQUIRE_OFF;
        } else {
            throw BAD_BENCH_REDSTONE.create();
        }
        bench.setRedstoneMode(mode);
        context.getSource().sendSuccess(() -> Component.literal(
            Component.translatable("linepipes.message.bench_redstone_set", mode.id()).getString()), false);
        return 1;
    }

    private static int benchContinuous(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        AutoCraftingBenchBlockEntity bench = benchAt(context);
        boolean value = BoolArgumentType.getBool(context, "value");
        bench.setContinuous(value);
        context.getSource().sendSuccess(() -> Component.literal(
            Component.translatable("linepipes.message.bench_continuous_set", value ? "on" : "off").getString()), false);
        return 1;
    }

    // --- Compuertas logicas H10-F1/F2 ---------------------------------------

    private static String[] gateConditionNames() {
        GateCondition.Type[] all = GateCondition.Type.values();
        String[] names = new String[all.length];
        for (int i = 0; i < all.length; i++) {
            names[i] = all[i].id();
        }
        return names;
    }

    private record GateTarget(PipeBlockEntity pipe, Direction face) {
    }

    private static GateTarget gateTarget(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)
            || level.getBlockState(pos).getBlock() instanceof LiquidPipeBlock) {
            throw NOT_A_PIPE.create();
        }
        Direction face = face(context);
        return new GateTarget(pipe, face);
    }

    private static GateState installedGate(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateTarget target = gateTarget(context);
        GateState gate = target.pipe().gate(target.face());
        if (gate == null) {
            throw NOT_GATE.create();
        }
        return gate;
    }

    private static int gateInstall(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateTarget target = gateTarget(context);
        GateTier tier = GateTier.byName(StringArgumentType.getString(context, "tier"));
        if (tier == null) {
            throw BAD_GATE_TIER.create();
        }
        if (!target.pipe().installGate(target.face(), tier)) {
            throw GATE_EXISTS.create();
        }
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta " + tier.id() + " instalada en la cara " + target.face().getName() + "."), false);
        return 1;
    }

    private static int gateRemove(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateTarget target = gateTarget(context);
        if (!target.pipe().uninstallGate(target.pipe().getLevel(), target.face(), null)) {
            throw NOT_GATE.create();
        }
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta retirada de la cara " + target.face().getName() + "."), false);
        return 1;
    }

    private static int gateInfo(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateTarget target = gateTarget(context);
        GateState gate = target.pipe().gate(target.face());
        if (gate == null) {
            context.getSource().sendSuccess(() -> Component.literal(
                "Cara " + target.face().getName() + ": sin compuerta en " + target.pipe().getBlockPos().toShortString() + "."), false);
            return 0;
        }
        String line = "Compuerta cara " + target.face().getName() + ": " + gate.describe();
        context.getSource().sendSuccess(() -> Component.literal(line), false);
        StringBuilder filters = new StringBuilder();
        for (int i = 0; i < GateState.FILTER_SLOTS; i++) {
            ItemStack stack = gate.filter().getItem(i);
            if (!stack.isEmpty()) {
                if (filters.length() > 0) {
                    filters.append(", ");
                }
                filters.append(BuiltInRegistries.ITEM.getKey(stack.getItem())).append(" x1");
            }
        }
        String filterLine = "  Filtro fantasma: " + (filters.length() == 0 ? "(vacio)" : filters);
        context.getSource().sendSuccess(() -> Component.literal(filterLine), false);
        return 1;
    }

    private static int gateCondition(CommandContext<CommandSourceStack> context, @Nullable Integer value)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        int index = IntegerArgumentType.getInteger(context, "index");
        GateCondition condition = gate.condition(index);
        if (condition == null) {
            throw BAD_GATE_INDEX.create();
        }
        String rawType = StringArgumentType.getString(context, "type");
        GateCondition.Type type = GateCondition.Type.byName(rawType);
        if (type == null || (type == GateCondition.Type.CABLE_SIGNAL
            && !gate.tier().supportsCables())) {
            throw BAD_GATE_CONDITION.create();
        }
        condition.setType(type, value == null);
        if (value != null) {
            condition.setThreshold(value);
        }
        condition.setEnabled(true);
        GateState gateRef = gate;
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + " condicion " + index + ": "
                + condition.describe()), false);
        return 1;
    }

    private static int gateThreshold(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        int index = IntegerArgumentType.getInteger(context, "index");
        GateCondition condition = gate.condition(index);
        if (condition == null) {
            throw BAD_GATE_INDEX.create();
        }
        condition.setThreshold(IntegerArgumentType.getInteger(context, "value"));
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + " condicion " + index + ": "
                + condition.describe()), false);
        return 1;
    }

    private static int gateToggle(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        int index = IntegerArgumentType.getInteger(context, "index");
        GateCondition condition = gate.condition(index);
        if (condition == null) {
            throw BAD_GATE_INDEX.create();
        }
        condition.setEnabled(!condition.enabled());
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + " condicion " + index + ": " + condition.describe()), false);
        return 1;
    }

    private static int gateNegate(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        int index = IntegerArgumentType.getInteger(context, "index");
        GateCondition condition = gate.condition(index);
        if (condition == null) {
            throw BAD_GATE_INDEX.create();
        }
        boolean value = BoolArgumentType.getBool(context, "value");
        if (value && !gate.tier().supportsNot()) {
            throw BAD_GATE_ARG.create();
        }
        condition.setNegate(value);
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + " condicion " + index + ": " + condition.describe()), false);
        return 1;
    }

    private static int gateLogic(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        String mode = StringArgumentType.getString(context, "mode");
        boolean and = mode.equalsIgnoreCase("and") || mode.equalsIgnoreCase("y");
        if (and && !gate.tier().supportsAndOr()) {
            throw BAD_GATE_ARG.create();
        }
        if (!and && !(mode.equalsIgnoreCase("or") || mode.equalsIgnoreCase("o"))) {
            throw BAD_GATE_ARG.create();
        }
        gate.setUseAnd(and);
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + ": logica " + (gate.useAnd() ? "AND" : "OR") + "."), false);
        return 1;
    }

    private static int gateAction(CommandContext<CommandSourceStack> context, @Nullable String param)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        GateAction.Type type = GateAction.Type.byName(StringArgumentType.getString(context, "type"));
        if (type == null) {
            throw BAD_GATE_ARG.create();
        }
        gate.action().setType(type);
        if (type == GateAction.Type.SET_PORT_MODE) {
            PortMode mode = param == null ? null : PortMode.byName(param);
            if (mode == null) {
                throw BAD_GATE_ARG.create();
            }
            gate.action().setMode(mode.id());
        } else if (type == GateAction.Type.EMIT_REDSTONE && param != null) {
            int power;
            try {
                power = Integer.parseInt(param);
            } catch (NumberFormatException error) {
                throw BAD_GATE_ARG.create();
            }
            gate.action().setPower(power);
        }
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + ": accion " + gate.action().describe() + "."), false);
        return 1;
    }

    private static int gateTimer(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        if (!gate.tier().supportsTimerLatch()) {
            throw BAD_GATE_ARG.create();
        }
        String raw = StringArgumentType.getString(context, "value");
        if (raw.equalsIgnoreCase("off") || raw.equalsIgnoreCase("0")) {
            gate.setTimerEnabled(false);
        } else {
            int ticks;
            try {
                ticks = Integer.parseInt(raw);
            } catch (NumberFormatException error) {
                throw BAD_GATE_ARG.create();
            }
            if (ticks < 1 || ticks > 1_000_000) {
                throw BAD_GATE_ARG.create();
            }
            gate.setTimerTicks(ticks);
            gate.setTimerEnabled(true);
        }
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + ": temporizador "
                + (gate.timerEnabled() ? gate.timerTicks() + " ticks" : "apagado") + "."), false);
        return 1;
    }

    private static int gateLatch(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        if (!gate.tier().supportsTimerLatch()) {
            throw BAD_GATE_ARG.create();
        }
        String raw = StringArgumentType.getString(context, "value");
        if (raw.equalsIgnoreCase("on")) {
            gate.setLatchEnabled(true);
        } else if (raw.equalsIgnoreCase("off")) {
            gate.setLatchEnabled(false);
        } else if (raw.equalsIgnoreCase("reset")) {
            gate.setLatched(false);
            gate.setActive(false);
        } else {
            throw BAD_GATE_ARG.create();
        }
        GateTarget target = gateTarget(context);
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + ": latch "
                + (gate.latchEnabled() ? (gate.latched() ? "activo (memoria on)" : "activo") : "apagado") + "."), false);
        return 1;
    }

    private static int gateFilter(CommandContext<CommandSourceStack> context, @Nullable String raw)
        throws CommandSyntaxException {
        GateState gate = installedGate(context);
        GateTarget target = gateTarget(context);
        if (raw == null) {
            for (int i = 0; i < GateState.FILTER_SLOTS; i++) {
                gate.filter().setItem(i, ItemStack.EMPTY);
            }
        } else {
            String id = raw;
            int slot = 0;
            int hash = raw.indexOf('#');
            if (hash >= 0) {
                id = raw.substring(0, hash);
                try {
                    slot = Integer.parseInt(raw.substring(hash + 1));
                } catch (NumberFormatException error) {
                    throw BAD_GATE_ARG.create();
                }
            }
            ResourceLocation key = ResourceLocation.tryParse(id);
            if (key == null || !BuiltInRegistries.ITEM.containsKey(key)) {
                throw BAD_ITEM_ID.create();
            }
            net.minecraft.world.item.Item item = BuiltInRegistries.ITEM.get(key);
            if (item == net.minecraft.world.item.Items.AIR) {
                throw BAD_ITEM_ID.create();
            }
            ItemStack reference = new ItemStack(item);
            gate.setFilterItem(reference, slot);
        }
        target.pipe().syncGateState();
        GateEngine.evaluateNow(target.pipe(), target.face());
        context.getSource().sendSuccess(() -> Component.literal(
            "Compuerta cara " + target.face().getName() + ": filtro fantasma actualizado."), false);
        return 1;
    }

    // --- Puerto solicitante H10-F5 ------------------------------------------

    private static int requesterSet(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateTarget target = gateTarget(context);
        if (!target.pipe().hasPort(target.face())) {
            throw NO_INSTALLED_PORT.create();
        }
        ResourceLocation key = ResourceLocationArgument.getId(context, "item");
        if (!BuiltInRegistries.ITEM.containsKey(key)) {
            throw BAD_ITEM_ID.create();
        }
        net.minecraft.world.item.Item item = BuiltInRegistries.ITEM.get(key);
        if (item == net.minecraft.world.item.Items.AIR) {
            throw BAD_ITEM_ID.create();
        }
        int count = IntegerArgumentType.getInteger(context, "count");
        if (count < 1 || count > RequesterConfig.MAX_TARGET) {
            throw BAD_REQUESTER_COUNT.create();
        }
        RequesterConfig config = target.pipe().requester(target.face());
        config.configure(key.toString(), count);
        target.pipe().setChanged();
        target.pipe().syncGateState();
        context.getSource().sendSuccess(() -> Component.literal(
            "Puerto solicitante cara " + target.face().getName() + ": mantener " + count
                + " de " + key + "."), false);
        return 1;
    }

    private static int requesterOff(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateTarget target = gateTarget(context);
        target.pipe().requester(target.face()).disable();
        target.pipe().setChanged();
        target.pipe().syncGateState();
        context.getSource().sendSuccess(() -> Component.literal(
            "Puerto solicitante cara " + target.face().getName() + ": desactivado."), false);
        return 1;
    }

    private static int requesterInfo(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        GateTarget target = gateTarget(context);
        RequesterConfig config = target.pipe().requester(target.face());
        String line = "Solicitante cara " + target.face().getName() + ": " + config.describe();
        context.getSource().sendSuccess(() -> Component.literal(line), false);
        return 1;
    }

    // --- Terminal de red H10-F6 ---------------------------------------------

    private static int terminalInfo(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockState(pos).getBlock() instanceof NetworkTerminalBlock)) {
            throw NOT_TERMINAL.create();
        }
        java.util.List<TerminalScanner.Entry> entries = TerminalScanner.scan(level, pos);
        int total = 0;
        for (TerminalScanner.Entry entry : entries) {
            total += entry.count();
        }
        final int totalRef = total;
        context.getSource().sendSuccess(() -> Component.literal(
            "Terminal " + pos.toShortString() + ": " + entries.size() + " tipos, " + totalRef + " items."), false);
        for (TerminalScanner.Entry entry : entries) {
            String id = BuiltInRegistries.ITEM.getKey(entry.stack().getItem()).toString();
            String name = entry.stack().getHoverName().getString();
            context.getSource().sendSuccess(() -> Component.literal(
                "  - " + id + " x" + entry.count() + " (" + name + ")"), false);
        }
        return entries.size();
    }

    // --- Controlador de recetas H10-F7 --------------------------------------

    private static RecipeControllerBlockEntity controllerAt(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockEntity(pos) instanceof RecipeControllerBlockEntity controller)) {
            throw NOT_CONTROLLER.create();
        }
        return controller;
    }

    private static int controllerInfo(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        RecipeControllerBlockEntity controller = controllerAt(context);
        String line = "Controlador " + controller.getBlockPos().toShortString() + ": "
            + controller.describe();
        context.getSource().sendSuccess(() -> Component.literal(line), false);
        for (ControllerSlot slot : controller.slots()) {
            ItemStack stack = controller.displayStack(slot);
            String item = stack.isEmpty() ? "-"
                : BuiltInRegistries.ITEM.getKey(stack.getItem()) + " x" + stack.getCount();
            String slotLine = "  " + slot.describe() + " item=" + item
                + " label=" + slot.key();
            context.getSource().sendSuccess(() -> Component.literal(slotLine), false);
        }
        return 1;
    }

    private static int controllerRefresh(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        RecipeControllerBlockEntity controller = controllerAt(context);
        controller.refreshDetection();
        context.getSource().sendSuccess(() -> Component.literal(
            "Controlador " + controller.getBlockPos().toShortString() + ": " + controller.describe()), false);
        return 1;
    }

    private static int controllerSetType(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        RecipeControllerBlockEntity controller = controllerAt(context);
        ResourceLocation type = ResourceLocationArgument.getId(context, "type");
        if (type == null || type.getPath().isEmpty()) {
            throw BAD_RECIPE_TYPE.create();
        }
        controller.setManualRecipeType(type.toString());
        controller.refreshDetection();
        context.getSource().sendSuccess(() -> Component.literal(
            "Controlador " + controller.getBlockPos().toShortString() + ": tipo manual "
                + type + " -> " + controller.describe()), false);
        return 1;
    }

    private static int controllerClearType(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        RecipeControllerBlockEntity controller = controllerAt(context);
        controller.setManualRecipeType("");
        controller.refreshDetection();
        context.getSource().sendSuccess(() -> Component.literal(
            "Controlador " + controller.getBlockPos().toShortString() + ": " + controller.describe()), false);
        return 1;
    }

    // --- Autocrafter H10-F8 -------------------------------------------------

    private static AutoCrafterPipeBlockEntity autocrafterAt(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(context.getSource().getLevel().getBlockEntity(pos) instanceof AutoCrafterPipeBlockEntity be)) {
            throw NOT_AUTOCRAFTER.create();
        }
        return be;
    }

    private static int autocrafterInfo(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        RecipeControllerBlockEntity controller = be.controller();
        String line = "Autocrafter " + be.getBlockPos().toShortString()
            + ": tier=" + be.tier().id()
            + " facing=" + be.facing().getName()
            + " throughput=" + be.tier().throughputPerCycle()
            + " recipes=" + be.configuredRecipeCount() + "/" + be.recipeLimit()
            + " controller=" + (controller == null ? "none" : controller.mode().id()
                + ":" + controller.recipeTypeId())
            + " status=" + be.statusId()
            + (be.statusDetail().isEmpty() ? "" : ":" + be.statusDetail())
            + " progress=" + be.progressA() + "/" + be.progressB()
            + " waiting=" + be.waitingCount()
            + " input=" + be.inputItemCount() + " output=" + be.outputItemCount()
            + " awake=" + (be.isAwake() ? "yes" : "no")
            + " ticks=" + be.ticksActive() + " scans=" + be.inventoryScans()
            + " wakes=" + be.wakeCount() + " sleeps=" + be.sleepCount()
            + " why=" + be.lastWakeReason();
        context.getSource().sendSuccess(() -> Component.literal(line), false);
        StringBuilder sides = new StringBuilder("  lados:");
        for (Direction dir : Direction.values()) {
            sides.append(' ').append(dir.getName()).append('=').append(be.sideRole(dir).id());
        }
        sides.append(" front=").append(be.facing().getName());
        context.getSource().sendSuccess(() -> Component.literal(sides.toString()), false);
        for (int i = 0; i < be.recipeLimit(); i++) {
            AutoCrafterRecipe recipe = be.recipe(i);
            if (recipe != null) {
                final int index = i;
                String rline = "  receta[" + index + "] " + recipe.describe();
                context.getSource().sendSuccess(() -> Component.literal(rline), false);
            }
        }
        StringBuilder in = new StringBuilder("  entrada:");
        StringBuilder out = new StringBuilder("  salida:");
        for (int i = 0; i < AutoCrafterPipeBlockEntity.BUFFER_SLOTS; i++) {
            ItemStack stack = be.inputAt(i);
            if (!stack.isEmpty()) {
                in.append(' ').append(BuiltInRegistries.ITEM.getKey(stack.getItem())).append(" x").append(stack.getCount());
            }
            ItemStack ostack = be.outputAt(i);
            if (!ostack.isEmpty()) {
                out.append(' ').append(BuiltInRegistries.ITEM.getKey(ostack.getItem())).append(" x").append(ostack.getCount());
            }
        }
        context.getSource().sendSuccess(() -> Component.literal(in.toString()), false);
        context.getSource().sendSuccess(() -> Component.literal(out.toString()), false);
        CraftBatch batch = be.activeBatch();
        if (batch != null) {
            String bline = "  lote: id=" + batch.id + " receta=" + batch.recipeIndex
                + " fase=" + batch.phase.id + " hechos=" + batch.doneCrafts + "/" + batch.totalCrafts
                + " producido=" + batch.producedResultCount + "/" + batch.totalResultCount
                + " extraido=" + batch.totalExtractedUnits() + "/" + batch.totalNeededUnits()
                + " destBuffer=" + batch.destBuffer
                + " dest=" + batch.destDim + "@" + batch.destPipePos + ":" + batch.destFace
                + " slots=" + batch.reservedSlots;
            context.getSource().sendSuccess(() -> Component.literal(bline), false);
            for (CraftBatch.Demand demand : batch.demands) {
                String dline = "    demanda " + AutoCrafterResolver.itemName(demand.key)
                    + " fuel=" + demand.fuel + " neces=" + demand.needed + " extraido=" + demand.extracted
                    + " insertado=" + demand.inserted + " reservas=" + demand.reservations.size();
                context.getSource().sendSuccess(() -> Component.literal(dline), false);
            }
        }
        return 1;
    }

    private static int autocrafterSide(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        Direction dir = face(context);
        AutoCrafterPipeBlockEntity.SideRole role = AutoCrafterPipeBlockEntity.SideRole.byName(
            StringArgumentType.getString(context, "role"));
        if (role == null || !be.isLateral(dir) || !be.setSideRole(dir, role)) {
            throw BAD_AUTOCRAFTER_ARG.create();
        }
        ServerLevel level = context.getSource().getLevel();
        be.wake(level, "side");
        context.getSource().sendSuccess(() -> Component.literal(
            "Autocrafter " + be.getBlockPos().toShortString() + ": lado " + dir.getName()
                + " = " + role.id() + "."), false);
        return 1;
    }

    private static AutoCrafterRecipe autocrafterRecipe(CommandContext<CommandSourceStack> context, boolean create)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        int index = IntegerArgumentType.getInteger(context, "index");
        if (index < 0 || index >= be.recipeLimit()) {
            throw BAD_AUTOCRAFTER_INDEX.create();
        }
        AutoCrafterRecipe recipe = be.recipe(index);
        if (recipe == null && create) {
            recipe = new AutoCrafterRecipe();
            recipe.priority = index;
            be.setRecipe(index, recipe);
        }
        if (recipe == null && !create) {
            throw BAD_AUTOCRAFTER_ARG.create();
        }
        return recipe;
    }

    private static int autocrafterRecipeSync(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        RecipeControllerBlockEntity controller = be.controller();
        ServerLevel server = context.getSource().getLevel();
        if (controller == null) {
            throw BAD_AUTOCRAFTER_ARG.create();
        }
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        if (!AutoCrafterResolver.syncBench(controller, recipe)) {
            throw BAD_AUTOCRAFTER_ARG.create();
        }
        be.setRecipe(IntegerArgumentType.getInteger(context, "index"), recipe);
        be.wake(server, "recipe");
        context.getSource().sendSuccess(() -> Component.literal(
            "Autocrafter " + be.getBlockPos().toShortString() + ": receta sincronizada con la banca ("
                + recipe.describe() + ")."), false);
        return 1;
    }

    private static int autocrafterRecipeClear(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        int index = IntegerArgumentType.getInteger(context, "index");
        if (index < 0 || index >= be.recipeLimit()) {
            throw BAD_AUTOCRAFTER_INDEX.create();
        }
        be.setRecipe(index, null);
        context.getSource().sendSuccess(() -> Component.literal(
            "Autocrafter " + be.getBlockPos().toShortString() + ": receta[" + index + "] borrada."), false);
        return 1;
    }

    private static int autocrafterRecipePriority(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        recipe.priority = IntegerArgumentType.getInteger(context, "value");
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.setChanged();
        be.sync();
        context.getSource().sendSuccess(() -> Component.literal(
            "Receta prioridad=" + recipe.priority + "."), false);
        return 1;
    }

    private static int autocrafterRecipeEnable(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        recipe.enabled = BoolArgumentType.getBool(context, "value");
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.setChanged();
        be.sync();
        context.getSource().sendSuccess(() -> Component.literal(
            "Receta enabled=" + recipe.enabled + "."), false);
        return 1;
    }

    private static int autocrafterRecipeResult(CommandContext<CommandSourceStack> context, int count)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        RecipeControllerBlockEntity controller = be.controller();
        ServerLevel server = context.getSource().getLevel();
        if (controller == null) {
            throw BAD_AUTOCRAFTER_ARG.create();
        }
        ResourceLocation id = ResourceLocationArgument.getId(context, "item");
        if (!BuiltInRegistries.ITEM.containsKey(id)) {
            throw BAD_ITEM_ID.create();
        }
        ItemStack requested = new ItemStack(BuiltInRegistries.ITEM.get(id), Math.max(1, count));
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        if (!AutoCrafterResolver.resolveResult(server, controller, recipe, requested, count)) {
            throw BAD_AUTOCRAFTER_ARG.create();
        }
        be.setRecipe(IntegerArgumentType.getInteger(context, "index"), recipe);
        be.wake(server, "recipe");
        context.getSource().sendSuccess(() -> Component.literal(
            "Autocrafter " + be.getBlockPos().toShortString() + ": receta resuelta ("
                + recipe.describe() + ")."), false);
        return 1;
    }

    private static int autocrafterRecipeIngredient(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        ResourceLocation id = ResourceLocationArgument.getId(context, "item");
        if (!BuiltInRegistries.ITEM.containsKey(id)) {
            throw BAD_ITEM_ID.create();
        }
        int count = IntegerArgumentType.getInteger(context, "count");
        recipe.addIngredient(new ItemStack(BuiltInRegistries.ITEM.get(id)), count);
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.setChanged();
        be.sync();
        context.getSource().sendSuccess(() -> Component.literal(
            "Receta ingrediente + " + count + "x" + id + "."), false);
        return 1;
    }

    private static int autocrafterRecipeIngredientClear(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        recipe.ingredients.clear();
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.setChanged();
        be.sync();
        context.getSource().sendSuccess(() -> Component.literal("Receta ingredientes borrados."), false);
        return 1;
    }

    private static int autocrafterRecipeFuel(CommandContext<CommandSourceStack> context, String raw)
        throws CommandSyntaxException {
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        if (raw == null || raw.isEmpty()) {
            recipe.fuel = ItemStack.EMPTY;
        } else {
            ResourceLocation id = ResourceLocation.tryParse(raw);
            if (id == null || !BuiltInRegistries.ITEM.containsKey(id)) {
                throw BAD_ITEM_ID.create();
            }
            recipe.fuel = new ItemStack(BuiltInRegistries.ITEM.get(id));
        }
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.setChanged();
        be.sync();
        context.getSource().sendSuccess(() -> Component.literal(
            "Receta combustible=" + (recipe.fuel.isEmpty() ? "-" : AutoCrafterResolver.itemName(recipe.fuel))
                + "."), false);
        return 1;
    }

    private static int autocrafterRecipeTarget(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        int count = IntegerArgumentType.getInteger(context, "count");
        recipe.targetCount = count;
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.setChanged();
        be.sync();
        be.wake(context.getSource().getLevel(), "target");
        context.getSource().sendSuccess(() -> Component.literal(
            "Receta meta de stock=" + count + "."), false);
        return 1;
    }

    private static int autocrafterRecipeDest(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        ServerLevel level = context.getSource().getLevel();
        BlockPos destPos = BlockPosArgument.getLoadedBlockPos(context, "pipePos");
        Direction dir = face(context);
        if (!(level.getBlockEntity(destPos) instanceof PipeBlockEntity destPipe)
            || !destPipe.hasPort(dir)) {
            throw BAD_AUTOCRAFTER_ARG.create();
        }
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        recipe.destDimension = level.dimension().location().toString();
        recipe.destPipePos = destPos.asLong();
        recipe.destFace = dir.ordinal();
        be.setChanged();
        be.sync();
        be.wake(level, "dest");
        context.getSource().sendSuccess(() -> Component.literal(
            "Receta destino puerto " + destPos.toShortString() + " cara " + dir.getName() + "."), false);
        return 1;
    }

    private static int autocrafterRecipeDestBuffer(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterRecipe recipe = autocrafterRecipe(context, true);
        recipe.destDimension = "";
        recipe.destPipePos = Long.MIN_VALUE;
        recipe.destFace = -1;
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.setChanged();
        be.sync();
        be.wake(context.getSource().getLevel(), "dest");
        context.getSource().sendSuccess(() -> Component.literal(
            "Receta destino: bufer propio del autocrafter."), false);
        return 1;
    }

    private static int autocrafterWake(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.wake(context.getSource().getLevel(), "command");
        context.getSource().sendSuccess(() -> Component.literal(
            "Autocrafter " + be.getBlockPos().toShortString() + ": despertado."), false);
        return 1;
    }

    private static int autocrafterResetStats(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        AutoCrafterPipeBlockEntity be = autocrafterAt(context);
        be.resetDiagnostics();
        context.getSource().sendSuccess(() -> Component.literal(
            "Autocrafter " + be.getBlockPos().toShortString() + ": contadores reiniciados."), false);
        return 1;
    }

}
