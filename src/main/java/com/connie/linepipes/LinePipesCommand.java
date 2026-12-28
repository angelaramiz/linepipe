package com.connie.linepipes;

import java.util.Optional;
import javax.annotation.Nullable;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.BoolArgumentType;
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
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.item.crafting.RecipeManager;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.Level;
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

    private LinePipesCommand() {
    }

    public static void register(CommandDispatcher<CommandSourceStack> dispatcher,
                                CommandBuildContext buildContext) {
        LiteralArgumentBuilder<CommandSourceStack> root = Commands.literal("linepipes")
            .requires(source -> source.hasPermission(2));

        root.then(Commands.literal("info")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::info)));

        root.then(Commands.literal("run")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::run)));

        root.then(Commands.literal("jade")
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .executes(LinePipesCommand::jadeInfo)));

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
                    .executes(LinePipesCommand::wirelessInfo))));

        root.then(Commands.literal("recipes").executes(LinePipesCommand::recipes));

        root.then(Commands.literal("capacity")
            .then(Commands.argument("tier", StringArgumentType.word())
                .suggests((context, builder) -> SharedSuggestionProvider.suggest(
                    new String[]{"copper", "iron", "gold", "netherite"}, builder))
                .then(Commands.argument("thickness", IntegerArgumentType.integer(1, 8))
                    .executes(LinePipesCommand::capacity))));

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
            .then(Commands.argument("pos", BlockPosArgument.blockPos())
                .then(Commands.argument("face", StringArgumentType.word())
                    .suggests(LinePipesCommand::suggestFaces)
                    .then(Commands.argument("value", IntegerArgumentType.integer(0, 99))
                        .executes(LinePipesCommand::setPriority)))));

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
                        .then(Commands.argument("pattern", StringArgumentType.string())
                            .executes(context -> addRule(context, false))
                            .then(Commands.argument("deny", BoolArgumentType.bool())
                                .executes(context -> addRule(context,
                                    BoolArgumentType.getBool(context, "deny")))))))));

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

    private static Direction face(CommandContext<CommandSourceStack> context)
        throws CommandSyntaxException {
        Direction direction = Direction.byName(StringArgumentType.getString(context, "face"));
        if (direction == null) {
            throw NO_FACE.create();
        }
        return direction;
    }

    private static int info(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        for (String line : LineNetwork.describe(level, pos)) {
            context.getSource().sendSuccess(() -> Component.literal(line), false);
        }
        return 1;
    }

    private static int run(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        int moved = LineNetwork.force(level, pos);
        context.getSource().sendSuccess(
            () -> Component.literal("Ciclo de despacho: " + moved + " items movidos."), false);
        return moved;
    }

    /** Diagnostico del contrato de datos de Jade, con o sin Jade instalado. */
    private static int jadeInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            throw NOT_A_PIPE.create();
        }
        boolean loaded = ModList.get().isLoaded("jade");
        String summary = PipeDisplayData.summary(pipe, level.getBlockState(pos), loaded);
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
                case DIFFERENT_METAL -> "ambos extremos deben ser del mismo metal";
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

    private static int wirelessInfo(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        ServerLevel level = context.getSource().getLevel();
        BlockPos pos = BlockPosArgument.getLoadedBlockPos(context, "pos");
        if (!(level.getBlockState(pos).getBlock() instanceof WirelessPipeBlock wireless)) {
            throw NOT_WIRELESS.create();
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            throw NOT_WIRELESS.create();
        }
        WirelessLinks.LinkStatus status = WirelessLinks.status(level, pos, pipe);
        WirelessRange effective = WirelessLinks.effectiveRange(wireless, pipe);
        GlobalPos peer = pipe.hasWirelessPeer() ? pipe.wirelessPeer() : null;
        String peerText = peer == null ? "sin pareja" : WirelessLinks.formatPos(peer);
        String[] lines = {
            "Tuberia inalambrica: metal " + wireless.tier().id() + ", alcance " + wireless.range().id()
                + " (" + wireless.range().rangeTextEs() + ")",
            "Alcance efectivo: " + effective.id() + " (" + effective.rangeTextEs() + ")",
            "Enlace: " + peerText,
            "Estado del enlace: " + status.id(),
        };
        for (String line : lines) {
            context.getSource().sendSuccess(() -> Component.literal(line), false);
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
        PipeBlockEntity be = pipe(context);
        BlockPos pos = be.getBlockPos();
        // pull/push turn the arm arrow too: the arrow is the face mode now.
        if (mode == PortMode.PULL) {
            PipeBlock.setArrow(level, pos, direction, FlowArrow.IN);
        } else if (mode == PortMode.PUSH) {
            PipeBlock.setArrow(level, pos, direction, FlowArrow.OUT);
        }
        be.setMode(direction, mode);
        String detail = mode == PortMode.AUTO
            ? mode.id() + (be.extracting(direction) ? " (extraccion)" : " (insercion)")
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
        if (!(state.getBlock() instanceof PipeBlock)) {
            throw NOT_A_PIPE.create();
        }
        Direction direction = face(context);
        String raw = StringArgumentType.getString(context, "direction");
        EnumProperty<FlowArrow> property = PipeBlock.ARROWS.get(direction);
        FlowArrow next;
        if (raw.equalsIgnoreCase("toggle") || raw.equalsIgnoreCase("girar")
            || raw.equalsIgnoreCase("invertir")) {
            next = state.getValue(property).next();
        } else {
            next = FlowArrow.byName(raw);
            if (next == null) {
                throw BAD_ARROW.create();
            }
        }
        PipeBlock.setArrow(level, pos, direction, next);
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
        PipeBlockEntity be = pipe(context);
        Direction direction = face(context);
        BlockPos pos = be.getBlockPos();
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
        PipeBlockEntity be = pipe(context);
        Direction direction = face(context);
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

    private static int setPriority(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        int value = IntegerArgumentType.getInteger(context, "value");
        be.setPriority(direction, value);
        context.getSource().sendSuccess(() -> Component.literal(
            "Prioridad de " + direction.getName() + " = " + value + "."), false);
        return 1;
    }

    private static int setOrder(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        int value = IntegerArgumentType.getInteger(context, "value");
        be.setOrder(direction, value);
        context.getSource().sendSuccess(() -> Component.literal(
            "Orden de " + direction.getName() + " = " + value + "."), false);
        return 1;
    }

    private static int clearRules(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        be.clearRules(direction);
        context.getSource().sendSuccess(
            () -> Component.literal("Reglas de " + direction.getName() + " borradas."), false);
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

    private static int addRule(CommandContext<CommandSourceStack> context, boolean deny)
        throws CommandSyntaxException {
        Direction direction = face(context);
        PipeBlockEntity be = pipe(context);
        PortRule rule = PortRule.parse(StringArgumentType.getString(context, "pattern"), deny);
        be.addRule(direction, rule);
        context.getSource().sendSuccess(
            () -> Component.literal("Regla " + rule.describe() + " en " + direction.getName() + "."), false);
        return 1;
    }
}
