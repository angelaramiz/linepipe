package com.connie.linepipes;

import java.util.HashMap;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.saveddata.SavedData;

/**
 * Roles stamped on inventory blocks with the port marker add-on.
 *
 * <p>Saved per server level (dimension), keyed by the inventory position.
 * A position without an entry is unmarked and keeps the old per-face behaviour.
 */
public final class PortMarks extends SavedData {
    private static final String DATA_NAME = "linepipes_port_marks";

    private final Map<BlockPos, PortRole> roles = new HashMap<>();

    public static PortMarks get(ServerLevel level) {
        return level.getDataStorage().computeIfAbsent(
            PortMarks::load, PortMarks::new, DATA_NAME);
    }

    /** Role of the inventory at that position, or null when unmarked. */
    public PortRole roleAt(BlockPos pos) {
        return roles.get(pos);
    }

    public void setRole(BlockPos pos, PortRole role) {
        if (role == null) {
            roles.remove(pos);
        } else {
            roles.put(pos.immutable(), role);
        }
        setDirty();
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
