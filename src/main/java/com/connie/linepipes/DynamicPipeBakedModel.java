package com.connie.linepipes;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.block.model.BakedQuad;
import net.minecraft.client.renderer.block.model.ItemOverrides;
import net.minecraft.client.renderer.block.model.ItemTransforms;
import net.minecraft.client.renderer.texture.TextureAtlas;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.model.BakedModel;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.RandomSource;
import net.minecraft.util.StringRepresentable;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;
import net.minecraftforge.client.ChunkRenderTypeSet;
import net.minecraftforge.client.model.IDynamicBakedModel;
import net.minecraftforge.client.model.data.ModelData;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

/**
 * Modelo horneado dinamico de una tuberia LinePipes (solo cliente).
 *
 * <p>Las plantillas de geometria se hornean una unica vez (98 JSON en total) y
 * este modelo compone sus quads segun el BlockState: nucleo siempre, brazos en
 * las caras conectadas con la flecha out/in, tapas en las puntas libres y
 * overlay de flujo en los tramos rectos (misma semantica que el antiguo
 * multipart). Los quads se retexturizan por paleta y se cachean por componente
 * y variante, de modo que no se duplica geometria por metal, direccion ni
 * sentido ni se crea un MultiPartBakedModel por cada uno de los estados.
 */
@OnlyIn(Dist.CLIENT)
final class DynamicPipeBakedModel implements IDynamicBakedModel {
    enum Kind { PIPE, WIRELESS, LIQUID1, LIQUID_BUNDLE, ADAPTER }

    private enum Rotation { NONE, Y90, Y180, Y270, X180 }

    private static final ChunkRenderTypeSet CUTOUT = ChunkRenderTypeSet.of(RenderType.cutout());
    private static final AtomicBoolean FIRST_BUILD_LOGGED = new AtomicBoolean();

    private final Block block;
    private final Kind kind;
    private final Map<String, Map<String, String>> palettes;
    private final Property<?> paletteProperty;
    private final Map<String, String> slotBySentinel;
    private final Map<String, BakedModel> templates;
    private final String particleSlot;
    private final Map<String, List<BakedQuad>> quadCache = new ConcurrentHashMap<>();
    private final Map<String, TextureAtlasSprite> spriteCache = new ConcurrentHashMap<>();
    private volatile TextureAtlasSprite particleIcon;

    DynamicPipeBakedModel(Block block, PipeModelBindings.BlockDef definition,
                          PipeModelBindings.Geometry geometry,
                          Map<String, BakedModel> templates) {
        this.block = block;
        this.kind = Kind.valueOf(definition.kind().toUpperCase(java.util.Locale.ROOT));
        this.palettes = definition.palettes();
        this.paletteProperty = definition.paletteProperty() == null ? null
                : block.getStateDefinition().getProperty(definition.paletteProperty());
        Map<String, String> reverseSlots = new HashMap<>();
        for (Map.Entry<String, String> entry : geometry.slots().entrySet()) {
            reverseSlots.put(entry.getValue(), entry.getKey());
        }
        this.slotBySentinel = Collections.unmodifiableMap(reverseSlots);
        this.templates = templates;
        String slot = "frame";
        Map<String, String> first = palettes.values().iterator().next();
        if (!first.containsKey(slot)) {
            slot = first.keySet().iterator().next();
        }
        this.particleSlot = slot;
    }

    @Override
    public @NotNull List<BakedQuad> getQuads(@Nullable BlockState state, @Nullable Direction side,
                                             @NotNull RandomSource rand, @NotNull ModelData data,
                                             @Nullable RenderType renderType) {
        if (state == null || side != null) {
            return Collections.emptyList();
        }
        String paletteKey = paletteKey(state);
        List<BakedQuad> out = new ArrayList<>(48);
        add(out, paletteKey, "core", false, Rotation.NONE);
        switch (kind) {
            case PIPE, WIRELESS -> {
                for (Direction direction : Direction.values()) {
                    if (state.getValue(PipeBlock.CONNECTIONS.get(direction))) {
                        boolean in = state.getValue(PipeBlock.ARROWS.get(direction)) == FlowArrow.IN;
                        add(out, paletteKey, "arm_" + direction.getName(), in, Rotation.NONE);
                    }
                }
            }
            case ADAPTER -> {
                for (Direction direction : Direction.values()) {
                    if (state.getValue(AdapterBlock.CONNECTIONS.get(direction))) {
                        add(out, paletteKey, "arm_" + direction.getName(), false, Rotation.NONE);
                    }
                }
            }
            case LIQUID1 -> {
                for (Direction direction : Direction.values()) {
                    ArmState arm = state.getValue(LiquidPipeBlock.ARMS.get(direction));
                    if (arm.connected()) {
                        add(out, paletteKey, "arm_" + direction.getName(),
                                arm == ArmState.IN, Rotation.NONE);
                    }
                }
            }
            case LIQUID_BUNDLE -> addLiquidBundle(out, state, paletteKey);
            default -> {
            }
        }
        return out;
    }

