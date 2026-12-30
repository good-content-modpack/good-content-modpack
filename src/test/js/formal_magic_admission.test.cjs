const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const {validateCatalogue} = require('../../../scripts/validate_formal_magic.js')
const base = require('../../../kubejs/config/formal_magic_domains.json')
const kube = resolve(__dirname,'../../../kubejs')

function fixture(data, available = () => true) {
    const callbacks = [], removals = [], recipes = new Map(), tags = new Map(), globals = {}
    const create = data => ({id:id=>recipes.set(id,data)})
    const shaped = (output, pattern, key) => create({output, pattern, key})
    const context = vm.createContext({global:globals,JsonIO:{readString:()=>JSON.stringify(data)},Item:{exists:available},
        ServerEvents:{recipes: fn=>callbacks.push(()=>fn({remove: row=>removals.push(row),custom:create,shaped})),
            tags: (_,fn)=>callbacks.push(()=>fn({add: (tag,ids)=>tags.set(tag,[...(tags.get(tag)||[]),...ids])}))}
    })
    const load = path => vm.runInContext(readFileSync(resolve(kube,path+'.js'),'utf8'),context)
    load('startup_scripts/policy/01_formal_magic_schema')
    load('server_scripts/compat/retained/refactor__questionable__70_formal_magic_domains')
    return {callbacks,removals,recipes,tags,load:()=>load('server_scripts/compat/retained/refactor__balance__127_ars_manuscript_progression')}
}

test('novice book binds three paper between six Archwood planks without an alloy or leather gate', () => {
    const f = fixture(base)
    f.load()
    f.callbacks.forEach(run=>run())
    const id = 'ars_nouveau:novice_spell_book'
    assert(f.removals.some(row=>row.output===id))
    const book = f.recipes.get(id)
    assert.equal(book.output,id)
    assert.deepEqual(Array.from(book.pattern.join(''), symbol=>book.key[symbol]), [
        ...Array(3).fill('ars_nouveau:archwood_planks'),
        ...Array(3).fill('minecraft:paper'),
        ...Array(3).fill('ars_nouveau:archwood_planks')
    ])
})

test('formal magic rejects same-normalized-key substitutions of exact item IDs', () => {
    const inventory = validateCatalogue(base)
    assert.equal(inventory.obtainable.length,105)
    assert.equal(inventory.quarantined.length,3)
    assert(inventory.quarantined.includes('ars_elemental:glyph_conjure_terrain'))
    const wrong = structuredClone(base)
    wrong.quarantined_glyphs.find(row=>row.id === 'ars_nouveau:rewind').id = 'ars_nouveau:glyph_rewind'
    assert.throws(() => validateCatalogue(wrong), /quarantined glyph IDs.*missing: ars_nouveau:rewind.*extra: ars_nouveau:glyph_rewind/)
    const obtain = structuredClone(base)
    obtain.glyphs.find(row=>row[0] === 'ars_nouveau:burst')[0] = 'ars_nouveau:glyph_burst'
    assert.throws(() => validateCatalogue(obtain), /obtainable glyph IDs.*missing: ars_nouveau:burst/)
})

test('all five proof tiers, typed tuples and real domain reagents are mandatory before event registration', () => {
    const missing = structuredClone(base); delete missing.proofs.uncommon
    const empty = structuredClone(base); empty.proofs.rare = []
    const blank = structuredClone(base); blank.domains.goety = ['']
    const incomplete = structuredClone(base); incomplete.glyphs[0] = ['accelerate',4,'core']
    const invalidMaterial = structuredClone(base); invalidMaterial.glyphs[0][4] = 'wrong id'
    for (const invalid of [null,missing,empty,blank,incomplete,invalidMaterial]) {
        assert.throws(() => validateCatalogue(invalid), /formal-magic/)
        const f = fixture(invalid)
        assert.throws(f.load,/formal-magic/)
        assert.equal(f.callbacks.length,0)
        assert.deepEqual(f.removals,[])
    }
})

