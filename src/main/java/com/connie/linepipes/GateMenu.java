package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ClickType;
import net.minecraft.world.inventory.ContainerData;
import net.minecraft.world.inventory.SimpleContainerData;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntity;

/**
 * GUI of an installed logic gate (H10-F1/F2/F4). Shows one row per condition
 * allowed by the gate tier with buttons to pick the condition, adjust its
 * threshold, enable/disable it and toggle NOT (Netherite). Also exposes logic
 * AND/OR, action, timer and latch (depending on tier) and four reference-only
 * ghost filter slots that never consume the items used to configure them.
 */
public class GateMenu extends AbstractContainerMenu {
    public static final int PANEL_W = 236;
    public static final int PANEL_H = 404;
    public static final int ROW_Y0 = 34;
    public static final int ROW_STEP = 19;
    public static final int FILTER_Y = 286;
    public static final int FILTER_SLOT_STEP = 18;
    public static final int INV_X = 28;
    public static final int INV_Y = 322;
    public static final int HOTBAR_Y = 380;

    public static final int DATA_TYPE0 = 0;
    public static final int DATA_THRESHOLD0 = 8;
    public static final int DATA_FLAGS0 = 16;
    public static final int DATA_LOGIC = 24;
    public static final int DATA_ACTION_TYPE = 25;
    public static final int DATA_ACTION_POWER = 26;
    public static final int DATA_ACTION_MODE = 27;
    public static final int DATA_TIMER_ENABLED = 28;
    public static final int DATA_TIMER_TICKS = 29;
    public static final int DATA_LATCH_ENABLED = 30;
    public static final int DATA_LATCHED = 31;
    public static final int DATA_ACTIVE = 32;
    public static final int DATA_OUTPUT = 33;
    public static final int DATA_COUNT = 34;

    public static final int BUTTON_LOGIC = 1;
    public static final int BUTTON_ACTION_CYCLE = 2;
    public static final int BUTTON_ACTION_MINUS = 3;
    public static final int BUTTON_ACTION_PLUS = 4;
    public static final int BUTTON_TIMER_TOGGLE = 5;
    public static final int BUTTON_TIMER_MINUS = 6;
    public static final int BUTTON_TIMER_PLUS = 7;
    public static final int BUTTON_LATCH_TOGGLE = 8;
    public static final int BUTTON_LATCH_RESET = 9;
    public static final int BUTTON_CONDITION_BASE = 100;
    public static final int CONDITION_OPS = 5;

    private final BlockPos pipePos;
    private final Direction face;
    private final GateTier tier;
    private final SimpleContainerData data = new SimpleContainerData(DATA_COUNT);

    public GateMenu(int id, Inventory inventory, FriendlyByteBuf buffer) {
        this(id, inventory, buffer.readBlockPos(), buffer.readEnum(Direction.class));
    }

