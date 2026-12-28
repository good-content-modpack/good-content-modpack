// Stable tank-only fluids for native stock that has no molten counterpart.
// No new metal source, ore, alloy, bucket, or world block. Keep these IDs when
// changing recipes so a saved tank remains readable across pack updates.
StartupEvents.registry('fluid', event => {
    const path = 'kubejs/config/stock_only_metals.json'
    let names
    try { names = JSON.parse(String(JsonIO.readString(path))) }
    catch (error) { throw new Error(path + ': unreadable catalog: ' + error) }
    if (!names || typeof names !== 'object' || Array.isArray(names) || !Object.keys(names).length) {
        throw new Error(path + ': expected a nonempty fluid catalog')
    }
    const ids = Object.keys(names)
    ids.forEach(id => {
        if (!/^[a-z][a-z0-9_]*$/.test(id) || typeof names[id] !== 'string' || !names[id].trim()) {
            throw new Error(path + ': invalid fluid id or label: ' + id)
        }
    })
    // Registry continuity is independent of the recipe catalog. These are the
    // retained stock IDs after the explicit Cataclysm retirement.
    const retained = ('azure_neodymium compressed_iron cursed dark dark_metal deep_void_dark_steel dragonsteel_fire ' +
        'dragonsteel_ice dragonsteel_lightning fiery hallowed_gold hellforged iesnium industrial_iron ironwood ' +
        'malignant_pewter pale_steel scarlet_neodymium soul_fused soul_stained_steel').split(' ')
    retained.forEach(id => {
        if (ids.indexOf(id) < 0) throw new Error(path + ': missing retained tank fluid molten_stock_' + id)
    })
    ids.forEach(m => event.create('molten_stock_'+m)
        .displayName('Molten '+names[m]).thickTexture(0xe3a666).noBucket().noBlock())
})
