package com.connie.linepipes;

import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.Fluid;
import net.minecraft.world.level.material.Fluids;
import net.minecraftforge.common.capabilities.Capability;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.common.util.LazyOptional;
import net.minecraftforge.fluids.FluidStack;
import net.minecraftforge.fluids.capability.IFluidHandler;
import org.jetbrains.annotations.NotNull;

/**
 * Entidad del tanque de prueba: 4 tanques independientes de 16 000 mB. Cada
 * tanque guarda un solo fluido (nunca mezcla); expone IFluidHandler y persiste
 * su contenido en NBT.
 */
public class TestTankBlockEntity extends BlockEntity implements IFluidHandler {
    public static final int TANKS = 4;
    public static final int CAPACITY = 16000;

    private final FluidStack[] tanks = new FluidStack[TANKS];
    private final LazyOptional<IFluidHandler> capability = LazyOptional.of(() -> this);

    public TestTankBlockEntity(BlockPos pos, BlockState state) {
        super(LinePipes.TEST_TANK_ENTITY.get(), pos, state);
        for (int i = 0; i < TANKS; i++) {
            tanks[i] = FluidStack.EMPTY;
        }
    }

    @Override
    public <T> LazyOptional<T> getCapability(@NotNull Capability<T> cap, @Nullable Direction side) {
        if (cap == ForgeCapabilities.FLUID_HANDLER) {
            return capability.cast();
        }
        return super.getCapability(cap, side);
    }

    @Override
    public void invalidateCaps() {
        super.invalidateCaps();
        capability.invalidate();
    }

    @Override
    public int getTanks() {
        return TANKS;
    }

    @NotNull
    @Override
    public FluidStack getFluidInTank(int tank) {
        if (tank < 0 || tank >= TANKS || tanks[tank] == null) {
            return FluidStack.EMPTY;
        }
        return tanks[tank].copy();
    }

    @Override
    public int getTankCapacity(int tank) {
        return CAPACITY;
    }

    @Override
    public boolean isFluidValid(int tank, @NotNull FluidStack stack) {
        return !stack.isEmpty();
    }

    @Override
    public int fill(FluidStack resource, FluidAction action) {
        if (resource == null || resource.isEmpty() || resource.getAmount() <= 0) {
            return 0;
        }
        int matching = -1;
        int empty = -1;
        for (int i = 0; i < TANKS; i++) {
            FluidStack tank = tanks[i];
            if (tank == null || tank.isEmpty()) {
                if (empty < 0) {
                    empty = i;
                }
            } else if (tank.isFluidEqual(resource)) {
                matching = i;
                break;
            }
        }
        int slot = matching >= 0 ? matching : empty;
        if (slot < 0) {
            return 0;
        }
        int current = matching >= 0 ? tanks[slot].getAmount() : 0;
        int accepted = Math.min(Math.max(0, CAPACITY - current), resource.getAmount());
        if (accepted <= 0) {
            return 0;
        }
        if (action.execute()) {
            if (matching >= 0) {
                tanks[slot].grow(accepted);
            } else {
                tanks[slot] = new FluidStack(resource, accepted);
            }
            super.setChanged();
        }
        return accepted;
    }

    @NotNull
    @Override
    public FluidStack drain(FluidStack resource, FluidAction action) {
        if (resource == null || resource.isEmpty() || resource.getAmount() <= 0) {
            return FluidStack.EMPTY;
        }
        int remaining = resource.getAmount();
        int drained = 0;
        for (int i = 0; i < TANKS && remaining > 0; i++) {
            FluidStack tank = tanks[i];
            if (tank == null || tank.isEmpty() || !tank.isFluidEqual(resource)) {
                continue;
            }
            int take = Math.min(remaining, tank.getAmount());
            if (take <= 0) {
                continue;
            }
            if (action.execute()) {
                tank.shrink(take);
                if (tank.getAmount() <= 0) {
                    tanks[i] = FluidStack.EMPTY;
                }
            }
            remaining -= take;
            drained += take;
        }
        if (drained > 0 && action.execute()) {
            super.setChanged();
        }
        return drained <= 0 ? FluidStack.EMPTY : new FluidStack(resource, drained);
    }

