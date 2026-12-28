const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const scripts = resolve(__dirname, '../../../kubejs/server_scripts/compat/retained')
const pixel = 'refactor__balance__165_protection_pixel_post_ae2_gates'
const tome = 'refactor__balance__166_tome_of_blood_post_ae2_gates'
const fonts = 'refactor__balance__63_fonts_hexerei_occultism_chalk'

function fixture(script, {missing=[], emptyTags=[], quietlyRejected=()=>false}={}) {
    const installed = new Map(), removed = [], logs = [], inputs = []
    const create = data => {
        if (quietlyRejected(data)) return {json:null,id() {assert.fail('errored recipe must not be assigned an ID')}}
        return {removed:false,id(id) {installed.set(id,this)}, data:JSON.parse(JSON.stringify(data))}
    }
    vm.runInNewContext(readFileSync(resolve(scripts,script+'.js'),'utf8'),{
        ServerEvents:{recipes: callback=>callback({custom:create,remove:filter=>removed.push(filter),
            replaceInput:(...inputsForRecipe)=>inputs.push(inputsForRecipe),
            shaped:(result,pattern,key)=>create({result,pattern,key})})},
        Item:{exists: id=>!missing.includes(id)}, Platform:{isLoaded:()=>false},
        Ingredient:{of: tag=>({itemIds:emptyTags.includes(tag) ? [] : ['test:present']})},
        console:{warn: message=>logs.push(message),error: message=>logs.push(message)}
    })
    return {installed,removed,logs,inputs,active:()=>[...installed.entries()].filter(([,row])=>!row.removed)}
}

test('protection pixel failure disables the entire protected branch, including both wings', () => {
    for (const id of ['kubejs:sky_steel_sheet','kubejs:ae_logic_package','protection_pixel:incompletealloyarmorplate','bloodmagic:etherealslate']) {
        const bad = fixture(pixel,{missing:[id]})
        assert.equal(bad.installed.size,0)
        for (const expected of ['wingsofprism_chestplate','wingsofprismas_chestplate','alloyarmorplate','reinforcedfiber','tosaki_chestplate']) {
            assert(bad.removed.some(row=>row.output==='protection_pixel:'+expected))
        }
        assert(bad.logs.some(line=>line.includes(id)))
    }
    const off = fixture(pixel,{missing:['protection_pixel:armorloadplatform']})
    assert.deepEqual(off.removed,[])
    const ok = fixture(pixel)
    assert(ok.installed.has('kubejs:protection_pixel/alloy_armor_plate'))
    assert(ok.installed.has('kubejs:protection_pixel/wingsofprism_as'))
    assert(ok.inputs.some(([filter])=>filter.output==='protection_pixel:wingsofprism_chestplate'))
    const failed = fixture(pixel,{quietlyRejected: data=>data.result?.item==='protection_pixel:armorloadplatform'})
    assert(failed.installed.size > 0)
    assert.equal(failed.active().length,0)
    assert(failed.logs.some(line=>line.includes('registration failed')))
})

test('Tome of Blood validates the complete real core chain, not just the registered core item', () => {
    const missingLens = fixture(tome,{missing:['kubejs:mountain_beryl_lens']})
    assert(missingLens.logs.some(line=>line.includes('purified source core') && line.includes('mountain_beryl_lens')))
    assert.equal(missingLens.installed.size,0)
    assert.equal(missingLens.removed.length,11)
    const absent = fixture(tome,{missing:['tomeofblood:novice_tome_of_blood']})
    assert.deepEqual(absent.removed,[])
    assert.deepEqual(absent.logs,[])
    const present = fixture(tome)
    assert.equal(present.active().length,12)
    assert(present.installed.has('kubejs:tomeofblood/enchanting_apparatus/purified_source_core'))
    const refused = fixture(tome,{quietlyRejected:data=>data.output?.item==='tomeofblood:living_mage_hood'})
    assert(refused.installed.size > 0)
    assert.equal(refused.active().length,0)
    assert.equal(refused.removed.length,11)
})

test('missing cauldron item or empty chalk tag keeps exactly the affected native route', () => {
    const empty = fixture(fonts,{missing:['occultism:purified_ink'],emptyTags:['#forge:dusts/gold','#forge:dusts/obsidian']})
    for (const expected of ['occultism:book_of_binding_empty','occultism:chalk_gold_impure','occultism:chalk_purple_impure']) {
        assert(!empty.removed.some(row=>row.output===expected))
        assert(empty.logs.some(line=>line.includes(expected)))
    }
    assert(empty.installed.has('kubejs:fonts_spine/hexerei_cauldron/occultism_chalk_red_impure'))
    const loaded = fixture(fonts)
    assert(loaded.removed.some(row=>row.output==='occultism:book_of_binding_empty'))
    const purple = loaded.installed.get('kubejs:fonts_spine/hexerei_cauldron/occultism_chalk_purple_impure').data
    assert(purple.ingredients.some(ingredient=>ingredient.tag==='forge:dusts/obsidian'))
})
