package com.connie.linepipes;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.VertexConsumer;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;
import org.joml.Matrix4f;

/**
 * Carga y dibuja plantillas de bloque vanilla (elements/faces) para los
 * accesorios 3D de LinePipes: puertos con boca rehundida y acoples con
 * reductores escalonados. Las plantillas viven en
 * {@code assets/linepipes/models/block/geo/} y se leen una sola vez; cada
 * ranura de textura se resuelve por modelo o por los reemplazos que pasa el
 * renderizador (tier, modo, oxidacion).
 */
@OnlyIn(Dist.CLIENT)
final class PipeGeoModels {
    private static final String MODELS_ROOT = "/assets/linepipes/models/block/geo/";

    /** Esquinas normalizadas (0=from, 1=to por eje) en el orden de FaceInfo. */
    private static final int[][][] VERTICES = {
        {{0, 0, 1}, {0, 0, 0}, {1, 0, 0}, {1, 0, 1}}, // down
        {{0, 1, 0}, {0, 1, 1}, {1, 1, 1}, {1, 1, 0}}, // up
        {{1, 1, 0}, {1, 0, 0}, {0, 0, 0}, {0, 1, 0}}, // north
        {{0, 1, 1}, {0, 0, 1}, {1, 0, 1}, {1, 1, 1}}, // south
        {{0, 1, 1}, {0, 0, 1}, {0, 0, 0}, {0, 1, 0}}, // west
        {{1, 1, 0}, {1, 0, 0}, {1, 0, 1}, {1, 1, 1}}  // east
    };

    private record Face(Direction direction, String texture, float[] uv, int rotation) {
    }

    private record Element(float[] from, float[] to, List<Face> faces) {
    }

    private record Model(Map<String, String> textures, List<Element> elements, float width) {
    }

    private static final Map<String, Model> MODELS = new HashMap<>();
    private static final Map<String, TextureAtlasSprite> SPRITES = new ConcurrentHashMap<>();

    private PipeGeoModels() {
    }

    static synchronized Model model(String name) {
        Model cached = MODELS.get(name);
        if (cached != null) {
            return cached;
        }
        Model parsed = parse(name);
        MODELS.put(name, parsed);
        return parsed;
    }

