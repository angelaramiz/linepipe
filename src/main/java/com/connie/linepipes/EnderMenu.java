package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.SimpleContainerData;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.item.ItemStack;

/**
 * Menu sin slots de la tuberia Ender: frecuencia (color), visibilidad
 * publica/privada por dueno, tier/alcance y estado del enlace. Los botones se
 * sincronizan por {@link #clickMenuButton(Player, int)} y los datos por
 * {@link SimpleContainerData}, sin paquetes propios.
 */
public class EnderMenu extends AbstractContainerMenu {
    public static final int DATA_CHANNEL = 0;
    public static final int DATA_PUBLIC = 1;
    public static final int DATA_RANGE = 2;
    public static final int DATA_EFFECTIVE = 3;
    public static final int DATA_STATUS = 4;
    public static final int DATA_LINKED = 5;
    public static final int DATA_OUT = 6;
    public static final int DATA_TOTAL = 7;
    public static final int DATA_REASON = 8;
    public static final int DATA_REASON_RANGE = 9;
    public static final int DATA_MANUAL = 10;
    public static final int DATA_COUNT = 11;

    public static final int BUTTON_CHANNEL_PREV = 0;
    public static final int BUTTON_CHANNEL_NEXT = 1;
    public static final int BUTTON_TOGGLE_PUBLIC = 2;
    public static final int BUTTON_CLEAR_MANUAL = 3;

    private final BlockPos pipePos;
    private final Player owner;
    private final SimpleContainerData data;

    public EnderMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        this(id, inventory, buffer.readBlockPos());
    }

    public EnderMenu(int id, Inventory inventory, BlockPos pipePos) {
        super(LinePipes.ENDER_MENU.get(), id);
        this.pipePos = pipePos.immutable();
        this.owner = inventory.player;
        this.data = new SimpleContainerData(DATA_COUNT);
        addDataSlots(data);
        if (inventory.player.level() instanceof ServerLevel server) {
            refresh(server);
        }
    }

    private void refresh(ServerLevel level) {
        if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)
            || !(level.getBlockState(pipePos).getBlock() instanceof WirelessPipeBlock wireless)) {
            return;
        }
        WirelessLinks.LinkReport report = WirelessLinks.report(level, pipePos, pipe);
        data.set(DATA_CHANNEL, pipe.wirelessChannelColor().getId());
        data.set(DATA_PUBLIC, pipe.wirelessPublic() ? 1 : 0);
        data.set(DATA_RANGE, wireless.range().ordinal());
        data.set(DATA_EFFECTIVE, WirelessLinks.effectiveRange(wireless, pipe).ordinal());
        data.set(DATA_STATUS, report.status().ordinal());
        data.set(DATA_LINKED, report.linked());
        data.set(DATA_OUT, report.outOfRange());
        data.set(DATA_TOTAL, report.total());
        data.set(DATA_REASON, report.reasonCode());
        data.set(DATA_REASON_RANGE, report.reasonRange() == null ? -1 : report.reasonRange().ordinal());
        data.set(DATA_MANUAL, report.manual() ? 1 : 0);
    }

    public int value(int index) {
        return data.get(index);
    }

    public DyeColor channel() {
        return DyeColor.byId(Math.floorMod(value(DATA_CHANNEL), DyeColor.values().length));
    }

    public boolean isPublic() {
        return value(DATA_PUBLIC) != 0;
    }

    public WirelessRange range() {
        return rangeAt(value(DATA_RANGE));
    }

    public WirelessRange effectiveRange() {
        return rangeAt(value(DATA_EFFECTIVE));
    }

    public static WirelessRange rangeAt(int ordinal) {
        WirelessRange[] values = WirelessRange.values();
        return values[Math.floorMod(ordinal, values.length)];
    }

    public WirelessLinks.LinkStatus status() {
        WirelessLinks.LinkStatus[] values = WirelessLinks.LinkStatus.values();
        return values[Math.floorMod(value(DATA_STATUS), values.length)];
    }

    public int linked() {
        return value(DATA_LINKED);
    }

    public int outOfRange() {
        return value(DATA_OUT);
    }

    public int total() {
        return value(DATA_TOTAL);
    }

    public int reasonCode() {
        return value(DATA_REASON);
    }

    public WirelessRange reasonRange() {
        int ordinal = value(DATA_REASON_RANGE);
        return ordinal < 0 ? null : rangeAt(ordinal);
    }

    public boolean manual() {
        return value(DATA_MANUAL) != 0;
    }

    @Override
    public void broadcastChanges() {
        if (owner != null && owner.level() instanceof ServerLevel server) {
            refresh(server);
        }
        super.broadcastChanges();
    }

    @Override
    public boolean clickMenuButton(Player player, int id) {
        if (!(player.level() instanceof ServerLevel level)
            || !(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)
            || !(level.getBlockState(pipePos).getBlock() instanceof WirelessPipeBlock)) {
            return false;
        }
        DyeColor[] colors = DyeColor.values();
        switch (id) {
            case BUTTON_CHANNEL_PREV -> {
                int index = Math.floorMod(pipe.wirelessChannelColor().getId() - 1, colors.length);
                pipe.setWirelessChannel(DyeColor.byId(index));
            }
            case BUTTON_CHANNEL_NEXT -> {
                int index = Math.floorMod(pipe.wirelessChannelColor().getId() + 1, colors.length);
                pipe.setWirelessChannel(DyeColor.byId(index));
            }
            case BUTTON_TOGGLE_PUBLIC -> pipe.setWirelessPublic(!pipe.wirelessPublic());
            case BUTTON_CLEAR_MANUAL -> {
                if (pipe.hasWirelessPeer()) {
                    WirelessLinks.unlink(level, pipePos, pipe);
                }
            }
            default -> {
                return false;
            }
        }
        refresh(level);
        broadcastChanges();
        return true;
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        return ItemStack.EMPTY;
    }

    @Override
    public boolean stillValid(Player player) {
        if (!(player.level().getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)
            || pipe.isRemoved()
            || !(player.level().getBlockState(pipePos).getBlock() instanceof WirelessPipeBlock)) {
            return false;
        }
        return player.distanceToSqr(pipePos.getX() + 0.5D, pipePos.getY() + 0.5D,
            pipePos.getZ() + 0.5D) <= 64.0D;
    }
}
