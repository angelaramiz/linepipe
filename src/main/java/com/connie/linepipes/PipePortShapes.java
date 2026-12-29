package com.connie.linepipes;

import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.annotation.Nullable;
import net.minecraft.core.Direction;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Geometria comun (servidor y cliente) de las cajas visibles de un puerto
 * instalado (H7-F2). Reproduce PipePortRenderer.COLLARS y BANDS escaladas en
 * los ejes perpendiculares a la cara por {@code scalePerpendicular} con el
 * factor de ancho del grosor, para que la seleccion y la colision coincidan con
 * lo que se dibuja.
 *
 * <p>Las formas combinadas se guardan en dos caches LRU acotadas (item/Ender y
 * liquidos) de 512 entradas cada una: nunca crecen sin limite aunque se visiten
 * muchos estados/posiciones.
 */
public final class PipePortShapes {
    public static final int CACHE_LIMIT = 512;

    /** Cajas visibles [minX,minY,minZ,maxX,maxY,maxZ] en pixeles 0..16 por cara. */
    private static final Map<Direction, float[][]> COLLARS = new EnumMap<>(Direction.class);
    private static final Map<Direction, float[][]> BANDS = new EnumMap<>(Direction.class);

    static {
        COLLARS.put(Direction.DOWN, new float[][] {{5.15F, 0F, 5.15F}, {10.85F, 2.5F, 10.85F}});
        COLLARS.put(Direction.UP, new float[][] {{5.15F, 13.5F, 5.15F}, {10.85F, 16F, 10.85F}});
        COLLARS.put(Direction.NORTH, new float[][] {{5.15F, 5.15F, 0F}, {10.85F, 10.85F, 2.5F}});
        COLLARS.put(Direction.SOUTH, new float[][] {{5.15F, 5.15F, 13.5F}, {10.85F, 10.85F, 16F}});
        COLLARS.put(Direction.WEST, new float[][] {{0F, 5.15F, 5.15F}, {2.5F, 10.85F, 10.85F}});
        COLLARS.put(Direction.EAST, new float[][] {{13.5F, 5.15F, 5.15F}, {16F, 10.85F, 10.85F}});

        BANDS.put(Direction.DOWN, new float[][] {{4.85F, 1.1F, 4.85F}, {11.15F, 2.9F, 11.15F}});
        BANDS.put(Direction.UP, new float[][] {{4.85F, 13.1F, 4.85F}, {11.15F, 14.9F, 11.15F}});
        BANDS.put(Direction.NORTH, new float[][] {{4.85F, 4.85F, 1.1F}, {11.15F, 11.15F, 2.9F}});
        BANDS.put(Direction.SOUTH, new float[][] {{4.85F, 4.85F, 13.1F}, {11.15F, 11.15F, 14.9F}});
        BANDS.put(Direction.WEST, new float[][] {{1.1F, 4.85F, 4.85F}, {2.9F, 11.15F, 11.15F}});
        BANDS.put(Direction.EAST, new float[][] {{13.1F, 4.85F, 4.85F}, {14.9F, 11.15F, 11.15F}});
    }

    /** Caja (en pixeles 0..16) de cada puerto por direccion, ya escalada. */
    private static final float[][][] PORT_BOXES =
        new float[PipeThickness.values().length][6][];

    /** Union de las cajas de los puertos indicados por mascara (6 bits). */
    private static final VoxelShape[][] PORT_MASKS =
        new VoxelShape[PipeThickness.values().length][64];

    private static final Map<Long, VoxelShape> ITEM_CACHE = lru();
    private static final Map<Long, VoxelShape> LIQUID_CACHE = lru();
    private static final int[] NO_NEIGHBORS = new int[6];

    static {
        for (PipeThickness thickness : PipeThickness.values()) {
            int t = thickness.ordinal();
            float scale = thickness.widthFactor();
            for (Direction direction : Direction.values()) {
                float[] collar = scaleBox(COLLARS.get(direction), direction, scale);
                float[] band = scaleBox(BANDS.get(direction), direction, scale);
                PORT_BOXES[t][direction.ordinal()] = new float[] {
                    Math.min(collar[0], band[0]), Math.min(collar[1], band[1]),
                    Math.min(collar[2], band[2]), Math.max(collar[3], band[3]),
                    Math.max(collar[4], band[4]), Math.max(collar[5], band[5])
                };
            }
            for (int mask = 0; mask < 64; mask++) {
                VoxelShape shape = Shapes.empty();
                for (Direction direction : Direction.values()) {
                    if ((mask & (1 << direction.ordinal())) != 0) {
                        float[] box = PORT_BOXES[t][direction.ordinal()];
                        shape = Shapes.or(shape, Shapes.box(
                            box[0] / 16F, box[1] / 16F, box[2] / 16F,
                            box[3] / 16F, box[4] / 16F, box[5] / 16F));
                    }
                }
                PORT_MASKS[t][mask] = shape;
            }
        }
    }

    private PipePortShapes() {
    }

