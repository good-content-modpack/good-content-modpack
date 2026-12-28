// priority: 100
// Share reload admission between recipe removals, loot and the diagnostic report.
;(function () {
    var ITEM_ID = /^[a-z0-9_.-]+:[a-z0-9_./-]+$/
    var MOD_ID = /^[a-z0-9_.-]+$/
    var ID_PATH = /^[a-z0-9_./-]+$/
    var DISPOSITIONS = ['cut', 'authority', 'canonical_duplicate', 'supported', 'creative_or_technical']
    var ROLES = ['world', 'presentation', 'gameplay_system', 'integration', 'content', 'infrastructure', 'edge_provider']
    var STATES = ['not_applicable', 'full']
    function object(value) { return value !== null && typeof value === 'object' && !Array.isArray(value) }
    function match(regex, value) { return typeof value === 'string' && regex.test(value) }
    function read(path, schema) {
        var data
        try { data = JSON.parse(String(JsonIO.readString(path))) }
        catch (error) { throw new Error(path + ': unreadable policy: ' + error) }
        if (!object(data) || data.schema !== schema) throw new Error(path + ': invalid or missing ' + schema)
        return data
    }
    function selector(row) {
        if (!object(row)) return false
        var fields = Object.keys(row)
        if (fields.length === 1 && match(ITEM_ID,row.exact_id)) return true
        if (fields.length === 1 && match(ITEM_ID,row.tag)) return true
        return fields.length > 0 && fields.every(function (key) {
            return (key === 'namespace' && match(MOD_ID,row.namespace)) ||
                (key === 'id_prefix' && match(ID_PATH,row.id_prefix))
        })
    }
    global.bcReadQuarantine = function () {
        var path = 'kubejs/config/quarantined_items.json'
        var data = read(path, 'bc.quarantined_items.v1')
        if (!Array.isArray(data.items) || !data.items.length || !data.items.every(function (id) { return match(ITEM_ID,id) })) {
            throw new Error(path + ': expected a nonempty exact item-ID list')
        }
        return data
    }
    global.bcReadCraftingPolicy = function () {
        var path = 'kubejs/config/crafting_policy.json'
        var data = read(path, 'bc.crafting_policy.v1')
        if (!object(data.namespaces) || !Array.isArray(data.families) || !data.families.length) {
            throw new Error(path + ': expected namespaces and a nonempty families list')
        }
        var seen = new Set()
        data.families.forEach(function (family) {
            if (!object(family) || !match(MOD_ID,family.id) || seen.has(family.id) ||
                DISPOSITIONS.indexOf(family.disposition) < 0 || !Array.isArray(family.selectors) ||
                !family.selectors.length || !family.selectors.every(selector)) {
                throw new Error(path + ': invalid or duplicate family rule ' + (family && family.id))
            }
            seen.add(family.id)
        })
        return data
    }
    var lastRules = null
    global.bcEnforcedCraftingRules = function () {
        try {
            lastRules = {policy:global.bcReadCraftingPolicy(), quarantine:global.bcReadQuarantine()}
        } catch (error) {
            if (!lastRules) throw error
            console.error('[crafting-policy] invalid reload, retained last complete enforcement rules: ' + error)
        }
        return lastRules
    }
    global.bcValidCraftingClassification = function (row) {
        return object(row) && ROLES.indexOf(row.primary_role) >= 0 && STATES.indexOf(row.support_state) >= 0
    }
})()
