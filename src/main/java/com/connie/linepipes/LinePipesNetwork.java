package com.connie.linepipes;

import java.util.function.Supplier;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkDirection;
import net.minecraftforge.network.NetworkEvent;
import net.minecraftforge.network.NetworkRegistry;
import net.minecraftforge.network.simple.SimpleChannel;

/**
 * Canal minimo cliente -> servidor para acciones que el cliente Forge no
 * puede delegar en el paquete vanilla (romper el puerto sin romper la tuberia).
 */
public final class LinePipesNetwork {
    private static final String PROTOCOL = "1";
    public static final SimpleChannel CHANNEL = NetworkRegistry.newSimpleChannel(
        new ResourceLocation(LinePipes.MOD_ID, "main"), () -> PROTOCOL,
        NetworkRegistry.acceptMissingOr(PROTOCOL), NetworkRegistry.acceptMissingOr(PROTOCOL));
    private static boolean registered;

    private LinePipesNetwork() {
    }

    public static void register() {
        if (registered) {
            return;
        }
        registered = true;
        CHANNEL.messageBuilder(BreakPortMessage.class, 0, NetworkDirection.PLAY_TO_SERVER)
            .encoder(BreakPortMessage::encode)
            .decoder(BreakPortMessage::decode)
            .consumerMainThread(BreakPortMessage::handle)
            .add();
    }

    public static void sendBreakPort(BlockPos pos, Direction face) {
        CHANNEL.sendToServer(new BreakPortMessage(pos, face));
    }

    public record BreakPortMessage(BlockPos pos, Direction face) {
        public void encode(FriendlyByteBuf buffer) {
            buffer.writeBlockPos(pos);
            buffer.writeEnum(face);
        }

        public static BreakPortMessage decode(FriendlyByteBuf buffer) {
            return new BreakPortMessage(buffer.readBlockPos(), buffer.readEnum(Direction.class));
        }

        public void handle(Supplier<NetworkEvent.Context> supplier) {
            NetworkEvent.Context context = supplier.get();
            ServerPlayer player = context.getSender();
            if (player != null) {
                context.enqueueWork(() -> PortBreak.handleClientRequest(player, pos, face));
            }
            context.setPacketHandled(true);
        }
    }
}