test('formal source audit rejects unknown overrides and missing quarantine origins', () => {
    const nearMiss=structuredClone(base); nearMiss.origin_overrides.acclerate=['core']
    const scalar=structuredClone(base); scalar.origin_overrides.accelerate='core'
    const bad=structuredClone(base); bad.origin_overrides.accelerate=['unknown']
    for(const row of [nearMiss,scalar,bad]) assert.throws(()=>validateCatalogue(row),/invalid origin override/)
    const missing=structuredClone(base); delete missing.quarantined_glyphs[0].origins
    const empty=structuredClone(base); empty.quarantined_glyphs[0].origins=[]
    for(const row of [missing,empty]) assert.throws(()=>validateCatalogue(row),/invalid quarantined glyph/)
})

test('every ordinary glyph consumes one slate, its own specimen and a distinct catalyst at the original tier price', () => {
    const f = fixture(base)
    f.load()
    f.callbacks.forEach(run=>run())
    const profiles = new Set()
    for (const [name,tier,,catalyst,specimens] of [...base.glyphs,...base.addon_glyphs]) {
        const key = name.split(':').at(-1).replace(/^glyph_/,'')
        const tag = 'kubejs:formal_magic/glyph_origin/' + key
        const recipe = f.recipes.get('kubejs:formal_magic/ars/glyph/' + name.replace(':','/'))
        assert.equal(recipe.exp,[0,27,55,160][tier])
        assert.equal(recipe.inputItems.length,3)
        const [surface,origin,part] = recipe.inputItems.map(row=>row.item)
        assert.equal(surface.item,'bloodmagic:blankslate')
        assert.equal(origin.tag,tag)
        assert.deepEqual(f.tags.get(tag),specimens)
        assert.equal(part.item || '#' + part.tag,catalyst)
        for (const specimen of specimens) {
            const profile = [catalyst,specimen].sort().join(' ')
            assert(!profiles.has(profile),profile)
            profiles.add(profile)
        }
    }
    assert.deepEqual(f.tags.get('kubejs:formal_magic/glyph_origin/harm'),['per_life_rpg_stats:heart_fragment'])
    assert.deepEqual(f.tags.get('kubejs:formal_magic/glyph_origin/launch'),['spirit_shard_trading:motion_spirit'])
    for (const {id} of base.quarantined_glyphs) {
        assert(f.removals.some(row=>row.output===id))
        assert(require('../../../kubejs/config/quarantined_items.json').items.includes(id))
    }
})

test('missing specimens, duplicate payments and Ars reagents are rejected', () => {
    for (const bad of [[],['bloodmagic:blankslate'],['ars_nouveau:air_essence'],['ars_elemental:anima_essence'],['minecraft:powered_rail']]) {
        const invalid = structuredClone(base)
        invalid.glyphs[0][4] = bad
        assert.throws(()=>validateCatalogue(invalid),/invalid glyph tuple/)
    }
    const absent = fixture(base,id=>id!=='per_life_rpg_stats:heart_fragment')
    absent.load()
    assert.throws(()=>absent.callbacks[1](),/missing inscription material.*glyph_harm/)
})

test('one validated snapshot serves both events without requiring optional addon registrations', () => {
    const all = fixture(base)
    all.load()
    all.callbacks.forEach(run=>run())
    assert.equal([...all.recipes.keys()].filter(id=>id.startsWith('kubejs:formal_magic/ars/glyph/')).length,105)
    assert(all.tags.get('kubejs:formal_magic/proof/legendary').length > 0)
    const withoutAddon = fixture(base,id=>!id.startsWith('ars_elemental:') && !id.startsWith('hexerei:'))
    withoutAddon.load()
    withoutAddon.callbacks.forEach(run=>run())
    assert.equal([...withoutAddon.recipes.keys()].filter(id=>id.startsWith('kubejs:formal_magic/ars/glyph/')).length,79)
    assert(withoutAddon.tags.get('kubejs:formal_magic/proof/common').every(id=>!id.startsWith('hexerei:')))
    assert(withoutAddon.removals.some(row=>row.output==='ars_nouveau:rewind'))
    const noProof = fixture(base,id=>!base.proofs.uncommon.includes(id))
    noProof.load()
    assert.throws(noProof.callbacks[1],/no installed reagent for required proof uncommon/)
    assert.equal(noProof.recipes.size,0)
    assert.deepEqual(noProof.removals,[])
})
