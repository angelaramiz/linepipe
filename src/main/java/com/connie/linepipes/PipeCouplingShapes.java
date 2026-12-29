package com.connie.linepipes;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.Direction;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Geometria de los modulos de acople (H8-F3) compartida por seleccion,
 * colision y el renderizador de bloque. Los acoples no tienen bloque propio:
 * el modulo se dibuja sobre la cara de union de cada tuberia.
 *
 * <p>Items: si la tuberia propia es mas delgada que la vecina, se dibuja un
 * reductor escalonado dentro de su cara (una rodaja por cada grosor de la
 * escalera 1x/2x/4x/8x, con la rodaja exterior del tamano de la vecina); si es
 * mas gruesa o igual, un collar del tier alrededor de la cara. Asi la union se
 * ve igual sin importar en que lado se instalo el modulo.
 */
public final class PipeCouplingShapes {
    /** Profundidad del collar/lado mayor (px). */
    public static final float SLEEVE_DEPTH = 2.5F;
    /** Holgura visible del collar por encima del tubo (px). */
    public static final float SLEEVE_BULGE = 0.35F;
    /** Profundidad total del reductor escalonado (px). */
    public static final float REDUCER_DEPTH = 6.0F;

    private static final Map<Integer, List<float[]>> ITEM_BOXES = new HashMap<>();
    private static final VoxelShape[] ITEM_FACE = new VoxelShape[5 * 5 * 6];

    static {
        for (int own = 0; own < PipeThickness.values().length; own++) {
            for (int neighbor = 0; neighbor < PipeThickness.values().length; neighbor++) {
                for (Direction direction : Direction.values()) {
                    List<float[]> boxes = computeItemBoxes(PipeThickness.values()[own],
                        PipeThickness.values()[neighbor], direction);
                    int index = (own * 5 + neighbor) * 6 + direction.ordinal();
                    ITEM_BOXES.put(index, List.copyOf(boxes));
                    ITEM_FACE[index] = shapeOf(boxes);
                }
            }
        }
    }

    private PipeCouplingShapes() {
    }

    /** Cajas del acople de items en la cara propia (pixeles 0..16). */
    public static List<float[]> itemBoxes(PipeThickness own, PipeThickness neighbor, Direction face) {
        int index = (own.ordinal() * 5 + neighbor.ordinal()) * 6 + face.ordinal();
        List<float[]> raw = ITEM_BOXES.get(index);
        List<float[]> out = new ArrayList<>(raw == null ? 0 : raw.size());
        if (raw != null) {
            for (float[] box : raw) {
                out.add(box.clone());
            }
        }
        return out;
    }

    /** Forma de los acoples de items presentes en la mascara de caras. */
    public static VoxelShape itemMaskShape(PipeThickness own, int couplingMask, int[] neighborOrdinals) {
        VoxelShape result = Shapes.empty();
        for (Direction direction : Direction.values()) {
            if ((couplingMask & (1 << direction.ordinal())) == 0) {
                continue;
            }
            int ord = neighborOrdinals == null || direction.ordinal() >= neighborOrdinals.length
                ? own.ordinal() : neighborOrdinals[direction.ordinal()];
            PipeThickness neighbor = PipeThickness.values()[Math.max(0,
                Math.min(PipeThickness.values().length - 1, ord))];
            result = Shapes.or(result, itemFaceShape(own, neighbor, direction));
        }
        return result;
    }

    /** Cajas del acople de liquidos (se completa en H8-F2/F3). */
    public static List<float[]> liquidBoxes(PipeThickness own, PipeThickness neighbor, Direction face) {
        return new ArrayList<>();
    }

    /** Forma de los acoples de liquidos (se completa en H8-F2/F3). */
    public static VoxelShape liquidMaskShape(PipeThickness own, int couplingMask, int[] neighborOrdinals) {
        return Shapes.empty();
    }

    public static VoxelShape itemFaceShape(PipeThickness own, PipeThickness neighbor, Direction face) {
        return ITEM_FACE[(own.ordinal() * 5 + neighbor.ordinal()) * 6 + face.ordinal()];
    }

    private static VoxelShape shapeOf(List<float[]> boxes) {
        VoxelShape result = Shapes.empty();
        for (float[] b : boxes) {
            result = Shapes.or(result, Shapes.box(b[0] / 16F, b[1] / 16F, b[2] / 16F,
                b[3] / 16F, b[4] / 16F, b[5] / 16F));
        }
        return result;
    }

    private static List<float[]> computeItemBoxes(PipeThickness own, PipeThickness neighbor,
                                                   Direction face) {
        List<float[]> boxes = new ArrayList<>();
        if (own.ordinal() < neighbor.ordinal()) {
            int steps = neighbor.ordinal() - own.ordinal() + 1;
            float slice = REDUCER_DEPTH / steps;
            // Rodaja exterior (junto a la cara) del tamano de la vecina; las
            // interiores van bajando hasta el grosor propio.
            for (int k = neighbor.ordinal(); k >= own.ordinal(); k--) {
                float level = neighbor.ordinal() - k;
                float d0 = level * slice;
                float d1 = d0 + slice;
                PipeThickness step = PipeThickness.values()[k];
                boxes.add(boxAlongFace(face, step.low(), step.high(), step.low(), step.high(), d0, d1));
            }
        } else {
            float low = Math.max(0F, own.low() - SLEEVE_BULGE);
            float high = Math.min(16F, own.high() + SLEEVE_BULGE);
            boxes.add(boxAlongFace(face, low, high, low, high, 0F, SLEEVE_DEPTH));
        }
        return boxes;
    }

    /** Construye una caja [minx,miny,minz,maxx,maxy,maxz] en pixeles desde
     *  profundidades medidas desde la cara hacia dentro del bloque. */
    public static float[] boxAlongFace(Direction face, float lowU, float highU,
                                       float lowV, float highV, float d0, float d1) {
        float lo = Math.min(d0, d1);
        float hi = Math.max(d0, d1);
        return switch (face) {
            case EAST -> new float[] {16F - hi, lowU, lowV, 16F - lo, highU, highV};
            case WEST -> new float[] {lo, lowU, lowV, hi, highU, highV};
            case SOUTH -> new float[] {lowU, lowV, 16F - hi, highU, highV, 16F - lo};
            case NORTH -> new float[] {lowU, lowV, lo, highU, highV, hi};
            case UP -> new float[] {lowU, 16F - hi, lowV, highU, 16F - lo, highV};
            case DOWN -> new float[] {lowU, lo, lowV, highU, hi, highV};
        };
    }

    public static float[][] itemBoxesForMask(PipeThickness own, int couplingMask,
                                             int[] neighborThicknessOrdinal) {
        List<float[]> boxes = new ArrayList<>();
        for (Direction direction : Direction.values()) {
            if ((couplingMask & (1 << direction.ordinal())) == 0) {
                continue;
            }
            int ord = neighborThicknessOrdinal == null || direction.ordinal() >= neighborThicknessOrdinal.length
                ? own.ordinal() : neighborThicknessOrdinal[direction.ordinal()];
            PipeThickness neighbor = PipeThickness.values()[Math.max(0,
                Math.min(PipeThickness.values().length - 1, ord))];
            boxes.addAll(itemBoxes(own, neighbor, direction));
        }
        return boxes.toArray(new float[0][]);
    }
}
