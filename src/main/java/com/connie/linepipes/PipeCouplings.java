package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Reglas compartidas de los modulos de acople (H8-F1 items, H8-F2 liquidos).
 *
 * <p>Un acople se instala en la cara de una tuberia que toca otra tuberia de
 * la misma familia (items/Ender o liquidos) y une ambas caras de forma
 * simetrica. El tier limita el grosor maximo de los dos lados:
 *
 * <ul>
 *   <li>Items: T1 hasta 2x, T2 hasta 4x, T3 hasta 8x.</li>
 *   <li>Liquidos: T1 hasta 2x, T2 hasta 4x, T3 hasta 8x, T4 hasta 16x.</li>
 * </ul>
 *
 * <p>Todos los tiers unen metales distintos y/o grosores distintos. Basta un
 * modulo por union: se guarda en la tuberia donde se instalo, en la cara hacia
 * la vecina, y ambos lados consultan la misma union activa.
 */
public final class PipeCouplings {
    public static final int MAX_ITEM_TIER = 3;
    public static final int MAX_LIQUID_TIER = 4;

    private PipeCouplings() {
    }

    public static boolean validTier(boolean liquid, int tier) {
        return tier >= 1 && tier <= (liquid ? MAX_LIQUID_TIER : MAX_ITEM_TIER);
    }

    /** Ordinal maximo de PipeThickness que permite el tier (T1=1 -> 2x, etc.). */
    public static int maxThicknessOrdinal(int tier) {
        return Math.max(0, Math.min(PipeThickness.values().length - 1, tier));
    }

    /** True si el grosor cabe en el limite del tier. */
    public static boolean tierFits(int tier, PipeThickness thickness) {
        return validTier(false, tier) && thickness != null && thickness.ordinal() <= tier;
    }

    public static String tierId(int tier) {
        return "t" + Math.max(0, tier);
    }

    /** True si la posicion puede consultarse sin forzar la carga de un chunk en servidor. */
    private static boolean chunkLoaded(BlockGetter level, BlockPos pos) {
        return !(level instanceof Level world) || world.isLoaded(pos);
    }

    /** Tier activo del acople de items en la cara de una tuberia (0 si no hay). */
    public static int activeItemTier(@Nullable BlockGetter level, BlockPos pos, Direction face) {
        if (level == null || pos == null || face == null) {
            return 0;
        }
        BlockPos neighborPos = pos.relative(face);
        if (!chunkLoaded(level, neighborPos)) {
            return 0;
        }
        BlockState state = level.getBlockState(pos);
        int own = 0;
        if (chunkLoaded(level, pos) && level.getBlockEntity(pos) instanceof PipeBlockEntity ownBe) {
            own = ownBe.couplingTier(face);
        }
        int neighborTier = 0;
        if (level.getBlockEntity(neighborPos) instanceof PipeBlockEntity otherBe) {
            neighborTier = otherBe.couplingTier(face.getOpposite());
        }
        BlockState neighborState = level.getBlockState(neighborPos);
        int tier = own > 0 ? own : neighborTier;
        if (!validTier(false, tier)) {
            return 0;
        }
        if (!(state.getBlock() instanceof PipeBlock ownPipe)) {
            return 0;
        }
        if (!tierFits(tier, ownPipe.thickness())) {
            return 0;
        }
        if (neighborState != null && neighborState.getBlock() instanceof PipeBlock otherPipe) {
            if (!tierFits(tier, otherPipe.thickness())) {
                return 0;
            }
        } else if (own <= 0) {
            return 0;
        }
        return tier;
    }

