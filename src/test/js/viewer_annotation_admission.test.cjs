const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const vm = require('node:vm')
const root = path.resolve(__dirname,'../../../kubejs/client_scripts')
const guidance = 'guidance/10_hover_annotations.js'
const staticPath='kubejs/config/hover_annotations.json', formalPath='kubejs/config/formal_magic_domains.json', combatPath='kubejs/config/tcon_edps_catalogue.json'
const label = (selector, rest={}) => ({selector, category:'correction', concept_id:'fixture.label', owner:'actual/source', domain:'fixture', lines:['One fact'], ...rest})
const form = data => ({schema:'bc.formal_magic_domains.v4', glyphs:[], addon_glyphs:[], quarantined_glyphs:[], origin_overrides:{},...data})
function compile({rows=[],catalogue=form({}),combat={},loaded=()=>true,exists=()=>true}={}) {
    const warnings=[], reads=[]
    let hover
    const files = {
        [staticPath]:{schema:'bc.hover_annotations.v2',annotations:rows}, [formalPath]:catalogue,
        [combatPath]:{schema:'bc.tcon_edps_catalogue.v1',tools:[],weapons:[],...combat}
    }
    const ctx = {
        JsonIO:{readString:file=>{reads.push(file);return JSON.stringify(files[file] || {type:'epicfight:sword'})}},
        Platform:{isLoaded:loaded}, Item:{exists}, Ingredient:{of:id=>({test:stack=>stack.tags.includes(id.substring(1))})},
        Text:{red:String,gray:String}, console:{info(){},warn:warning=>warnings.push(warning)},
        ItemEvents:{tooltip:f=>f({addAdvancedToAll:fn=>{hover=fn}})}
    }
    vm.createContext(ctx); vm.runInContext(fs.readFileSync(path.join(root,guidance),'utf8'),ctx)
    function render(id,tags=[]) {const out=[];hover({id,tags},false,{add:text=>out.push(text)});return out}
    return {render,warnings,reads,ctx}
}

test('line count is physical and boxed text is valid without object coercion', () => {
    const rows = [null,42,{},'one\ntwo','foo\u2028bar',''].map((text,i)=>label({item:'test:bad_'+i},{lines:[text]}))
    rows.push(label({item:'test:ok'}))
    const {warnings,render,ctx}=compile({rows})
    assert.equal(warnings.length,6)
    for(let i=0;i<6;i++)assert.deepEqual(render('test:bad_'+i),[])
    assert.deepEqual(render('test:ok'),['One fact'])
    assert.deepEqual(Array.from(ctx.bcHoverLines([new String('boxed')],'boxed')),['boxed'])
})

test('prototype keys and nontext metadata cannot grant authoring or displayed labels', () => {
    const {render,warnings}=compile({rows:[label({item:'test:bad1'},{category:'constructor'}),label({item:'test:bad2'},{owner:42}),
        label({item:'test:bad3'},{domain:{}}),label({item:'test:ok'})],
        catalogue:form({glyphs:[['no_origin',1,'constructor']]}),
        combat:{tools:[{item:'test:combat_bad',alternate:{mode:'toString'}}]}})
    for(const id of ['test:bad1','test:bad2','test:bad3','ars_nouveau:glyph_no_origin','test:combat_bad'])assert.deepEqual(render(id),[])
    assert.deepEqual(render('test:ok'),['One fact'])
    assert.equal(warnings.length,5)
})

test('malformed selector members never become tags and valid unavailable items quietly skip', () => {
    const {render,warnings}=compile({rows:[label({items:['test:valid','#test:tag',null,'test:a:b','test:none']}),
        label({item:'#test:tag'}),label({tag:'#test:tag'})],
        catalogue:form({addon_glyphs:[['ars_elemental:glyph_ok',1,'core'],['ars_elemental:bad:extra',1,'core']]}),
        exists:id=>id!=='test:none'})
    assert.deepEqual(render('test:valid'),['One fact'])
    assert.deepEqual(render('test:none',['test:tag']),[])
    assert.deepEqual(render('ars_elemental:glyph_ok'),['Origin: Ars Nouveau'])
    assert.equal(warnings.length,6)
})

test('exact rows take precedence and synchronized overlapping tags share one budget', () => {
    const long='One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty twentyone twentytwo'
    const {render,warnings}=compile({rows:[label({item:'test:marked'},{lines:[long],concept_id:'exact.tagged'}),
        label({tag:'test:one'},{lines:['lower first hint','another'],concept_id:'tags.first'}),
        label({tag:'test:two'},{lines:['last hint'],concept_id:'tags.second'}),
        label({tag:'test:two'},{lines:['duplicate'],concept_id:'tags.dupe'})],
        combat:{tools:[{item:'test:weapon'}]}})
    assert.deepEqual(render('test:marked',['test:one','test:two']),[long,'last hint'])
    assert.deepEqual(render('test:ordinary',['test:one','test:two']),['lower first hint','another'])
    assert.deepEqual(render('test:ordinary',['test:two']),['last hint'])
    assert.equal(render('test:weapon',['test:one','test:two']).length,2)
    assert.equal(warnings.length,1)
})