    @NotNull
    @Override
    public FluidStack drain(int maxDrain, FluidAction action) {
        if (maxDrain <= 0) {
            return FluidStack.EMPTY;
        }
        for (int i = 0; i < TANKS; i++) {
            FluidStack tank = tanks[i];
            if (tank == null || tank.isEmpty() || tank.getAmount() <= 0) {
                continue;
            }
            int take = Math.min(maxDrain, tank.getAmount());
            FluidStack result = new FluidStack(tank, take);
            if (action.execute()) {
                tank.shrink(take);
                if (tank.getAmount() <= 0) {
                    tanks[i] = FluidStack.EMPTY;
                }
                super.setChanged();
            }
            return result;
        }
        return FluidStack.EMPTY;
    }

    /** Anade fluido como el comando /linepipes tank fill; devuelve los mB aceptados. */
    public int addFluid(FluidStack stack) {
        int accepted = fill(stack, FluidAction.EXECUTE);
        return accepted;
    }

    public int countFluid(Fluid fluid) {
        int total = 0;
        for (FluidStack tank : tanks) {
            if (tank != null && !tank.isEmpty() && tank.getFluid() == fluid) {
                total += tank.getAmount();
            }
        }
        return total;
    }

    public int totalFluid() {
        int total = 0;
        for (FluidStack tank : tanks) {
            if (tank != null && !tank.isEmpty()) {
                total += tank.getAmount();
            }
        }
        return total;
    }

    public void clearTanks() {
        for (int i = 0; i < TANKS; i++) {
            tanks[i] = FluidStack.EMPTY;
        }
        super.setChanged();
    }

    public String describeTank(int index) {
        if (index < 0 || index >= TANKS || tanks[index] == null || tanks[index].isEmpty()) {
            return "vacio 0/" + CAPACITY + " mB";
        }
        return FluidFilter.fluidId(tanks[index]) + " " + tanks[index].getAmount()
            + "/" + CAPACITY + " mB";
    }

    @Override
    protected void saveAdditional(CompoundTag tag) {
        super.saveAdditional(tag);
        ListTag list = new ListTag();
        for (int i = 0; i < TANKS; i++) {
            FluidStack tank = tanks[i];
            if (tank == null || tank.isEmpty()) {
                continue;
            }
            String id = FluidFilter.fluidId(tank);
            if (id.isEmpty()) {
                continue;
            }
            CompoundTag entry = new CompoundTag();
            entry.putInt("Tank", i);
            entry.putString("Fluid", id);
            entry.putInt("Amount", tank.getAmount());
            list.add(entry);
        }
        tag.put("Tanks", list);
    }

    @Override
    public void load(CompoundTag tag) {
        super.load(tag);
        for (int i = 0; i < TANKS; i++) {
            tanks[i] = FluidStack.EMPTY;
        }
        ListTag list = tag.getList("Tanks", Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size(); i++) {
            CompoundTag entry = list.getCompound(i);
            int index = entry.contains("Tank") ? entry.getInt("Tank") : i;
            if (index < 0 || index >= TANKS || !tanks[index].isEmpty()) {
                continue;
            }
            ResourceLocation fluidId = ResourceLocation.tryParse(entry.getString("Fluid"));
            if (fluidId == null) {
                continue;
            }
            Fluid fluid = BuiltInRegistries.FLUID.get(fluidId);
            int amount = Math.max(0, Math.min(CAPACITY, entry.getInt("Amount")));
            if (fluid == null || fluid == Fluids.EMPTY || amount <= 0) {
                continue;
            }
            tanks[index] = new FluidStack(fluid, amount);
        }
    }
}
