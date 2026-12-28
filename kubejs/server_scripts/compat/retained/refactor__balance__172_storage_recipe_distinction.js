// STORE-02: keep wood storage at the verified copper-tier capacity while
// giving barrels and chests distinct, visible construction costs. Copper
// storage remains disabled by sophisticatedcore-common.toml.
ServerEvents.recipes(function (event) {
    if (!Platform.isLoaded('sophisticatedstorage')) return

    // Native oak conversion otherwise remains a second chest + lever outcome.
    event.remove({ id: 'sophisticatedstorage:oak_chest_from_vanilla_chest' })

    var woods = ['oak', 'spruce', 'birch', 'jungle', 'acacia', 'dark_oak', 'mangrove', 'cherry', 'bamboo', 'crimson', 'warped']
    // The authored data override retains GenericWoodStorageRecipe's native
    // mixed/non-custom-wood predicate and now charges eight planks + a lever.
    // It consumes no stateful barrel; the vanilla-barrel bypass stays removed.

    function replaceEnabledWood(sourceId, outputId, targetId, wood, pattern, key) {
        // KubeJS's admitted native inventory is already gated by Forge conditions.
        // Item.exists would still pass for a configured-off registered item.
        event.forEachRecipe({ id: sourceId }, function (source) {
            if (source.removed) return
            source.serialize()
            var inherited = JSON.parse(String(source.json))
            if (inherited.type !== 'minecraft:crafting_shaped' || !inherited.result || inherited.result.item !== outputId) {
                console.error('[wood-storage] left unreviewed native recipe unchanged: ' + sourceId)
                return
            }
            var target = { type:'minecraft:crafting_shaped', pattern:pattern, key:key,
                result:{ item: outputId, nbt: '{woodType:"' + wood + '"}' } }
            ;['conditions', 'forge:conditions'].forEach(function (name) {
                if (inherited[name]) target[name] = inherited[name]
            })
            // Retain the exact native per-item recipe-only setting, even when
            // the source inventory strips already evaluated conditions.
            var conditions = target.conditions || []
            if (!conditions.some(function (rule) {
                return rule.type === 'sophisticatedcore:item_enabled' && rule.itemRegistryName === outputId
            })) target.conditions = conditions.concat([{ type:'sophisticatedcore:item_enabled', itemRegistryName:outputId }])
            var installed = event.custom(target)
            if (!installed || installed.json === null) throw new Error('[wood-storage] serializer refused ' + targetId)
            installed.id(targetId)
            source.removed = true
        })
    }

    woods.forEach(function (wood) {
        var barrelId = 'sophisticatedstorage:' + wood + '_barrel'
        var chestId = 'sophisticatedstorage:' + wood + '_chest'
        // Upstream now parses Quark conversions. Keep the same plank cost even if
        // disabled variant chests remain registered and pass Forge's item_exists.
        event.remove({ id: chestId + '_from_quark_' + wood + '_chest' })

        var plank = { item:'minecraft:' + wood + '_planks' }, lever = { item:'minecraft:lever' }
        replaceEnabledWood(barrelId, 'sophisticatedstorage:barrel', 'kubejs:storage/' + wood + '_barrel_plank_ring',
            wood, ['PPP', 'PLP', 'PPP'], { P:plank, L:lever })

        // One exact-family plank distinguishes every authored wood outcome.
        replaceEnabledWood(chestId, 'sophisticatedstorage:chest', 'kubejs:storage/' + wood + '_chest_container',
            wood, ['P', 'C', 'L'], { P:plank, C:{ item:'minecraft:chest' }, L:lever })
    })
})
