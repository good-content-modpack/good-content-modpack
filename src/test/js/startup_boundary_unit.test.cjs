const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const kube = resolve(__dirname,'../../../kubejs')
const source = path => readFileSync(resolve(kube,'startup_scripts',path),'utf8')

test('client never hides a server warning using unrelated local Tectonic defaults', () => {
    for (const authoritativeServerEnabled of [true,false]) {
        let callbacks = [], canceled = false
        vm.runInNewContext(source('compat/dynamic_waters_login.js'), {
            Platform:{isClientEnvironment:()=>true}, JsonIO:{read:()=>({undergroundRivers:true})},
            ForgeEvents:{onEvent:(_, fn)=>callbacks.push(fn)}
        })
        if (!authoritativeServerEnabled) for (const notify of callbacks) notify({
            getMessage:()=>({getString:()=> '\u00a7a[Dynamic Waters] Tectonic underground rivers were automatically disabled for better performance.'}),
            setCanceled: value=>{canceled=value}
        })
        assert.equal(canceled,false)
        assert.deepEqual(callbacks,[])
    }
})

test('missing and partially valid hex colors preserve fluid IDs with a logged neutral fallback', () => {
    const rocks = ['test:valid', 'test:bad_digit', 'test:bad_prefix', 'test:absent']
    const actual = new Map(), warnings = []
    vm.runInNewContext(source('progression/refractory_lining_fluids.js'), {
        console:{warn:message=>warnings.push(message)}, JsonIO:{read:path=> path.endsWith('grout_tints.json') ?
            {'test:valid':'#Ab12Cf', 'test:bad_digit':'#12ABzF', 'test:bad_prefix':'012ABcd'} : {values:rocks}},
        StartupEvents:{registry:(_,fn)=>fn({create(id) {return {
            displayName(){return this}, thickTexture(tint) {actual.set(id,tint); return this},
            noBucket(){return this},noBlock(){}
        }}})}
    })
    assert.deepEqual([...actual],rocks.map((rock,i)=>['molten_lining_' + rock.replace(':','_'),i === 0 ? 0xab12cf : 0x808080]))
    assert.equal(warnings.length,3)
    for (const rock of rocks.slice(1)) assert(warnings.some(line=>line.includes(rock)))
})
