package com.connie.linepipes;

import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.common.capabilities.ForgeCapabilities;

/**
 * Connection port item of one material tier. Right-click a pipe face that
 * touches an inventory to install the port there (and open its screen). Any
 * port tier can be installed on any pipe tier; the lowest of pipe tier, source
 * port tier and sink port tier limits the transfer. An inventory only
 * exchanges items with the pipe through an installed port.
 *
 * <p>H7-F3: Shift + right-click with the port item on a chest or other
 * inventory face installs the port on the adjacent pipe on the pipe face
 * opposite the clicked face; on a fluid tank (FLUID_HANDLER) it does the same
 * when the adjacent block is a liquid pipe. If there is no suitable pipe or the
 * face already has a port, the item is not consumed.
 *
 * <p>Installing on a face that already has a port is rejected with a clear
 * message; the existing port, its tier and its filters stay untouched.
 *
 * <p>With an empty hand: right-click an installed port opens its screen;
 * sneak-right-click removes it and returns the installed port item.
 */
public class PortItem extends Item {
    private final PipeTier tier;

    public PortItem(Properties properties, PipeTier tier) {
        super(properties);
        this.tier = tier == null ? PipeTier.COPPER : tier;
    }

    public PortItem(Properties properties) {
        this(properties, PipeTier.COPPER);
    }

    public PipeTier tier() {
        return tier;
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos pos = context.getClickedPos();
        BlockState state = level.getBlockState(pos);
        if (state.getBlock() instanceof LiquidPipeBlock) {
            return useOnLiquidPipe(context, level, pos);
        }
        if (!(state.getBlock() instanceof PipeBlock)) {
            return useOnAdjacentInventory(context, level, pos, state);
        }
        if (level.isClientSide) {
            return InteractionResult.sidedSuccess(true);
        }
        if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        Direction face = PipeBlock.inventoryFaceFor(level, pos, context.getClickedFace(),
            context.getClickLocation());
        if (face == null) {
            if (player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.port_needs_inventory"), true);
            }
            return InteractionResult.CONSUME;
        }
        return installOnPipe(context, level, pos, pipe, face, player);
    }

