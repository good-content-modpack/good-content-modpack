// Keep each rock distinct in the smeltery. Tank-only: no placeable blocks or buckets.
StartupEvents.registry('fluid', function (event) {
    var colors = JsonIO.read('kubejs/config/grout_tints.json')
    JsonIO.read('kubejs/data/kubejs/tags/items/grout_linings.json').values.forEach(function (source) {
        var rock = String(source)
        var name = rock.split(':')[1].split('_').map(s => s.charAt(0).toUpperCase() + s.slice(1)).join(' ')
        var tint = colors && String(colors[rock])
        if (!tint || !/^#[0-9a-fA-F]{6}$/.test(tint)) {
            console.warn('[refractory-linings] invalid/missing tint for ' + rock + '; using #808080')
            tint = '#808080' // Color-only fallback: the saved fluid registry identity must not change.
        }
        event.create('molten_lining_' + rock.replace(':', '_')).displayName('Molten Crushed ' + name)
            .thickTexture(parseInt(tint.slice(1), 16)).noBucket().noBlock()
    })
})
