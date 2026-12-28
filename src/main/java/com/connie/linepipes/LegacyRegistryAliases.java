package com.connie.linepipes;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraftforge.registries.MissingMappingsEvent;

/**
 * Migración de mundos anteriores a 0.9.0: los ids de Diamante se reasignan a
 * Netherite al cargar el mundo. No se conserva el id antiguo como bloque o
 * item registrado; Forge convierte las referencias guardadas
 * ({@code linepipes:diamond_line_pipe} y {@code linepipes:diamond_port}) a los
 * objetos nuevos mediante {@link MissingMappingsEvent}. Los block entities no
 * necesitan migración especial: su tier de puerto se guarda por ordinal y el
 * ordinal 3 sigue siendo el tier superior (antes Diamante, ahora Netherite).
 */
public final class LegacyRegistryAliases {
    private static final String OLD_PIPE = "diamond_line_pipe";
    private static final String OLD_PORT = "diamond_port";

    private LegacyRegistryAliases() {
    }

    public static void onMissingMappings(MissingMappingsEvent event) {
        for (MissingMappingsEvent.Mapping<Block> mapping
            : event.getAllMappings(ForgeRegistries.Keys.BLOCKS)) {
            if (isOurs(mapping.getKey(), OLD_PIPE)) {
                mapping.remap(LinePipes.NETHERITE_LINE_PIPE.get());
            }
        }
        for (MissingMappingsEvent.Mapping<Item> mapping
            : event.getAllMappings(ForgeRegistries.Keys.ITEMS)) {
            ResourceLocation key = mapping.getKey();
            if (isOurs(key, OLD_PIPE)) {
                mapping.remap(LinePipes.NETHERITE_LINE_PIPE_ITEM.get());
            } else if (isOurs(key, OLD_PORT)) {
                mapping.remap(LinePipes.NETHERITE_PORT.get());
            }
        }
    }

    private static boolean isOurs(ResourceLocation key, String path) {
        return LinePipes.MOD_ID.equals(key.getNamespace()) && path.equals(key.getPath());
    }
}