    /** Tier activo del acople de liquidos en la cara de una tuberia (0 si no hay). */
    public static int activeLiquidTier(@Nullable BlockGetter level, BlockPos pos, Direction face) {
        if (level == null || pos == null || face == null) {
            return 0;
        }
        BlockPos neighborPos = pos.relative(face);
        if (!chunkLoaded(level, neighborPos)) {
            return 0;
        }
        BlockState state = level.getBlockState(pos);
        int own = 0;
        if (chunkLoaded(level, pos) && level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity ownBe) {
            own = ownBe.couplingTier(face);
        }
        int neighborTier = 0;
        if (level.getBlockEntity(neighborPos) instanceof LiquidPipeBlockEntity otherBe) {
            neighborTier = otherBe.couplingTier(face.getOpposite());
        }
        BlockState neighborState = level.getBlockState(neighborPos);
        int tier = own > 0 ? own : neighborTier;
        if (!validTier(true, tier)) {
            return 0;
        }
        if (!(state.getBlock() instanceof LiquidPipeBlock ownPipe)) {
            return 0;
        }
        if (!tierFitsLiquid(tier, ownPipe.thickness())) {
            return 0;
        }
        if (neighborState instanceof BlockState && neighborState.getBlock() instanceof LiquidPipeBlock otherPipe) {
            if (!tierFitsLiquid(tier, otherPipe.thickness())) {
                return 0;
            }
        } else if (own <= 0) {
            return 0;
        }
        return tier;
    }

    public static boolean tierFitsLiquid(int tier, PipeThickness thickness) {
        return validTier(true, tier) && thickness != null && thickness.ordinal() <= tier;
    }

    /** True cuando la union entre dos tuberias de items esta acoplada y es valida. */
    public static boolean itemCoupled(@Nullable BlockGetter level, BlockPos pos, Direction face) {
        if (level == null) {
            return false;
        }
        BlockPos neighborPos = pos.relative(face);
        if (!chunkLoaded(level, neighborPos)
            || !(level.getBlockState(neighborPos).getBlock() instanceof PipeBlock)) {
            return false;
        }
        return activeItemTier(level, pos, face) > 0;
    }

    public static boolean liquidCoupled(@Nullable BlockGetter level, BlockPos pos, Direction face) {
        if (level == null) {
            return false;
        }
        BlockPos neighborPos = pos.relative(face);
        if (!chunkLoaded(level, neighborPos)
            || !(level.getBlockState(neighborPos).getBlock() instanceof LiquidPipeBlock)) {
            return false;
        }
        return activeLiquidTier(level, pos, face) > 0;
    }

    /** Grosor de la tuberia vecina en esa cara, o null si no es de la misma familia. */
    @Nullable
    public static PipeThickness neighborItemThickness(BlockGetter level, BlockPos pos, Direction face) {
        BlockPos neighborPos = pos.relative(face);
        if (!chunkLoaded(level, neighborPos)) {
            return null;
        }
        BlockState state = level.getBlockState(neighborPos);
        if (state.getBlock() instanceof PipeBlock pipe) {
            return pipe.thickness();
        }
        return null;
    }

    @Nullable
    public static PipeThickness neighborLiquidThickness(BlockGetter level, BlockPos pos, Direction face) {
        BlockPos neighborPos = pos.relative(face);
        if (!chunkLoaded(level, neighborPos)) {
            return null;
        }
        BlockState state = level.getBlockState(neighborPos);
        if (state.getBlock() instanceof LiquidPipeBlock pipe) {
            return pipe.thickness();
        }
        return null;
    }

    /** Ticks de despacho naturales de una tuberia de items (Cobre oxidado, Oro 5, resto 10). */
    public static int naturalIntervalTicks(BlockState state, PipeTier tier) {
        if (tier == PipeTier.COPPER) {
            CopperOxidation oxidation = state != null && state.hasProperty(PipeBlock.OXIDATION)
                ? state.getValue(PipeBlock.OXIDATION) : CopperOxidation.NONE;
            return oxidation.cycleTicks();
        }
        return tier == PipeTier.GOLD ? PipeTier.GOLD_IMPULSE_TICKS : LinePipes.TRANSFER_INTERVAL;
    }

    /** Velocidad real de una tuberia de items en items/s (incluye oxidacion y Oro x2). */
    public static double itemPipePerSecond(BlockState state, PipeTier tier, PipeThickness thickness) {
        int perCycle = tier.itemsPerCycleAtThickness(thickness.multiplier());
        int interval = naturalIntervalTicks(state, tier);
        return perCycle * 20.0 / interval;
    }

    /** Velocidad real de una tuberia de liquidos en mB/s por canal (Oro x2). */
    public static double liquidPipePerSecond(PipeTier tier, PipeThickness thickness) {
        return tier.fluidPerSecondAtThickness(thickness.multiplier());
    }
}
