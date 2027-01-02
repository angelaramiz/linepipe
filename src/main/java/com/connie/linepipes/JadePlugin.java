package com.connie.linepipes;

import snownee.jade.api.IWailaClientRegistration;
import snownee.jade.api.IWailaCommonRegistration;
import snownee.jade.api.IWailaPlugin;
import snownee.jade.api.WailaPlugin;

/**
 * Punto de entrada opcional de Jade (Forge 1.20.1, API 11.x).
 *
 * <p>Jade descubre esta clase por la anotación {@code @WailaPlugin} en su
 * escaneo de mods. Si Jade no está presente, la clase no se carga nunca y
 * LinePipes funciona sin errores ni clases faltantes.
 */
@WailaPlugin(LinePipes.MOD_ID)
public final class JadePlugin implements IWailaPlugin {
    public JadePlugin() {
    }

    @Override
    public void register(IWailaCommonRegistration registration) {
        registration.registerBlockDataProvider(PipeJadeProvider.INSTANCE, PipeBlockEntity.class);
        registration.registerBlockDataProvider(PipeJadeProvider.INSTANCE, LiquidPipeBlockEntity.class);
        registration.registerBlockDataProvider(PipeJadeProvider.INSTANCE, LooseAttachmentBlockEntity.class);
        registration.registerBlockDataProvider(PipeJadeProvider.INSTANCE, AutoCrafterPipeBlockEntity.class);
    }

    @Override
    public void registerClient(IWailaClientRegistration registration) {
        registration.registerBlockComponent(PipeJadeProvider.INSTANCE, PipeBlock.class);
        registration.registerBlockComponent(PipeJadeProvider.INSTANCE, LiquidPipeBlock.class);
        // El icono del puerto apuntado solo se consulta si el proveedor esta
        // registrado como proveedor de icono; WirelessPipeBlock hereda de
        // PipeBlock y queda cubierto por el registro de PipeBlock.
        registration.registerBlockIcon(PipeJadeProvider.INSTANCE, PipeBlock.class);
        registration.registerBlockIcon(PipeJadeProvider.INSTANCE, LiquidPipeBlock.class);
        registration.registerBlockComponent(PipeJadeProvider.INSTANCE, LooseAttachmentBlock.class);
        registration.registerBlockIcon(PipeJadeProvider.INSTANCE, LooseAttachmentBlock.class);
        registration.registerBlockComponent(PipeJadeProvider.INSTANCE, AutoCrafterPipeBlock.class);
        registration.registerBlockIcon(PipeJadeProvider.INSTANCE, AutoCrafterPipeBlock.class);
    }
}
