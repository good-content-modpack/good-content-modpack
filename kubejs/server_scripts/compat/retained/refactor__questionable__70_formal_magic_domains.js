// Shared formal-magic depth, origin, and per-glyph provenance tags.

// The manuscript script supplies the same checked snapshot used by its recipe event.
global.bcRegisterFormalMagicTags = function (event, catalogue) {
    function add(tag, ids) {
        var available = ids.filter(function (id) { return Item.exists(id) })
        if (available.length) event.add(tag, available)
    }
    var proofs = catalogue.proofs
    var proofTiers = Object.keys(proofs)
    for (var i = 0; i < proofTiers.length; i++) {
        var tier = proofTiers[i]
        add('kubejs:formal_magic/proof/' + tier, proofs[tier])
    }

    var domains = catalogue.domains
    var domainIds = Object.keys(domains)
    for (var d = 0; d < domainIds.length; d++) {
        var domain = domainIds[d]
        add('kubejs:formal_magic/domain/' + domain, domains[domain])
    }

    var originOverrides = catalogue.origin_overrides
    var glyphs = catalogue.glyphs.concat(catalogue.addon_glyphs)
    for (var g = 0; g < glyphs.length; g++) {
        var spec = glyphs[g]
        var rawName = String(spec[0])
        var glyphName = rawName.substring(rawName.lastIndexOf(':') + 1).replace(/^glyph_/, '')
        var origins = originOverrides[glyphName] || [spec[2]]
        for (var o = 0; o < origins.length; o++) {
            add('kubejs:formal_magic/glyph_origin/' + glyphName, domains[origins[o]])
        }
    }
}
