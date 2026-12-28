// Shared recipe-surface helpers for retained expert-pass rewrites.
// Keep these small and Rhino-safe; recipe scripts call them through global.*.

global.bcRecipeIngredient = function (input) {
    if (typeof input !== 'string') return input
    if (input.charAt(0) === '#') return { tag: input.substring(1) }
    return { item: input }
}

global.bcRecipeResult = function (output, count) {
    var result = { item: output }
    if (count && count > 1) result.count = count
    return result
}

global.bcRecipeKey = function (keys) {
    var out = {}
    for (var key in keys) out[key] = global.bcRecipeIngredient(keys[key])
    return out
}

global.bcPatternWidth = function (pattern) {
    var width = 0
    for (var i = 0; i < pattern.length; i++) {
        var row = String(pattern[i] || '')
        if (row.length > width) width = row.length
    }
    return width
}

global.bcIsLargeFormatPattern = function (pattern) {
    return pattern.length > 3 || global.bcPatternWidth(pattern) > 3
}

global.bcCraftingPatternProblem = function (pattern, keys, limit) {
    if (!Array.isArray(pattern) || !pattern.length || pattern.length > limit || !keys || typeof keys !== 'object' || Array.isArray(keys))
        return 'invalid grid or keys (limit ' + limit + 'x' + limit + ')'
    if (typeof pattern[0] !== 'string' || !pattern[0].length || pattern[0].length > limit ||
        pattern.some(function (row) { return typeof row !== 'string' || row.length !== pattern[0].length }))
        return 'invalid grid dimensions (limit ' + limit + 'x' + limit + ')'
    var used = new Set(pattern.join('').split('').filter(function (symbol) { return symbol !== ' ' }))
    var names = Object.keys(keys)
    if (!used.size || used.size !== names.length || names.some(function (key) { return !used.has(key) }))
        return 'grid and key symbols do not match'
    if (names.some(function (key) {
        return typeof keys[key] !== 'string' || !/^#?(?:[a-z0-9_.-]+:)?[a-z0-9_./-]+$/.test(keys[key])
    })) return 'invalid item or tag selector'
    return null
}

global.bcFactoryCrafting = function (event, id, output, count, pattern, keys, mechanical) {
    // Create sets its supported native shaped serializer maximum to 9x9.
    var problem = global.bcCraftingPatternProblem(pattern, keys, mechanical ? 9 : 3)
    if (problem) { console.warn('[recipe-surface] kept native route for ' + id + ': ' + problem); return false }
    var staged = null
    try {
        if (mechanical) staged = event.custom({type: 'create:mechanical_crafting', acceptMirrored: false, pattern: pattern,
            key: global.bcRecipeKey(keys), result: global.bcRecipeResult(output, count || 1)})
        else {
            var recipeCount = count || 1
            staged = event.shaped(recipeCount > 1 ? recipeCount + 'x ' + output : output, pattern, keys)
        }
        if (!staged || staged.json === null) throw new Error('serializer rejected replacement')
        staged.id(id)
        return true
    } catch (error) {
        if (staged) staged.removed = true
        console.warn('[recipe-surface] kept native route for ' + id + ': ' + error)
        return false
    }
}

global.bcCreateCompacting = function (event, id, output, count, inputs, heat) {
    var recipe = {
        type: 'create:compacting',
        ingredients: inputs.map(global.bcRecipeIngredient),
        results: [global.bcRecipeResult(output, count || 1)],
        processingTime: 160
    }
    if (heat) recipe.heatRequirement = heat
    event.custom(recipe).id(id)
}

global.bcPncrStack = function (input, count) {
    var stack = global.bcRecipeIngredient(input)
    stack.type = 'pneumaticcraft:stacked_item'
    stack.count = count || 1
    return stack
}

global.bcPncrPressure = function (event, id, output, count, pressure, inputs) {
    event.custom({
        type: 'pneumaticcraft:pressure_chamber',
        inputs: inputs.map(function (entry) {
            if (typeof entry === 'string') return global.bcPncrStack(entry, 1)
            return global.bcPncrStack(entry.id, entry.count || 1)
        }),
        pressure: pressure,
        results: [global.bcRecipeResult(output, count || 1)]
    }).id(id)
}