    private static Model parse(String name) {
        String path = MODELS_ROOT + name + ".json";
        try (InputStream in = PipeGeoModels.class.getResourceAsStream(path)) {
            if (in == null) {
                throw new IllegalStateException("Falta plantilla de accesorio " + name);
            }
            JsonObject root = JsonParser.parseReader(
                new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
            Map<String, String> textures = new HashMap<>();
            if (root.has("textures") && root.get("textures").isJsonObject()) {
                for (Map.Entry<String, JsonElement> entry
                    : root.getAsJsonObject("textures").entrySet()) {
                    textures.put(entry.getKey(), entry.getValue().getAsString());
                }
            }
            List<Element> elements = new ArrayList<>();
            float minX = 16.0F, maxX = 0.0F, minY = 16.0F, maxY = 0.0F, minZ = 16.0F, maxZ = 0.0F;
            if (root.has("elements") && root.get("elements").isJsonArray()) {
                for (JsonElement raw : root.getAsJsonArray("elements")) {
                    JsonObject object = raw.getAsJsonObject();
                    float[] from = vector(object, "from");
                    float[] to = vector(object, "to");
                    minX = Math.min(minX, Math.min(from[0], to[0]));
                    maxX = Math.max(maxX, Math.max(from[0], to[0]));
                    minY = Math.min(minY, Math.min(from[1], to[1]));
                    maxY = Math.max(maxY, Math.max(from[1], to[1]));
                    minZ = Math.min(minZ, Math.min(from[2], to[2]));
                    maxZ = Math.max(maxZ, Math.max(from[2], to[2]));
                    List<Face> faces = new ArrayList<>();
                    if (object.has("faces") && object.get("faces").isJsonObject()) {
                        for (Map.Entry<String, JsonElement> entry
                            : object.getAsJsonObject("faces").entrySet()) {
                            Direction direction = direction(entry.getKey());
                            if (direction == null) {
                                continue;
                            }
                            JsonObject face = entry.getValue().getAsJsonObject();
                            String texture = face.get("texture").getAsString();
                            float[] uv = face.has("uv") ? vector4(face.get("uv"))
                                : new float[] {0.0F, 0.0F, 16.0F, 16.0F};
                            int rotation = face.has("rotation")
                                ? face.get("rotation").getAsInt() : 0;
                            faces.add(new Face(direction, texture, uv, rotation));
                        }
                    }
                    elements.add(new Element(from, to, List.copyOf(faces)));
                }
            }
            float width = Math.max(maxX - minX, Math.max(maxY - minY, maxZ - minZ));
            Model model = new Model(Collections.unmodifiableMap(textures),
                List.copyOf(elements), width);
            if (model.elements().isEmpty()) {
                throw new IllegalStateException("Plantilla de accesorio vacia: " + name);
            }
            return model;
        } catch (Exception exception) {
            throw new IllegalStateException("No se pudo leer la plantilla de accesorio " + name, exception);
        }
    }

    private static float[] vector(JsonObject object, String key) {
        JsonArray array = object.getAsJsonArray(key);
        return new float[] {array.get(0).getAsFloat(), array.get(1).getAsFloat(),
            array.get(2).getAsFloat()};
    }

    private static float[] vector4(JsonElement raw) {
        JsonArray array = raw.getAsJsonArray();
        return new float[] {array.get(0).getAsFloat(), array.get(1).getAsFloat(),
            array.get(2).getAsFloat(), array.get(3).getAsFloat()};
    }

    private static Direction direction(String name) {
        for (Direction direction : Direction.values()) {
            if (direction.getName().equals(name)) {
                return direction;
            }
        }
        return null;
    }

    /**
     * Dibuja la plantilla indicada aplicando reemplazos de ranura
     * (clave sin '#' -> ubicacion completa "linepipes:block/...").
     */
    static void render(VertexConsumer consumer, PoseStack pose, String name,
                       Map<String, String> overrides, int light, int overlay) {
        Model model = model(name);
        PoseStack.Pose last = pose.last();
        Matrix4f matrix = last.pose();
        for (Element element : model.elements()) {
            for (Face face : element.faces()) {
                String symbol = face.texture();
                String location;
                if (symbol.startsWith("#")) {
                    String key = symbol.substring(1);
                    location = overrides.get(key);
                    if (location == null) {
                        location = model.textures().get(key);
                    }
                } else {
                    location = symbol;
                }
                if (location == null) {
                    location = "linepipes:block/port_collar";
                }
                TextureAtlasSprite sprite = sprite(location);
                int rotation = Math.floorMod(face.rotation(), 360) / 90;
                int[][] corners = VERTICES[face.direction().ordinal()];
                float nx = face.direction().getStepX();
                float ny = face.direction().getStepY();
                float nz = face.direction().getStepZ();
                for (int i = 0; i < 4; i++) {
                    int j = (i + rotation) % 4;
                    float u = j == 0 || j == 1 ? face.uv()[0] : face.uv()[2];
                    float v = j == 0 || j == 3 ? face.uv()[1] : face.uv()[3];
                    int[] corner = corners[i];
                    float x = (corner[0] == 0 ? element.from()[0] : element.to()[0]) / 16.0F;
                    float y = (corner[1] == 0 ? element.from()[1] : element.to()[1]) / 16.0F;
                    float z = (corner[2] == 0 ? element.from()[2] : element.to()[2]) / 16.0F;
                    consumer.vertex(matrix, x, y, z)
                        .color(255, 255, 255, 255)
                        .uv(sprite.getU(u), sprite.getV(v))
                        .overlayCoords(overlay)
                        .uv2(light)
                        .normal(last.normal(), nx, ny, nz)
                        .endVertex();
                }
            }
        }
    }

    private static TextureAtlasSprite sprite(String location) {
        TextureAtlasSprite cached = SPRITES.get(location);
        if (cached != null) {
            return cached;
        }
        ResourceLocation resource = ResourceLocation.tryParse(location);
        if (resource == null) {
            resource = new ResourceLocation(LinePipes.MOD_ID, "block/port_collar");
        }
        TextureAtlasSprite sprite = Minecraft.getInstance().getTextureAtlas(TextureAtlas.LOCATION_BLOCKS)
            .apply(resource);
        SPRITES.put(location, sprite);
        return sprite;
    }

    /** Ancho exterior maximo (px) de una plantilla, para escalar el accesorio al grosor del tubo. */
    static float width(String name) {
        return model(name).width();
    }

    /** Escala el accesorio alrededor del centro conservando su labio sobre el tubo. */
    static void scaleToThickness(PoseStack pose, Direction direction, PipeThickness thickness,
                                 float baseWidthPx) {
        float pipeWidth = thickness.high() - thickness.low();
        float lip = Math.max(0.0F, baseWidthPx - PipeThickness.BASE_HALF * 2.0F);
        float target = Math.min(16.0F, Math.max(pipeWidth, pipeWidth + lip));
        float scale = baseWidthPx <= 0.0F ? 1.0F : target / baseWidthPx;
        if (Math.abs(scale - 1.0F) < 1e-4F) {
            return;
        }
        float sx = direction.getAxis() == Direction.Axis.X ? 1.0F : scale;
        float sy = direction.getAxis() == Direction.Axis.Y ? 1.0F : scale;
        float sz = direction.getAxis() == Direction.Axis.Z ? 1.0F : scale;
        pose.translate(0.5D, 0.5D, 0.5D);
        pose.scale(sx, sy, sz);
        pose.translate(-0.5D, -0.5D, -0.5D);
    }
}
