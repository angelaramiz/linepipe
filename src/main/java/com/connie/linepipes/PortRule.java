package com.connie.linepipes;

import java.util.Locale;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.tags.ItemTags;
import net.minecraft.tags.TagKey;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraftforge.registries.ForgeRegistries;

/**
 * One line rule attached to a pipe face.
 *
 * <p>Patterns: {@code minecraft:iron_ingot} matches one item,
 * {@code #forge:ingots} matches an item tag, {@code @create} matches a mod.
 * An allowed rule turns the face into a whitelist; a denied rule always wins.
 */
public final class PortRule {
    public enum Kind { ITEM, TAG, MOD }

    private final Kind kind;
    private final String pattern;
    private final boolean deny;

    public PortRule(Kind kind, String pattern, boolean deny) {
        this.kind = kind;
        this.pattern = pattern;
        this.deny = deny;
    }

    public static PortRule parse(String raw, boolean deny) {
        if (raw.startsWith("#")) {
            return new PortRule(Kind.TAG, raw.substring(1), deny);
        }
        if (raw.startsWith("@")) {
            return new PortRule(Kind.MOD, raw.substring(1), deny);
        }
        return new PortRule(Kind.ITEM, raw, deny);
    }

    public boolean isDeny() {
        return deny;
    }

    public String pattern() {
        return pattern;
    }

    public Kind kind() {
        return kind;
    }

    public boolean matches(ItemStack stack) {
        if (stack.isEmpty()) {
            return false;
        }
        return switch (kind) {
            case ITEM -> {
                ResourceLocation id = ForgeRegistries.ITEMS.getKey(stack.getItem());
                yield id != null && id.toString().equals(pattern);
            }
            case MOD -> {
                ResourceLocation id = ForgeRegistries.ITEMS.getKey(stack.getItem());
                yield id != null && id.getNamespace().equals(pattern);
            }
            case TAG -> {
                ResourceLocation id = ResourceLocation.tryParse(pattern);
                if (id == null) {
                    yield false;
                }
                TagKey<Item> tag = TagKey.create(Registries.ITEM, id);
                yield stack.is(tag);
            }
        };
    }

    public String describe() {
        String prefix = kind == Kind.TAG ? "#" : kind == Kind.MOD ? "@" : "";
        return (deny ? "-" : "+") + prefix + pattern;
    }

    public String toLowerCasePattern() {
        return pattern.toLowerCase(Locale.ROOT);
    }
}