    public GateMenu(int id, Inventory inventory, BlockPos pipePos, Direction face) {
        super(LinePipes.GATE_MENU.get(), id);
        this.pipePos = pipePos;
        this.face = face;
        BlockEntity entity = inventory.player.level().getBlockEntity(pipePos);
        GateState gate = entity instanceof PipeBlockEntity pipe ? pipe.gate(face) : null;
        this.tier = gate == null ? GateTier.COPPER : gate.tier();

        PortFilter filter = gate != null ? gate.filter()
            : new PortFilter(() -> { }, GateState.FILTER_SLOTS);
        for (int i = 0; i < GateState.FILTER_SLOTS; i++) {
            addSlot(new ReferenceFilterSlot(filter, i,
                PANEL_W / 2 - (GateState.FILTER_SLOTS * FILTER_SLOT_STEP - 2) / 2
                    + i * FILTER_SLOT_STEP, FILTER_Y));
        }
        int playerStart = GateState.FILTER_SLOTS;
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

    public Direction face() {
        return face;
    }

    public GateTier tier() {
        return tier;
    }

    private void refreshData(ServerLevel level, PipeBlockEntity pipe) {
        GateState gate = pipe.gate(face);
        if (gate == null) {
            return;
        }
        for (int i = 0; i < 8; i++) {
            GateCondition condition = gate.condition(i);
            data.set(DATA_TYPE0 + i, condition == null ? 0 : condition.type().ordinal());
            data.set(DATA_THRESHOLD0 + i, condition == null ? 0 : condition.threshold());
            int flags = 0;
            if (condition != null) {
                if (condition.enabled()) {
                    flags |= 1;
                }
                if (condition.negate()) {
                    flags |= 2;
                }
            }
            data.set(DATA_FLAGS0 + i, flags);
        }
        data.set(DATA_LOGIC, gate.useAnd() ? 1 : 0);
        data.set(DATA_ACTION_TYPE, gate.action().type().ordinal());
        data.set(DATA_ACTION_POWER, gate.action().power());
        PortMode mode = gate.action().parsedMode();
        data.set(DATA_ACTION_MODE, mode.ordinal());
        data.set(DATA_TIMER_ENABLED, gate.timerEnabled() ? 1 : 0);
        data.set(DATA_TIMER_TICKS, gate.timerTicks());
        data.set(DATA_LATCH_ENABLED, gate.latchEnabled() ? 1 : 0);
        data.set(DATA_LATCHED, gate.latched() ? 1 : 0);
        data.set(DATA_ACTIVE, gate.active() ? 1 : 0);
        data.set(DATA_OUTPUT, gate.output());
    }

    public int conditionType(int index) {
        return data.get(DATA_TYPE0 + index);
    }

    public int threshold(int index) {
        return data.get(DATA_THRESHOLD0 + index);
    }

    public boolean conditionEnabled(int index) {
        return (data.get(DATA_FLAGS0 + index) & 1) != 0;
    }

    public boolean conditionNegated(int index) {
        return (data.get(DATA_FLAGS0 + index) & 2) != 0;
    }

    public boolean useAnd() {
        return data.get(DATA_LOGIC) != 0;
    }

    public int actionType() {
        return data.get(DATA_ACTION_TYPE);
    }

    public int actionPower() {
        return data.get(DATA_ACTION_POWER);
    }

    public int actionMode() {
        return data.get(DATA_ACTION_MODE);
    }

    public boolean timerEnabled() {
        return data.get(DATA_TIMER_ENABLED) != 0;
    }

    public int timerTicks() {
        return data.get(DATA_TIMER_TICKS);
    }

    public boolean latchEnabled() {
        return data.get(DATA_LATCH_ENABLED) != 0;
    }

    public boolean latched() {
        return data.get(DATA_LATCHED) != 0;
    }

    public boolean active() {
        return data.get(DATA_ACTIVE) != 0;
    }

    public int output() {
        return data.get(DATA_OUTPUT);
    }

    @Override
    public boolean clickMenuButton(Player player, int id) {
        if (!(player.level() instanceof ServerLevel level)) {
            return false;
        }
        if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
            return false;
        }
        GateState gate = pipe.gate(face);
        if (gate == null) {
            return false;
        }
        if (id >= BUTTON_CONDITION_BASE) {
            int relative = id - BUTTON_CONDITION_BASE;
            int index = relative / CONDITION_OPS;
            int op = relative % CONDITION_OPS;
            GateCondition condition = gate.condition(index);
            if (condition == null) {
                return false;
            }
            switch (op) {
                case 0 -> {
                    GateCondition.Type[] all = GateCondition.Type.values();
                    int ordinal = condition.type().ordinal();
                    for (int step = 0; step < all.length; step++) {
                        ordinal = (ordinal + 1) % all.length;
                        if (all[ordinal] == GateCondition.Type.CABLE_SIGNAL
                            && !gate.tier().supportsCables()) {
                            continue;
                        }
                        break;
                    }
                    condition.setType(all[ordinal], true);
                    condition.setEnabled(true);
                }
                case 1 -> condition.setThreshold(stepThreshold(condition, -1));
                case 2 -> condition.setThreshold(stepThreshold(condition, 1));
                case 3 -> condition.setEnabled(!condition.enabled());
                case 4 -> condition.setNegate(gate.tier().supportsNot() && !condition.negate());
                default -> {
                    return false;
                }
            }
            pipe.syncGateState();
            refreshData(level, pipe);
            return true;
        }
        switch (id) {
            case BUTTON_LOGIC -> gate.toggleLogic();
            case BUTTON_ACTION_CYCLE -> gate.action().cycleType();
            case BUTTON_ACTION_MINUS -> adjustAction(gate.action(), -1);
            case BUTTON_ACTION_PLUS -> adjustAction(gate.action(), 1);
            case BUTTON_TIMER_TOGGLE -> {
                if (gate.tier().supportsTimerLatch()) {
                    gate.setTimerEnabled(!gate.timerEnabled());
                }
            }
            case BUTTON_TIMER_MINUS -> gate.setTimerTicks(Math.max(1, gate.timerTicks() - 10));
            case BUTTON_TIMER_PLUS -> gate.setTimerTicks(Math.min(72_000, gate.timerTicks() + 10));
            case BUTTON_LATCH_TOGGLE -> gate.setLatchEnabled(!gate.latchEnabled());
            case BUTTON_LATCH_RESET -> gate.setLatched(false);
            default -> {
                return false;
            }
        }
        pipe.syncGateState();
        refreshData(level, pipe);
        return true;
    }

