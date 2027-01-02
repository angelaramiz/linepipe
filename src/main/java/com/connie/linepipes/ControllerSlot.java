package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.Direction;

/**
 * One slot exposed by a recipe controller (H10-F7). {@code machineSide} is the
 * face of the machine (world direction queried on its capability) or null for
 * virtual/custom slots. {@code handlerSlot} is the slot index in the handler
 * queried with that side.
 */
public record ControllerSlot(int index, Role role, @Nullable Direction machineSide,
                             int handlerSlot, String key) {
    public enum Role {
        INPUT("input"),
        FUEL("fuel"),
        OUTPUT("output"),
        CUSTOM("custom");

        private final String id;

        Role(String id) {
            this.id = id;
        }

        public String id() {
            return id;
        }
    }

    public String describe() {
        return "slot=" + index + " role=" + role.id() + " face="
            + (machineSide == null ? "custom" : machineSide.getName())
            + " handlerSlot=" + handlerSlot + " key=" + key;
    }
}
