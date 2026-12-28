// priority: -100003
// Before ingot_rewrites: it also processes queued recipes and replaces
// the glass pedestal's iron with brass without losing the selected color.
// Malum selects the first matching primary + spirits BEFORE looking at
// pedestals. Increasing counts is not a discriminator: matches uses >=.
ServerEvents.recipes(event => {
    if (!Platform.isLoaded('malum')) return
    function prepare(path, change) {
        const id = 'malum:' + path
        const matches = []
        event.addedRecipes.forEach(recipe => {
            if (!recipe.removed && String(recipe.getId()) === id) matches.push(recipe)
        })
        if (matches.length === 0) event.forEachRecipe({ id: id }, recipe => { if (!recipe.removed) matches.push(recipe) })
        if (matches.length !== 1) throw new Error('expected one live recipe ' + id + '; found ' + matches.length)
        const recipe = matches[0]
        recipe.serialize()
        const data = JSON.parse(String(recipe.json))
        change(data)
        return { id: id, recipe: recipe, data: data }
    }
    function install(rows) {
        const staged = []
        try {
            rows.forEach(row => {
                const next = event.custom(row.data)
                if (next) staged.push(next)
                if (!next || next.json === null) throw new Error('serializer rejected recipe ' + row.id)
                next.id(row.id)
            })
        } catch (failure) {
            staged.forEach(recipe => { recipe.removed = true })
            throw failure
        }
        rows.forEach(row => { if (row.recipe) row.recipe.removed = true })
    }
    function revise(path, change) {
        try { install([prepare(path, change)]) }
        catch (error) { console.warn('[malum-selection] kept original ' + path + ': ' + error) }
    }
    // One Power would also shadow four Power (blazing quartz). Keep the
    // alchemical impetus, durability, time and total number of spirits.
    revise('spirit_crucible/glowstone_dust', data => { data.spirits = [{ type: 'sacred', count: 1 }] })
    revise('spirit_crucible/redstone', data => { data.spirits = [{ type: 'wicked', count: 1 }] })
    revise('spirit_crucible/prismarine_shard', data => {
        data.spirits = [{ type: 'aqueous', count: 2 }, { type: 'aerial', count: 2 }]
    })
    const glass = { aqueous: 'blue', earthen: 'brown', arcane: 'purple', infernal: 'red' }
    Object.keys(glass).forEach(kind => {
        revise('spirit_infusion/' + kind + '_spirited_glass', data => {
            data.input = { count: 16, item: 'minecraft:' + glass[kind] + '_stained_glass' }
        })
    })

    // The bench has no third slot. Only the inlay marker, not cosmetic NBT,
    // distinguishes the two inputs. Lodestone reads Forge ingredient JSON here.
    function tablet(kind, reagent, pairs) {
        const item = 'malum:' + kind + '_tablet'
        const marked = { type: 'forge:partial_nbt', item: item, nbt: { bc_inlaid: 1 } }
        const plain = { type: 'forge:difference', base: { item: item }, subtracted: marked }
        const title = kind.replace('_', ' ') + ' tablet'
        const mark = { display: { Name: JSON.stringify({ text: 'Inlaid ' + title, italic: false }) }, bc_inlaid: 1 }
        try {
            const rows = []
            pairs.forEach(pair => pair.forEach((rune, index) => {
                rows.push(prepare('runeworking/rune_of_' + rune, data => {
                    const input = data.primaryInput
                    if (data.type !== 'malum:runeworking' || !data.output || data.output.item !== 'malum:rune_of_' + rune ||
                        !input || input.item !== item || (input.count !== undefined && input.count !== 1) ||
                        Object.keys(input).some(key => key !== 'item' && key !== 'count') || !data.secondaryInput) {
                        throw new Error('unexpected native tablet bill for rune_of_' + rune)
                    }
                    data.primaryInput = Object.assign({}, index === 0 ? plain : marked, { count: 1 })
                }))
            }))
            rows.push({ id: 'kubejs:malum/inlay_' + kind + '_tablet', data: {
                type: 'minecraft:crafting_shapeless', ingredients: [plain, { item: 'minecraft:' + reagent }],
                result: { item: item, count: 1, nbt: mark }
            } })
            install(rows)
        } catch (error) {
            console.warn('[malum-selection] kept original tablet routes for ' + kind + '; inlay omitted: ' + error)
        }
    }
    tablet('tainted_rock', 'iron_nugget', [['aliment_cleansing', 'reactive_shielding'], ['fervor', 'reinforcement']])
    tablet('void', 'lapis_lazuli', [['igneous_solace', 'spell_mastery'], ['toughness', 'twinned_duration']])
    tablet('runewood', 'gold_nugget', [['loyalty', 'warding']])
    tablet('soulwood', 'clay_ball', [['the_arena', 'the_seas']])
})
