package com.connie.linepipes;

import java.util.List;
import java.util.function.Predicate;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.phys.Vec3;

/**
 * Copper wrench.
 *
 * <p>H7-F4 decides by the pointed part using {@link PipeHitTest}:
 * <ul>
 *   <li>On an installed port: right-click toggles its effective mode between
 *       Extraction (in) and Insertion (out) via {@code setArrow}, clearing any
 *       legacy {@link PortMarks} role first because the marker has priority
 *       over the arrow; Shift + right-click removes the port (legacy item
 *       return). A paused (off) port keeps the old behaviour: the wrench turns
 *       its arrow without activating it.</li>
 *   <li>On a connected arm: right-click turns its arrow, Shift + right-click
 *       disconnects or reconnects that face (same as before).</li>
 *   <li>On the core/body: the previous nearest-arm behaviour is kept; for a
 *       face that has no arm because it was manually disconnected, Shift +
 *       right-click on the core face in that direction reconnects it.</li>
 * </ul>
 * The same rules apply to item/Ender pipes and to liquid pipes.
 */
public class PipeWrenchItem extends Item {
    public PipeWrenchItem(Properties properties) {
        super(properties);
    }

    @Override
    public InteractionResult useOn(UseOnContext context) {
        Level level = context.getLevel();
        BlockPos pos = context.getClickedPos();
        BlockState state = level.getBlockState(pos);
        if (state.getBlock() instanceof LooseAttachmentBlock) {
            return useOnLoose(context, level, pos);
        }
        boolean liquid = state.getBlock() instanceof LiquidPipeBlock;
        if (!(state.getBlock() instanceof PipeBlock) && !liquid) {
            return InteractionResult.PASS;
        }
        Player player = context.getPlayer();
        if (!level.isClientSide) {
            if (liquid) {
                if (!(level.getBlockEntity(pos) instanceof LiquidPipeBlockEntity pipe)) {
                    return InteractionResult.CONSUME;
                }
                return useOnLiquid(level, pos, state, context, player, pipe);
            }
            if (!(level.getBlockEntity(pos) instanceof PipeBlockEntity pipe)) {
                return InteractionResult.CONSUME;
            }
            Direction clickedFace = context.getClickedFace();
            Vec3 center = Vec3.atCenterOf(pos);
            Vec3 hit = context.getClickLocation();
            PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit, clickedFace);
            if (pointed.isCoupling()) {
                Direction couplingFace = pointed.direction();
                if (player != null && player.isShiftKeyDown()) {
                    return removeItemCoupling(level, pos, pipe, couplingFace, player);
                }
                return rotateItemArm(level, pos, state, pipe, couplingFace, player);
            }
            if (pointed.isPort()) {
                Direction port = pointed.direction();
                if (player != null && player.isShiftKeyDown()) {
                    return removeItemPort(level, pos, pipe, port, player);
                }
                return toggleItemPort(level, pos, state, pipe, port, player);
            }
            Direction arm = pointed.isArm() ? pointed.direction()
                : targetArm(state,
                    dir -> state.getValue(PipeBlock.CONNECTIONS.get(dir)),
                    pipe::isDisconnected, center, hit, clickedFace);
            if (player != null && player.isShiftKeyDown()) {
                // Shift + llave sobre la cara del nucleo de una cara sin brazo
                // (desconectada a mano): reconecta esa misma direccion.
                if (pointed.isCore() && pointed.direction() != null
                    && pipe.isDisconnected(pointed.direction())) {
                    arm = pointed.direction();
                }
                if (arm == null) {
                    player.displayClientMessage(
                        Component.translatable("linepipes.message.wrench_no_arm"), true);
                    return InteractionResult.CONSUME;
                }
                boolean disconnected = PipeBlock.toggleManualConnection(level, pos, arm);
                level.playSound(null, pos, SoundEvents.LEVER_CLICK, SoundSource.BLOCKS,
                    0.6F, disconnected ? 0.8F : 1.1F);
                player.displayClientMessage(Component.translatable(
                    disconnected ? "linepipes.message.face_disconnected"
                        : "linepipes.message.face_reconnected",
                    Component.translatable("linepipes.face." + arm.getName())), true);
                return InteractionResult.CONSUME;
            }
            if (arm == null) {
                if (player != null) {
                    player.displayClientMessage(
                        Component.translatable("linepipes.message.wrench_no_arm"), true);
                }
                return InteractionResult.CONSUME;
            }
            rotateItemArm(level, pos, state, pipe, arm, player);
        }
        return InteractionResult.sidedSuccess(level.isClientSide);
    }

    /** Llave sobre un puerto/acople de un bloque suelto (H8-F6): misma logica que en tuberia. */
    private static InteractionResult useOnLoose(UseOnContext context, Level level, BlockPos pos) {
        Player player = context.getPlayer();
        if (!(level.getBlockEntity(pos) instanceof LooseAttachmentBlockEntity loose)) {
            return InteractionResult.PASS;
        }
        PipeHitTest.Hit pointed = loose.hitAt(context.getClickLocation(), context.getClickedFace());
        if (pointed.isPort() && pointed.direction() != null) {
            Direction face = pointed.direction();
            if (player != null && player.isShiftKeyDown()) {
                if (!level.isClientSide) {
                    LooseAdoption.removePort(loose, level, pos, face, player);
                    level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                        SoundSource.BLOCKS, 0.7F, 1.0F);
                    player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                        Component.translatable("linepipes.face." + face.getName())), true);
                }
                return InteractionResult.sidedSuccess(level.isClientSide);
            }
            if (!level.isClientSide) {
                loose.togglePort(face);
                level.playSound(null, pos, SoundEvents.SPYGLASS_USE,
                    SoundSource.BLOCKS, 0.6F, 1.35F);
                if (player != null) {
                    FlowArrow next = loose.arrow(face);
                    Component message = Component.translatable("linepipes.message.arrow",
                        Component.translatable("linepipes.face." + face.getName()), next.label());
                    if (loose.mode(face) != PortMode.OFF) {
                        Component mode = Component.translatable(next == FlowArrow.IN
                            ? "linepipes.mode.pull" : "linepipes.mode.push");
                        message = Component.translatable("linepipes.message.arrow_mode",
                            Component.translatable("linepipes.face." + face.getName()),
                            next.label(), mode);
                    }
                    player.displayClientMessage(message, true);
                }
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        if (pointed.isCoupling() && pointed.direction() != null && player != null
            && player.isShiftKeyDown()) {
            Direction face = pointed.direction();
            if (!level.isClientSide) {
                int tier = loose.couplingTier(face);
                LooseAdoption.removeCoupling(loose, level, pos, face, player);
                level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                    SoundSource.BLOCKS, 0.7F, 1.0F);
                player.displayClientMessage(Component.translatable("linepipes.message.coupling_removed",
                    Component.translatable("linepipes.face." + face.getName()),
                    Component.translatable("linepipes.coupling.tier", tier)), true);
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        return InteractionResult.PASS;
    }

    private static InteractionResult rotateItemArm(Level level, BlockPos pos, BlockState state,
                                                    PipeBlockEntity pipe, Direction arm,
                                                    @Nullable Player player) {
        EnumProperty<FlowArrow> property = PipeBlock.ARROWS.get(arm);
        FlowArrow next = state.getValue(property).next();
        PipeBlock.setArrow(level, pos, arm, next);
        level.playSound(null, pos, SoundEvents.SPYGLASS_USE,
            SoundSource.BLOCKS, 0.6F, 1.35F);
        if (player != null) {
            player.displayClientMessage(arrowMessage(pipe, arm, next), true);
        }
        return InteractionResult.CONSUME;
    }

    private static InteractionResult removeItemCoupling(Level level, BlockPos pos, PipeBlockEntity pipe,
                                                         Direction face, Player player) {
        int tier = pipe.couplingTier(face);
        PipeBlockEntity owner = pipe;
        BlockPos ownerPos = pos;
        Direction ownerFace = face;
        if (tier <= 0) {
            BlockPos neighborPos = pos.relative(face);
            if (level.getBlockEntity(neighborPos) instanceof PipeBlockEntity other
                && other.couplingTier(face.getOpposite()) > 0) {
                tier = other.couplingTier(face.getOpposite());
                owner = other;
                ownerPos = neighborPos;
                ownerFace = face.getOpposite();
            }
        }
        if (tier <= 0) {
            player.displayClientMessage(Component.translatable("linepipes.message.coupling_not_found"), true);
            return InteractionResult.CONSUME;
        }
        owner.uninstallCoupling(level, ownerFace, player);
        level.playSound(null, ownerPos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
            SoundSource.BLOCKS, 0.7F, 1.0F);
        player.displayClientMessage(Component.translatable("linepipes.message.coupling_removed",
            Component.translatable("linepipes.face." + face.getName()),
            Component.translatable("linepipes.coupling.tier", tier)), true);
        return InteractionResult.CONSUME;
    }

    private static InteractionResult removeItemPort(Level level, BlockPos pos, PipeBlockEntity pipe,
                                                    Direction port, Player player) {
        pipe.uninstallPort(level, port, player);
        level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
            SoundSource.BLOCKS, 0.7F, 1.0F);
        player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
            Component.translatable("linepipes.face." + port.getName())), true);
        return InteractionResult.CONSUME;
    }

    /**
     * Clic derecho con la llave sobre un puerto de items/Ender: alterna el modo
     * efectivo Extraccion (in) <-> Insercion (out). Si hay marca de puerto en el
     * inventario vecino, tiene prioridad en effectiveMode, asi que se limpia
     * antes de girar la flecha. Un puerto pausado (off) conserva el
     * comportamiento anterior: gira la flecha sin reactivarlo.
     */
    private static InteractionResult toggleItemPort(Level level, BlockPos pos, BlockState state,
                                                     PipeBlockEntity pipe, Direction port,
                                                     @Nullable Player player) {
        FlowArrow next;
        if (pipe.isPaused(port)) {
            next = state.getValue(PipeBlock.ARROWS.get(port)).next();
        } else {
            PortMode current = level instanceof ServerLevel server
                ? pipe.effectiveMode(server, port) : pipe.mode(port);
            next = current.canPull() ? FlowArrow.OUT : FlowArrow.IN;
        }
        if (level instanceof ServerLevel server) {
            PortMarks.get(server).setRole(pos.relative(port), null);
        }
        PipeBlock.setArrow(level, pos, port, next);
        level.playSound(null, pos, SoundEvents.SPYGLASS_USE,
            SoundSource.BLOCKS, 0.6F, 1.35F);
        if (player != null) {
            player.displayClientMessage(arrowMessage(pipe, port, next), true);
        }
        return InteractionResult.CONSUME;
    }

    private static Component arrowMessage(PipeBlockEntity pipe, Direction face, FlowArrow next) {
        Component message = Component.translatable("linepipes.message.arrow",
            Component.translatable("linepipes.face." + face.getName()),
            next.label());
        if (pipe.hasPort(face)) {
            Component mode = Component.translatable(next == FlowArrow.IN
                ? "linepipes.mode.pull" : "linepipes.mode.push");
            message = Component.translatable("linepipes.message.arrow_mode",
                Component.translatable("linepipes.face." + face.getName()),
                next.label(), mode);
        }
        return message;
    }

    private static Component arrowMessage(LiquidPipeBlockEntity pipe, Direction face, FlowArrow next) {
        Component message = Component.translatable("linepipes.message.arrow",
            Component.translatable("linepipes.face." + face.getName()),
            next.label());
        if (pipe.hasPort(face)) {
            Component mode = Component.translatable(next == FlowArrow.IN
                ? "linepipes.mode.pull" : "linepipes.mode.push");
            message = Component.translatable("linepipes.message.arrow_mode",
                Component.translatable("linepipes.face." + face.getName()),
                next.label(), mode);
        }
        return message;
    }

    private InteractionResult useOnLiquid(Level level, BlockPos pos, BlockState state,
                                          UseOnContext context, @Nullable Player player,
                                          LiquidPipeBlockEntity pipe) {
        Direction clickedFace = context.getClickedFace();
        Vec3 center = Vec3.atCenterOf(pos);
        Vec3 hit = context.getClickLocation();
        PipeHitTest.Hit pointed = PipeHitTest.test(state, level, pos, hit, clickedFace);
        if (pointed.isCoupling()) {
            Direction couplingFace = pointed.direction();
            if (player != null && player.isShiftKeyDown()) {
                return removeLiquidCoupling(level, pos, pipe, couplingFace, player);
            }
            return rotateLiquidArm(level, pos, state, pipe, couplingFace, player);
        }
        if (pointed.isPort()) {
            Direction port = pointed.direction();
            if (player != null && player.isShiftKeyDown()) {
                pipe.uninstallPort(level, port, player);
                level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                    SoundSource.BLOCKS, 0.7F, 1.0F);
                player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                    Component.translatable("linepipes.face." + port.getName())), true);
                return InteractionResult.CONSUME;
            }
            return toggleLiquidPort(level, pos, state, pipe, port, player);
        }
        Direction arm = pointed.isArm() ? pointed.direction()
            : targetArm(state,
                dir -> state.getValue(LiquidPipeBlock.ARMS.get(dir)).connected(),
                pipe::isDisconnected, center, hit, clickedFace);
        if (player != null && player.isShiftKeyDown()) {
            if (pointed.isCore() && pointed.direction() != null
                && pipe.isDisconnected(pointed.direction())) {
                arm = pointed.direction();
            }
            if (arm == null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.wrench_no_arm"), true);
                return InteractionResult.CONSUME;
            }
            boolean disconnected = LiquidPipeBlock.toggleManualConnection(level, pos, arm);
            level.playSound(null, pos, SoundEvents.LEVER_CLICK, SoundSource.BLOCKS,
                0.6F, disconnected ? 0.8F : 1.1F);
            player.displayClientMessage(Component.translatable(
                disconnected ? "linepipes.message.face_disconnected"
                    : "linepipes.message.face_reconnected",
                Component.translatable("linepipes.face." + arm.getName())), true);
            return InteractionResult.CONSUME;
        }
        if (arm == null) {
            if (player != null) {
                player.displayClientMessage(
                    Component.translatable("linepipes.message.wrench_no_arm"), true);
            }
            return InteractionResult.CONSUME;
        }
        return rotateLiquidArm(level, pos, state, pipe, arm, player);
    }

    private static InteractionResult rotateLiquidArm(Level level, BlockPos pos, BlockState state,
                                                      LiquidPipeBlockEntity pipe, Direction arm,
                                                      @Nullable Player player) {
        ArmState current = state.getValue(LiquidPipeBlock.ARMS.get(arm));
        FlowArrow next = current.arrow().next();
        LiquidPipeBlock.setArrow(level, pos, arm, next);
        level.playSound(null, pos, SoundEvents.SPYGLASS_USE,
            SoundSource.BLOCKS, 0.6F, 1.35F);
        if (player != null) {
            player.displayClientMessage(arrowMessage(pipe, arm, next), true);
        }
        return InteractionResult.CONSUME;
    }

    private static InteractionResult removeLiquidCoupling(Level level, BlockPos pos,
                                                           LiquidPipeBlockEntity pipe,
                                                           Direction face, Player player) {
        int tier = pipe.couplingTier(face);
        LiquidPipeBlockEntity owner = pipe;
        BlockPos ownerPos = pos;
        Direction ownerFace = face;
        if (tier <= 0) {
            BlockPos neighborPos = pos.relative(face);
            if (level.getBlockEntity(neighborPos) instanceof LiquidPipeBlockEntity other
                && other.couplingTier(face.getOpposite()) > 0) {
                tier = other.couplingTier(face.getOpposite());
                owner = other;
                ownerPos = neighborPos;
                ownerFace = face.getOpposite();
            }
        }
        if (tier <= 0) {
            player.displayClientMessage(Component.translatable("linepipes.message.coupling_not_found"), true);
            return InteractionResult.CONSUME;
        }
        owner.uninstallCoupling(level, ownerFace, player);
        level.playSound(null, ownerPos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
            SoundSource.BLOCKS, 0.7F, 1.0F);
        player.displayClientMessage(Component.translatable("linepipes.message.coupling_removed",
            Component.translatable("linepipes.face." + face.getName()),
            Component.translatable("linepipes.coupling.tier", tier)), true);
        return InteractionResult.CONSUME;
    }

    private static InteractionResult toggleLiquidPort(Level level, BlockPos pos, BlockState state,
                                                       LiquidPipeBlockEntity pipe, Direction port,
                                                       @Nullable Player player) {
        FlowArrow next;
        if (pipe.mode(port) == PortMode.OFF) {
            next = state.getValue(LiquidPipeBlock.ARMS.get(port)).arrow().next();
        } else {
            PortMode current = level instanceof ServerLevel server
                ? pipe.effectiveMode(server, port) : pipe.mode(port);
            next = current.canPull() ? FlowArrow.OUT : FlowArrow.IN;
        }
        if (level instanceof ServerLevel server) {
            PortMarks.get(server).setRole(pos.relative(port), null);
        }
        LiquidPipeBlock.setArrow(level, pos, port, next);
        level.playSound(null, pos, SoundEvents.SPYGLASS_USE,
            SoundSource.BLOCKS, 0.6F, 1.35F);
        if (player != null) {
            player.displayClientMessage(arrowMessage(pipe, port, next), true);
        }
        return InteractionResult.CONSUME;
    }

    @Override
    public void appendHoverText(ItemStack stack, @Nullable Level level,
                                List<Component> tooltip, TooltipFlag flag) {
        tooltip.add(Component.translatable("linepipes.tooltip.pipe_wrench")
            .withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.translatable("linepipes.tooltip.pipe_wrench_liquid")
            .withStyle(ChatFormatting.DARK_AQUA));
    }

    /**
     * Installed port a sneak click should remove: the clicked face when it has
     * a port, otherwise the target arm's port. Only when no arm can be targeted
     * (orphaned port on a pipe without arms) it falls back to the nearest port.
     */
    @Nullable
    private static Direction portTarget(Predicate<Direction> hasPort, BlockPos pos,
                                        Direction clickedFace, @Nullable Direction arm, Vec3 hit) {
        if (hasPort.test(clickedFace)) {
            return clickedFace;
        }
        if (arm != null) {
            return hasPort.test(arm) ? arm : null;
        }
        // Sin brazo apuntable: el puerto instalado mas cercano al punto de clic.
        return nearestPort(hasPort, pos, hit);
    }

    @Nullable
    private static Direction nearestPort(Predicate<Direction> hasPort, BlockPos pos, Vec3 hit) {
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        Vec3 center = Vec3.atCenterOf(pos);
        for (Direction direction : Direction.values()) {
            if (!hasPort.test(direction)) {
                continue;
            }
            Vec3 face = center.add(direction.getStepX() * 0.5, direction.getStepY() * 0.5,
                direction.getStepZ() * 0.5);
            double distance = hit.distanceToSqr(face);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = direction;
            }
        }
        return best;
    }

    /**
     * Arm the wrench should act on on the core fallback: the clicked face when
     * it is a connected arm or a face manually disconnected with the wrench,
     * otherwise the closest of those arms to the point that was clicked.
     * Including manually disconnected faces lets a second Shift + click find
     * and reconnect them.
     */
    @Nullable
    private static Direction targetArm(BlockState state, Predicate<Direction> connected,
                                       Predicate<Direction> disconnected,
                                       Vec3 center, Vec3 hit, Direction clickedFace) {
        if (isArm(connected, disconnected, clickedFace)) {
            return clickedFace;
        }
        Direction best = null;
        double bestDistance = Double.MAX_VALUE;
        for (Direction direction : Direction.values()) {
            if (!isArm(connected, disconnected, direction)) {
                continue;
            }
            Vec3 axis = Vec3.atLowerCornerOf(direction.getNormal());
            double along = Math.max(0.0, Math.min(0.5, hit.subtract(center).dot(axis)));
            double distance = hit.distanceToSqr(center.add(axis.scale(along)));
            if (distance < bestDistance) {
                bestDistance = distance;
                best = direction;
            }
        }
        return best;
    }

    private static boolean isArm(Predicate<Direction> connected, Predicate<Direction> disconnected,
                                 Direction direction) {
        return connected.test(direction) || disconnected.test(direction);
    }
}
