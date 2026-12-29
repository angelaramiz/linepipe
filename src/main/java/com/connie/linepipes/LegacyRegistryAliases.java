package com.connie.linepipes;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.MissingMappingsEvent;

/**
 * Migración de mundos anteriores.
 *
 * <p>0.9.0: los ids de Diamante se reasignan a Netherite al cargar el mundo.
 * No se conserva el id antiguo como bloque o item registrado; Forge convierte
 * las referencias guardadas ({@code linepipes:diamond_line_pipe} y
 * {@code linepipes:diamond_port}) a los objetos nuevos mediante
 * {@link MissingMappingsEvent}. Los block entities no necesitan migración
 * especial: su tier de puerto se guarda por ordinal y el ordinal 3 sigue siendo
 * el tier superior (antes Diamante, ahora Netherite).
 *
 * <p>H7-F1: las 20 variantes Ender con metal ({@code iron_wireless_line_pipe_t1}
 * .. {@code netherite_wireless_line_pipe_t5}) se migran al tier equivalente de
 * la familia unica sin metal {@code wireless_line_pipe_t1..t5}. Los ids de
 * Cobre ({@code wireless_line_pipe_t1..t5}) ya son los ids nuevos y no pasan
 * por el remapeo. El block state (conexiones y flechas) y el NBT de la block
 * entity (puertos, filtros, WirelessPeer y el resto) se conservan al remapear
 * el bloque.
 */
public final class LegacyRegistryAliases {
    private static final String OLD_PIPE = "diamond_line_pipe";
    private static final String OLD_PORT = "diamond_port";
    private static final String[] OLD_WIRELESS_PREFIXES = {
        "iron_wireless_line_pipe_t",
        "gold_wireless_line_pipe_t",
        "netherite_wireless_line_pipe_t"
    };
    private static final String WIRELESS_STEM = "wireless_line_pipe_t";

    private LegacyRegistryAliases() {
    }

    public static void onMissingMappings(MissingMappingsEvent event) {
        for (MissingMappingsEvent.Mapping<Block> mapping
            : event.getAllMappings(ForgeRegistries.Keys.BLOCKS)) {
            ResourceLocation key = mapping.getKey();
            if (isOurs(key, OLD_PIPE)) {
                mapping.remap(LinePipes.NETHERITE_LINE_PIPE.get());
            } else {
                WirelessRange range = legacyWirelessRange(key);
                if (range != null) {
                    mapping.remap(LinePipes.wirelessBlockFor(range));
                }
            }
        }
        for (MissingMappingsEvent.Mapping<Item> mapping
            : event.getAllMappings(ForgeRegistries.Keys.ITEMS)) {
            ResourceLocation key = mapping.getKey();
            if (isOurs(key, OLD_PIPE)) {
                mapping.remap(LinePipes.NETHERITE_LINE_PIPE_ITEM.get());
            } else if (isOurs(key, OLD_PORT)) {
                mapping.remap(LinePipes.NETHERITE_PORT.get());
            } else {
                WirelessRange range = legacyWirelessRange(key);
                if (range != null) {
                    mapping.remap(LinePipes.wirelessItemFor(range));
                }
            }
        }
    }

    /** Tier de alcance de una variante Ender antigua con metal, o null si no es nuestra. */
    static WirelessRange legacyWirelessRange(ResourceLocation key) {
        if (key == null || !LinePipes.MOD_ID.equals(key.getNamespace())) {
            return null;
        }
        String path = key.getPath();
        for (String prefix : OLD_WIRELESS_PREFIXES) {
            if (!path.startsWith(prefix)) {
                continue;
            }
            String suffix = path.substring(prefix.length());
            if (suffix.length() != 1 || suffix.charAt(0) < '1' || suffix.charAt(0) > '5') {
                return null;
            }
            return WirelessRange.byId("t" + suffix);
        }
        return null;
    }

    private static boolean isOurs(ResourceLocation key, String path) {
        return LinePipes.MOD_ID.equals(key.getNamespace()) && path.equals(key.getPath());
    }
}
