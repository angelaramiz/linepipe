package com.connie.linepipes;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;

/**
 * Autocrafter recipe engine (H10-F9/F10). Filled in F9/F10; F8 keeps the
 * lifecycle hooks so the block sleeps immediately without recipes.
 */
final class AutoCrafterEngine {
    private AutoCrafterEngine() {
    }

    static void tick(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be) {
        if (!be.hasValidController()) {
            be.setStatus("no_controller", "");
            be.sleep(level);
            return;
        }
        if (be.configuredRecipeCount() == 0) {
            be.setStatus("no_recipe", "");
            be.sleep(level);
            return;
        }
        be.setStatus("idle", "");
        be.sleep(level);
    }

    static void onBlockRemoved(ServerLevel level, BlockPos pos, AutoCrafterPipeBlockEntity be) {
    }

    static void onBlockLoaded(AutoCrafterPipeBlockEntity be) {
    }
}
