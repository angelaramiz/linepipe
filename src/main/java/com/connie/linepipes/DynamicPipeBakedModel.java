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
 * <p>Las plantillas de geometria se hornean una unica vez y este modelo
 * compone sus quads segun el BlockState. Items/Ender/Adaptador: nucleo, brazos
 * en caras conectadas, con H8-F7 ocultando la tapa interna y recortando 1
 * texel del borde claro en el extremo exterior de las caras laterales.
 * Liquidos H8-F9: placas metalicas cerradas (sin vidrio, ventana ni slime);
 * el nucleo, los brazos y la tapa de boca se proyectan en UV sobre la cara
 * completa del bloque para que la union sea continua, y las bocas muestran el
 * marco grueso y el hueco oscuro por canal (1/2/4/6/9).
 */
@OnlyIn(Dist.CLIENT)
final class DynamicPipeBakedModel implements IDynamicBakedModel {
    enum Kind { PIPE, WIRELESS, LIQUID1, LIQUID_BUNDLE, ADAPTER }

    /** Rotaciones de la tapa de boca base (sur) a las 6 caras. */
    private enum Rotation { NONE, ROT_180, ROT_EAST, ROT_WEST, ROT_UP, ROT_DOWN }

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
        if (kind == Kind.LIQUID1 || kind == Kind.LIQUID_BUNDLE) {
            addLiquid(out, state, paletteKey);
            return out;
        }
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
            default -> {
            }
        }
        return out;
    }

    /** H8-F9: placas metalicas cerradas; nucleo, brazos y tapas de boca. */
    private void addLiquid(List<BakedQuad> out, BlockState state, String paletteKey) {
        int connectionMask = 0;
        int connectedCount = 0;
        Direction onlyConnected = null;
        for (Direction direction : Direction.values()) {
            ArmState arm = state.getValue(LiquidPipeBlock.ARMS.get(direction));
            if (arm.connected()) {
                connectionMask |= 1 << direction.ordinal();
                connectedCount++;
                onlyConnected = direction;
            }
        }
        int tipMask = 0;
        if (connectedCount == 0) {
            tipMask = (1 << Direction.NORTH.ordinal()) | (1 << Direction.SOUTH.ordinal());
        } else if (connectedCount == 1 && onlyConnected != null) {
            tipMask = 1 << onlyConnected.getOpposite().ordinal();
        }
        int stateKey = connectionMask | (tipMask << 6);
        int skipMask = connectionMask | tipMask;
        add(out, paletteKey, "core", false, Rotation.NONE, stateKey, skipMask);
        for (Direction direction : Direction.values()) {
            if ((connectionMask & (1 << direction.ordinal())) != 0) {
                add(out, paletteKey, "arm_" + direction.getName(), false, Rotation.NONE,
                    stateKey, 0);
            }
        }
        for (Direction direction : Direction.values()) {
            if ((tipMask & (1 << direction.ordinal())) != 0) {
                add(out, paletteKey, "tip", false, tipRotation(direction), stateKey, 0);
            }
        }
    }

    private static Rotation tipRotation(Direction direction) {
        return switch (direction) {
            case SOUTH -> Rotation.NONE;
            case NORTH -> Rotation.ROT_180;
            case EAST -> Rotation.ROT_EAST;
            case WEST -> Rotation.ROT_WEST;
            case UP -> Rotation.ROT_UP;
            case DOWN -> Rotation.ROT_DOWN;
        };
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
        add(out, paletteKey, part, in, rotation, -1, 0);
    }

    private void add(List<BakedQuad> out, String paletteKey, String part, boolean in,
                     Rotation rotation, int liquidStateKey, int skipMask) {
        String cacheKey = paletteKey + '|' + part + '|' + (in ? '1' : '0') + '|'
            + rotation.ordinal() + '|' + liquidStateKey + '|' + skipMask;
        List<BakedQuad> quads = quadCache.get(cacheKey);
        if (quads == null) {
            List<BakedQuad> built = buildQuads(paletteKey, part, in, rotation,
                liquidStateKey, skipMask);
            List<BakedQuad> previous = quadCache.putIfAbsent(cacheKey, built);
            quads = previous == null ? built : previous;
        }
        out.addAll(quads);
    }

    private record LiquidUv(float low, float high, int connectionMask) {
    }

    private LiquidUv liquidUv(int stateKey) {
        if (stateKey < 0) {
            return null;
        }
        float low = 5.45F;
        float high = 10.55F;
        if (block instanceof LiquidPipeBlock liquid) {
            low = liquid.thickness().low();
            high = liquid.thickness().high();
        }
        return new LiquidUv(low, high, stateKey & 63);
    }

    private List<BakedQuad> buildQuads(String paletteKey, String part, boolean in, Rotation rotation,
                                       int liquidStateKey, int skipMask) {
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
        LiquidUv liquidUv = liquidUv(liquidStateKey);
        for (BakedQuad quad : raw) {
            if ("core".equals(part) && skipMask != 0
                && (skipMask & (1 << quad.getDirection().ordinal())) != 0) {
                continue;
            }
            BakedQuad rotated = rotation == Rotation.NONE ? quad : rotate(quad, rotation);
            String slot = slotBySentinel.get(quad.getSprite().contents().name().toString());
            // H8-F7: la tapa #cap del extremo del brazo cae en la junta entre dos
            // bloques conectados; es una cara interna y no debe dibujarse.
            if (armPart && "cap".equals(slot)) {
                continue;
            }
            result.add(retexture(rotated, palette, in,
                armPart && "side".equals(slot) ? armOut : null, liquidUv));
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

    private BakedQuad retexture(BakedQuad quad, Map<String, String> palette, boolean in,
                                Direction armSideOut, LiquidUv liquidUv) {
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
        // 1.3.1: las plantillas usan el orden de vertices de PipeGeoModels
        // (west/east con Z invertida). El horno vanilla de modelos usa FaceInfo
        // con el orden opuesto en esas dos caras; se compensa con 180 grados en
        // las caras laterales west/east de los brazos (las unicas #side que
        // caen en esos planos; los brazos E/W no tienen #side en west/east).
        boolean geoFlip = "side".equals(slot)
            && (quad.getDirection() == Direction.WEST || quad.getDirection() == Direction.EAST);
        boolean flip = (in && "side".equals(slot)) ^ geoFlip;
        boolean projectPlate = liquidUv != null && "frame".equals(slot);
        for (int vertex = 0; vertex < 4; vertex++) {
            int uv = vertex * 8 + 4;
            if (projectPlate) {
                int base = vertex * 8;
                float px = Float.intBitsToFloat(source[base]) * 16.0F;
                float py = Float.intBitsToFloat(source[base + 1]) * 16.0F;
                float pz = Float.intBitsToFloat(source[base + 2]) * 16.0F;
                int conn = liquidUv.connectionMask();
                float minX = (conn & (1 << Direction.WEST.ordinal())) != 0 ? 0.0F : liquidUv.low();
                float maxX = (conn & (1 << Direction.EAST.ordinal())) != 0 ? 16.0F : liquidUv.high();
                float minY = (conn & (1 << Direction.DOWN.ordinal())) != 0 ? 0.0F : liquidUv.low();
                float maxY = (conn & (1 << Direction.UP.ordinal())) != 0 ? 16.0F : liquidUv.high();
                float minZ = (conn & (1 << Direction.NORTH.ordinal())) != 0 ? 0.0F : liquidUv.low();
                float maxZ = (conn & (1 << Direction.SOUTH.ordinal())) != 0 ? 16.0F : liquidUv.high();
                float mu = project(px, minX, maxX);
                float mv = project(py, minY, maxY);
                float mz = project(pz, minZ, maxZ);
                float u;
                float v;
                switch (quad.getDirection().getAxis()) {
                    case X -> {
                        u = mz;
                        v = 16.0F - mv;
                    }
                    case Y -> {
                        u = mu;
                        v = mz;
                    }
                    default -> {
                        u = mu;
                        v = 16.0F - mv;
                    }
                }
                vertices[uv] = Float.floatToRawIntBits(newSprite.getU(u));
                vertices[uv + 1] = Float.floatToRawIntBits(newSprite.getV(v));
                continue;
            }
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

    private static float project(float value, float min, float max) {
        if (max <= min + 1e-5F) {
            return 0.0F;
        }
        return Math.max(0.0F, Math.min(16.0F, (value - min) * 16.0F / (max - min)));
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
                case ROT_180 -> {
                    nx = 1.0F - x;
                    nz = 1.0F - z;
                }
                case ROT_EAST -> {
                    nx = z;
                    nz = 1.0F - x;
                }
                case ROT_WEST -> {
                    nx = 1.0F - z;
                    nz = x;
                }
                case ROT_UP -> {
                    ny = z;
                    nz = 1.0F - y;
                }
                case ROT_DOWN -> {
                    ny = 1.0F - z;
                    nz = y;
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
            case ROT_180 -> {
                nx = -x;
                nz = -z;
            }
            case ROT_EAST -> {
                nx = z;
                nz = -x;
            }
            case ROT_WEST -> {
                nx = -z;
                nz = x;
            }
            case ROT_UP -> {
                ny = z;
                nz = -y;
            }
            case ROT_DOWN -> {
                ny = -z;
                nz = y;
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
