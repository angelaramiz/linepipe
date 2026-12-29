package com.connie.linepipes;

import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import net.minecraft.client.resources.model.BakedModel;
import net.minecraft.client.resources.model.ModelBakery;
import net.minecraft.client.resources.model.ModelResourceLocation;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.api.distmarker.OnlyIn;

/**
 * Instala los modelos dinamicos de LinePipes justo despues del horneado.
 *
 * <p>Los blockstates de las 57 tuberias y del Adaptador apuntan a una unica
 * variante proxy, de modo que ModelBakery hornea un solo modelo ligero para
 * todos sus estados (evita cientos de miles de MultiPartBakedModel con sus
 * predicados). Despues, aqui, se sustituye el modelo de cada estado por la
 * instancia dinamica del bloque y se asigna un grupo de modelo distinto a cada
 * estado para que el cliente redibuje cuando cambian brazos o flechas.
 */
@OnlyIn(Dist.CLIENT)
final class DynamicPipeModels {
    private static final int GROUP_BASE = 1_000_000;

    private DynamicPipeModels() {
    }

    static void install(Map<ResourceLocation, BakedModel> models, ModelBakery bakery) {
        Map<String, BakedModel> templateModels = new HashMap<>();
        int missingTemplates = 0;
        for (String location : PipeModelBindings.templateLocations()) {
            ResourceLocation id = new ResourceLocation(location);
            BakedModel baked = models.get(id);
            if (baked == null) {
                missingTemplates++;
                LinePipes.LOGGER.warn("LinePipes cliente: plantilla sin hornear {}", location);
            } else {
                templateModels.put(location, baked);
            }
        }

        Map<String, DynamicPipeBakedModel> byPath = new LinkedHashMap<>();
        Map<String, Block> blockByPath = new LinkedHashMap<>();
        for (Map.Entry<String, PipeModelBindings.BlockDef> entry : PipeModelBindings.blocks().entrySet()) {
            String path = entry.getKey();
            ResourceLocation blockId = new ResourceLocation(LinePipes.MOD_ID, path);
            if (!BuiltInRegistries.BLOCK.containsKey(blockId)) {
                LinePipes.LOGGER.warn("LinePipes cliente: bloque enlazado inexistente {}", blockId);
                continue;
            }
            Block block = BuiltInRegistries.BLOCK.get(blockId);
            PipeModelBindings.BlockDef definition = entry.getValue();
            PipeModelBindings.Geometry geometry = PipeModelBindings.geometries()
                    .get(definition.geom());
            if (geometry == null) {
                LinePipes.LOGGER.warn("LinePipes cliente: geometria desconocida {} para {}",
                        definition.geom(), path);
                continue;
            }
            Map<String, BakedModel> parts = new HashMap<>();
            for (Map.Entry<String, String> part : geometry.parts().entrySet()) {
                BakedModel baked = templateModels.get(part.getValue());
                if (baked != null) {
                    parts.put(part.getKey(), baked);
                }
            }
            byPath.put(path, new DynamicPipeBakedModel(block, definition, geometry, parts));
            blockByPath.put(path, block);
        }

        int statesReplaced = 0;
        for (Map.Entry<ResourceLocation, BakedModel> entry : models.entrySet()) {
            if (!(entry.getKey() instanceof ModelResourceLocation location)) {
                continue;
            }
            if (!LinePipes.MOD_ID.equals(location.getNamespace())
                    || "inventory".equals(location.getVariant())) {
                continue;
            }
            DynamicPipeBakedModel dynamic = byPath.get(location.getPath());
            if (dynamic != null) {
                entry.setValue(dynamic);
                statesReplaced++;
            }
        }

        int groupId = GROUP_BASE;
        for (Map.Entry<String, Block> entry : blockByPath.entrySet()) {
            for (BlockState state : entry.getValue().getStateDefinition().getPossibleStates()) {
                bakery.getModelGroups().put(state, groupId++);
            }
        }

        LinePipes.LOGGER.info("LinePipes cliente: {} bloques dinamicos, {} estados enlazados, "
                        + "{} plantillas de geometria, {} sin hornear",
                byPath.size(), statesReplaced, templateModels.size(), missingTemplates);
    }
}