    private void addLiquidBundle(List<BakedQuad> out, BlockState state, String paletteKey) {
        ArmState north = state.getValue(LiquidPipeBlock.ARMS.get(Direction.NORTH));
        ArmState south = state.getValue(LiquidPipeBlock.ARMS.get(Direction.SOUTH));
        ArmState east = state.getValue(LiquidPipeBlock.ARMS.get(Direction.EAST));
        ArmState west = state.getValue(LiquidPipeBlock.ARMS.get(Direction.WEST));
        ArmState up = state.getValue(LiquidPipeBlock.ARMS.get(Direction.UP));
        ArmState down = state.getValue(LiquidPipeBlock.ARMS.get(Direction.DOWN));
        ArmState[] arms = {north, south, east, west, up, down};
        int connected = 0;
        for (ArmState arm : arms) {
            if (arm.connected()) {
                connected++;
            }
        }
        for (Direction direction : Direction.values()) {
            ArmState arm = state.getValue(LiquidPipeBlock.ARMS.get(direction));
            if (arm.connected()) {
                add(out, paletteKey, "arm_" + direction.getName(), arm == ArmState.IN, Rotation.NONE);
            }
        }
        // Tapas: bloque aislado (norte y sur) o un unico brazo (punta opuesta).
        if (connected == 0) {
            add(out, paletteKey, "tip_north", false, Rotation.NONE);
            add(out, paletteKey, "tip_south", false, Rotation.NONE);
        } else if (connected == 1) {
            for (Direction direction : Direction.values()) {
                if (state.getValue(LiquidPipeBlock.ARMS.get(direction)).connected()) {
                    add(out, paletteKey, "tip_" + direction.getOpposite().getName(),
                            false, Rotation.NONE);
                }
            }
        }
        // Overlay de flujo: misma seleccion de eje y sentido que el multipart.
        if (!east.connected() && !west.connected() && !up.connected() && !down.connected()) {
            int sign = flowSign(north, south);
            add(out, paletteKey, "flow_z", false, sign < 0 ? Rotation.Y180 : Rotation.NONE);
        } else if (!north.connected() && !south.connected() && !up.connected() && !down.connected()
                && (east.connected() || west.connected())) {
            int sign = flowSign(west, east);
            add(out, paletteKey, "flow_z", false, sign > 0 ? Rotation.Y270 : Rotation.Y90);
        } else if (!north.connected() && !south.connected() && !east.connected() && !west.connected()
                && (up.connected() || down.connected())) {
            int sign = flowSign(down, up);
            add(out, paletteKey, "flow_y", false, sign > 0 ? Rotation.NONE : Rotation.X180);
        }
    }