test('invalid formal collections or quarantine disable only formal annotations', () => {
    for(const fault of [{glyphs:{}},{addon_glyphs:'not a list'},{quarantined_glyphs:[null]},{quarantined_glyphs:[{id:'#bad:tag'}]}]) {
        const {render,warnings}=compile({rows:[label({item:'test:static'})],combat:{weapons:[{item:'test:blade'}]},
            catalogue:form({glyphs:[['good',1,'core']],...fault})})
        assert.deepEqual(render('test:static'),['One fact'])
        assert.deepEqual(render('test:blade'),['Combat handling: Sword.'])
        assert.deepEqual(render('ars_nouveau:glyph_good'),[])
        assert.equal(warnings.length,1)
    }
})

test('malformed or unknown origins reject the targeted glyph only', () => {
    const {render}=compile({catalogue:form({glyphs:[['ok',1,'core'],['empty',1,'core'],['string',1,'core'],['unknown',1,'core'],['default',1,'example']],
        origin_overrides:{empty:[],string:'core',unknown:['wrong']}})})
    assert.deepEqual(render('ars_nouveau:glyph_ok'),['Origin: Ars Nouveau'])
    for(const id of ['empty','string','unknown','default'])assert.deepEqual(render('ars_nouveau:glyph_'+id),[])
})

test('unsafe combat IDs never reach file lookup; malformed groups do not suppress valid ones', () => {
    const {render,reads,warnings}=compile({combat:{tools:{item:'test:ignored'},weapons:['one','x:y:z','x:a/../b','x:/bad','..:x','x:a//b','test:ok'].map(item=>({item}))}})
    assert.deepEqual(reads.filter(name=>name.startsWith('kubejs/data/')),['kubejs/data/test/capabilities/weapons/ok.json'])
    assert.deepEqual(render('test:ok'),['Combat handling: Sword.'])
    assert.equal(warnings.length,7)
})

function hides(file, reads={}, {exists=()=>true, fail=new Set()}={}) {
    const warnings=[], results={jei:{items:[],fluids:[]},emi:{items:[],fluids:[]}}
    const events = who=>({hideItems:fn=>fn({hide:id=>{
        if (fail.has(id)) throw new Error('viewer failure')
        results[who].items.push(id)
    }}),hideFluids:fn=>fn({hide:id=>results[who].fluids.push(id)})})
    vm.runInNewContext(fs.readFileSync(path.join(root,file),'utf8'), {
        JsonIO:{readString: name=>{const value=reads[name]; if(value instanceof Error)throw value; return value}},
        console:{warn:msg=>warnings.push(msg)}, JEIEvents:events('jei'), EMIEvents:events('emi'), Platform:{isLoaded:()=>true}, Item:{exists}
    })
    assert.deepEqual(results.jei,results.emi)
    return {...results.jei,warnings}
}

test('damaged quarantine and retirement files are independent of each other and local hides', () => {
    const file = 'compat/retained/remove__40_hide_quarantined_systems.js'
    const q = 'kubejs/config/quarantined_items.json', retired = 'kubejs/config/retired_workshop_items.json'
    for(const fault of ['bad json', '{}', '"example:string"','["bad path"]', new Error('missing file')]) {
        const qBad = hides(file,{[q]:fault,[retired]:'["example:workshop"]'})
        assert(qBad.items.includes('example:workshop')&&qBad.items.includes('valkyrienskies:ship_creator')&&qBad.fluids.length>0)
        assert(qBad.warnings[0].includes(q))
        const retiredBad=hides(file,{[q]:'{"schema":"bc.quarantined_items.v1","items":["example:quarantined"]}',[retired]:fault})
        assert(retiredBad.items.includes('example:quarantined')&&retiredBad.items.includes('valkyrienskies:ship_creator')&&retiredBad.fluids.length>0)
        assert(retiredBad.warnings[0].includes(retired))
    }
})

test('viewer hide failures report the ID and continue without warning on optional absence', () => {
    const q = 'kubejs/config/quarantined_items.json', retired = 'kubejs/config/retired_workshop_items.json'
    const {items,warnings} = hides('compat/retained/remove__40_hide_quarantined_systems.js', {
        [q]:'{"schema":"bc.quarantined_items.v1","items":["example:broken","example:absent","example:later"]}', [retired]:'[]'
    }, {exists:id=>id!=='example:absent', fail:new Set(['example:broken'])})
    assert(items.includes('example:later'))
    assert(!items.includes('example:absent'))
    assert.equal(warnings.length,2)
    for (const warning of warnings) {
        assert.match(warning, /example:broken: Error: viewer failure/)
        assert.doesNotMatch(warning, /example:absent/)
    }
})

test('retired Ratlantis materials hide on both viewers without hiding archaeology', () => {
    const {items}=hides('policy/hide_retired_ratlantis.js')
    assert(items.includes('rats:raw_oratchalcum') && items.includes('rats:ratlantean_gem_ore'))
    assert(!items.includes('rats:cheese') && !items.includes('rats:archeologist_hat') && !items.includes('rats:rat_upgrade_archeologist'))
})
