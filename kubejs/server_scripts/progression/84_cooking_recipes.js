// priority: -100001
// Sole cooking recipe installer. Validate changed sources and the complete
// replacement plan before mutating recipes; retain unrelated native routes.
ServerEvents.recipes(function (event) {
    // Read one snapshot: raw Gson is also used directly for serializer payloads
    // so numeric-looking shaped pattern keys (e.g. "0") remain untouched.
    var rawPolicy = JsonIO.readJson('kubejs/config/cooking_recipes.json')
    var policy = rawPolicy && JSON.parse(String(rawPolicy))
    if (!policy || String(policy.schema) !== 'better_cooking:recipe_policy.v1' || policy.enabled !== true ||
        !policy.routes || !policy.definitions || !policy.remove_ids || !policy.expected_sources || !policy.source_recipe_hashes) {
        throw new Error('[cooking-recipes] Missing or incomplete recipe plan')
    }
    var Objects = Java.loadClass('java.util.Objects')
    var rawSources = rawPolicy.getAsJsonObject('expected_sources')
    var rawDefinitions = rawPolicy.getAsJsonArray('definitions')
    function sameJson(left, right) { return Objects.equals(JsonIO.of(left), JsonIO.of(right)) }
    var seen = {}, owned = {}, remove = {}, pendingIds = {}, pendingSources = {}, pendingCounts = {}
    var id, i, route, definition, target, action
    var market = 'kubejs:food_eras/market_fried_rice'
    var pineapple = 'fruitsdelight:cooking/pineapple_fried_rice'
    var requestedPending = policy.pending_source_ids === undefined ? [] : policy.pending_source_ids
    if (!Array.isArray(requestedPending)) throw new Error('[cooking-recipes] Invalid pending source ID list')
    var requested = new Set()
    for (i = 0; i < requestedPending.length; i++) {
        id = requestedPending[i]
        if (typeof id !== 'string' || !policy.routes[id] || id === market || id === pineapple || requested.has(id)) {
            throw new Error('[cooking-recipes] Invalid pending source ID ' + id)
        }
        requested.add(id)
        // The inventory also classifies historical non-edited queued food rows.
        // Never use that roster to retire or gate retained recipes.
        if (String(policy.routes[id].action) !== 'retain') pendingIds[id] = true
    }
    if (event.addedRecipes) event.addedRecipes.forEach(function (recipe) {
        if (recipe.removed) return
        var key = String(recipe.getId())
        pendingSources[key] = recipe
        pendingCounts[key] = (pendingCounts[key] || 0) + 1
    })
    function nativeRows(key) {
        var rows = []
        event.forEachRecipe({id: String(key)}, function (recipe) { if (!recipe.removed) rows.push(recipe) })
        return rows
    }

    // Only sources that this installer replaces/removes need a live source
    // comparison. The historical 2,160 retained rows are not a global food
    // qualification gate (nor a reason to reject unrelated ore/tray changes).
    var problems = []
    for (id in policy.routes) {
        route = policy.routes[id]
        action = String(route.action)
        if (action === 'retain') continue
        if (['redirect', 'replace', 'remove'].indexOf(action) < 0 || !route.reason ||
            !policy.source_recipe_hashes[id] || !policy.expected_sources[id] || !rawSources.has(id)) {
            throw new Error('[cooking-recipes] Invalid changed route ' + id)
        }
        // The former market recipe was pack-authored in food_eras.js; it no
        // longer queues an FD recipe, so require its stable ID to be vacant.
        var nativeMatches = nativeRows(id)
        var queuedCount = pendingCounts[id] || 0
        if (id === market) {
            if (nativeMatches.length || queuedCount) problems.push('Old market FD source still active ' + id)
            continue
        }
        var pending = pendingIds[id] === true
        if (nativeMatches.length !== (pending ? 0 : 1) || queuedCount !== (pending ? 1 : 0)) {
            problems.push('Missing/duplicate changed source recipe ' + id + ' (native=' + nativeMatches.length + ', queued=' + queuedCount + ')')
            continue
        }
        var candidate = pending ? pendingSources[id] : nativeMatches[0]
        if (pending) candidate.serialize()
        var actual = candidate.json
        var expected = rawSources.get(String(id))
        if (!Objects.equals(actual, expected)) {
            problems.push('Changed source recipe ' + id + ' expected=' + expected + ' actual=' + actual)
        }
    }
    if (problems.length) throw new Error('[cooking-recipes] Changed source validation failed (' + problems.length + '):\n' + problems.join('\n'))

    // Assert the two separately approved fixed wok ports preserve each source
    // formulation, bowl payment and feast-block output. No quality on the feast.
    var friedRice = [pineapple, market]
    for (i = 0; i < friedRice.length; i++) {
        id = friedRice[i]
        route = policy.routes[id]
        var source = policy.expected_sources[id]
        if (!route || String(route.action) !== 'redirect' || !source ||
            !source.ingredients || source.ingredients.length !== 6 || !source.container || !source.result ||
            !sameJson(source.container, { item: 'minecraft:bowl' }) ||
            !sameJson(source.result, { item: 'fruitsdelight:pineapple_fried_rice' })) {
            throw new Error('[cooking-recipes] Invalid fried-rice source ' + id)
        }
        var port = route.definitions && route.definitions[0] && route.definitions[0].json
        if (!port || String(port.type) !== 'kaleidoscope_cookery:pot' ||
            !port.ingredients || !port.result || !port.carrier ||
            !sameJson(port.ingredients, source.ingredients) || !sameJson(port.result, source.result) ||
            !sameJson(port.carrier, source.container) || Number(port.time) !== Number(source.cookingtime) ||
            Number(port.stir_fry_count) !== 3 || port.soup_base || port.quality) {
            throw new Error('[cooking-recipes] Fried-rice cost/output drift ' + id)
        }
    }

    // Validate the full set of *changes* before any event.custom/event.remove.
    for (i = 0; i < policy.definitions.length; i++) {
        definition = policy.definitions[i]
        id = String(definition.id)
        if (!definition.json || !definition.json.type || String(definition.json.type).indexOf('better_cooking:') === 0 || seen[id]) {
            throw new Error('[cooking-recipes] Invalid or duplicate definition ' + id)
        }
        seen[id] = definition.json
    }
    for (id in policy.routes) {
        route = policy.routes[id]
        action = String(route.action)
        if (action === 'retain' || action === 'remove') continue
        if (!route.definitions || !route.definitions.length) throw new Error('[cooking-recipes] Missing replacement ' + id)
        for (i = 0; i < route.definitions.length; i++) {
            target = String(route.definitions[i].id)
            if (!seen[target] || owned[target] || !sameJson(seen[target], route.definitions[i].json)) {
                throw new Error('[cooking-recipes] Missing, duplicate-owned or changed definition ' + target)
            }
            if (action === 'redirect' && (route.definitions.length !== 1 || target !== id)) {
                throw new Error('[cooking-recipes] Redirect must retain source ID ' + id)
            }
            owned[target] = id
        }
    }
    for (id in seen) {
        if (!owned[id]) throw new Error('[cooking-recipes] Orphan replacement ' + id)
        if (owned[id] !== id) {
            if (nativeRows(id).length || pendingCounts[id]) throw new Error('[cooking-recipes] Replacement ID already exists ' + id)
        }
    }
    for (i = 0; i < policy.remove_ids.length; i++) {
        id = String(policy.remove_ids[i]); route = policy.routes[id]
        if (remove[id] || !route || (String(route.action) !== 'replace' && String(route.action) !== 'remove') || seen[id]) {
            throw new Error('[cooking-recipes] Invalid exact removal ' + id)
        }
        if (String(route.action) === 'remove') {
            var canonical = policy.routes[String(route.canonical_recipe)]
            if (!canonical || String(canonical.action) !== 'retain' || String(route.canonical_recipe) === id) {
                throw new Error('[cooking-recipes] Removal lacks retained canonical route ' + id)
            }
        }
        remove[id] = true
    }
    for (id in policy.routes) {
        route = policy.routes[id]
        if ((String(route.action) === 'replace' || String(route.action) === 'remove') && !remove[id]) {
            throw new Error('[cooking-recipes] Missing removal ' + id)
        }
    }
    // Exact queued-object removal keeps the same-ID replacement that follows.
    for (id in pendingIds) {
        pendingSources[id].removed = true
    }
    for (i = 0; i < policy.definitions.length; i++) {
        definition = policy.definitions[i]
        event.custom(rawDefinitions.get(i).getAsJsonObject().getAsJsonObject('json')).id(String(definition.id))
    }
    for (i = 0; i < policy.remove_ids.length; i++) event.remove({ id: String(policy.remove_ids[i]) })
    console.info('[cooking-recipes] Installed ' + policy.definitions.length + ' definitions; removed ' + policy.remove_ids.length + ' exact IDs')
})
