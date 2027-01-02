package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.world.item.ItemStack;

/**
 * Configuration and persisted runtime state of one gate installed on a pipe
 * face (H10-F1). Each face of a pipe can hold at most one gate; removing it
 * returns the gate item without touching items or fluids in transit.
 */
public final class GateState {
    public static final int FILTER_SLOTS = 4;

    private GateTier tier;
    private final List<GateCondition> conditions = new ArrayList<>();
    private boolean useAnd;
    private GateAction action = new GateAction();
    private boolean timerEnabled;
    private int timerTicks = 20;
    private boolean latchEnabled;
    /** Persisted latch memory (Gold and Netherite). */
    private boolean latched;
    /** Persisted output signal emitted by the gate (0..15). */
    private int output;
    /** Last evaluated active state (persisted so latch/redstone survive reload). */
    private boolean active;
    private boolean lastConditionResult;
    private long lastEvalTick = Long.MIN_VALUE;
    private long timerAnchorTick = Long.MIN_VALUE;
    /** Transient/persisted bookkeeping for SET_PORT_MODE restore. */
    private boolean modeActionApplied;
    private String modeBeforeAction = "";
    private final PortFilter filter;

    public GateState(GateTier tier) {
        this.tier = tier == null ? GateTier.COPPER : tier;
        for (int i = 0; i < this.tier.maxConditions(); i++) {
            GateCondition condition = new GateCondition();
            condition.setEnabled(i == 0);
            conditions.add(condition);
        }
        this.filter = new PortFilter(() -> { }, FILTER_SLOTS);
    }

    public GateTier tier() {
        return tier;
    }

    void setTier(GateTier tier) {
        GateTier normalized = tier == null ? GateTier.COPPER : tier;
        this.tier = normalized;
        while (conditions.size() < normalized.maxConditions()) {
            GateCondition condition = new GateCondition();
            condition.setEnabled(false);
            conditions.add(condition);
        }
        while (conditions.size() > normalized.maxConditions()) {
            conditions.remove(conditions.size() - 1);
        }
        if (!normalized.supportsAndOr()) {
            useAnd = false;
        }
        if (!normalized.supportsTimerLatch()) {
            timerEnabled = false;
            latchEnabled = false;
            latched = false;
        }
        if (!normalized.supportsNot()) {
            for (GateCondition condition : conditions) {
                condition.setNegate(false);
            }
        }
    }

    public int conditionCount() {
        return conditions.size();
    }

    public GateCondition condition(int index) {
        return index >= 0 && index < conditions.size() ? conditions.get(index) : null;
    }

    public List<GateCondition> conditions() {
        return conditions;
    }

    public boolean useAnd() {
        return useAnd && tier.supportsAndOr();
    }

    public void setUseAnd(boolean value) {
        this.useAnd = value && tier.supportsAndOr();
    }

    public void toggleLogic() {
        if (tier.supportsAndOr()) {
            useAnd = !useAnd;
        }
    }

    public GateAction action() {
        return action;
    }

    public void setAction(GateAction action) {
        this.action = action == null ? new GateAction() : action;
    }

    public boolean timerEnabled() {
        return timerEnabled && tier.supportsTimerLatch();
    }

    public int timerTicks() {
        return timerTicks;
    }

    public void setTimerTicks(int ticks) {
        this.timerTicks = Math.max(1, Math.min(1_000_000, ticks));
    }

    public void setTimerEnabled(boolean enabled) {
        this.timerEnabled = enabled && tier.supportsTimerLatch();
    }

    public boolean latchEnabled() {
        return latchEnabled && tier.supportsTimerLatch();
    }

    public void setLatchEnabled(boolean enabled) {
        this.latchEnabled = enabled && tier.supportsTimerLatch();
        if (!this.latchEnabled) {
            this.latched = false;
        }
    }

    public boolean latched() {
        return latched;
    }

    public void setLatched(boolean value) {
        this.latched = value;
    }

    public int output() {
        return output;
    }

    public void setOutput(int value) {
        this.output = Math.max(0, Math.min(15, value));
    }

    public boolean active() {
        return active;
    }

    public void setActive(boolean value) {
        this.active = value;
    }

    public boolean lastConditionResult() {
        return lastConditionResult;
    }

    public void setLastConditionResult(boolean value) {
        this.lastConditionResult = value;
    }

    public long lastEvalTick() {
        return lastEvalTick;
    }

    public void setLastEvalTick(long tick) {
        this.lastEvalTick = tick;
    }

    public long timerAnchorTick() {
        return timerAnchorTick;
    }

    public void setTimerAnchorTick(long tick) {
        this.timerAnchorTick = tick;
    }

    public boolean modeActionApplied() {
        return modeActionApplied;
    }

