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
    const context = vm.createContext({global:globals,JsonIO:{readString:()=>JSON.stringify(data)},Item:{exists:available},
        ServerEvents:{recipes: fn=>callbacks.push(()=>fn({remove: row=>removals.push(row),custom:create,shaped:create})),
            tags: (_,fn)=>callbacks.push(()=>fn({add: (tag,ids)=>tags.set(tag,[...(tags.get(tag)||[]),...ids])}))}
    })
    const load = path => vm.runInContext(readFileSync(resolve(kube,path+'.js'),'utf8'),context)
    load('startup_scripts/policy/01_formal_magic_schema')
    load('server_scripts/compat/retained/refactor__questionable__70_formal_magic_domains')
    return {callbacks,removals,recipes,tags,load:()=>load('server_scripts/compat/retained/refactor__balance__127_ars_manuscript_progression')}
}

test('formal magic rejects same-normalized-key substitutions of exact item IDs', () => {
    assert.equal(validateCatalogue(base).obtainable.length,106)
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

test('one validated snapshot serves both events without requiring optional addon registrations', () => {
    const all = fixture(base)
    all.load()
    all.callbacks.forEach(run=>run())
    assert.equal([...all.recipes.keys()].filter(id=>id.startsWith('kubejs:formal_magic/ars/glyph/')).length,106)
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
