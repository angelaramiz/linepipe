package com.connie.linepipes;

import net.minecraft.ChatFormatting;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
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
        if (!(accessor.getBlockState().getBlock() instanceof PipeBlock)
            || !(accessor.getBlockEntity() instanceof PipeBlockEntity pipe)) {
            return;
        }
        data.merge(PipeDisplayData.build(pipe, accessor.getBlockState()));
    }

    @Override
    public void appendTooltip(ITooltip tooltip, BlockAccessor accessor, IPluginConfig config) {
        CompoundTag data = accessor.getServerData();
        if (!data.contains(PipeDisplayData.TIER) || !data.contains(PipeDisplayData.THICKNESS)) {
            return;
        }
        PipeTier tier = PipeTier.byName(data.getString(PipeDisplayData.TIER));
        PipeThickness thickness = PipeThickness.byId(data.getString(PipeDisplayData.THICKNESS));
        if (tier == null || thickness == null) {
            return;
        }
        if (data.getBoolean(PipeDisplayData.WIRELESS)) {
            WirelessRange range = WirelessRange.byId(data.getString(PipeDisplayData.RANGE));
            if (range == null) {
                return;
            }
            tooltip.add(Component.translatable("linepipes.jade.wireless_metal_range",
                tier.label(), range.label()).withStyle(ChatFormatting.GOLD));
            tooltip.add(Component.translatable("linepipes.jade.capacity",
                data.getInt(PipeDisplayData.PER_CYCLE),
                PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.PER_SECOND)))
                .withStyle(ChatFormatting.GRAY));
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
            tooltip.add(Component.translatable("linepipes.jade.buffer",
                data.getInt(PipeDisplayData.BUFFER_COUNT),
                data.getInt(PipeDisplayData.BUFFER_CAPACITY)).withStyle(ChatFormatting.AQUA));
            return;
        }
        tooltip.add(Component.translatable("linepipes.jade.metal_thickness",
            tier.label(), Component.translatable(thickness.translationKey()), thickness.id())
            .withStyle(ChatFormatting.GOLD));
        tooltip.add(Component.translatable("linepipes.jade.capacity",
            data.getInt(PipeDisplayData.PER_CYCLE),
            PipeDisplayData.formatSpeed(data.getDouble(PipeDisplayData.PER_SECOND)))
            .withStyle(ChatFormatting.GRAY));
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
        } else {
            tooltip.add(Component.translatable("linepipes.jade.state_active",
                data.getInt(PipeDisplayData.PORTS)).withStyle(ChatFormatting.GRAY));
        }
        tooltip.add(Component.translatable("linepipes.jade.buffer",
            data.getInt(PipeDisplayData.BUFFER_COUNT),
            data.getInt(PipeDisplayData.BUFFER_CAPACITY)).withStyle(ChatFormatting.AQUA));
    }
}
