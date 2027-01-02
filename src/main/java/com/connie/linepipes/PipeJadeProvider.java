package com.connie.linepipes;

import net.minecraft.ChatFormatting;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.BlockHitResult;
import snownee.jade.api.ui.IElement;
import snownee.jade.api.ui.IElementHelper;
import snownee.jade.api.Identifiers;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.material.Fluid;
import net.minecraftforge.fluids.FluidStack;
import snownee.jade.api.BlockAccessor;
import snownee.jade.api.IBlockComponentProvider;
import snownee.jade.api.IServerDataProvider;
import snownee.jade.api.ITooltip;
import snownee.jade.api.config.IPluginConfig;

/**
 * Proveedor opcional de Jade para LinePipes (H4-F2).
 *
 * <p>Esta clase solo se carga cuando Jade escanea y registra su plugin
 * ({@link JadePlugin}); si Jade no está instalado ninguna clase de LinePipes
 * la referencia y el mod funciona igual. En el servidor envía metal, grosor,
 * capacidad, estado (oxidación/encerado) y buffer interno; en el cliente los
 * muestra como líneas del HUD al mirar una tubería.
 */
public enum PipeJadeProvider implements IBlockComponentProvider, IServerDataProvider<BlockAccessor> {
    INSTANCE;

    public static final ResourceLocation UID = new ResourceLocation(LinePipes.MOD_ID, "pipe");

    @Override
    public ResourceLocation getUid() {
        return UID;
    }

    @Override
    public void appendServerData(CompoundTag data, BlockAccessor accessor) {
        BlockHitResult hit = accessor.getHitResult();
        PipeHitTest.Hit pointed = hit == null ? null
            : PipeHitTest.test(accessor.getBlockState(), accessor.getLevel(),
                accessor.getPosition(), hit);
        if (accessor.getBlockEntity() instanceof AutoCrafterPipeBlockEntity autoCrafter) {
            data.merge(PipeDisplayData.buildAutoCrafter(autoCrafter));
            return;
        }
        if (accessor.getBlockEntity() instanceof LooseAttachmentBlockEntity loose) {
            if (hit != null) {
                PipeHitTest.Hit point = loose.hitAt(hit.getLocation(), hit.getDirection());
                if (point.isPort() && point.direction() != null) {
                    CompoundTag port = PipeDisplayData.buildLoosePort(loose, point.direction());
                    if (port.getBoolean(PipeDisplayData.PORT_POINTED)) {
                        data.merge(port);
                        return;
                    }
                } else if (point.isCoupling() && point.direction() != null) {
                    CompoundTag coupling = PipeDisplayData.buildLooseCoupling(loose, point.direction());
                    if (coupling.contains(PipeDisplayData.COUPLINGS)) {
                        data.merge(coupling);
                        return;
                    }
                }
            }
            return;
        }
        if (accessor.getBlockState().getBlock() instanceof LiquidPipeBlock
            && accessor.getBlockEntity() instanceof LiquidPipeBlockEntity liquid) {
            if (pointed != null && pointed.isPort()) {
                CompoundTag port = PipeDisplayData.buildPort(liquid, accessor.getBlockState(),
                    pointed.direction());
                if (port.getBoolean(PipeDisplayData.PORT_POINTED)) {
                    data.merge(port);
                    return;
                }
            }
            data.merge(PipeDisplayData.build(liquid, accessor.getBlockState()));
            return;
        }
        if (!(accessor.getBlockState().getBlock() instanceof PipeBlock)
            || !(accessor.getBlockEntity() instanceof PipeBlockEntity pipe)) {
            return;
        }
        Direction pointedFace = pointed != null && pointed.direction() != null
            ? pointed.direction() : (hit != null ? hit.getDirection() : null);
        if (pointed != null && pointed.isPort()) {
            CompoundTag port = PipeDisplayData.buildPort(pipe, accessor.getBlockState(),
                pointed.direction());
            if (port.getBoolean(PipeDisplayData.PORT_POINTED)) {
                data.merge(port);
                if (pointedFace != null && pipe.hasGate(pointedFace)) {
                    data.merge(PipeDisplayData.buildGate(pipe, accessor.getBlockState(), pointedFace));
                }
                return;
            }
        }
        if (pointedFace != null && pipe.hasGate(pointedFace)) {
            data.merge(PipeDisplayData.buildGate(pipe, accessor.getBlockState(), pointedFace));
        }
        data.merge(PipeDisplayData.build(pipe, accessor.getBlockState()));
    }

