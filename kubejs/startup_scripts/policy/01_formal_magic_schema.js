// priority: 100
// Native-free shape contract shared by formal-magic recipes, tags and source audit.
;(function () {
    var origins = ['core','hexerei','occultism','blood_magic','malum','goety']
    var proofs = ['common','uncommon','rare','epic','legendary']
    var resource = /^[a-z0-9_.-]+:[a-z0-9_./-]+$/
    var shortName = /^[a-z0-9_]+$/
    var selector = /^#?[a-z0-9_.-]+:[a-z0-9_./-]+$/
    function object(value) { return value !== null && typeof value === 'object' && !Array.isArray(value) }
    function text(value) { return typeof value === 'string' && value.trim().length > 0 }
    function matches(rule,value) { return typeof value === 'string' && rule.test(value) }
    function list(values, predicate) {
        return Array.isArray(values) && values.length > 0 && values.every(predicate) && new Set(values).size === values.length
    }
    function key(fullId) { return fullId.substring(fullId.indexOf(':')+1).replace(/^glyph_/,'') }
    function glyphId(name) { return name.indexOf(':') >= 0 ? name : 'ars_nouveau:glyph_' + name }
    function specimen(id) {
        return matches(resource,id) && id !== 'bloodmagic:blankslate' && !/^ars_(nouveau|elemental):/.test(id)
    }
    function fail(message) { throw new Error('[formal-magic] ' + message) }
    function knownOrigin(origin) { return origins.indexOf(origin) >= 0 }
    function tier(value) { return Number.isInteger(value) && value >= 1 && value <= 3 }

    global.bcValidateFormalMagic = function (data) {
        if (!object(data) || data.schema !== 'bc.formal_magic_domains.v4') fail('missing or invalid v4 catalogue')
        if (!object(data.proofs) || Object.keys(data.proofs).length !== proofs.length) fail('expected all five proof tiers')
        proofs.forEach(function (depth) {
            if (!list(data.proofs[depth],function (id) { return matches(resource,id) })) fail('invalid proof items for ' + depth)
        })
        if (!object(data.domains) || Object.keys(data.domains).length !== origins.length || !object(data.origin_milestones)) {
            fail('expected all reviewed origin domains and milestones')
        }
        origins.forEach(function (origin) {
            if (!list(data.domains[origin],function (id) { return matches(resource,id) })) fail('invalid origin reagents for ' + origin)
            if (origin !== 'core' && !list(data.origin_milestones[origin],function (id) { return matches(shortName,id) })) {
                fail('invalid origin milestones for ' + origin)
            }
        })
        if (!Array.isArray(data.glyphs) || !data.glyphs.length || !Array.isArray(data.addon_glyphs) ||
            !Array.isArray(data.quarantined_glyphs) || !data.quarantined_glyphs.length || !object(data.origin_overrides)) {
            fail('missing glyph, addon, quarantine or override collections')
        }
        var covered = new Set(), obtainable = [], quarantined = []
        function record(full, output) {
            var normalized = key(full)
            if (!matches(shortName,normalized) || covered.has(normalized)) fail('invalid or colliding glyph tag: ' + full)
            covered.add(normalized)
            output.push(full)
        }
        function tuple(spec, addon) {
            // [glyph, tier, discipline, catalyst, alternative specimens, optional part material]
            if (!Array.isArray(spec) || (spec.length !== 5 && spec.length !== 6) ||
                !(matches(resource,spec[0]) || (!addon && matches(shortName,spec[0]))) ||
                !tier(spec[1]) || !knownOrigin(spec[2]) || !matches(selector,spec[3]) ||
                !specimen(spec[3].replace(/^#/,'')) || !list(spec[4],specimen) || spec[4].indexOf(spec[3]) >= 0 ||
                (spec.length === 6 && (!specimen(spec[5]) || spec[3].charAt(0) === '#'))) {
                fail('invalid glyph tuple: ' + JSON.stringify(spec))
            }
            record(glyphId(spec[0]),obtainable)
        }
        data.glyphs.forEach(function (spec) { tuple(spec,false) })
        data.addon_glyphs.forEach(function (spec) { tuple(spec,true) })
        Object.keys(data.origin_overrides).forEach(function (id) {
            if (!covered.has(id) || !list(data.origin_overrides[id],knownOrigin)) fail('invalid origin override for ' + id)
        })
        data.quarantined_glyphs.forEach(function (entry) {
            if (!object(entry) || !matches(resource,entry.id) || !tier(entry.tier) ||
                !list(entry.origins,knownOrigin) || !text(entry.reason)) fail('invalid quarantined glyph: ' + JSON.stringify(entry))
            record(entry.id,quarantined)
        })
        return {catalogue:data,obtainable:obtainable,quarantined:quarantined}
    }

    global.bcReadFormalMagic = function () {
        var source = 'kubejs/config/formal_magic_domains.json'
        var value
        try { value = JSON.parse(String(JsonIO.readString(source))) }
        catch (error) { fail(source + ': ' + error) }
        return global.bcValidateFormalMagic(value).catalogue
    }
})()
