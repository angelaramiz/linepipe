package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.nbt.CompoundTag;

/**
 * Action executed by a logic gate when its condition is satisfied (H10-F2).
 */
public final class GateAction {
    public enum Type {
        DISABLE_PIPE("disable_pipe", "linepipes.gate.action.disable_pipe"),
        ENABLE_PIPE("enable_pipe", "linepipes.gate.action.enable_pipe"),
        SET_PORT_MODE("set_port_mode", "linepipes.gate.action.set_port_mode"),
        EMIT_REDSTONE("emit_redstone", "linepipes.gate.action.emit_redstone");

        private final String id;
        private final String translation;

        Type(String id, String translation) {
            this.id = id;
            this.translation = translation;
        }

        public String id() {
            return id;
        }

        public String translation() {
            return translation;
        }

        public static Type byName(String raw) {
            if (raw == null) {
                return null;
            }
            String normalized = raw.trim().toLowerCase(Locale.ROOT);
            for (Type type : values()) {
                if (type.id.equals(normalized) || type.name().equalsIgnoreCase(normalized)) {
                    return type;
                }
            }
            if (normalized.equals("disable") || normalized.equals("off_pipe") || normalized.equals("apagar")) {
                return DISABLE_PIPE;
            }
            if (normalized.equals("enable") || normalized.equals("on_pipe") || normalized.equals("encender")) {
                return ENABLE_PIPE;
            }
            if (normalized.equals("port") || normalized.equals("mode") || normalized.equals("modo")) {
                return SET_PORT_MODE;
            }
            if (normalized.equals("redstone") || normalized.equals("emit") || normalized.equals("senal")) {
                return EMIT_REDSTONE;
            }
            return null;
        }
    }

    private Type type;
    /** 0..15 for EMIT_REDSTONE. */
    private int power = 15;
    /** PortMode name for SET_PORT_MODE. */
    private String mode = PortMode.OFF.id();

    public GateAction() {
        this(Type.EMIT_REDSTONE);
    }

    public GateAction(Type type) {
        this.type = type == null ? Type.EMIT_REDSTONE : type;
    }

    public Type type() {
        return type;
    }

    public void setType(Type type) {
        this.type = type == null ? Type.EMIT_REDSTONE : type;
    }

    public void cycleType() {
        Type[] all = Type.values();
        this.type = all[(this.type.ordinal() + 1) % all.length];
    }

    public int power() {
        return power;
    }

    public void setPower(int power) {
        this.power = Math.max(0, Math.min(15, power));
    }

    public String mode() {
        return mode;
    }

    public void setMode(String mode) {
        PortMode parsed = PortMode.byName(mode);
        this.mode = (parsed == null ? PortMode.OFF : parsed).id();
    }

    public PortMode parsedMode() {
        PortMode parsed = PortMode.byName(mode);
        return parsed == null ? PortMode.OFF : parsed;
    }

    public String describe() {
        return switch (type) {
            case DISABLE_PIPE, ENABLE_PIPE -> type.id;
            case SET_PORT_MODE -> type.id + ":" + mode;
            case EMIT_REDSTONE -> type.id + ":" + power;
        };
    }

    public CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        tag.putString("Type", type.id);
        tag.putInt("Power", power);
        tag.putString("Mode", mode);
        return tag;
    }

    public void load(CompoundTag tag) {
        Type loaded = Type.byName(tag.getString("Type"));
        this.type = loaded == null ? Type.EMIT_REDSTONE : loaded;
        this.power = Math.max(0, Math.min(15, tag.getInt("Power")));
        String loadedMode = tag.getString("Mode");
        PortMode parsed = PortMode.byName(loadedMode);
        this.mode = parsed == null ? PortMode.OFF.id() : parsed.id();
    }

    public GateAction copy() {
        GateAction out = new GateAction(type);
        out.power = power;
        out.mode = mode;
        return out;
    }
}
