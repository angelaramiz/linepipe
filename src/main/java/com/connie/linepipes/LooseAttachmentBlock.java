package com.connie.linepipes;

import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundBlockEntityDataPacket;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.storage.loot.LootParams;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Bloque ligero sin modelo propio (H8-F5/F6) que representa puertos y acoples
 * que sobreviven cuando falta la tuberia. Su forma, colision, render, Jade y
 * llave salen del {@link LooseAttachmentBlockEntity}; al colocar una tuberia
 * compatible en su posicion es reemplazado y la tuberia adopta el NBT.
 */
public class LooseAttachmentBlock extends BaseEntityBlock {
    public LooseAttachmentBlock(Properties properties) {
        super(properties);
        registerDefaultState(stateDefinition.any());
    }

    @Override
    protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
    }

    @Nullable
    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new LooseAttachmentBlockEntity(pos, state);
    }

    /** Coloca el bloque suelto en una posicion de aire con el snapshot indicado. */
    public static boolean placeLoose(ServerLevel level, BlockPos pos, CompoundTag snapshot) {
        BlockState old = level.getBlockState(pos);
        if (!level.isLoaded(pos) || !old.isAir()) {
            return false;
        }
        BlockState target = LinePipes.LOOSE_ATTACHMENT.get().defaultBlockState();
        if (!level.setBlock(pos, target, Block.UPDATE_ALL)) {
            return false;
        }
        if (level.getBlockEntity(pos) instanceof LooseAttachmentBlockEntity loose) {
            loose.applySnapshot(snapshot);
            BlockState placed = level.getBlockState(pos);
            level.sendBlockUpdated(pos, old, placed, 3);
            level.getServer().getPlayerList().broadcastAll(
                ClientboundBlockEntityDataPacket.create(loose), level.dimension());
            return true;
        }
        return false;
    }

    private static VoxelShape shapeAt(@Nullable BlockGetter level, @Nullable BlockPos pos) {
        if (level != null && pos != null && level.getBlockEntity(pos) instanceof LooseAttachmentBlockEntity loose) {
            return loose.shape();
        }
        return Shapes.empty();
    }

    @Override
    public VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
        return shapeAt(level, pos);
    }

    @Override
    public VoxelShape getCollisionShape(BlockState state, BlockGetter level, BlockPos pos,
                                        CollisionContext context) {
        return shapeAt(level, pos);
    }

    @Override
    public boolean canBeReplaced(BlockState state, BlockPlaceContext context) {
        if (!(context.getItemInHand().getItem() instanceof BlockItem blockItem)) {
            return false;
        }
        Block placed = blockItem.getBlock();
        boolean liquidPipe = placed instanceof LiquidPipeBlock;
        boolean itemPipe = placed instanceof PipeBlock && !liquidPipe;
        if (!liquidPipe && !itemPipe) {
            return false;
        }
        return context.getLevel().getBlockEntity(context.getClickedPos()) instanceof LooseAttachmentBlockEntity loose
            && loose.liquid() == liquidPipe;
    }

    @Override
    public List<ItemStack> getDrops(BlockState state, LootParams.Builder params) {
        return List.of();
    }

    @Override
    public void playerWillDestroy(Level level, BlockPos pos, BlockState state, Player player) {
        if (!level.isClientSide && player != null && player.isCreative()
            && level.getBlockEntity(pos) instanceof LooseAttachmentBlockEntity loose) {
            loose.suppressDrops();
        }
        super.playerWillDestroy(level, pos, state, player);
    }

    @Override
    public void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState, boolean isMoving) {
        if (!state.is(newState.getBlock()) && !level.isClientSide
            && level.getBlockEntity(pos) instanceof LooseAttachmentBlockEntity loose) {
            if (level instanceof ServerLevel server) {
                boolean liquidPipe = newState.getBlock() instanceof LiquidPipeBlock;
                boolean itemPipe = newState.getBlock() instanceof PipeBlock && !liquidPipe;
                if ((liquidPipe && loose.liquid()) || (itemPipe && !loose.liquid())) {
                    LooseAdoption.stash(server, pos, loose.snapshot());
                } else if (!loose.dropsSuppressed()) {
                    LooseAdoption.dropAll(server, pos, loose);
                }
            }
        }
        super.onRemove(state, level, pos, newState, isMoving);
    }

    @Override
    public InteractionResult use(BlockState state, Level level, BlockPos pos, Player player,
                                 InteractionHand hand, BlockHitResult hit) {
        ItemStack held = player.getItemInHand(hand);
        if (!held.isEmpty()) {
            return InteractionResult.PASS;
        }
        if (!(level.getBlockEntity(pos) instanceof LooseAttachmentBlockEntity loose)) {
            return InteractionResult.PASS;
        }
        PipeHitTest.Hit pointed = loose.hitAt(hit.getLocation(), hit.getDirection());
        if (pointed.isPort() && pointed.direction() != null) {
            Direction face = pointed.direction();
            if (player.isShiftKeyDown()) {
                if (!level.isClientSide) {
                    LooseAdoption.removePort(loose, level, pos, face, player);
                    level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                        SoundSource.BLOCKS, 0.7F, 1.0F);
                    player.displayClientMessage(Component.translatable("linepipes.message.port_removed",
                        LooseAdoption.faceName(face)), true);
                }
                return InteractionResult.sidedSuccess(level.isClientSide);
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        if (pointed.isCoupling() && pointed.direction() != null && player.isShiftKeyDown()) {
            Direction face = pointed.direction();
            if (!level.isClientSide) {
                int tier = loose.couplingTier(face);
                LooseAdoption.removeCoupling(loose, level, pos, face, player);
                level.playSound(null, pos, SoundEvents.ITEM_FRAME_REMOVE_ITEM,
                    SoundSource.BLOCKS, 0.7F, 1.0F);
                player.displayClientMessage(Component.translatable("linepipes.message.coupling_removed",
                    LooseAdoption.faceName(face),
                    Component.translatable("linepipes.coupling.tier", tier)), true);
            }
            return InteractionResult.sidedSuccess(level.isClientSide);
        }
        return InteractionResult.sidedSuccess(level.isClientSide);
    }
}
