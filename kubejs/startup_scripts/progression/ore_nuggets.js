// Keep fallback IDs registered. Nuclear Engineering owns thorium stock in Lineage.
StartupEvents.registry('item', event => {
    const products = JSON.parse(String(JsonIO.readString('kubejs/config/ore_products.json')))
    // Registry identity comes from the product roster, never from presentation metadata.
    const tints = products.tints || {}
    Object.keys(products.nuggets).forEach(metal => {
        const id = products.nuggets[metal]
        if (typeof id !== 'string' || !/^kubejs:[a-z0-9_]+_nugget$/.test(id)) return
        const tint = tints[metal]
        const color = typeof tint === 'string' && /^#[0-9a-fA-F]{6}$/.test(tint) ? tint : '#FF00FF'
        const builder = event.create(id)
            .displayName(metal.charAt(0).toUpperCase() + metal.slice(1) + ' Nugget')
            .texture('kubejs:item/ore_nugget_base').color(0, color)
        if (metal !== 'thorium' || !Platform.isLoaded('fission_reactors')) {
            builder.tag('forge:nuggets').tag('forge:nuggets/' + metal)
        }
    })
})
