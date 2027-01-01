package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.network.chat.Component;

/**
 * Control de la banca por redstone vanilla (H9-F2).
 *
 * <p>REQUIRE_ON es el modo de una banca nueva: una palanca vanilla encendida
 * la habilita y apagada la detiene.
 */
public enum BenchRedstoneMode {
    IGNORE("ignore"),
    REQUIRE_ON("on"),
    REQUIRE_OFF("off");

    private final String id;

    BenchRedstoneMode(String id) {
        this.id = id;
    }

    public String id() {
        return id;
    }

    public Component label() {
        return Component.translatable("linepipes.bench.redstone." + id);
    }

    public boolean enabled(boolean powered) {
        return switch (this) {
            case IGNORE -> true;
            case REQUIRE_ON -> powered;
            case REQUIRE_OFF -> !powered;
        };
    }

    public BenchRedstoneMode next() {
        return switch (this) {
            case IGNORE -> REQUIRE_ON;
            case REQUIRE_ON -> REQUIRE_OFF;
            case REQUIRE_OFF -> IGNORE;
        };
    }

    public static BenchRedstoneMode byName(String raw) {
        if (raw == null) {
            return null;
        }
        String value = raw.toLowerCase(Locale.ROOT);
        return switch (value) {
            case "ignore", "ignorar" -> IGNORE;
            case "on", "signal", "senal", "con_senal" -> REQUIRE_ON;
            case "off", "no_signal", "sin_senal" -> REQUIRE_OFF;
            default -> null;
        };
    }
}