    /**
     * H7-F3: Shift + clic derecho con el Puerto sobre un cofre/inventario
     * (ITEM_HANDLER) o un tanque (FLUID_HANDLER) instala el puerto en la tuberia
     * adyacente a la cara pulsada, en la cara opuesta de la tuberia. Si no hay
     * tuberia compatible el item no se consume y el clic sigue su curso normal.
     */
    private InteractionResult useOnAdjacentInventory(UseOnContext context, Level level,
                                                     BlockPos clickedPos, BlockState clickedState) {
        Player player = context.getPlayer();
        if (player == null || !player.isShiftKeyDown()) {
            return InteractionResult.PASS;
        }
        Direction clickedFace = context.getClickedFace();
        BlockPos pipePos = clickedPos.relative(clickedFace);
        if (!level.isLoaded(pipePos)) {
            return InteractionResult.PASS;
        }
        BlockState pipeState = level.getBlockState(pipePos);
        Direction face = clickedFace.getOpposite();
        if (pipeState.getBlock() instanceof LiquidPipeBlock) {
            if (level.isClientSide) {
                return InteractionResult.sidedSuccess(true);
            }
            if (!hasCapability(level, clickedPos, clickedFace, ForgeCapabilities.FLUID_HANDLER)) {
                return InteractionResult.PASS;
            }
            if (!(level.getBlockEntity(pipePos) instanceof LiquidPipeBlockEntity pipe)) {
                return InteractionResult.PASS;
            }
            return installOnLiquidPipe(context, level, pipePos, pipe, face, player);
        }
        if (pipeState.getBlock() instanceof LooseAttachmentBlock) {
            if (level.isClientSide) {
                return InteractionResult.sidedSuccess(true);
            }
            if (!(level.getBlockEntity(pipePos) instanceof LooseAttachmentBlockEntity loose)) {
                return InteractionResult.PASS;
            }
            boolean fluidCap = hasCapability(level, clickedPos, clickedFace, ForgeCapabilities.FLUID_HANDLER);
            boolean itemCap = hasCapability(level, clickedPos, clickedFace, ForgeCapabilities.ITEM_HANDLER);
            boolean liquidFamily = fluidCap && !itemCap;
            if (loose.liquid() != liquidFamily || loose.hasPort(face)
                || (liquidFamily && !fluidCap) || (!liquidFamily && !itemCap)) {
                if (player != null && loose.hasPort(face)) {
                    player.displayClientMessage(Component.translatable(
                        "linepipes.message.port_already_installed",
                        Component.translatable("linepipes.face." + face.getName()),
                        loose.portTier(face).label()), true);
                }
                return InteractionResult.CONSUME;
            }
            loose.setPort(face, tier, PortMode.PULL, FlowArrow.IN, null, null);
            LooseAdoption.applyPortTag(loose, face, context.getItemInHand());
            if (!player.getAbilities().instabuild) {
                context.getItemInHand().shrink(1);
            }
            level.playSound(null, pipePos, SoundEvents.ITEM_FRAME_ADD_ITEM,
                SoundSource.BLOCKS, 0.7F, 1.15F);
            player.displayClientMessage(Component.translatable("linepipes.message.port_left_for_pipe",
                Component.translatable("linepipes.face." + face.getName()),
                clickedState.getBlock().getName()), true);
            return InteractionResult.CONSUME;
        }
        if (!(pipeState.getBlock() instanceof PipeBlock)) {
            // H8-F5: sin tuberia, el puerto queda listo como bloque ligero en
            // la cara del cofre/tanque y la primera tuberia que se coloque ahi
            // lo adopta sin reinstalarlo.
            boolean fluidCap = hasCapability(level, clickedPos, clickedFace, ForgeCapabilities.FLUID_HANDLER);
            boolean itemCap = hasCapability(level, clickedPos, clickedFace, ForgeCapabilities.ITEM_HANDLER);
            if (!fluidCap && !itemCap) {
                return InteractionResult.PASS;
            }
            if (!pipeState.isAir()) {
                return InteractionResult.PASS;
            }
            if (level.isClientSide) {
                return InteractionResult.sidedSuccess(true);
            }
            if (!(level instanceof ServerLevel server)) {
                return InteractionResult.PASS;
            }
            boolean liquidFamily = fluidCap && !itemCap;
            if (!server.setBlock(pipePos, LinePipes.LOOSE_ATTACHMENT.get().defaultBlockState(),
                Block.UPDATE_ALL)) {
                return InteractionResult.PASS;
            }
            if (!(server.getBlockEntity(pipePos) instanceof LooseAttachmentBlockEntity loose)) {
                return InteractionResult.PASS;
            }
            loose.setLiquid(liquidFamily);
            loose.setThickness(PipeThickness.NORMAL);
            loose.setPipeKind(liquidFamily ? PipeDisplayData.PORT_KIND_LIQUID : PipeDisplayData.PORT_KIND_ITEM);
            loose.setPipeTier(tier.id());
            loose.setPort(face, tier, PortMode.PULL, FlowArrow.IN, null, null);
            LooseAdoption.applyPortTag(loose, face, context.getItemInHand());
            loose.sync();
            if (!player.getAbilities().instabuild) {
                context.getItemInHand().shrink(1);
            }
            level.playSound(null, pipePos, SoundEvents.ITEM_FRAME_ADD_ITEM,
                SoundSource.BLOCKS, 0.7F, 1.15F);
            player.displayClientMessage(Component.translatable("linepipes.message.port_left_for_pipe",
                Component.translatable("linepipes.face." + face.getName()),
                clickedState.getBlock().getName()), true);
            return InteractionResult.CONSUME;
        }
        if (level.isClientSide) {
            return InteractionResult.sidedSuccess(true);
        }
        if (!hasCapability(level, clickedPos, clickedFace, ForgeCapabilities.ITEM_HANDLER)) {
            return InteractionResult.PASS;
        }
        if (!(level.getBlockEntity(pipePos) instanceof PipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        return installOnPipe(context, level, pipePos, pipe, face, player);
    }

    private static boolean hasCouplingAtUnion(Level level, BlockPos pos, Direction face, boolean liquid) {
        if (liquid) {
            if (level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity own && own.couplingTier(face) > 0) {
                return true;
            }
            BlockPos neighbor = pos.relative(face);
            return level.getBlockEntity(neighbor) instanceof LiquidPipeBlockEntity other
                && other.couplingTier(face.getOpposite()) > 0;
        }
        if (level.getBlockEntity(pos) instanceof PipeBlockEntity own && own.couplingTier(face) > 0) {
            return true;
        }
        BlockPos neighbor = pos.relative(face);
        return level.getBlockEntity(neighbor) instanceof PipeBlockEntity other
            && other.couplingTier(face.getOpposite()) > 0;
    }

    private static boolean hasCapability(Level level, BlockPos pos, Direction side,
                                         net.minecraftforge.common.capabilities.Capability<?> capability) {
        BlockEntity entity = level.getBlockEntity(pos);
        return entity != null && entity.getCapability(capability, side).isPresent();
    }

    /** Instala el puerto en una cara concreta de una tuberia de items/Ender. */
    private InteractionResult installOnPipe(UseOnContext context, Level level, BlockPos pos,
                                            PipeBlockEntity pipe, Direction face, @Nullable Player player) {
        if (hasCouplingAtUnion(level, pos, face, false)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_face_has_coupling",
                    Component.translatable("linepipes.face." + face.getName())), true);
            }
            return InteractionResult.CONSUME;
        }
        if (pipe.hasPort(face)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
        if (!pipe.installPort(face, tier)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
        if (level instanceof ServerLevel server) {
            LooseAdoption.applyPortTag(pipe, face, context.getItemInHand(), server, pos);
        }
        if (player != null && !player.getAbilities().instabuild) {
            context.getItemInHand().shrink(1);
        }
        level.playSound(null, pos, SoundEvents.ITEM_FRAME_ADD_ITEM,
            SoundSource.BLOCKS, 0.7F, 1.15F);
        if (player != null) {
            Component inventory = level.getBlockState(pos.relative(face)).getBlock().getName();
            player.displayClientMessage(Component.translatable("linepipes.message.port_installed",
                Component.translatable("linepipes.face." + face.getName()), inventory), true);
        }
        if (player instanceof ServerPlayer serverPlayer) {
            PipeBlock.openPortScreen(serverPlayer, pos, face);
        }
        return InteractionResult.CONSUME;
    }

    /** Instala el mismo item de puerto en una tuberia de liquidos junto a un tanque. */
    private InteractionResult useOnLiquidPipe(UseOnContext context, Level level, BlockPos pos) {
        if (level.isClientSide) {
            return InteractionResult.sidedSuccess(true);
        }
        if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        Direction face = LiquidPipeBlock.fluidFaceFor(level, pos, context.getClickedFace(),
            context.getClickLocation());
        if (face == null) {
            if (player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.port_needs_fluid_tank"), true);
            }
            return InteractionResult.CONSUME;
        }
        return installOnLiquidPipe(context, level, pos, pipe, face, player);
    }

    /** Instala el puerto en una cara concreta de una tuberia de liquidos. */
    private InteractionResult installOnLiquidPipe(UseOnContext context, Level level, BlockPos pos,
                                                  LiquidPipeBlockEntity pipe, Direction face,
                                                  @Nullable Player player) {
        if (hasCouplingAtUnion(level, pos, face, true)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_face_has_coupling",
                    Component.translatable("linepipes.face." + face.getName())), true);
            }
            return InteractionResult.CONSUME;
        }
        if (pipe.hasPort(face)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
        if (!pipe.installPort(face, tier)) {
            if (player != null) {
                player.displayClientMessage(Component.translatable(
                    "linepipes.message.port_already_installed",
                    Component.translatable("linepipes.face." + face.getName()),
                    pipe.portTier(face).label()), true);
            }
            return InteractionResult.CONSUME;
        }
        if (level instanceof ServerLevel server) {
            LooseAdoption.applyPortTag(pipe, face, context.getItemInHand(), server, pos);
        }
        if (player != null && !player.getAbilities().instabuild) {
            context.getItemInHand().shrink(1);
        }
        level.playSound(null, pos, SoundEvents.ITEM_FRAME_ADD_ITEM,
            SoundSource.BLOCKS, 0.7F, 1.15F);
        if (player != null) {
            Component tank = level.getBlockState(pos.relative(face)).getBlock().getName();
            player.displayClientMessage(Component.translatable(
                "linepipes.message.fluid_port_installed",
                Component.translatable("linepipes.face." + face.getName()), tank,
                tier.label()), true);
        }
        return InteractionResult.CONSUME;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.port")
            .withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.port.stats",
                tier.label(), tier.filterSlots(), tier.itemsPerSecond())
            .withStyle(ChatFormatting.DARK_GRAY));
    }
}
