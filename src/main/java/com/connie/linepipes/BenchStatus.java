package com.connie.linepipes;

import net.minecraft.network.chat.Component;

/** Estados visibles de la banca automática. */
public enum BenchStatus {
    NO_RECIPE("sin_receta"),
    INVALID_RECIPE("receta_invalida"),
    UNSUPPORTED_RECIPE("receta_no_compatible"),
    REDSTONE_OFF("apagada_redstone"),
    WAITING_CHUNKS("esperando_chunks"),
    TARGET_REACHED("objetivo_alcanzado"),
    MISSING_INGREDIENTS("faltan_ingredientes"),
    OUTPUT_FULL("salida_llena"),
    CRAFTING("fabricando");

    private final String id;

    BenchStatus(String id) {
        this.id = id;
    }

    public String id() {
        return id;
    }

    public Component label() {
        return Component.translatable("linepipes.bench.status." + id);
    }
}
