// Ars is the programmable formal-magic system. Its book and writing desk are early
// shells; proofs gate book upgrades, while glyph tags select matching specimens.

const BC_FORMAL_MAGIC = global.bcReadFormalMagic()
ServerEvents.tags('item', function (event) { global.bcRegisterFormalMagicTags(event, BC_FORMAL_MAGIC) })

function bcFormalExists(id) {
    try { return Item.exists(id) } catch (e) { return false }
}

function bcFormalIngredient(input) {
    var value = String(input)
    if (value.indexOf('#') === 0) return { tag: value.substring(1) }
    return { item: value }
}

function bcFormalGlyphInput(input) {
    return { item: bcFormalIngredient(input) }
}

function bcFormalGlyph(event, spec) {
    const name = spec[0]
    const tier = spec[1]
    // One catalyst and one of the glyph's specimens, written on a tradeable slate.
    const catalyst = bcFormalGlyphInput(spec[3])
    if (spec.length === 6) {
        catalyst.item.type = 'forge:partial_nbt'
        catalyst.item.nbt = { Material: String(spec[5]) }
    }
    const output = name.indexOf(':') >= 0 ? name : 'ars_nouveau:glyph_' + name
    if (!bcFormalExists(output)) return
    const glyphName = output.substring(output.indexOf(':') + 1).replace(/^glyph_/, '')

    if (!spec[4].some(bcFormalExists) || (spec[3].charAt(0) !== '#' && !bcFormalExists(spec[3]))) {
        throw new Error('[formal-magic] missing inscription material for ' + output)
    }

    event.custom({
        type: 'ars_nouveau:glyph',
        count: 1,
        exp: [0, 27, 55, 160][tier],
        inputItems: [
            bcFormalGlyphInput('bloodmagic:blankslate'),
            bcFormalGlyphInput('#kubejs:formal_magic/glyph_origin/' + glyphName),
            catalyst
        ],
        output: output
    }).id('kubejs:formal_magic/ars/glyph/' + name.replace(':', '/'))
}

ServerEvents.recipes(function (event) {
    if (!bcFormalExists('ars_nouveau:novice_spell_book')) return
    Object.keys(BC_FORMAL_MAGIC.proofs).forEach(function (tier) {
        if (!BC_FORMAL_MAGIC.proofs[tier].some(bcFormalExists)) {
            throw new Error('[formal-magic] no installed reagent for required proof ' + tier)
        }
    })
    const glyphs = BC_FORMAL_MAGIC.glyphs.concat(BC_FORMAL_MAGIC.addon_glyphs)
    for (let i = 0; i < glyphs.length; i++) {
        var glyphOutput = glyphs[i][0].indexOf(':') >= 0 ? glyphs[i][0] : 'ars_nouveau:glyph_' + glyphs[i][0]
        if (bcFormalExists(glyphOutput)) event.remove({ output: glyphOutput })
    }
    BC_FORMAL_MAGIC.quarantined_glyphs.forEach(function (entry) { event.remove({ output: entry.id }) })

    event.remove({ output: 'ars_nouveau:novice_spell_book' })
    event.remove({ output: 'ars_nouveau:apprentice_spell_book' })
    event.remove({ output: 'ars_nouveau:archmage_spell_book' })
    event.remove({ output: 'ars_nouveau:scribes_table' })

    event.shaped('ars_nouveau:novice_spell_book', [
        'AAA',
        'PPP',
        'AAA'
    ], {
        A: 'ars_nouveau:archwood_planks',
        P: 'minecraft:paper'
    }).id('ars_nouveau:novice_spell_book')

    event.shaped('ars_nouveau:scribes_table', [
        'PCP',
        ' L ',
        'W W'
    ], {
        P: 'minecraft:paper',
        C: 'create:copper_sheet',
        L: 'minecraft:lectern',
        W: '#minecraft:planks'
    }).id('kubejs:formal_magic/ars/scribes_table')

    event.custom({
        type: 'ars_nouveau:book_upgrade',
        ingredients: [
            { item: 'ars_nouveau:novice_spell_book' },
            { tag: 'kubejs:formal_magic/proof/uncommon' },
            { item: 'minecraft:obsidian' },
            { item: 'minecraft:diamond' }
        ],
        result: { item: 'ars_nouveau:apprentice_spell_book' }
    }).id('ars_nouveau:apprentice_spell_book_upgrade')

    event.custom({
        type: 'ars_nouveau:book_upgrade',
        ingredients: [
            { item: 'ars_nouveau:apprentice_spell_book' },
            { tag: 'kubejs:formal_magic/proof/legendary' },
            { item: 'minecraft:nether_star' },
            { item: 'ars_nouveau:wilden_tribute' }
        ],
        result: { item: 'ars_nouveau:archmage_spell_book' }
    }).id('ars_nouveau:archmage_spell_book_upgrade')

    for (let g = 0; g < glyphs.length; g++) bcFormalGlyph(event, glyphs[g])

})