    private static Component mixedNetworkLine(CompoundTag data, boolean liquid) {
        PipeTier bottleneck = PipeTier.byName(data.getString(PipeDisplayData.EFFECTIVE_TIER));
        PipeThickness thickness = PipeThickness.byId(data.getString(PipeDisplayData.EFFECTIVE_THICKNESS));
        Component tierName = bottleneck == null
            ? Component.literal(data.getString(PipeDisplayData.EFFECTIVE_TIER))
            : bottleneck.label();
        String thickId = thickness == null ? data.getString(PipeDisplayData.EFFECTIVE_THICKNESS)
            : thickness.id();
        if (liquid) {
            return Component.translatable("linepipes.jade.mixed_liquid_network",
                tierName, thickId, data.getInt(PipeDisplayData.EFFECTIVE_PER_CYCLE),
                PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.EFFECTIVE_PER_SECOND)))
                .withStyle(ChatFormatting.YELLOW);
        }
        return Component.translatable("linepipes.jade.mixed_network",
            tierName, thickId, data.getInt(PipeDisplayData.EFFECTIVE_PER_CYCLE),
            PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.EFFECTIVE_PER_SECOND)))
            .withStyle(ChatFormatting.YELLOW);
    }

    @Override
    public IElement getIcon(BlockAccessor accessor, IPluginConfig config, IElement currentIcon) {
        CompoundTag data = accessor.getServerData();
        if (data.getBoolean(PipeDisplayData.PORT_POINTED)) {
            PipeTier tier = PipeTier.byName(data.getString(PipeDisplayData.PORT_TIER));
            if (tier != null) {
                return IElementHelper.get().item(new ItemStack(LinePipes.portItemFor(tier)));
            }
        }
        if (data.getBoolean(PipeDisplayData.GATE_PRESENT)) {
            GateTier gateTier = GateTier.byName(data.getString(PipeDisplayData.GATE_TIER));
            if (gateTier != null) {
                return IElementHelper.get().item(new ItemStack(LinePipes.gateItemFor(gateTier)));
            }
        }
        if (data.getBoolean(PipeDisplayData.AUTOCRAFTER_PRESENT)) {
            AutoCrafterTier tier = AutoCrafterTier.byName(data.getString(PipeDisplayData.AUTOCRAFTER_TIER));
            if (tier != null) {
                return IElementHelper.get().item(new ItemStack(LinePipes.autoCrafterItemFor(tier)));
            }
        }
        if (data.contains(PipeDisplayData.LOOSE_COUPLING_TIER)) {
            int tier = data.getInt(PipeDisplayData.LOOSE_COUPLING_TIER);
            return IElementHelper.get().item(new ItemStack(data.getBoolean(PipeDisplayData.LOOSE_COUPLING_LIQUID)
                ? LinePipes.liquidCouplingFor(tier) : LinePipes.itemCouplingFor(tier)));
        }
        return currentIcon;
    }

    private static void addTransitLines(ITooltip tooltip, CompoundTag data) {
        int held = data.getInt(PipeDisplayData.TRANSIT_HELD);
        if (held > 0) {
            int count = data.getInt(PipeDisplayData.TRANSIT_HELD_ITEM_COUNT);
            if (count <= 0) {
                count = held;
            }
            String itemId = data.getString(PipeDisplayData.TRANSIT_HELD_ITEM);
            Component itemName = Component.empty();
            ResourceLocation key = ResourceLocation.tryParse(itemId);
            if (key != null) {
                itemName = new ItemStack(BuiltInRegistries.ITEM.get(key)).getHoverName();
            }
            tooltip.add(Component.translatable("linepipes.jade.held", count, itemName)
                .withStyle(ChatFormatting.GOLD));
        }
        int blocked = data.getInt(PipeDisplayData.TRANSIT_BLOCKED);
        if (blocked > 0) {
            tooltip.add(Component.translatable("linepipes.jade.blocked", blocked)
                .withStyle(ChatFormatting.RED));
        }
    }

    @Override
    public void appendTooltip(ITooltip tooltip, BlockAccessor accessor, IPluginConfig config) {
        CompoundTag data = accessor.getServerData();
        if (data.getBoolean(PipeDisplayData.AUTOCRAFTER_PRESENT)) {
            java.util.List<Component> lines = PipeDisplayData.autoCrafterTooltip(data);
            if (!lines.isEmpty()) {
                tooltip.remove(Identifiers.CORE_OBJECT_NAME);
                tooltip.add(0, lines.get(0), Identifiers.CORE_OBJECT_NAME);
                for (int i = 1; i < lines.size(); i++) {
                    tooltip.add(lines.get(i));
                }
            }
            return;
        }
        if (data.getBoolean(PipeDisplayData.PORT_POINTED)) {
            java.util.List<Component> lines = PipeDisplayData.portTooltip(data);
            if (!lines.isEmpty()) {
                // Jade ya inserto el nombre de la tuberia como titulo con la
                // etiqueta CORE_OBJECT_NAME; se reemplaza por el del puerto y
                // el resto de lineas (incluido el pie gris normal) va debajo.
                tooltip.remove(Identifiers.CORE_OBJECT_NAME);
                tooltip.add(0, lines.get(0), Identifiers.CORE_OBJECT_NAME);
                for (int i = 1; i < lines.size(); i++) {
                    tooltip.add(lines.get(i));
                }
            }
            if (data.getBoolean(PipeDisplayData.GATE_PRESENT)) {
                java.util.List<Component> gateLines = PipeDisplayData.gateTooltip(data);
                for (int i = 1; i < gateLines.size(); i++) {
                    tooltip.add(gateLines.get(i));
                }
            }
            return;
        }
        if (data.getBoolean(PipeDisplayData.GATE_PRESENT)) {
            java.util.List<Component> gateLines = PipeDisplayData.gateTooltip(data);
            if (!gateLines.isEmpty()) {
                tooltip.remove(Identifiers.CORE_OBJECT_NAME);
                tooltip.add(0, gateLines.get(0), Identifiers.CORE_OBJECT_NAME);
                for (int i = 1; i < gateLines.size(); i++) {
                    tooltip.add(gateLines.get(i));
                }
            }
            return;
        }
        if (data.getBoolean(PipeDisplayData.LOOSE_COUPLING)) {
            for (Component line : PipeDisplayData.couplingLines(data)) {
                tooltip.add(line);
            }
            return;
        }
        if (!data.contains(PipeDisplayData.TIER) || !data.contains(PipeDisplayData.THICKNESS)) {
            return;
        }
        PipeTier tier = PipeTier.byName(data.getString(PipeDisplayData.TIER));
        PipeThickness thickness = PipeThickness.byId(data.getString(PipeDisplayData.THICKNESS));
        if (tier == null || thickness == null) {
            return;
        }
        if (data.getBoolean(PipeDisplayData.LIQUID)) {
            tooltip.add(Component.translatable("linepipes.jade.liquid_pipe",
                tier.label(), thickness.tierNumber(),
                Component.translatable(thickness.translationKey()), thickness.id())
                .withStyle(ChatFormatting.GOLD));
            tooltip.add(Component.translatable("linepipes.jade.liquid_capacity",
                data.getInt(PipeDisplayData.FLUID_PER_CYCLE),
                PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.FLUID_PER_SECOND)),
                data.getInt(PipeDisplayData.CHANNEL_CAPACITY)).withStyle(ChatFormatting.GRAY));
            if (tier == PipeTier.GOLD && data.contains(PipeDisplayData.GOLD_WEAR)) {
                tooltip.add(Component.translatable("linepipes.jade.state_gold_wear",
                    Component.translatable("linepipes.gold_wear." + data.getString(PipeDisplayData.GOLD_WEAR)),
                    PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.GOLD_WEAR_PROGRESS)))
                    .withStyle(ChatFormatting.GRAY));
            }
            if (data.getBoolean(PipeDisplayData.MIXED_NETWORK)) {
                tooltip.add(mixedNetworkLine(data, true));
            }
            int capacity = data.getInt(PipeDisplayData.CHANNEL_CAPACITY);
            int channelCount = data.getInt(PipeDisplayData.CHANNEL_COUNT);
            ListTag channels = data.getList(PipeDisplayData.CHANNELS, Tag.TAG_COMPOUND);
            // En 8x (6) y 16x (9) solo se listan los canales ocupados y se
            // resume el resto en una linea compacta para no desbordar el HUD.
            boolean compact = channelCount > 4;
            java.util.List<String> emptyIndices = new java.util.ArrayList<>();
            for (int i = 0; i < channels.size(); i++) {
                CompoundTag entry = channels.getCompound(i);
                int index = entry.getInt("Index") + 1;
                String fluidId = entry.getString("Fluid");
                int amount = entry.getInt("Amount");
                if (fluidId.isEmpty() || amount <= 0) {
                    if (compact) {
                        emptyIndices.add(Integer.toString(index));
                    } else {
                        tooltip.add(Component.translatable("linepipes.jade.liquid_channel_empty",
                            index, capacity).withStyle(ChatFormatting.DARK_AQUA));
                    }
                    continue;
                }
                ResourceLocation key = ResourceLocation.tryParse(fluidId);
                Fluid fluid = key == null ? null : BuiltInRegistries.FLUID.get(key);
                Component fluidName = fluid == null
                    ? Component.literal(fluidId)
                    : new FluidStack(fluid, 1).getDisplayName();
                tooltip.add(Component.translatable("linepipes.jade.liquid_channel",
                    index, fluidName, amount, capacity).withStyle(ChatFormatting.AQUA));
            }
            if (compact && !emptyIndices.isEmpty()) {
                tooltip.add(Component.translatable("linepipes.jade.liquid_empty_summary",
                    String.join(", ", emptyIndices), capacity)
                    .withStyle(ChatFormatting.DARK_AQUA));
            }
            tooltip.add(Component.translatable("linepipes.jade.liquid_status",
                    data.getInt(PipeDisplayData.USED_CHANNELS),
                    data.getInt(PipeDisplayData.CHANNEL_COUNT),
                    data.getInt(PipeDisplayData.PORTS))
                .withStyle(ChatFormatting.YELLOW));
            for (Component line : PipeDisplayData.couplingLines(data)) {
                tooltip.add(line);
            }
            return;
        }
        if (data.getBoolean(PipeDisplayData.WIRELESS)) {
            WirelessRange range = WirelessRange.byId(data.getString(PipeDisplayData.RANGE));
            if (range == null) {
                return;
            }
            tooltip.add(Component.translatable("linepipes.jade.ender_range",
                range.label()).withStyle(ChatFormatting.GOLD));
            DyeColor color = DyeColor.byName(data.getString(PipeDisplayData.WIRELESS_CHANNEL),
                DyeColor.WHITE);
            if (color == null) {
                color = DyeColor.WHITE;
            }
            boolean selfPublic = data.getBoolean(PipeDisplayData.WIRELESS_PUBLIC);
            tooltip.add(Component.translatable("linepipes.jade.wireless_frequency",
                Component.translatable("color.minecraft." + color.getName()),
                Component.translatable(selfPublic ? "linepipes.wireless.scope.public"
                    : "linepipes.wireless.scope.private")).withStyle(ChatFormatting.GOLD));
            tooltip.add(Component.translatable("linepipes.jade.capacity",
                data.getInt(PipeDisplayData.PER_CYCLE),
                PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.PER_SECOND)))
                .withStyle(ChatFormatting.GRAY));
            if (data.getBoolean(PipeDisplayData.MIXED_NETWORK)) {
                tooltip.add(mixedNetworkLine(data, false));
                if (data.getBoolean(PipeDisplayData.IRON_ROUND_ROBIN)) {
                    tooltip.add(Component.translatable("linepipes.jade.iron_round_robin")
                        .withStyle(ChatFormatting.GOLD));
                }
            }
            Component peer = data.getString(PipeDisplayData.PEER).isEmpty()
                ? Component.translatable("linepipes.jade.link_none")
                : Component.literal(data.getString(PipeDisplayData.PEER));
            tooltip.add(Component.translatable("linepipes.jade.wireless_link", peer)
                .withStyle(ChatFormatting.GRAY));
            String statusId = data.getString(PipeDisplayData.LINK_STATUS);
            if (statusId.isEmpty()) {
                statusId = WirelessLinks.LinkStatus.NO_PEER.id();
            }
            tooltip.add(Component.translatable("linepipes.jade.wireless_status",
                    Component.translatable("linepipes.wireless.status." + statusId))
                .withStyle(ChatFormatting.YELLOW));
            int linkedPeers = data.getInt(PipeDisplayData.PEERS_LINKED);
            int outPeers = data.getInt(PipeDisplayData.PEERS_OUT);
            tooltip.add((linkedPeers > 0
                ? Component.translatable("linepipes.jade.wireless_linked_yes", linkedPeers)
                : Component.translatable("linepipes.jade.wireless_linked_no"))
                .withStyle(ChatFormatting.YELLOW));
            int reasonCode = data.getInt(PipeDisplayData.REASON_CODE);
            if (reasonCode != WirelessLinks.REASON_NONE) {
                WirelessRange reasonRange = WirelessRange.byId(data.getString(PipeDisplayData.REASON_RANGE));
                Component reason = WirelessLinks.reasonComponent(reasonCode, reasonRange);
                tooltip.add(Component.translatable("linepipes.jade.wireless_reason_prefix", reason)
                    .withStyle(ChatFormatting.YELLOW));
                if (linkedPeers > 0 && outPeers > 0) {
                    tooltip.add(Component.translatable("linepipes.jade.wireless_out_of_range",
                        outPeers, reason).withStyle(ChatFormatting.GOLD));
                }
            }
            addTransitLines(tooltip, data);
            for (Component line : PipeDisplayData.couplingLines(data)) {
                tooltip.add(line);
            }
            return;
        }
        tooltip.add(Component.translatable("linepipes.jade.metal_thickness",
            tier.label(), Component.translatable(thickness.translationKey()), thickness.id())
            .withStyle(ChatFormatting.GOLD));
        tooltip.add(Component.translatable("linepipes.jade.capacity",
            data.getInt(PipeDisplayData.PER_CYCLE),
            PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.PER_SECOND)))
            .withStyle(ChatFormatting.GRAY));
        if (data.getBoolean(PipeDisplayData.MIXED_NETWORK)) {
            tooltip.add(mixedNetworkLine(data, false));
            if (data.getBoolean(PipeDisplayData.IRON_ROUND_ROBIN)) {
                tooltip.add(Component.translatable("linepipes.jade.iron_round_robin")
                    .withStyle(ChatFormatting.GOLD));
            }
        }
        if (tier == PipeTier.COPPER) {
            CopperOxidation oxidation = CopperOxidation.byName(data.getString(PipeDisplayData.OXIDATION));
            if (oxidation == null) {
                oxidation = CopperOxidation.NONE;
            }
            boolean waxed = data.getBoolean(PipeDisplayData.WAXED);
            tooltip.add(Component.translatable(
                waxed ? "linepipes.jade.state_copper_waxed" : "linepipes.jade.state_copper",
                Component.translatable("linepipes.oxidation." + oxidation.id()))
                .withStyle(ChatFormatting.GRAY));
        } else if (tier == PipeTier.IRON) {
            IronOxidation rust = IronOxidation.byName(data.getString(PipeDisplayData.OXIDATION));
            if (rust == null) {
                rust = IronOxidation.NEW;
            }
            boolean waxed = data.getBoolean(PipeDisplayData.WAXED);
            tooltip.add(Component.translatable(
                waxed ? "linepipes.jade.state_iron_waxed" : "linepipes.jade.state_iron",
                Component.translatable("linepipes.iron_oxidation." + rust.id()))
                .withStyle(ChatFormatting.GRAY));
        } else if (tier == PipeTier.GOLD && data.contains(PipeDisplayData.GOLD_WEAR)) {
            tooltip.add(Component.translatable("linepipes.jade.state_gold_wear",
                Component.translatable("linepipes.gold_wear." + data.getString(PipeDisplayData.GOLD_WEAR)),
                PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.GOLD_WEAR_PROGRESS)))
                .withStyle(ChatFormatting.GRAY));
        } else {
            tooltip.add(Component.translatable("linepipes.jade.state_active",
                data.getInt(PipeDisplayData.PORTS)).withStyle(ChatFormatting.GRAY));
        }
        addTransitLines(tooltip, data);
        for (Component line : PipeDisplayData.couplingLines(data)) {
            tooltip.add(line);
        }
    }
}
