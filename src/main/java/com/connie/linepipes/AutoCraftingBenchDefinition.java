package com.connie.linepipes;

/**
 * Parámetros únicos de la banca automática base (H9-F1).
 *
 * <p>Una sola banca, sin variantes por tier: los tiers de banca no están
 * aprobados. Todos los valores de capacidad, tiempo y ranuras viven aquí para
 * poder añadirlos más adelante sin repartirlos por la lógica.
 *
 * <p>Valores elegidos para la única banca:
 * <ul>
 *   <li>cuadrícula fantasma: 9 casillas (3x3);</li>
 *   <li>entrada real: 4 ranuras de hasta 64 ítems (respetando límites menores
 *       de cada ítem) y como máximo 64 por ingrediente distinto;</li>
 *   <li>salida real: 2 ranuras de hasta 64 ítems (resultado y contenedores
 *       restantes de una receta, agrupados por tipo);</li>
 *   <li>tiempo de fabricación: 10 ticks (0,5 s) por crafteo;</li>
 *   <li>recetas simultáneas: 1 por banca (un paso de fabricación cada vez).</li>
 * </ul>
 */
public final class AutoCraftingBenchDefinition {
    public static final AutoCraftingBenchDefinition BASE = new AutoCraftingBenchDefinition(
        "base", 10, 9, 4, 64, 2, 1);

    private final String id;
    private final int craftTicks;
    private final int patternSlots;
    private final int inputSlots;
    private final int ingredientCapacity;
    private final int outputSlots;
    private final int simultaneousRecipes;

    private AutoCraftingBenchDefinition(String id, int craftTicks, int patternSlots,
                                        int inputSlots, int ingredientCapacity,
                                        int outputSlots, int simultaneousRecipes) {
        this.id = id;
        this.craftTicks = Math.max(1, craftTicks);
        this.patternSlots = Math.max(1, patternSlots);
        this.inputSlots = Math.max(1, inputSlots);
        this.ingredientCapacity = Math.max(1, ingredientCapacity);
        this.outputSlots = Math.max(1, outputSlots);
        this.simultaneousRecipes = Math.max(1, simultaneousRecipes);
    }

    public String id() {
        return id;
    }

    public int craftTicks() {
        return craftTicks;
    }

    public int patternSlots() {
        return patternSlots;
    }

    public int inputSlots() {
        return inputSlots;
    }

    /** Tope total de unidades almacenadas por cada ingrediente distinto. */
    public int ingredientCapacity() {
        return ingredientCapacity;
    }

    public int outputSlots() {
        return outputSlots;
    }

    public int simultaneousRecipes() {
        return simultaneousRecipes;
    }
}
