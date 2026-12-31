package com.connie.linepipes;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;

/**
 * Enlaces de bloque y plantillas de geometria de las tuberias (solo cliente).
 *
 * <p>Lee {@code assets/linepipes/model_bindings.json}: cada bloque declara su
 * tipo de comportamiento, la geometria compartida, las ranuras de textura
 * (sustituyendo a las texturas centinela de las plantillas) y sus paletas por
 * metal, etapa de oxidacion o tier inalambrico. Asi no hay un modelo JSON por
 * bloque/direccion/sentido y el cliente no hornea miles de multipart.
 */
@OnlyIn(Dist.CLIENT)
final class PipeModelBindings {
    record Geometry(Map<String, String> slots, Map<String, String> parts) {
    }

    record BlockDef(String kind, String geom, String paletteProperty,
                    Map<String, Map<String, String>> palettes) {
    }

    private static Map<String, Geometry> geometries;
    private static Map<String, BlockDef> blocks;
    private static Map<String, Map<Integer, Map<String, String>>> couplingTextures;
    private static boolean liquidPlaceholderMetal;

    private PipeModelBindings() {
    }

    static synchronized void load() {
        if (geometries != null && blocks != null) {
            return;
        }
        try (InputStream in = PipeModelBindings.class.getResourceAsStream(
                "/assets/linepipes/model_bindings.json")) {
            if (in == null) {
                throw new IllegalStateException("Falta assets/linepipes/model_bindings.json");
            }
            JsonObject root = JsonParser.parseReader(
                    new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
            Map<String, Geometry> geomMap = new LinkedHashMap<>();
            for (Map.Entry<String, JsonElement> entry : root.getAsJsonObject("geometries").entrySet()) {
                JsonObject object = entry.getValue().getAsJsonObject();
                Map<String, String> slots = new LinkedHashMap<>();
                for (Map.Entry<String, JsonElement> slot : object.getAsJsonObject("slots").entrySet()) {
                    slots.put(slot.getKey(), slot.getValue().getAsString());
                }
                Map<String, String> parts = new LinkedHashMap<>();
                for (Map.Entry<String, JsonElement> part : object.getAsJsonObject("parts").entrySet()) {
                    parts.put(part.getKey(), part.getValue().getAsString());
                }
                geomMap.put(entry.getKey(), new Geometry(
                        Collections.unmodifiableMap(slots), Collections.unmodifiableMap(parts)));
            }
            Map<String, BlockDef> blockMap = new LinkedHashMap<>();
            for (Map.Entry<String, JsonElement> entry : root.getAsJsonObject("blocks").entrySet()) {
                JsonObject object = entry.getValue().getAsJsonObject();
                String paletteProperty = object.has("palette_property")
                        ? object.get("palette_property").getAsString() : null;
                Map<String, Map<String, String>> palettes = new LinkedHashMap<>();
                for (Map.Entry<String, JsonElement> pal : object.getAsJsonObject("palettes").entrySet()) {
                    Map<String, String> slots = new LinkedHashMap<>();
                    for (Map.Entry<String, JsonElement> slot : pal.getValue().getAsJsonObject().entrySet()) {
                        slots.put(slot.getKey(), slot.getValue().getAsString());
                    }
                    palettes.put(pal.getKey(), Collections.unmodifiableMap(slots));
                }
                blockMap.put(entry.getKey(), new BlockDef(
                        object.get("kind").getAsString(), object.get("geom").getAsString(),
                        paletteProperty, Collections.unmodifiableMap(palettes)));
            }
            Map<String, Map<Integer, Map<String, String>>> couplingMap = new LinkedHashMap<>();
            boolean placeholderMetal = false;
            if (root.has("couplings") && root.get("couplings").isJsonObject()) {
                for (Map.Entry<String, JsonElement> family
                    : root.getAsJsonObject("couplings").entrySet()) {
                    if (!family.getValue().isJsonObject()) {
                        continue;
                    }
                    JsonObject familyObject = family.getValue().getAsJsonObject();
                    if ("liquid".equals(family.getKey())
                        && familyObject.has("placeholder_metal")) {
                        placeholderMetal = familyObject.get("placeholder_metal").getAsBoolean();
                    }
                    if (!familyObject.has("tiers") || !familyObject.get("tiers").isJsonObject()) {
                        continue;
                    }
                    Map<Integer, Map<String, String>> tiers = new LinkedHashMap<>();
                    for (Map.Entry<String, JsonElement> tier
                        : familyObject.getAsJsonObject("tiers").entrySet()) {
                        if (!tier.getValue().isJsonObject()) {
                            continue;
                        }
                        Map<String, String> fields = new LinkedHashMap<>();
                        for (Map.Entry<String, JsonElement> field
                            : tier.getValue().getAsJsonObject().entrySet()) {
                            if (field.getValue().isJsonPrimitive()
                                && field.getValue().getAsJsonPrimitive().isString()) {
                                fields.put(field.getKey(), field.getValue().getAsString());
                            }
                        }
                        try {
                            tiers.put(Integer.parseInt(tier.getKey()),
                                Collections.unmodifiableMap(fields));
                        } catch (NumberFormatException ignored) {
                            // clave de tier no numerica: se ignora
                        }
                    }
                    couplingMap.put(family.getKey(), Collections.unmodifiableMap(tiers));
                }
            }
            geometries = Collections.unmodifiableMap(geomMap);
            blocks = Collections.unmodifiableMap(blockMap);
            couplingTextures = Collections.unmodifiableMap(couplingMap);
            liquidPlaceholderMetal = placeholderMetal;
        } catch (Exception exception) {
            throw new IllegalStateException("No se pudieron leer los enlaces de modelos de LinePipes", exception);
        }
    }

    static Map<String, Geometry> geometries() {
        load();
        return geometries;
    }

    static Map<String, BlockDef> blocks() {
        load();
        return blocks;
    }

    /** Textura de paleta del acople (por familia y tier), configurable en model_bindings.json. */
    static String couplingTexture(String family, int tier) {
        return couplingSlotTexture(family, tier, "texture");
    }

    /** Ranura de textura del acople: texture, inner, band o rim. */
    static String couplingSlotTexture(String family, int tier, String slot) {
        load();
        Map<Integer, Map<String, String>> tiers = couplingTextures.get(family);
        if (tiers != null) {
            Map<String, String> fields = tiers.get(tier);
            if (fields != null) {
                String texture = fields.get(slot);
                if (texture != null) {
                    return texture;
                }
            }
        }
        return couplingTextureDefault(family, slot);
    }

    private static String couplingTextureDefault(String family, String slot) {
        if (!"texture".equals(slot)) {
            return "linepipes:block/port_collar";
        }
        return "liquid".equals(family)
            ? "linepipes:block/liquid_copper_pipe_frame" : "linepipes:block/port_collar";
    }

    /** True solo si model_bindings.json marca aun el placeholder metalico antiguo. */
    static boolean liquidCouplingPlaceholder() {
        load();
        return liquidPlaceholderMetal;
    }

    /** Todas las ubicaciones de plantilla que el cliente debe hornear una sola vez. */
    static Set<String> templateLocations() {
        Set<String> result = new LinkedHashSet<>();
        for (Geometry geometry : geometries().values()) {
            result.addAll(geometry.parts().values());
        }
        return result;
    }
}
