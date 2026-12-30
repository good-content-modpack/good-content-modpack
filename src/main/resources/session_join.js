// Disposable full-pack clients only. Do not let Quick Play race a cold or unpublished server.
;(function () {
    const Minecraft = Java.loadClass('net.minecraft.client.Minecraft')
    const TitleScreen = Java.loadClass('net.minecraft.client.gui.screens.TitleScreen')
    const ConnectScreen = Java.loadClass('net.minecraft.client.gui.screens.ConnectScreen')
    const ServerAddress = Java.loadClass('net.minecraft.client.multiplayer.resolver.ServerAddress')
    const ServerData = Java.loadClass('net.minecraft.client.multiplayer.ServerData')
    let attempted = false
    ForgeEvents.onEvent('net.minecraftforge.event.TickEvent$ClientTickEvent', event => {
        if (attempted || event.phase.name() != 'END') return
        var mc = Minecraft.getInstance()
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