    /** Mismo sentido que _flow_sign de gen_liquid.py: +1 hacia la cara positiva. */
    private static int flowSign(ArmState negative, ArmState positive) {
        if (positive == ArmState.OUT) {
            return 1;
        }
        if (negative == ArmState.OUT) {
            return -1;
        }
        if (positive == ArmState.IN) {
            return -1;
        }
        if (negative == ArmState.IN) {
            return 1;
        }
        return 1;
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private String paletteKey(BlockState state) {
        if (paletteProperty == null) {
            return palettes.containsKey("default") ? "default" : palettes.keySet().iterator().next();
        }
        Object value = state.getValue((Property) paletteProperty);
        String key = value instanceof StringRepresentable named
                ? named.getSerializedName() : String.valueOf(value);
        return palettes.containsKey(key) ? key : palettes.keySet().iterator().next();
    }

    private void add(List<BakedQuad> out, String paletteKey, String part, boolean in, Rotation rotation) {
        String cacheKey = paletteKey + '|' + part + '|' + (in ? '1' : '0') + '|' + rotation.ordinal();
        List<BakedQuad> quads = quadCache.get(cacheKey);
        if (quads == null) {
            List<BakedQuad> built = buildQuads(paletteKey, part, in, rotation);
            List<BakedQuad> previous = quadCache.putIfAbsent(cacheKey, built);
            quads = previous == null ? built : previous;
        }
        out.addAll(quads);
    }

    private List<BakedQuad> buildQuads(String paletteKey, String part, boolean in, Rotation rotation) {
        BakedModel template = templates.get(part);
        if (template == null) {
            return Collections.emptyList();
        }
        List<BakedQuad> raw = template.getQuads(null, null, RandomSource.create(0L),
                ModelData.EMPTY, null);
        if (raw == null || raw.isEmpty()) {
            raw = template.getQuads(null, null, RandomSource.create(0L));
        }
        if (raw == null || raw.isEmpty()) {
            return Collections.emptyList();
        }
        Map<String, String> palette = palettes.get(paletteKey);
        if (palette == null) {
            palette = palettes.values().iterator().next();
        }
        List<BakedQuad> result = new ArrayList<>(raw.size());
        boolean armPart = part.startsWith("arm_");
        Direction armOut = armPart ? directionFromPart(part) : null;
        for (BakedQuad quad : raw) {
            BakedQuad rotated = rotation == Rotation.NONE ? quad : rotate(quad, rotation);
            String slot = slotBySentinel.get(quad.getSprite().contents().name().toString());
            // H8-F7: la tapa #cap del extremo del brazo cae en la junta entre dos
            // bloques conectados; es una cara interna y no debe dibujarse.
            if (armPart && "cap".equals(slot)) {
                continue;
            }
            result.add(retexture(rotated, palette, in, armPart && "side".equals(slot) ? armOut : null));
        }
        if (FIRST_BUILD_LOGGED.compareAndSet(false, true)) {
            LinePipes.LOGGER.info("LinePipes cliente: primer componente dinamico horneado ({} quads, "
                    + "ranura particle {})", result.size(), particleSlot);
        }
        return Collections.unmodifiableList(result);
    }

    private TextureAtlasSprite sprite(String location) {
        TextureAtlasSprite cached = spriteCache.get(location);
        if (cached != null) {
            return cached;
        }
        TextureAtlas atlas = Minecraft.getInstance().getModelManager()
                .getAtlas(TextureAtlas.LOCATION_BLOCKS);
        TextureAtlasSprite sprite = atlas.getSprite(new ResourceLocation(location));
        spriteCache.put(location, sprite);
        return sprite;
    }

    /** Direccion del brazo a partir del nombre de plantilla, o null si no es un brazo. */
    private static Direction directionFromPart(String part) {
        int underscore = part.indexOf('_');
        if (underscore < 0 || underscore + 1 >= part.length()) {
            return null;
        }
        String name = part.substring(underscore + 1);
        for (Direction direction : Direction.values()) {
            if (direction.getName().equals(name)) {
                return direction;
            }
        }
        return null;
    }

    private BakedQuad retexture(BakedQuad quad, Map<String, String> palette, boolean in) {
        return retexture(quad, palette, in, null);
    }

    private BakedQuad retexture(BakedQuad quad, Map<String, String> palette, boolean in,
                                Direction armSideOut) {
        TextureAtlasSprite oldSprite = quad.getSprite();
        String slot = slotBySentinel.get(oldSprite.contents().name().toString());
        if (slot == null) {
            return quad;
        }
        String target = palette.get(slot);
        if (target == null) {
            return quad;
        }
        TextureAtlasSprite newSprite = sprite(target);
        int[] source = quad.getVertices();
        int[] vertices = source.clone();
        boolean flip = in && "side".equals(slot);
        for (int vertex = 0; vertex < 4; vertex++) {
            int uv = vertex * 8 + 4;
            float u = oldSprite.getUOffset(Float.intBitsToFloat(source[uv]));
            float v = oldSprite.getVOffset(Float.intBitsToFloat(source[uv + 1]));
            if (armSideOut != null) {
                // H8-F7: recorta 1 texel del borde en el extremo exterior del
                // brazo para que el borde claro del cristal no forme una placa
                // en la junta con la tuberia vecina; la union queda continua.
                float along = Float.intBitsToFloat(source[vertex * 8 + armSideOut.getAxis().ordinal()]);
                boolean outer = armSideOut.getAxisDirection() == Direction.AxisDirection.POSITIVE
                        ? along > 0.999F : along < 0.001F;
                if (outer) {
                    if (u > 8.0F) {
                        u = 15.0F;
                    } else if (u < 8.0F) {
                        u = 1.0F;
                    }
                    if (v > 8.0F) {
                        v = 15.0F;
                    } else if (v < 8.0F) {
                        v = 1.0F;
                    }
                }
            }
            if (flip) {
                u = 16.0F - u;
                v = 16.0F - v;
            }
            vertices[uv] = Float.floatToRawIntBits(newSprite.getU(u));
            vertices[uv + 1] = Float.floatToRawIntBits(newSprite.getV(v));
        }
        return new BakedQuad(vertices, quad.getTintIndex(), quad.getDirection(), newSprite,
                quad.isShade(), quad.hasAmbientOcclusion());
    }

    private static BakedQuad rotate(BakedQuad quad, Rotation rotation) {
        int[] source = quad.getVertices();
        int[] vertices = source.clone();
        for (int vertex = 0; vertex < 4; vertex++) {
            int base = vertex * 8;
            float x = Float.intBitsToFloat(source[base]);
            float y = Float.intBitsToFloat(source[base + 1]);
            float z = Float.intBitsToFloat(source[base + 2]);
            float nx = x;
            float ny = y;
            float nz = z;
            switch (rotation) {
                case Y90 -> {
                    nx = 1.0F - z;
                    nz = x;
                }
                case Y180 -> {
                    nx = 1.0F - x;
                    nz = 1.0F - z;
                }
                case Y270 -> {
                    nx = z;
                    nz = 1.0F - x;
                }
                case X180 -> {
                    ny = 1.0F - y;
                    nz = 1.0F - z;
                }
                default -> {
                }
            }
            vertices[base] = Float.floatToRawIntBits(nx);
            vertices[base + 1] = Float.floatToRawIntBits(ny);
            vertices[base + 2] = Float.floatToRawIntBits(nz);
        }
        Direction direction = rotateDirection(quad.getDirection(), rotation);
        int normal = packNormal(direction);
        for (int vertex = 0; vertex < 4; vertex++) {
            vertices[vertex * 8 + 7] = normal;
        }
        return new BakedQuad(vertices, quad.getTintIndex(), direction, quad.getSprite(),
                quad.isShade(), quad.hasAmbientOcclusion());
    }

    private static Direction rotateDirection(Direction direction, Rotation rotation) {
        float x = direction.getStepX();
        float y = direction.getStepY();
        float z = direction.getStepZ();
        float nx = x;
        float ny = y;
        float nz = z;
        switch (rotation) {
            case Y90 -> {
                nx = -z;
                nz = x;
            }
            case Y180 -> {
                nx = -x;
                nz = -z;
            }
            case Y270 -> {
                nx = z;
                nz = -x;
            }
            case X180 -> {
                ny = -y;
                nz = -z;
            }
            default -> {
            }
        }
        if (nx > 0.5F) {
            return Direction.EAST;
        }
        if (nx < -0.5F) {
            return Direction.WEST;
        }
        if (ny > 0.5F) {
            return Direction.UP;
        }
        if (ny < -0.5F) {
            return Direction.DOWN;
        }
        return nz > 0.5F ? Direction.SOUTH : Direction.NORTH;
    }

    private static int packNormal(Direction direction) {
        int x = ((byte) Math.round(direction.getStepX() * 127)) & 0xFF;
        int y = ((byte) Math.round(direction.getStepY() * 127)) & 0xFF;
        int z = ((byte) Math.round(direction.getStepZ() * 127)) & 0xFF;
        return x | (y << 8) | (z << 16);
    }

    @Override
    public boolean useAmbientOcclusion() {
        return true;
    }

    @Override
    public boolean isGui3d() {
        return false;
    }

    @Override
    public boolean usesBlockLight() {
        return true;
    }

    @Override
    public boolean isCustomRenderer() {
        return false;
    }

    @Override
    public TextureAtlasSprite getParticleIcon() {
        TextureAtlasSprite icon = particleIcon;
        if (icon == null) {
            Map<String, String> palette = palettes.values().iterator().next();
            String target = palette.getOrDefault(particleSlot, palette.values().iterator().next());
            icon = sprite(target);
            particleIcon = icon;
        }
        return icon;
    }

    @Override
    public ItemOverrides getOverrides() {
        return ItemOverrides.EMPTY;
    }

    @Override
    public ItemTransforms getTransforms() {
        return ItemTransforms.NO_TRANSFORMS;
    }

    @Override
    public ChunkRenderTypeSet getRenderTypes(@NotNull BlockState state, @NotNull RandomSource rand,
                                             @NotNull ModelData data) {
        return CUTOUT;
    }
}
