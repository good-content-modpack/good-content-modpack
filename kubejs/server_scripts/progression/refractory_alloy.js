// priority: -100008
// After stock, compatibility, manufacturing and Lineage recipe replacements.
function bcRefractoryLinings(visit) {
    JsonIO.read('kubejs/data/kubejs/tags/items/grout_linings.json').values.forEach(function (source) {
        var suffix = String(source).replace(':', '_')
        visit('kubejs:crushed_lining_' + suffix, 'kubejs:molten_lining_' + suffix)
    })
}

ServerEvents.tags('fluid', function (event) {
    bcRefractoryLinings(function (item, fluid) { event.add('kubejs:molten_linings', fluid) })
})
ServerEvents.tags('item', function (event) {
    ;['create:create_ingots', 'createdeco:internal/ingots/andesite_ingots'].forEach(function (tag) {
        event.remove(tag, 'create:andesite_alloy')
        event.add(tag, 'tconstruct:seared_brick')
    })
})

ServerEvents.recipes(function (event) {
    var old = 'create:andesite_alloy'
    var alloy = 'tconstruct:seared_brick'
    // replaceInput alone misses nested Forge conditions, custom serializers
    // and recipes queued by the pack. Edit only exact input IDs, never substrings.
    var replacements = new Map()
    function rewrite(recipe) {
        if (recipe.removed) return
        recipe.serialize()
        var text = String(recipe.json)
        var id = String(recipe.getId())
        if (text.indexOf('"' + old + '"') < 0) {
            replacements.delete(id) // a later live queued definition already owns this ID
            return
        }
        var data = JSON.parse(text)
        if (data.type === 'unknown') data.type = String(recipe.getType())
        var changed = false
        function ingredient(value) {
            if (value === old) { changed = true; return alloy }
            if (Array.isArray(value)) return value.map(ingredient)
            if (!value || typeof value !== 'object') return value
            var roles = ['item', 'ingredient', 'ingredients', 'ingredient_list']
            if (value.type === 'forge:difference') roles = roles.concat(['base', 'subtracted'])
            if (value.type === 'forge:intersection') roles.push('children')
            roles.forEach(function (key) {
                if (Object.prototype.hasOwnProperty.call(value, key)) value[key] = ingredient(value[key])
            })
            return value
        }
        function legacyOutput(value) {
            if (Array.isArray(value)) return value.some(legacyOutput)
            return value === old || (!!value && typeof value === 'object' && legacyOutput(value.item))
        }
        function visit(recipe) {
            if (!recipe || typeof recipe !== 'object') return
            if (recipe.type === 'forge:conditional') {
                recipe.recipes.forEach(function (branch) { visit(branch.recipe) })
                return
            }
            // Conditions, serialized NBT, tags, and other metadata are neither
            // payments nor produced item stacks.
            if (recipe.key) Object.keys(recipe.key).forEach(function (key) { recipe.key[key] = ingredient(recipe.key[key]) })
            ;['ingredient','ingredients','input','inputs','primaryInput','secondaryInput','pedestalItems',
                'reagent','cast','template','addition','base'].forEach(function (key) {
                if (Object.prototype.hasOwnProperty.call(recipe, key)) recipe[key] = ingredient(recipe[key])
            })
            if (recipe.type === 'create:sequenced_assembly') {
                if (Array.isArray(recipe.sequence)) recipe.sequence.forEach(visit)
                // Retain the pinned failed assembly weight, but not obsolete alloy output.
                if (id === 'create:sequenced_assembly/precision_mechanism' && Array.isArray(recipe.results)) {
                    recipe.results.forEach(function (stack) {
                        if (stack && stack.item === old) { stack.item = 'minecraft:andesite'; changed = true }
                    })
                }
            }
            if (['result', 'results', 'output', 'outputs'].some(function (key) { return legacyOutput(recipe[key]) }))
                throw new Error('Unexpected Andesite Alloy output: ' + id)
        }
        visit(data)
        if (!changed) { replacements.delete(id); return }
        var previous = replacements.get(id) || { originals: [] }
        if (previous.originals.indexOf(recipe) < 0) previous.originals.push(recipe)
        previous.data = data // Keep the last queued definition, but retire originals only after all validation.
        replacements.set(id, previous)
    }
    // Custom serializers don't all expose ingredients. Prefilter the original
    // JSON before serializing; queued typed recipes don't have JSON yet.
    event.forEachRecipe({}, function (recipe) {
        if (String(recipe.json).indexOf('"' + old + '"') >= 0) rewrite(recipe)
    })
    event.addedRecipes.forEach(rewrite)

    // TCon's AlloyRecipe marks matched tank slots as used. A smeltery merges
    // identical fluids, so three slots from this tag require three rock IDs.
    // Read the complete lining catalogue before changing any original recipe.
    var melts = []
    bcRefractoryLinings(function (item, fluid) {
        melts.push({ item: item, fluid: fluid })
    })
    replacements.forEach(function (replacement, id) {
        replacement.originals.forEach(function (recipe) { recipe.removed = true })
        event.custom(replacement.data).id(id)
    })
    melts.forEach(function (melt) {
        event.custom({type: 'tconstruct:melting', ingredient: {item: melt.item}, temperature: 600, time: 53,
            result: {fluid: melt.fluid, amount: 250}}).id('kubejs:refractory/melt/' + melt.item.split(':')[1])
    })
    var lining = {tag: 'kubejs:molten_linings', amount: 250}
    event.custom({type: 'tconstruct:alloy', temperature: 600,
        inputs: [lining, lining, lining, {fluid: 'tconstruct:molten_clay', amount: 250}],
        result: {fluid: 'tconstruct:seared_stone', amount: 750}}).id('kubejs:refractory/alloy')

    // One-way recovery for old stacks and tanks. No recipe creates either legacy form.
    event.custom({type: 'tconstruct:melting', ingredient: {item: old}, temperature: 600, time: 53,
        result: {fluid: 'tconstruct:seared_stone', amount: 250}}).id('kubejs:refractory/recover_item')
    event.custom({type: 'tconstruct:casting_table', cast: {tag: 'tconstruct:casts/multi_use/ingot'},
        fluid: {fluid: 'kubejs:molten_andesite_alloy', amount: 90}, result: alloy, cooling_time: 89})
        .id('kubejs:refractory/recover_fluid')
})
