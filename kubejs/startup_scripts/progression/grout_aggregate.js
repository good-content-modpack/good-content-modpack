// Stable IDs retain the original rock identity through milling and storage.
global.bcReadGroutPalette = function () {
    const path = 'kubejs/data/kubejs/tags/items/grout_linings.json'
    const data = JSON.parse(String(JsonIO.readString(path)))
    if (!data || !Array.isArray(data.values) || data.values.length < 3) {
        throw new Error(path + ': expected at least three concrete host IDs')
    }
    const seen = new Set(['minecraft_moss_block','natures_spirit_red_moss_block'])
    data.values.forEach(id => {
        if (typeof id !== 'string' || !/^[a-z0-9_.-]+:[a-z0-9_.-]+$/.test(id) || seen.has(id.replace(':','_'))) {
            throw new Error(path + ': invalid or duplicate aggregate id from ' + id)
        }
        seen.add(id.replace(':','_'))
    })
    return data.values
}

global.bcGroutRecipePalette = function () {
    try {
        // Rhino re-enters this try block from several independent recipe callbacks.
        var ids = global.bcReadGroutPalette()
        if (ids.join(',') !== global.BC_STARTUP_GROUT_PALETTE) throw new Error('palette differs from startup registry')
        ids.forEach(id => {
            const crushed = 'kubejs:crushed_lining_' + id.replace(':','_')
            if (!Item.exists(id) || !Item.exists(crushed)) throw new Error('unavailable host or aggregate: ' + id)
        })
        return ids
    } catch (error) {
        console.warn('[grout] kept existing routes; restore the palette or fully restart: ' + error)
        return null
    }
}

StartupEvents.registry('item', event => {
    const palette = global.bcReadGroutPalette()
    let colors
    try { colors = JSON.parse(String(JsonIO.readString('kubejs/config/grout_tints.json'))) }
    catch (error) { console.warn('[grout] unreadable cosmetic tint map: ' + error) }
    const fallback = []
    // Preserve the former four-shard calcite yield without the old biome provider.
    event.create('calcite_shard').displayName('Calcite Shard')
        .texture('kubejs:item/crushed_lining_base').color(0, '#eae7df')
    function register(id, tint) {
        const name = id.split(':')[1].split('_').map(s => s.charAt(0).toUpperCase()+s.slice(1)).join(' ')
        if (typeof tint !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(tint)) {
            fallback.push(id)
            tint = '#a4a09b'
        }
        event.create('crushed_lining_'+id.replace(':','_')).displayName('Crushed '+name)
            .texture('kubejs:item/crushed_lining_base').color(0,tint)
    }
    palette.forEach(source => register(source, colors && colors[source]))
    // Keep Build 114 inventory stacks readable; neither moss is milled or accepted in grout.
    register('minecraft:moss_block', '#596e2d')
    register('natures_spirit:red_moss_block', '#7d3933')
    if (fallback.length) console.warn('[grout] neutral tint for: ' + fallback.join(', '))
    global.BC_STARTUP_GROUT_PALETTE = palette.join(',')
})