    public void setModeActionApplied(boolean applied) {
        this.modeActionApplied = applied;
    }

    public String modeBeforeAction() {
        return modeBeforeAction == null ? "" : modeBeforeAction;
    }

    public void setModeBeforeAction(String mode) {
        this.modeBeforeAction = mode == null ? "" : mode;
    }

    public PortFilter filter() {
        return filter;
    }

    public int activeConditionCount() {
        int count = 0;
        for (GateCondition condition : conditions) {
            if (condition.enabled()) {
                count++;
            }
        }
        return count;
    }

    public String describe() {
        StringBuilder out = new StringBuilder();
        out.append(tier.id()).append(" conditions=");
        for (int i = 0; i < conditions.size(); i++) {
            GateCondition condition = conditions.get(i);
            if (i > 0) {
                out.append(';');
            }
            out.append(condition.describe());
        }
        out.append(" logic=").append(useAnd() ? "AND" : "OR");
        out.append(" action=").append(action.describe());
        if (tier.supportsTimerLatch()) {
            out.append(" timer=").append(timerEnabled() ? Integer.toString(timerTicks) : "off");
            out.append(" latch=").append(latchEnabled() ? (latched ? "on" : "off") : "off");
        }
        out.append(" active=").append(active);
        out.append(" output=").append(output);
        return out.toString();
    }

    public CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        tag.putString("Tier", tier.id());
        ListTag list = new ListTag();
        for (GateCondition condition : conditions) {
            list.add(condition.save());
        }
        tag.put("Conditions", list);
        tag.putBoolean("UseAnd", useAnd);
        tag.put("Action", action.save());
        tag.putBoolean("TimerEnabled", timerEnabled);
        tag.putInt("TimerTicks", timerTicks);
        tag.putBoolean("LatchEnabled", latchEnabled);
        tag.putBoolean("Latched", latched);
        tag.putInt("Output", output);
        tag.putBoolean("Active", active);
        tag.putBoolean("LastCondition", lastConditionResult);
        tag.putBoolean("ModeActionApplied", modeActionApplied);
        tag.putString("ModeBeforeAction", modeBeforeAction());
        tag.put("Filter", filter.save());
        return tag;
    }

    public static GateState load(CompoundTag tag) {
        GateTier tier = GateTier.byName(tag.getString("Tier"));
        if (tier == null) {
            tier = GateTier.fromOrdinal(tag.getInt("TierOrdinal"));
        }
        GateState state = new GateState(tier);
        ListTag list = tag.getList("Conditions", Tag.TAG_COMPOUND);
        for (int i = 0; i < state.conditions.size(); i++) {
            if (i < list.size()) {
                state.conditions.get(i).load(list.getCompound(i));
            }
        }
        state.useAnd = tag.getBoolean("UseAnd") && tier.supportsAndOr();
        if (tag.contains("Action", Tag.TAG_COMPOUND)) {
            state.action.load(tag.getCompound("Action"));
        }
        state.timerTicks = Math.max(1, Math.min(1_000_000,
            tag.contains("TimerTicks", Tag.TAG_INT) ? tag.getInt("TimerTicks") : 20));
        state.timerEnabled = tag.getBoolean("TimerEnabled") && tier.supportsTimerLatch();
        state.latchEnabled = tag.getBoolean("LatchEnabled") && tier.supportsTimerLatch();
        state.latched = tag.getBoolean("Latched") && state.latchEnabled;
        state.output = Math.max(0, Math.min(15, tag.getInt("Output")));
        state.active = tag.getBoolean("Active");
        state.lastConditionResult = tag.getBoolean("LastCondition");
        state.modeActionApplied = tag.getBoolean("ModeActionApplied");
        state.modeBeforeAction = tag.getString("ModeBeforeAction");
        if (tag.contains("Filter", Tag.TAG_COMPOUND)) {
            state.filter.load(tag.getCompound("Filter"));
        }
        return state;
    }

    /** Returns the first ghost filter item, or EMPTY when none is configured. */
    public ItemStack filterItem() {
        for (int i = 0; i < FILTER_SLOTS; i++) {
            ItemStack stack = filter.getItem(i);
            if (!stack.isEmpty()) {
                return stack;
            }
        }
        return ItemStack.EMPTY;
    }

    /**
     * Sets the ghost filter entry without consuming anything from the source
     * stack: only a one-item reference copy is stored.
     */
    public void setFilterItem(@Nullable ItemStack source, int slot) {
        if (slot < 0 || slot >= FILTER_SLOTS) {
            return;
        }
        if (source == null || source.isEmpty()) {
            filter.setItem(slot, ItemStack.EMPTY);
            return;
        }
        ItemStack single = source.copy();
        single.setCount(1);
        filter.setItem(slot, single);
    }
}
