// kubejs/server_scripts/badfurnace.js
;(function () {
    var DEBUG = true
    var NUGGETS_ORE_RAW = 4
    var NUGGETS_RAW_BLOCK = 36
    var TYPES = ['minecraft:smelting', 'minecraft:blasting']
    var NUGGET_TAG_PREFIXES = ['forge:nuggets/', 'c:nuggets/']

    function log(msg) { if (DEBUG) console.log('[ore_to_nuggets] ' + msg) }
    function warn(msg) { console.log('[ore_to_nuggets] ' + msg) }

    function itemExists(id) {
        try { return !Item.of(id).isEmpty() } catch (e) { return false }
    }

    function endsWith(s, suf) {
        s = '' + s
        return s.length >= suf.length && s.substring(s.length - suf.length) === suf
    }

    function splitId(id) {
        var match = /^(?:([a-z0-9_.-]+):)?([a-z0-9_./-]+)$/.exec(String(id))
        return match ? { ns: match[1] || 'minecraft', path: match[2] } : null
    }

    function getResultItemId(json) {
        if (!json || !json.has('result')) return null
            var el = json.get('result')
            if (!el) return null

                if (el.isJsonPrimitive && el.isJsonPrimitive()) {
                    try { return '' + el.getAsString() } catch (e1) { return null }
                }

                if (el.isJsonObject && el.isJsonObject()) {
                    var obj = el.getAsJsonObject()
                    if (obj.has('item')) {
                        try { return '' + obj.get('item').getAsString() } catch (e2) { return null }
                    }
                }

                return null
    }

    function pickNuggetId(base, preferredNs) {
        var i, tag, ids

        for (i = 0; i < NUGGET_TAG_PREFIXES.length; i++) {
            tag = '#' + NUGGET_TAG_PREFIXES[i] + base
            try {
                ids = Ingredient.of(tag).itemIds
                if (ids && ids.length) return '' + ids[0]
            } catch (e1) {}
        }

        var same = preferredNs + ':' + base + '_nugget'
        if (itemExists(same)) return same

            var mc = 'minecraft:' + base + '_nugget'
            if (itemExists(mc)) return mc

                return null
    }

    function tagPath(tagId) {
        var t = '' + tagId
        var parts = t.split(':')
        return parts.length > 1 ? parts[1] : parts[0]
    }

    function tagMatchesOreOrRaw(tagId, base) {
        try {
            var path = tagPath(tagId)
            if (path === (base + '_ores') || path === ('ores_' + base)) return true
            var seg = path.split('/')
            if (seg.length < 2) return false
                var kind = seg[seg.length - 2]
                var name = seg[seg.length - 1]
                if (name !== base) return false
                    return (kind === 'ores' || kind === 'raw_materials')
        } catch (e) { return false }
    }

    function tagMatchesRawBlock(tagId, base) {
        try {
            var seg = tagPath(tagId).split('/')
            if (seg.length < 2) return false
                var kind = seg[seg.length - 2]
                var name = seg[seg.length - 1]
                if (kind !== 'storage_blocks') return false
                    return (name === ('raw_' + base) || name === (base + '_raw'))
        } catch (e) { return false }
    }

    function itemMatchesOreOrRaw(itemId, base) {
        try {
            var parsed = splitId(itemId)
            if (!parsed) return false
            var p = parsed.path
            if (base === 'gold' && parsed.ns === 'minecraft' && p === 'nether_gold_ore') return true
            if (p === (base + '_ore')) return true
                if (p === ('deepslate_' + base + '_ore')) return true
                    if (p === ('raw_' + base)) return true
                        if (p === (base + '_raw')) return true
        } catch (e) {}
        return false
    }

    function itemMatchesRawBlock(itemId, base) {
        try {
            var parsed = splitId(itemId)
            if (!parsed) return false
            var p = parsed.path
            if (p === ('raw_' + base + '_block')) return true
                if (p === (base + '_raw_block')) return true
                    if (p === ('raw_' + base + '_bricks')) return true
                        if (p === (base + '_raw_bricks')) return true
        } catch (e) {}
        return false
    }

    // Returns: 'raw_block' | 'ore_raw' | null
    function ingredientKind(ingEl, base) {
        if (!ingEl) return null

            if (ingEl.isJsonArray && ingEl.isJsonArray()) {
                var arr = ingEl.getAsJsonArray()
                var kind = null
                for (var i = 0; i < arr.size(); i++) {
                    var branch = ingredientKind(arr.get(i), base)
                    if (!branch || (kind && kind !== branch)) return null
                    kind = branch
                }
                return kind
            }

            if (ingEl.isJsonObject && ingEl.isJsonObject()) {
                var obj = ingEl.getAsJsonObject()
                // A difference may narrow its base, but cannot add differently priced inputs.
                if (obj.has('type') && String(obj.get('type').getAsString()) === 'forge:difference') {
                    return obj.has('base') ? ingredientKind(obj.get('base'), base) : null
                }

                if (obj.has('item')) {
                    try {
                        var it = '' + obj.get('item').getAsString()
                        if (itemMatchesRawBlock(it, base)) return 'raw_block'
                            if (itemMatchesOreOrRaw(it, base)) return 'ore_raw'
                                return null
                    } catch (e1) { return null }
                }

                if (obj.has('tag')) {
                    try {
                        var tg = '' + obj.get('tag').getAsString()
                        if (tagMatchesRawBlock(tg, base)) return 'raw_block'
                            if (tagMatchesOreOrRaw(tg, base)) return 'ore_raw'
                                return null
                    } catch (e2) { return null }
                }
            }

            return null
    }

    ServerEvents.recipes(function (event) {
        var changed = 0
        var skippedUnsupportedResult = 0
        var skippedNotTarget = 0
        var skippedNoNugget = 0
        var errored = 0

        TYPES.forEach(function (typeId) {
            event.forEachRecipe({ type: typeId }, function (r) {
                var rid = '' + r.getId()
                var json = r.json

                try {
                    var resultId = getResultItemId(json)
                    if (!resultId) return

                        var res = splitId(resultId)
                        if (!res) { skippedUnsupportedResult++; return }
                        var base = null
                        if (endsWith(res.path, '_ingot')) {
                            base = res.path.substring(0, res.path.length - '_ingot'.length)
                        } else if (endsWith(res.path, '_block')) {
                            base = res.path.substring(0, res.path.length - '_block'.length)
                        } else {
                            skippedUnsupportedResult++
                            return
                        }

                        if (!json || !json.has('ingredient')) return
                            var ingEl = json.get('ingredient')

                            var kind = ingredientKind(ingEl, base)
                            if (!kind) { skippedNotTarget++; return }
                            if (endsWith(res.path, '_block') && kind !== 'raw_block') {
                                skippedNotTarget++
                                return
                            }

                            var nuggetId = pickNuggetId(base, res.ns)
                            if (!nuggetId) { skippedNoNugget++; return }

                            var replacement = JSON.parse(String(json))
                            // Keep the original serializer and full input JSON, including typed
                            // Forge predicates and every alternative. An unfamiliar envelope
                            // cannot be safely rebuilt by coercing its ingredient.
                            if (replacement.type !== typeId) throw new Error('unexpected cooking recipe serializer')
                            var outCount = (kind === 'raw_block') ? NUGGETS_RAW_BLOCK : NUGGETS_ORE_RAW
                            replacement.result = { item: nuggetId, count: outCount }
                            var staged = event.custom(replacement)
                            if (!staged || staged.json === null) throw new Error('cooking serializer rejected the recipe')
                            staged.id(rid)
                            r.removed = true
                            changed++
                            if (DEBUG) log(typeId + ' ' + rid + ' : ' + resultId + ' (' + kind + ') -> ' + outCount + 'x ' + nuggetId)
                } catch (e) {
                    errored++
                    warn('ERROR at ' + rid + ': ' + e)
                }
            })
        })

        log('done: changed=' + changed +
        ' skippedUnsupportedResult=' + skippedUnsupportedResult +
        ' skippedNotTarget=' + skippedNotTarget +
        ' skippedNoNugget=' + skippedNoNugget +
        ' errored=' + errored)
    })
})()

// Keep the canonical sand-tag glass recipe after mod datapacks narrow it.
ServerEvents.recipes(function (event) {
    event.remove({ id: 'minecraft:glass' })
    event.smelting('minecraft:glass', '#minecraft:smelts_to_glass')
        .xp(0.1)
        .cookingTime(200)
        .id('minecraft:glass')
})
