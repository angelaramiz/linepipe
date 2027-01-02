package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ClickType;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;

/**
 * Read-only terminal menu (H10-F6 / H9-F6). It has zero slots: the list is
 * drawn by the screen from the snapshot sent when the screen opens, so the
 * player cannot take, put or move any item through it.
 */
public class TerminalMenu extends AbstractContainerMenu {
    private final BlockPos terminalPos;
    private final List<TerminalScanner.Entry> entries;

    public TerminalMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        this(id, inventory, buffer.readBlockPos(), readEntries(buffer));
    }

    public TerminalMenu(int id, Inventory inventory, BlockPos pos) {
        this(id, inventory, pos, scanOnServer(inventory.player.level(), pos));
    }

    private TerminalMenu(int id, Inventory inventory, BlockPos pos, List<TerminalScanner.Entry> entries) {
        super(LinePipes.TERMINAL_MENU.get(), id);
        this.terminalPos = pos;
        this.entries = entries;
    }

    private static List<TerminalScanner.Entry> scanOnServer(Level level, BlockPos pos) {
        if (level instanceof ServerLevel server) {
            return TerminalScanner.scan(server, pos);
        }
        return List.of();
    }

    private static List<TerminalScanner.Entry> readEntries(FriendlyByteBuf buffer) {
        int size = buffer.readVarInt();
        List<TerminalScanner.Entry> list = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            ItemStack stack = buffer.readItem();
            int count = buffer.readVarInt();
            list.add(new TerminalScanner.Entry(stack, count));
        }
        return list;
    }

    public List<TerminalScanner.Entry> entries() {
        return entries;
    }

    public BlockPos terminalPos() {
        return terminalPos;
    }

    @Override
    public void clicked(int slotId, int button, ClickType clickType, Player player) {
        // Read-only: no clicks are ever forwarded to slots or the cursor.
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        return ItemStack.EMPTY;
    }

    @Override
    public boolean stillValid(Player player) {
        Level level = player.level();
        return level.getBlockState(terminalPos).getBlock() instanceof NetworkTerminalBlock
            && player.distanceToSqr(terminalPos.getX() + 0.5, terminalPos.getY() + 0.5,
                terminalPos.getZ() + 0.5) <= 64.0;
    }
}
