// Final recipe-graph reporting pass for bc.crafting_policy.v1. The existing
// pre-application backlog remains non-blocking; every finding names the recipe,
// family, and item so runtime-snapshot review can distinguish removals from leaks.
function bcPolicyItemIds(value, result, consuming) {
    if (value == null) return true // optional stack/branch fields may be absent
    if (typeof value === 'string') {
        if (!/^(?:[a-z0-9_.-]+:)?[a-z0-9_./-]+$/.test(value)) return false
        result.push(value.indexOf(':') >= 0 ? value : 'minecraft:' + value)
        return true
    }
    if (Array.isArray(value)) {
        var complete = true
        value.forEach(function (entry) { if (!bcPolicyItemIds(entry, result, consuming)) complete = false })
        return complete
    }
    if (typeof value !== 'object' || value.type === 'forge:difference' || value.type === 'forge:intersection') return false
    if (value.item !== undefined) return bcPolicyItemIds(value.item, result, consuming)
    if (typeof value.tag === 'string') return true // A tag name is not an exact item ID.
    if (consuming && value.ingredient !== undefined) return bcPolicyItemIds(value.ingredient, result, consuming)
    if (consuming && value.ingredient_list !== undefined) return bcPolicyItemIds(value.ingredient_list, result, consuming)
    return false
}

var BC_POLICY_RECIPE_ROLES = {
    'minecraft:crafting_shaped': ['key', 'result'], 'create:mechanical_crafting': ['key', 'result'],
    'machine_parts:part_variant': ['key', 'result'], 'machine_parts:mechanical_part_variant': ['key', 'result'],
    'machine_parts:powergrid_mechanical_variant': ['key', 'result'], 'machine_parts:trackwork_mechanical': ['key', 'result'],
    'machine_parts:bulk_wheel_variant': ['key', 'result'], 'sophisticatedstorage:storage_tier_upgrade': ['key', 'result'],
    'minecraft:crafting_shapeless': ['ingredients', 'result'], 'minecraft:stonecutting': ['ingredient', 'result'],
    'minecraft:smelting': ['ingredient', 'result'], 'minecraft:blasting': ['ingredient', 'result'],
    'minecraft:campfire_cooking': ['ingredient', 'result'], 'minecraft:smoking': ['ingredient', 'result'],
    'minecraft:smithing_transform': ['template,base,addition', 'result'],
    'pneumaticcraft:pressure_chamber': ['inputs', 'results'],
    'tconstruct:casting_table': ['cast', 'result'], 'tconstruct:casting_basin': ['cast', 'result'],
    'malum:runeworking': ['primaryInput,secondaryInput', 'output'],
    'malum:spirit_infusion': ['input,extra_items', 'output'], 'hexerei:mixingcauldron': ['ingredients', 'output'],
    'create:sequenced_assembly': ['ingredient', 'results']
}
;['compacting','crushing','cutting','deploying','filling','haunting','item_application','milling','mixing','pressing','splashing'].forEach(function (name) {
    BC_POLICY_RECIPE_ROLES['create:' + name] = ['ingredients','results']
})

function bcPolicyRecipeRoles(data, inputs, outputs, finalOutputs) {
    if (!data || typeof data !== 'object') return false
    if (data.type === 'forge:conditional') {
        if (!Array.isArray(data.recipes) || !data.recipes.length) return false
        var complete = true
        data.recipes.forEach(function (branch) {
            if (!branch || !bcPolicyRecipeRoles(branch.recipe, inputs, outputs, finalOutputs)) complete = false
        })
        return complete
    }
    var roles = Object.prototype.hasOwnProperty.call(BC_POLICY_RECIPE_ROLES, data.type) ? BC_POLICY_RECIPE_ROLES[data.type] : null
    if (!roles) return false
    var known = true
    roles[0].split(',').forEach(function (field) {
        if (field === 'key') {
            if (!data.key || typeof data.key !== 'object' || !Array.isArray(data.pattern)) { known = false; return }
            new Set(data.pattern.join('').split('')).forEach(function (symbol) {
                if (symbol !== ' ' && (!Object.prototype.hasOwnProperty.call(data.key, symbol) ||
                    !bcPolicyItemIds(data.key[symbol], inputs, true))) known = false
            })
        } else if (!bcPolicyItemIds(data[field], inputs, true)) known = false
    })
    if (finalOutputs && !bcPolicyItemIds(data[roles[1]], outputs, false)) known = false
    if (data.type === 'create:sequenced_assembly' && Array.isArray(data.sequence)) {
        data.sequence.forEach(function (step) { if (!bcPolicyRecipeRoles(step, inputs, outputs, false)) known = false })
    }
    return known
}

