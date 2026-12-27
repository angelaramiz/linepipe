package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.SimpleContainer;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerData;
import net.minecraft.world.inventory.SimpleContainerData;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntity;

/**
 * Interface of a pipe connection port.
 *
 * <p>Left column: extraction from the inventory (items leaving it). Right
 * column: insertion into the inventory (items entering it). Each side has a
 * 3x3 list of filter items, an on/off switch, whitelist/blacklist mode and a
 * metadata switch. Filter slots are real slots of the pipe block entity: the
 * item placed is the filter entry and is returned when taken out.
 */
public class PortMenu extends AbstractContainerMenu {
    public static final int PANEL_W = 200;
    public static final int PANEL_H = 268;

    public static final int EXTRACT_X = 25;
    public static final int INSERT_X = 121;
    public static final int FILTER_Y = 112;
    public static final int INV_X = 20;
    public static final int INV_Y = 182;
    public static final int HOTBAR_Y = 240;

    public static final int BUTTON_WIDTH = 80;
    public static final int LEFT_BUTTON_X = 12;
    public static final int RIGHT_BUTTON_X = 108;
    public static final int ROW1_Y = 38;
    public static final int ROW2_Y = 60;
    public static final int ROW3_Y = 82;

    public static final int DATA_EXTRACT_ON = 0;
    public static final int DATA_INSERT_ON = 1;
    public static final int DATA_EXTRACT_WHITELIST = 2;
    public static final int DATA_EXTRACT_META = 3;
    public static final int DATA_INSERT_WHITELIST = 4;
    public static final int DATA_INSERT_META = 5;

    private final BlockPos pipePos;
    private final Direction face;
    private final ContainerData data;

    public PortMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        this(id, inventory, buffer.readBlockPos(), buffer.readEnum(Direction.class));
    }

    public PortMenu(int id, Inventory inventory, BlockPos pipePos, Direction face) {
        super(LinePipes.PORT_MENU.get(), id);
        this.pipePos = pipePos;
        this.face = face;
        this.data = new SimpleContainerData(6);

        BlockEntity entity = inventory.player.level().getBlockEntity(pipePos);
        Container extract;
        Container insert;
        if (entity instanceof PipeBlockEntity pipe) {
            extract = pipe.extractFilter(face);
            insert = pipe.insertFilter(face);
        } else {
            extract = new SimpleContainer(PortFilter.SIZE);
            insert = new SimpleContainer(PortFilter.SIZE);
        }

        for (int i = 0; i < PortFilter.SIZE; i++) {
            int row = i / 3;
            int col = i % 3;
            addSlot(new Slot(extract, i, EXTRACT_X + col * 18, FILTER_Y + row * 18));
        }
        for (int i = 0; i < PortFilter.SIZE; i++) {
            int row = i / 3;
            int col = i % 3;
            addSlot(new Slot(insert, i, INSERT_X + col * 18, FILTER_Y + row * 18));
        }
        for (int row = 0; row < 3; row++) {
            for (int col = 0; col < 9; col++) {
                addSlot(new Slot(inventory, 9 + row * 9 + col,
                    INV_X + col * 18, INV_Y + row * 18));
            }
        }
        for (int col = 0; col < 9; col++) {
            addSlot(new Slot(inventory, col, INV_X + col * 18, HOTBAR_Y));
        }
        addDataSlots(data);

        if (inventory.player.level() instanceof ServerLevel level && entity instanceof PipeBlockEntity pipe) {
            refreshData(level, pipe);
        }
    }

    private void refreshData(ServerLevel level, PipeBlockEntity pipe) {
        PortMode mode = pipe.effectiveMode(level, face);
        data.set(DATA_EXTRACT_ON, mode.canPull() ? 1 : 0);
        data.set(DATA_INSERT_ON, mode.canPush() ? 1 : 0);
        PortFilter extract = pipe.extractFilter(face);
        PortFilter insert = pipe.insertFilter(face);
        data.set(DATA_EXTRACT_WHITELIST, extract.isWhitelist() ? 1 : 0);
        data.set(DATA_EXTRACT_META, extract.isMatchNbt() ? 1 : 0);
        data.set(DATA_INSERT_WHITELIST, insert.isWhitelist() ? 1 : 0);
        data.set(DATA_INSERT_META, insert.isMatchNbt() ? 1 : 0);
    }

    public boolean flag(int dataIndex) {
        return data.get(dataIndex) != 0;
    }

    public Direction face() {
        return face;
    }

    @Override
    public boolean clickMenuButton(Player player, int id) {
        if (!(player.level() instanceof ServerLevel level)) {
            return false;
        }
        if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
            return false;
        }
        PortFilter extract = pipe.extractFilter(face);
        PortFilter insert = pipe.insertFilter(face);
        switch (id) {
            case DATA_EXTRACT_ON, DATA_INSERT_ON -> {
                PortMode current = pipe.effectiveMode(level, face);
                boolean pull = current.canPull();
                boolean push = current.canPush();
                if (id == DATA_EXTRACT_ON) {
                    pull = !pull;
                } else {
                    push = !push;
                }
                pipe.setMode(face, PortMode.fromFlags(pull, push));
                // The interface is the boss: clear any legacy marker on the inventory.
                PortMarks.get(level).setRole(pipePos.relative(face), null);
                pipe.refreshVisualState();
            }
            case DATA_EXTRACT_WHITELIST -> extract.setWhitelist(!extract.isWhitelist());
            case DATA_EXTRACT_META -> extract.setMatchNbt(!extract.isMatchNbt());
            case DATA_INSERT_WHITELIST -> insert.setWhitelist(!insert.isWhitelist());
            case DATA_INSERT_META -> insert.setMatchNbt(!insert.isMatchNbt());
            default -> {
                return false;
            }
        }
        refreshData(level, pipe);
        return true;
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        if (index < 0 || index >= slots.size()) {
            return ItemStack.EMPTY;
        }
        Slot slot = slots.get(index);
        if (!slot.hasItem()) {
            return ItemStack.EMPTY;
        }
        ItemStack stack = slot.getItem();
        if (index < 18) {
            ItemStack copy = stack.copy();
            if (!moveItemStackTo(stack, 18, slots.size(), true)) {
                return ItemStack.EMPTY;
            }
            if (stack.isEmpty()) {
                slot.set(ItemStack.EMPTY);
            } else {
                slot.setChanged();
            }
            return copy;
        }
        return ItemStack.EMPTY;
    }

    @Override
    public boolean stillValid(Player player) {
        BlockEntity entity = player.level().getBlockEntity(pipePos);
        return entity instanceof PipeBlockEntity pipe && !pipe.isRemoved() && pipe.hasPort(face)
            && player.distanceToSqr(pipePos.getX() + 0.5, pipePos.getY() + 0.5,
                pipePos.getZ() + 0.5) <= 64.0;
    }
}
