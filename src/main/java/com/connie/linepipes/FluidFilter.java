package com.connie.linepipes;

import java.util.ArrayList;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.material.Fluid;
import net.minecraft.world.level.material.Fluids;
import net.minecraftforge.fluids.FluidStack;
import net.minecraftforge.fluids.FluidUtil;
import net.minecraftforge.fluids.capability.IFluidHandler;

/**
 * Filtro de fluido de un lado de un puerto (extraccion o insercion) H6-F1.
 *
 * <p>Guarda hasta {@link #MAX_SIZE} (15) identificadores de fluido; solo los
 * primeros {@link #activeSlots()} estan activos (3 Cobre, 6 Hierro, 9 Oro, 15
 * Netherita, igual que los filtros de items). Sin entradas activas deja pasar
 * cualquier fluido. En lista blanca solo pasa lo listado; en lista negra se
 * bloquea lo listado. Un item contenedor (cubeta de agua, de lava o cualquier
 * contenedor con fluido de Forge) se resuelve a su fluido con
 * {@link FluidUtil#getFluidContained(ItemStack)}.
 */
public final class FluidFilter {
    public static final int MAX_SIZE = 15;
    public static final int DEFAULT_ACTIVE_SLOTS = PipeTier.COPPER.filterSlots();

    private final List<String> fluids = new ArrayList<>();
    private boolean whitelist = true;
    private int activeSlots;
    private final Runnable changed;

    public FluidFilter(Runnable changed, int activeSlots) {
        this.changed = changed;
        this.activeSlots = clampActive(activeSlots);
    }

    private static int clampActive(int slots) {
        return Math.max(1, Math.min(MAX_SIZE, slots));
    }

    public int activeSlots() {
        return activeSlots;
    }

    public void setActiveSlots(int slots) {
        this.activeSlots = clampActive(slots);
    }

    public boolean isWhitelist() {
        return whitelist;
    }

    public void setWhitelist(boolean whitelist) {
        this.whitelist = whitelist;
        changed.run();
    }

    /** Id de registro del fluido, o cadena vacia si no tiene id. */
    public static String fluidId(Fluid fluid) {
        if (fluid == null) {
            return "";
        }
        ResourceLocation key = BuiltInRegistries.FLUID.getKey(fluid);
        return key == null ? "" : key.toString();
    }

    public static String fluidId(FluidStack stack) {
        return stack == null || stack.isEmpty() ? "" : fluidId(stack.getFluid());
    }

    public int entryCount() {
        int count = 0;
        for (int i = 0; i < Math.min(activeSlots, fluids.size()); i++) {
            if (!fluids.get(i).isEmpty()) {
                count++;
            }
        }
        return count;
    }

    public List<String> entries() {
        List<String> result = new ArrayList<>();
        for (int i = 0; i < Math.min(activeSlots, fluids.size()); i++) {
            if (!fluids.get(i).isEmpty()) {
                result.add(fluids.get(i));
            }
        }
        return result;
    }

    /** True si el fluido puede pasar este filtro (lista blanca/negra). */
    public boolean allows(FluidStack stack) {
        if (stack == null || stack.isEmpty()) {
            return false;
        }
        String id = fluidId(stack);
        if (id.isEmpty()) {
            return false;
        }
        List<String> active = entries();
        if (active.isEmpty()) {
            return true;
        }
        boolean matched = active.contains(id);
        return whitelist == matched;
    }

    public boolean allows(Fluid fluid) {
        return fluid != null && fluid != Fluids.EMPTY && allows(new FluidStack(fluid, 1));
    }

    /** Anade un fluido por id; false si esta repetido o no cabe. */
    public boolean addFluidId(String rawId) {
        ResourceLocation key = ResourceLocation.tryParse(rawId == null ? "" : rawId.trim());
        if (key == null) {
            return false;
        }
        Fluid fluid = BuiltInRegistries.FLUID.get(key);
        if (fluid == null || fluid == Fluids.EMPTY) {
            return false;
        }
        return addFluid(fluid);
    }

    public boolean addFluid(Fluid fluid) {
        if (fluid == null || fluid == Fluids.EMPTY) {
            return false;
        }
        String id = fluidId(fluid);
        if (id.isEmpty()) {
            return false;
        }
        while (fluids.size() < activeSlots) {
            fluids.add("");
        }
        int limit = Math.min(activeSlots, fluids.size());
        for (int i = 0; i < limit; i++) {
            if (fluids.get(i).equals(id)) {
                return false;
            }
        }
        for (int i = 0; i < limit; i++) {
            if (fluids.get(i).isEmpty()) {
                fluids.set(i, id);
                changed.run();
                return true;
            }
        }
        return false;
    }

    /**
     * Resuelve un contenedor de fluido (cubeta u otro item con
     * {@code IFluidHandlerItem}) a su fluido. Null si el item no contiene
     * fluido reconocible.
     */
    @Nullable
    public static Fluid fluidFromContainer(ItemStack stack) {
        if (stack == null || stack.isEmpty()) {
            return null;
        }
        return FluidUtil.getFluidContained(stack)
            .map(FluidStack::getFluid)
            .filter(fluid -> fluid != null && fluid != Fluids.EMPTY)
            .orElse(null);
    }

    /** True si el item en la mano es un contenedor con algun fluido. */
    public static boolean isFluidContainer(ItemStack stack) {
        return fluidFromContainer(stack) != null;
    }

    public void clear() {
        fluids.clear();
        changed.run();
    }

    public String summary() {
        int count = entryCount();
        if (count == 0) {
            return "sin filtro";
        }
        return (whitelist ? "blanca" : "negra") + " " + count;
    }

    public CompoundTag save() {
        CompoundTag tag = new CompoundTag();
        ListTag list = new ListTag();
        for (String id : entries()) {
            CompoundTag entry = new CompoundTag();
            entry.putString("Fluid", id);
            list.add(entry);
        }
        tag.put("Fluids", list);
        tag.putBoolean("Whitelist", whitelist);
        return tag;
    }

    public void load(CompoundTag tag) {
        fluids.clear();
        ListTag list = tag.getList("Fluids", Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size() && i < MAX_SIZE; i++) {
            String id = list.getCompound(i).getString("Fluid");
            if (id.isEmpty() || fluids.contains(id)) {
                continue;
            }
            ResourceLocation key = ResourceLocation.tryParse(id);
            if (key == null || BuiltInRegistries.FLUID.get(key) == null
                || BuiltInRegistries.FLUID.get(key) == Fluids.EMPTY) {
                continue;
            }
            fluids.add(id);
        }
        whitelist = !tag.contains("Whitelist") || tag.getBoolean("Whitelist");
        changed.run();
    }

    /** Lista de fluidos disponibles para sugerencias (agua, lava, ...). */
    public static List<String> commonFluidIds() {
        return List.of("minecraft:water", "minecraft:lava", "minecraft:water_bucket",
            "minecraft:lava_bucket");
    }

    /** Extrae el fluido de un plano de trabajo para mensajes. */
    public static IFluidHandler.FluidAction action(boolean simulate) {
        return simulate ? IFluidHandler.FluidAction.SIMULATE : IFluidHandler.FluidAction.EXECUTE;
    }
}