function bcPolicyMatchesPrefix(id, selector) {
    var split = id.indexOf(':')
    var namespace = split < 0 ? '' : id.substring(0, split)
    var path = split < 0 ? id : id.substring(split + 1)
    if (selector.namespace && namespace !== selector.namespace) return false
    if (selector.id_prefix && path.indexOf(selector.id_prefix) !== 0) return false
    return !!(selector.namespace || selector.id_prefix)
}

ServerEvents.recipes(function (event) {
    var contract, quarantine
    try {
        contract = global.bcReadCraftingPolicy()
        quarantine = global.bcReadQuarantine()
    } catch (error) {
        console.warn('[bc.crafting_policy.v1] pre-application recipe report: INCOMPLETE; invalid policy: ' + error)
        return
    }
    var exactCuts = quarantine.items
    var exactFamilies = Object.create(null)
    var prefixFamilies = []
    var exactCutLookup = Object.create(null)
    exactCuts.forEach(function (item) { exactCutLookup[item] = true })
    contract.families.forEach(function (family) {
        if (family.disposition === 'creative_or_technical' || family.disposition === 'supported') return
        family.selectors.forEach(function (selector) {
            if (selector.tag) return
            var rule = { family: family.id, selector: selector }
            if (selector.exact_id) {
                if (!exactFamilies[selector.exact_id]) exactFamilies[selector.exact_id] = []
                exactFamilies[selector.exact_id].push(rule)
            } else {
                prefixFamilies.push(rule)
            }
        })
    })

    var findings = {}
    function recordMatches(id, item, output) {
        if (exactCutLookup[item]) {
            findings[(output ? 'leak|' + id + '|quarantine|' : 'consumer|' + id + '|') + item] = true
        }
        var exact = exactFamilies[item]
        if (exact) exact.forEach(function (rule) {
            findings[(output ? 'leak|' : 'family-consumer|') + id + '|' + rule.family + '|' + item] = true
        })
        prefixFamilies.forEach(function (rule) {
            if (bcPolicyMatchesPrefix(item, rule.selector)) {
                findings[(output ? 'leak|' : 'family-consumer|') + id + '|' + rule.family + '|' + item] = true
            }
        })
    }
    var scanned = 0, skipped = 0, unknownRoles = 0
    function inspect(recipe) {
        if (recipe.removed) return
        var id = '<unknown recipe>', data
        try {
            id = String(recipe.getId())
            recipe.serialize()
            data = JSON.parse(String(recipe.json))
            if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('expected a recipe object')
        } catch (error) {
            skipped++
            console.warn('[bc.crafting_policy.v1] unreadable recipe JSON: ' + id + ' (' + error + ')')
            return
        }
        scanned++
        if ((data.type === 'unknown' || data.type === undefined) && typeof recipe.getType === 'function') data.type = String(recipe.getType())
        var inputIds = []
        var outputIds = []
        if (!bcPolicyRecipeRoles(data, inputIds, outputIds, true)) unknownRoles++
        inputIds.forEach(function (item) { recordMatches(id, item, false) })
        outputIds.forEach(function (item) { recordMatches(id, item, true) })
    }
    event.forEachRecipe({}, inspect)
    if (event.addedRecipes) event.addedRecipes.forEach(inspect)

    var keys = Object.keys(findings).sort()
    keys.forEach(function (finding) {
        console.info('[bc.crafting_policy.v1] pre-application: ' + finding.replace(/\|/g, ': '))
    })
    if (skipped || unknownRoles) {
        console.warn('[bc.crafting_policy.v1] pre-application recipe report: INCOMPLETE; ' + skipped + ' unreadable, ' +
            scanned + ' scanned, ' + unknownRoles + ' with unknown recipe roles, ' + keys.length + ' observed findings')
    } else {
        console.info('[bc.crafting_policy.v1] pre-application recipe report: ' + keys.length + ' exact findings in ' + scanned + ' readable recipes')
    }
})