    private static Map<Long, VoxelShape> lru() {
        return new LinkedHashMap<>(64, 0.75F, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<Long, VoxelShape> eldest) {
                return size() > CACHE_LIMIT;
            }
        };
    }

    /** Escala una caja en los ejes perpendiculares a la cara alrededor de 8 px. */
    private static float[] scaleBox(float[][] box, Direction direction, float scale) {
        float[] a = box[0];
        float[] b = box[1];
        float[] result = new float[6];
        for (int axis = 0; axis < 3; axis++) {
            float lo = Math.min(a[axis], b[axis]);
            float hi = Math.max(a[axis], b[axis]);
            if (direction.getAxis().ordinal() != axis && Math.abs(scale - 1.0F) > 1e-5F) {
                lo = 8.0F + (lo - 8.0F) * scale;
                hi = 8.0F + (hi - 8.0F) * scale;
            }
            result[axis] = lo;
            result[axis + 3] = hi;
        }
        return result;
    }

    /** True si el punto local (en pixeles 0..16) cae dentro de la caja visible del puerto. */
    public static boolean contains(Direction direction, PipeThickness thickness,
                                   float xPx, float yPx, float zPx) {
        float[] box = PORT_BOXES[thickness.ordinal()][direction.ordinal()];
        return xPx >= box[0] - 1e-3F && xPx <= box[3] + 1e-3F
            && yPx >= box[1] - 1e-3F && yPx <= box[4] + 1e-3F
            && zPx >= box[2] - 1e-3F && zPx <= box[5] + 1e-3F;
    }

    /** Caja AABB (unidades de bloque 0..1) del puerto instalado en una cara. */
    public static AABB portAabb(Direction direction, PipeThickness thickness) {
        float[] box = PORT_BOXES[thickness.ordinal()][direction.ordinal()];
        return new AABB(box[0] / 16D, box[1] / 16D, box[2] / 16D,
            box[3] / 16D, box[4] / 16D, box[5] / 16D);
    }

    /** Forma de los puertos de una mascara (6 bits por Direction.ordinal). */
    public static VoxelShape maskShape(PipeThickness thickness, int portMask) {
        return PORT_MASKS[thickness.ordinal()][portMask & 63];
    }

    /**
     * Une la forma base (nucleo + brazos) con las cajas de los puertos
     * instalados usando una cache LRU acotada por familia (item/Ender o
     * liquido). {@code baseKey} identifica la mascara de brazos de la base.
     */
    public static VoxelShape withPorts(VoxelShape base, PipeThickness thickness, int baseMask,
                                       int portMask, boolean liquid) {
        return withPorts(base, thickness, baseMask, portMask, 0, NO_NEIGHBORS, liquid);
    }

    /**
     * Une la forma base con las cajas de puertos y de acoples (H8). La clave de
     * cache incluye la mascara de acoples y el grosor de la tuberia vecina en
     * cada cara; sigue acotada por las LRU de 512 entradas.
     */
    public static VoxelShape withPorts(VoxelShape base, PipeThickness thickness, int baseMask,
                                       int portMask, int couplingMask, int[] neighborThickness,
                                       boolean liquid) {
        int ports = portMask & 63;
        int couplings = couplingMask & 63;
        if (ports == 0 && couplings == 0) {
            return base;
        }
        long neighborKey = 0L;
        if (couplings != 0 && neighborThickness != null) {
            for (int i = 0; i < 6 && i < neighborThickness.length; i++) {
                neighborKey |= (long) ((neighborThickness[i] + 1) & 7) << (i * 3);
            }
        }
        long key = ((long) thickness.ordinal() << 40)
            | ((long) (baseMask & 63) << 34)
            | ((long) ports << 28)
            | ((long) couplings << 22)
            | (neighborKey & 0x3FFFFL);
        Map<Long, VoxelShape> cache = liquid ? LIQUID_CACHE : ITEM_CACHE;
        synchronized (cache) {
            VoxelShape cached = cache.get(key);
            if (cached != null) {
                return cached;
            }
            VoxelShape combined = base;
            if (ports != 0) {
                combined = Shapes.or(combined, PORT_MASKS[thickness.ordinal()][ports]);
            }
            if (couplings != 0) {
                if (liquid) {
                    combined = Shapes.or(combined,
                        PipeCouplingShapes.liquidMaskShape(thickness, couplings, neighborThickness));
                } else {
                    combined = Shapes.or(combined,
                        PipeCouplingShapes.itemMaskShape(thickness, couplings, neighborThickness));
                }
            }
            cache.put(key, combined);
            return combined;
        }
    }

    /** Tamano actual de las caches (para pruebas de memoria acotada). */
    public static int itemCacheSize() {
        synchronized (ITEM_CACHE) {
            return ITEM_CACHE.size();
        }
    }

    public static int liquidCacheSize() {
        synchronized (LIQUID_CACHE) {
            return LIQUID_CACHE.size();
        }
    }

    @Nullable
    public static AABB portAabbOrNull(@Nullable Direction direction, PipeThickness thickness) {
        return direction == null ? null : portAabb(direction, thickness);
    }
}
