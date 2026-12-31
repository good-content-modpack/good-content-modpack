const { test } = require('node:test')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { join } = require('node:path')
const vm = require('node:vm')

const source = readFileSync(join(__dirname, '../../main/resources/session_join.js'), 'utf8')
function fixture() {
    class TitleScreen {}
    const mc = { screen: new TitleScreen(), getOverlay() { return this.overlay }, player: null }
    const calls = [], logs = []
    class DisconnectedScreen {
        constructor(message) { this.getNarrationMessage = () => ({getString: () => message}) }
    }
    let tick, port = 0
    const classes = {
        'net.minecraft.client.Minecraft': { getInstance: () => mc },
        'net.minecraft.client.gui.screens.TitleScreen': TitleScreen,
        'net.minecraft.client.gui.screens.DisconnectedScreen': DisconnectedScreen,
        'net.minecraft.client.gui.screens.ConnectScreen': { startConnecting: (...args) => calls.push(args) },
        'net.minecraft.client.multiplayer.resolver.ServerAddress': class { constructor(host, port) { this.host = host; this.port = port } },
        'net.minecraft.client.multiplayer.ServerData': class { constructor(name, target) { this.target = target } }
    }
    vm.runInNewContext(source, {
        Java: { loadClass: name => classes[name] },
        console: { info: line => logs.push(line) },
        ForgeEvents: { onEvent(name, callback) {
            assert.equal(name, 'net.minecraftforge.event.TickEvent$ClientTickEvent')
            tick = callback
        } },
        JsonIO: { read(path) { assert.equal(path, 'kubejs/config/gc_session_join.json'); return {port} } }
    })
    return { mc, calls, logs, DisconnectedScreen, publish: value => { port = value }, tick: (phase = 'END') => tick({phase: {name: () => phase}}) }
}

test('client-first and server-first boots both attempt exactly one loopback login', () => {
    for (const clientFirst of [true, false]) {
        const f = fixture()
        if (clientFirst) { f.tick(); f.tick() }
        f.publish(32567)
        f.tick('START')
        f.mc.overlay = {}; f.tick(); f.mc.overlay = null
        const menu = f.mc.screen
        f.mc.screen = {}; f.tick(); f.mc.screen = menu
        assert.equal(f.calls.length, 0)
        f.tick(); f.tick()
        assert.equal(f.calls.length, 1)
        const [screen, client, address, data, quickPlay] = f.calls[0]
        assert.equal(screen, menu); assert.equal(client, f.mc)
        assert.equal(address.host, '127.0.0.1'); assert.equal(address.port, 32567)
        assert.equal(data.target, '127.0.0.1:32567'); assert.equal(quickPlay, true)
    }
})

test('only a rendered final kick reason supplies one independent receipt without reconnecting', () => {
    const reason = 'Session complete a9302d26-cccc-438d-b1bc-85a21717c5d1'
    for (const message of [reason, 'Disconnected', reason + '-wrong', 'Chat: ' + reason]) {
        const f = fixture()
        f.publish(32567); f.tick()
        f.mc.screen = new f.DisconnectedScreen('Connection Lost. ' + message)
        f.tick(); f.tick()
        assert.deepEqual(f.logs, message === reason ? ['BC_DISCONNECT_SCREEN ' + reason] : [])
        assert.equal(f.calls.length, 1)
    }
})

test('invalid gate cannot connect or retry', () => {
    const f = fixture()
    f.publish(65536); assert.throws(() => f.tick(), /Invalid PT join port/)
    f.publish(32567); f.tick(); assert.equal(f.calls.length, 0)
})
