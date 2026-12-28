// Stock portals from older saves can already be lit. Enforce closed gameplay
// entry on the server without deactivating portal blocks or preventing exits.
;(function () {
    const ServerPlayer = Java.loadClass('net.minecraft.server.level.ServerPlayer')
    ForgeEvents.onEvent('net.minecraftforge.event.entity.EntityTravelToDimensionEvent', event => {
        const player = event.getEntity()
        if (!(player instanceof ServerPlayer)) return
        if (String(event.getDimension().location()) !== 'minecraft:the_end') return
        if (String(player.level().dimension().location()) === 'minecraft:the_end') return
        // Retain administrative teleports; ordinary Creative is not an override.
        if (!player.hasPermissions(2)) event.setCanceled(true)
    })
})()
