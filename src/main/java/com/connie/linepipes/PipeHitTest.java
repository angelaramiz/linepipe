package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Hit-test comun (H7-F2) entre las cajas del nucleo, los brazos conectados y
 * los puertos instalados de una tuberia (items, Ender y liquidos). Convierte
 * el punto de impacto de {@link BlockHitResult} o {@link UseOnContext} a
 * coordenadas locales del bloque y devuelve que parte se apunto y su
 * direccion.
 *
 * <p>La prioridad es puerto (caja visible de collar+banda), brazo conectado y
 * nucleo. Las cajas del brazo y del nucleo usan las mismas dimensiones que las
 * formas de seleccion/colision de {@link PipeBlock} y {@link LiquidPipeBlock};
 * los puertos usan {@link PipePortShapes}.
 */
public final class PipeHitTest {
    public enum Part {
        NONE, CORE, ARM, PORT, COUPLING
    }

    public record Hit(Part part, @Nullable Direction direction) {
        public boolean isPort() {
            return part == Part.PORT && direction != null;
        }

        public boolean isCoupling() {
            return part == Part.COUPLING && direction != null;
        }

        public boolean isArm() {
            return part == Part.ARM && direction != null;
        }

        public boolean isCore() {
            return part == Part.CORE;
        }

        public boolean isNone() {
            return part == Part.NONE;
        }
    }

    private static final Hit NONE = new Hit(Part.NONE, null);

    private PipeHitTest() {
    }

    /** Hit-test a partir del resultado de raycast del bloque. */
    public static Hit test(BlockState state, BlockGetter level, BlockPos pos, BlockHitResult hit) {
        return test(state, level, pos, hit.getLocation(), hit.getDirection());
    }

    /** Hit-test a partir del contexto de uso del item (equivalente de UseOnContext). */
    public static Hit test(BlockState state, UseOnContext context) {
        return test(state, context.getLevel(), context.getClickedPos(),
            context.getClickLocation(), context.getClickedFace());
    }

    /** Hit-test con punto de impacto absoluto y cara pulsada. */
    public static Hit test(BlockState state, @Nullable BlockGetter level, BlockPos pos,
                           Vec3 worldLocation, @Nullable Direction clickedFace) {
        if (worldLocation == null) {
            return NONE;
        }
        float lx = (float) ((worldLocation.x - pos.getX()) * 16.0D);
        float ly = (float) ((worldLocation.y - pos.getY()) * 16.0D);
        float lz = (float) ((worldLocation.z - pos.getZ()) * 16.0D);
        return testLocal(state, level, pos, lx, ly, lz, clickedFace);
    }

    /** Hit-test en pixeles locales 0..16 (util para pruebas y diagnostico). */
    public static Hit testLocal(BlockState state, @Nullable BlockGetter level, BlockPos pos,
                                float xPx, float yPx, float zPx,
                                @Nullable Direction clickedFace) {
        PipeThickness thickness;
        boolean liquid;
        int portMask;
        if (state.getBlock() instanceof PipeBlock pipe) {
            thickness = pipe.thickness();
            liquid = false;
            portMask = level != null && level.getBlockEntity(pos) instanceof PipeBlockEntity entity
                ? entity.portMask() : 0;
        } else if (state.getBlock() instanceof LiquidPipeBlock liquidPipe) {
            thickness = liquidPipe.thickness();
            liquid = true;
            portMask = level != null && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity entity
                ? entity.portMask() : 0;
        } else {
            return NONE;
        }
        // 0. Acoples instalados en la cara (H8): reductor/collar real.
        for (Direction direction : Direction.values()) {
            if (!liquid) {
                if (PipeCouplings.activeItemTier(level, pos, direction) > 0) {
                    PipeThickness neighbor = level == null ? null
                        : PipeCouplings.neighborItemThickness(level, pos, direction);
                    java.util.List<float[]> boxes = PipeCouplingShapes.itemBoxes(thickness,
                        neighbor == null ? thickness : neighbor, direction);
                    for (float[] box : boxes) {
                        if (contains(box, xPx, yPx, zPx)) {
                            return new Hit(Part.COUPLING, direction);
                        }
                    }
                }
            } else if (PipeCouplings.activeLiquidTier(level, pos, direction) > 0) {
                PipeThickness neighbor = level == null ? null
                    : PipeCouplings.neighborLiquidThickness(level, pos, direction);
                java.util.List<float[]> boxes = PipeCouplingShapes.liquidBoxes(thickness,
                    neighbor == null ? thickness : neighbor, direction);
                for (float[] box : boxes) {
                    if (contains(box, xPx, yPx, zPx)) {
                        return new Hit(Part.COUPLING, direction);
                    }
                }
            }
        }
        // 1. Puertos instalados: caja visible (collar+banda escalados).
        for (Direction direction : Direction.values()) {
            if ((portMask & (1 << direction.ordinal())) != 0
                && PipePortShapes.contains(direction, thickness, xPx, yPx, zPx)) {
                return new Hit(Part.PORT, direction);
            }
        }
        boolean bundle = liquid && thickness != PipeThickness.NORMAL;
        // 2. Brazos conectados en su direccion real.
        for (Direction direction : Direction.values()) {
            if (!isArmConnected(state, direction)) {
                continue;
            }
            float[] arm = armBox(direction, thickness, bundle);
            if (contains(arm, xPx, yPx, zPx)) {
                return new Hit(Part.ARM, direction);
            }
        }
        // 3. Nucleo.
        float[] core = coreBox(thickness, bundle);
        if (contains(core, xPx, yPx, zPx)) {
            return new Hit(Part.CORE, clickedFace);
        }
        // El rayo puede caer en el borde exacto de la forma de seleccion;
        // se conserva la cara pulsada como parte apuntada del nucleo.
        return clickedFace == null ? NONE : new Hit(Part.CORE, clickedFace);
    }