    private static int stepThreshold(GateCondition condition, int delta) {
        return switch (condition.type()) {
            case TANK_PERCENT_ABOVE, TANK_PERCENT_BELOW -> {
                int value = condition.threshold() + delta * 5;
                yield Math.max(0, Math.min(100, value));
            }
            case REDSTONE_IN -> {
                int value = condition.threshold() + delta;
                yield Math.max(1, Math.min(15, value));
            }
            default -> Math.max(0, condition.threshold() + delta);
        };
    }

    private static void adjustAction(GateAction action, int delta) {
        switch (action.type()) {
            case SET_PORT_MODE -> {
                PortMode[] modes = {PortMode.OFF, PortMode.PULL, PortMode.PUSH, PortMode.AUTO};
                int index = action.parsedMode().ordinal();
                int next = Math.floorMod(index + delta, modes.length);
                action.setMode(modes[next].id());
            }
            case EMIT_REDSTONE -> action.setPower(action.power() + delta);
            default -> {
            }
        }
    }

    private boolean isFilterSlot(int slotId) {
        return slotId >= 0 && slotId < GateState.FILTER_SLOTS && slotId < slots.size()
            && slots.get(slotId) instanceof ReferenceFilterSlot;
    }

    @Override
    public void clicked(int slotId, int button, ClickType clickType, Player player) {
        if (!isFilterSlot(slotId)) {
            super.clicked(slotId, button, clickType, player);
            return;
        }
        if (!(player.level() instanceof ServerLevel level)
            || !stillValid(player)
            || !(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)
            || pipe.gate(face) == null) {
            return;
        }
        switch (clickType) {
            case PICKUP -> {
                ItemStack carried = this.getCarried();
                writeFilterSlot(slotId, carried);
            }
            case QUICK_MOVE -> writeFilterSlot(slotId, ItemStack.EMPTY);
            default -> {
            }
        }
        pipe.syncGateState();
        broadcastChanges();
    }

    private void writeFilterSlot(int slotId, ItemStack source) {
        if (!isFilterSlot(slotId)) {
            return;
        }
        ReferenceFilterSlot slot = (ReferenceFilterSlot) slots.get(slotId);
        ItemStack single = ItemStack.EMPTY;
        if (source != null && !source.isEmpty()) {
            single = source.copy();
            single.setCount(1);
        }
        slot.filter().setItem(slot.getSlotIndex(), single);
        slot.setChanged();
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        if (index < 0 || index >= slots.size()) {
            return ItemStack.EMPTY;
        }
        Slot slot = slots.get(index);
        if (slot == null || !slot.hasItem() || slot instanceof ReferenceFilterSlot) {
            return ItemStack.EMPTY;
        }
        int playerStart = GateState.FILTER_SLOTS;
        int hotbarStart = playerStart + 27;
        int playerEnd = hotbarStart + 9;
        if (index < playerStart || index >= playerEnd) {
            return ItemStack.EMPTY;
        }
        ItemStack stack = slot.getItem();
        ItemStack original = stack.copy();
        if (index < hotbarStart) {
            if (!moveItemStackTo(stack, hotbarStart, playerEnd, false)) {
                return ItemStack.EMPTY;
            }
        } else if (!moveItemStackTo(stack, playerStart, hotbarStart, false)) {
            return ItemStack.EMPTY;
        }
        if (stack.isEmpty()) {
            slot.setByPlayer(ItemStack.EMPTY);
        } else {
            slot.setChanged();
        }
        if (stack.getCount() == original.getCount()) {
            return ItemStack.EMPTY;
        }
        slot.onTake(player, stack);
        return original;
    }

    private static final class ReferenceFilterSlot extends Slot {
        private final PortFilter filter;

        ReferenceFilterSlot(PortFilter container, int slot, int x, int y) {
            super(container, slot, x, y);
            this.filter = container;
        }

        PortFilter filter() {
            return filter;
        }

        @Override
        public boolean mayPlace(ItemStack stack) {
            return false;
        }

        @Override
        public boolean mayPickup(Player player) {
            return false;
        }

        @Override
        public int getMaxStackSize() {
            return 1;
        }

        @Override
        public ItemStack remove(int amount) {
            if (amount <= 0) {
                return ItemStack.EMPTY;
            }
            container.removeItem(getSlotIndex(), amount);
            return ItemStack.EMPTY;
        }
    }

    @Override
    public boolean stillValid(Player player) {
        BlockEntity entity = player.level().getBlockEntity(pipePos);
        return entity instanceof PipeBlockEntity pipe && !pipe.isRemoved() && pipe.hasGate(face)
            && player.distanceToSqr(pipePos.getX() + 0.5, pipePos.getY() + 0.5,
                pipePos.getZ() + 0.5) <= 64.0;
    }
}
