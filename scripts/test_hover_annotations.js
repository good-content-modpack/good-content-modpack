// Run the shipped hover compiler with every optional integration enabled.
// The client normally logs and skips invalid rows instead of failing startup.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')

const read = file => fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8')
let hover
const warnings = []
const render = (id, tags=[]) => {
    const lines = []
    hover({id,tags},false,{add:text=>lines.push(text)})
    return lines
}
const script = 'kubejs/client_scripts/guidance/10_hover_annotations.js'
vm.runInNewContext(read(script), {
    JsonIO: { readString: read },
    Platform: { isLoaded: () => true },
    Item: {exists:()=>true},
    Ingredient: {of: key => ({test: stack => stack.tags.includes(key.substring(1))})},
    Text: { gray: String, red: String },
    console: { warn: warning => warnings.push(warning), info: console.info },
    ItemEvents: { tooltip: register => register({addAdvancedToAll: callback=>{hover=callback}}) }
}, { filename: script })
assert.deepEqual(warnings, [])
const { annotations } = JSON.parse(read('kubejs/config/hover_annotations.json'))
for (const row of annotations) {
    const { item, items, tag } = row.selector
    for (const target of items || [item || '#' + tag]) {
        const lines = tag ? render('fixture:tag_member',[tag]) : render(target)
        for (const line of row.lines) assert.ok(lines.includes(line), `Missing hover line for ${target}: ${line}`)
    }
}
assert.ok(render('create:brass_ingot').length > 0, 'Missing molten brass guidance')
assert.ok(render('additionalweaponry:butcher_knife').some(line => line.includes('Also suited to gathering.')),
    'Butcher Knife should display the tool tooltip')