    public static boolean isArmConnected(BlockState state, Direction direction) {
        if (state.getBlock() instanceof PipeBlock) {
            return state.getValue(PipeBlock.CONNECTIONS.get(direction));
        }
        if (state.getBlock() instanceof LiquidPipeBlock) {
            return state.getValue(LiquidPipeBlock.ARMS.get(direction)).connected();
        }
        return false;
    }

    public static int portMask(@Nullable BlockGetter level, BlockPos pos) {
        if (level == null) {
            return 0;
        }
        if (level.getBlockEntity(pos) instanceof PipeBlockEntity pipe) {
            return pipe.portMask();
        }
        if (level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity liquid) {
            return liquid.portMask();
        }
        return 0;
    }

    /** Caja del nucleo en pixeles 0..16: [minX,minY,minZ,maxX,maxY,maxZ]. */
    public static float[] coreBox(PipeThickness thickness, boolean bundle) {
        if (!bundle) {
            float low = thickness.low();
            float high = thickness.high();
            return new float[] {low, low, low, high, high, high};
        }
        BundleDims dims = bundleDims(thickness);
        return new float[] {dims.x0, dims.y0, dims.z0, dims.x1, dims.y1, dims.z1};
    }

    /** Caja de un brazo en pixeles 0..16. */
    public static float[] armBox(Direction direction, PipeThickness thickness, boolean bundle) {
        if (!bundle) {
            float low = thickness.low();
            float high = thickness.high();
            return switch (direction) {
                case NORTH -> new float[] {low, low, 0, high, high, low};
                case SOUTH -> new float[] {low, low, high, high, high, 16};
                case WEST -> new float[] {0, low, low, low, high, high};
                case EAST -> new float[] {high, low, low, 16, high, high};
                case DOWN -> new float[] {low, 0, low, high, low, high};
                case UP -> new float[] {low, high, low, high, 16, high};
            };
        }
        BundleDims d = bundleDims(thickness);
        return switch (direction) {
            case NORTH -> new float[] {d.x0 - d.b, d.y0 - d.b, 0, d.x1 + d.b, d.y1 + d.b, d.z0};
            case SOUTH -> new float[] {d.x0 - d.b, d.y0 - d.b, d.z1, d.x1 + d.b, d.y1 + d.b, 16};
            case WEST -> new float[] {0, d.y0 - d.b, d.z0 - d.b, d.x0, d.y1 + d.b, d.z1 + d.b};
            case EAST -> new float[] {d.x1, d.y0 - d.b, d.z0 - d.b, 16, d.y1 + d.b, d.z1 + d.b};
            case DOWN -> new float[] {d.x0 - d.b, 0, d.bz0 - d.b, d.x1 + d.b, d.y0, d.bz1 + d.b};
            case UP -> new float[] {d.x0 - d.b, d.y1, d.bz0 - d.b, d.x1 + d.b, 16, d.bz1 + d.b};
        };
    }

    public static boolean contains(float[] box, float x, float y, float z) {
        return x >= box[0] - 1e-3F && x <= box[3] + 1e-3F
            && y >= box[1] - 1e-3F && y <= box[4] + 1e-3F
            && z >= box[2] - 1e-3F && z <= box[5] + 1e-3F;
    }

    private static final class BundleDims {
        float x0;
        float x1;
        float y0;
        float y1;
        float z0;
        float z1;
        float bz0;
        float bz1;
        float b;
    }

    private static BundleDims bundleDims(PipeThickness thickness) {
        int cols;
        int rows;
        switch (thickness) {
            case WIDE -> {
                cols = 2;
                rows = 1;
            }
            case HUGE -> {
                cols = 2;
                rows = 2;
            }
            case COLOSSAL -> {
                cols = 3;
                rows = 2;
            }
            default -> {
                cols = 3;
                rows = 3;
            }
        }
        float tube = 4.2F;
        float gap = 1.0F;
        float bulge = 0.02F;
        float wx = cols * tube + (cols - 1) * gap;
        float hy = rows * tube + (rows - 1) * gap;
        BundleDims d = new BundleDims();
        d.x0 = 8.0F - wx / 2.0F;
        d.x1 = 8.0F + wx / 2.0F;
        d.y0 = 8.0F - hy / 2.0F;
        d.y1 = 8.0F + hy / 2.0F;
        d.z0 = d.x0;
        d.z1 = d.x1;
        d.bz0 = 8.0F - hy / 2.0F;
        d.bz1 = 8.0F + hy / 2.0F;
        d.b = bulge;
        return d;
    }

    /** Direccion normalizada para una cara pulsada (nunca null si hay cara). */
    public static Direction coreDirection(Hit hit, @Nullable Direction clickedFace) {
        if (hit.direction() != null) {
            return hit.direction();
        }
        return clickedFace == null ? Direction.NORTH : clickedFace;
    }

    /** Construye una caja VoxelShape (para pruebas/diagnostico) de un arreglo [0..16]. */
    public static net.minecraft.world.phys.shapes.VoxelShape toVoxelShape(float[] box) {
        return Block.box(box[0], box[1], box[2], box[3], box[4], box[5]);
    }
}
