package com.connie.linepipes;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.saveddata.SavedData;

/**
 * Roles stamped on inventory blocks with the port marker add-on.
 *
 * <p>Saved per server level (dimension), keyed by the inventory position.
 * A position without an entry is unmarked and keeps the old per-face behaviour.
 * Marks are tied to the inventory block that was marked: when that block is
 * broken or replaced, the mark is cleared so a new inventory placed later at
 * the same coordinates starts clean instead of inheriting the old role.
 */
public final class PortMarks extends SavedData {
    private static final String DATA_NAME = "linepipes_port_marks";

    private final Map<BlockPos, PortRole> roles = new HashMap<>();
    /**
     * Transient identity of the block entity that was marked at each position.
     * Not saved: after a chunk or world reload it is taken again from the
     * loaded block entity. Within a running session it detects a block that
     * was replaced without passing through air (creative pick, /setblock).
     */
    private final Map<BlockPos, BlockEntity> anchors = new HashMap<>();
    private ServerLevel level;

    public static PortMarks get(ServerLevel level) {
        PortMarks data = level.getDataStorage().computeIfAbsent(
            PortMarks::load, PortMarks::new, DATA_NAME);
        data.level = level;
        return data;
    }

    /** Role of the inventory at that position, or null when unmarked or orphaned. */
    public PortRole roleAt(BlockPos pos) {
        PortRole role = roles.get(pos);
        if (role == null) {
            return null;
        }
        if (isOrphaned(pos)) {
            removeMark(pos);
            return null;
        }
        return role;
    }

    public boolean hasRole(BlockPos pos) {
        return roles.containsKey(pos);
    }

    public void setRole(BlockPos pos, PortRole role) {
        if (role == null) {
            removeMark(pos);
        } else {
            BlockPos key = pos.immutable();
            roles.put(key, role);
            BlockEntity be = level == null ? null : level.getBlockEntity(key);
            if (be == null) {
                anchors.remove(key);
            } else {
                anchors.put(key, be);
            }
            setDirty();
        }
    }

    /**
     * True when the marked position is loaded and no longer holds the same
     * inventory block entity (block broken, replaced or no item handler).
     * Unloaded positions keep their mark until their chunk is loaded again.
     */
    private boolean isOrphaned(BlockPos pos) {
        if (level == null || !level.isLoaded(pos)) {
            return false;
        }
        BlockEntity be = level.getBlockEntity(pos);
        if (!PortMarkerItem.hasItemHandler(be)) {
            return true;
        }
        BlockEntity anchor = anchors.get(pos);
        if (anchor == null) {
            anchors.put(pos.immutable(), be);
            return false;
        }
        return anchor != be;
    }

    private void removeMark(BlockPos pos) {
        roles.remove(pos);
        anchors.remove(pos);
        setDirty();
    }

    /** Clears the mark of a position whose block was broken or replaced. */
    public void clearOnRemoval(BlockPos pos) {
        if (roles.containsKey(pos)) {
            removeMark(pos);
        }
    }

    /**
     * Validates one position and clears its mark if it is orphaned.
     * Returns true when a mark was removed so the caller can refresh visuals.
     */
    public boolean pruneAt(BlockPos pos) {
        if (!roles.containsKey(pos) || !isOrphaned(pos)) {
            return false;
        }
        removeMark(pos);
        return true;
    }

    /**
     * Clears every orphaned mark in loaded chunks. Marks in unloaded chunks
     * are kept untouched. Returns the positions whose mark was removed.
     */
    public List<BlockPos> prune() {
        List<BlockPos> cleared = new ArrayList<>();
        for (BlockPos pos : new ArrayList<>(roles.keySet())) {
            if (isOrphaned(pos)) {
                removeMark(pos);
                cleared.add(pos);
            }
        }
        return cleared;
    }

    /** Drops transient block-entity anchors for an unloaded chunk. */
    public void forgetChunk(int chunkX, int chunkZ) {
        anchors.keySet().removeIf(pos -> (pos.getX() >> 4) == chunkX && (pos.getZ() >> 4) == chunkZ);
    }

    public int size() {
        return roles.size();
    }

    private static PortMarks load(CompoundTag tag) {
        PortMarks data = new PortMarks();
        ListTag list = tag.getList("Marks", Tag.TAG_COMPOUND);
        for (int i = 0; i < list.size(); i++) {
            CompoundTag entry = list.getCompound(i);
            PortRole role = PortRole.byName(entry.getString("Role"));
            if (role == null) {
                continue;
            }
            data.roles.put(new BlockPos(entry.getInt("X"), entry.getInt("Y"), entry.getInt("Z")), role);
        }
        return data;
    }

    @Override
    public CompoundTag save(CompoundTag tag) {
        ListTag list = new ListTag();
        for (Map.Entry<BlockPos, PortRole> entry : roles.entrySet()) {
            CompoundTag item = new CompoundTag();
            item.putInt("X", entry.getKey().getX());
            item.putInt("Y", entry.getKey().getY());
            item.putInt("Z", entry.getKey().getZ());
            item.putString("Role", entry.getValue().id());
            list.add(item);
        }
        tag.put("Marks", list);
        return tag;
    }
}
