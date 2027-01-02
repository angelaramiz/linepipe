package com.connie.linepipes;

import net.minecraft.client.gui.screens.MenuScreens;
import net.minecraft.resources.ResourceLocation;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.client.event.EntityRenderersEvent;
import net.minecraftforge.client.event.ModelEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.event.lifecycle.FMLClientSetupEvent;

/** Registers the port screen and the port renderer on the client only. */
@Mod.EventBusSubscriber(modid = LinePipes.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD, value = Dist.CLIENT)
public final class ClientSetup {
    private ClientSetup() {
    }

    @SubscribeEvent
    public static void onClientSetup(FMLClientSetupEvent event) {
        event.enqueueWork(() -> {
            MenuScreens.register(LinePipes.PORT_MENU.get(), PortScreen::new);
            MenuScreens.register(LinePipes.ENDER_MENU.get(), EnderScreen::new);
            MenuScreens.register(LinePipes.AUTO_CRAFTING_BENCH_MENU.get(), AutoCraftingBenchScreen::new);
            MenuScreens.register(LinePipes.GATE_MENU.get(), GateScreen::new);
            MenuScreens.register(LinePipes.TERMINAL_MENU.get(), TerminalScreen::new);
            MenuScreens.register(LinePipes.AUTO_CRAFTER_MENU.get(), AutoCrafterScreen::new);
        });
    }

    @SubscribeEvent
    public static void onRegisterRenderers(EntityRenderersEvent.RegisterRenderers event) {
        event.registerBlockEntityRenderer(LinePipes.PIPE_ENTITY.get(), PipePortRenderer::new);
        event.registerBlockEntityRenderer(LinePipes.LIQUID_PIPE_ENTITY.get(),
            PipeCouplingRenderer.Liquid::new);
        event.registerBlockEntityRenderer(LinePipes.LOOSE_ATTACHMENT_ENTITY.get(),
            LooseAttachmentRenderer::new);
        event.registerBlockEntityRenderer(LinePipes.AUTOCRAFTER_PIPE_ENTITY.get(),
            AutoCrafterRenderer::new);
    }

    /** Hornea una sola vez las 98 plantillas de geometria compartidas. */
    @SubscribeEvent
    public static void onRegisterAdditionalModels(ModelEvent.RegisterAdditional event) {
        for (String location : PipeModelBindings.templateLocations()) {
            event.register(new ResourceLocation(location));
        }
    }

    /** Sustituye el modelo proxy de cada estado por el modelo dinamico del bloque. */
    @SubscribeEvent
    public static void onModifyBakingResult(ModelEvent.ModifyBakingResult event) {
        DynamicPipeModels.install(event.getModels(), event.getModelBakery());
    }
}
