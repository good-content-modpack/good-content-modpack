// Disposable full-pack clients only. Do not let Quick Play race a cold or unpublished server.
;(function () {
    const Minecraft = Java.loadClass('net.minecraft.client.Minecraft')
    const TitleScreen = Java.loadClass('net.minecraft.client.gui.screens.TitleScreen')
    const ConnectScreen = Java.loadClass('net.minecraft.client.gui.screens.ConnectScreen')
    const ServerAddress = Java.loadClass('net.minecraft.client.multiplayer.resolver.ServerAddress')
    const ServerData = Java.loadClass('net.minecraft.client.multiplayer.ServerData')
    const DisconnectedScreen = Java.loadClass('net.minecraft.client.gui.screens.DisconnectedScreen')
    let attempted = false, observedDeparture = false
    ForgeEvents.onEvent('net.minecraftforge.event.TickEvent$ClientTickEvent', event => {
        if (event.phase.name() != 'END' || observedDeparture) return
        var mc = Minecraft.getInstance()
        if (attempted) {
            // Observe only the reason rendered by this peer. The controller never
            // publishes the nonce to this script or sends it as a chat marker.
            if (DisconnectedScreen && mc.screen instanceof DisconnectedScreen) {
                observedDeparture = true
                var message = String(mc.screen.getNarrationMessage().getString())
                var kick = message.match(/(?:^|\n|\. ?)((?:Session|Heat phase) complete [0-9a-f-]{36})$/)
                if (kick) console.info('BC_DISCONNECT_SCREEN ' + kick[1])
            }
            return
        }
        if (!(mc.screen instanceof TitleScreen) || mc.getOverlay() != null || mc.player != null) return
        var port = Number(JsonIO.read('kubejs/config/gc_session_join.json').port)
        if (port === 0) return
        attempted = true // A failed login must never turn into a reconnect.
        if (!(port > 0 && port <= 65535 && port === Math.floor(port))) throw new Error('Invalid PT join port')
        var host = '127.0.0.1'
        ConnectScreen.startConnecting(mc.screen, mc, new ServerAddress(host, port),
            new ServerData('PT', host + ':' + port, false), true)
    })
})()
