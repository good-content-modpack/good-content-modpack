// Forge syncs both tags to clients. One catalogue drives tooltips, input and block protection.
ServerEvents.tags('item', function (event) {
    const catalogue = JSON.parse(String(JsonIO.readString('kubejs/config/tcon_edps_catalogue.json')))
    if (!catalogue || catalogue.schema !== 'bc.tcon_edps_catalogue.v1' ||
        !Array.isArray(catalogue.weapons) || !Array.isArray(catalogue.tools)) {
        throw new Error('[combat-classification] invalid catalogue or missing classification lists')
    }
    // No overlapping classifications: tool-first and combat-first have opposing input behavior.
    const seen = new Set()
    function validate(rows, group) {
        return rows.map((row, i) => {
            const id = row && row.item
            if (typeof id !== 'string' || !/^[a-z0-9_.-]+:[a-z0-9_./-]+$/.test(id) ||
                id.split(/[:/]/).some(part => part === '' || part === '.' || part === '..')) {
                throw new Error('[combat-classification] invalid item in ' + group + '[' + i + ']')
            }
            if (seen.has(id)) throw new Error('[combat-classification] duplicate or conflicting item ' + id)
            seen.add(id)
            return id
        })
    }
    const weapons = validate(catalogue.weapons, 'weapons')
    const tools = validate(catalogue.tools, 'tools')
    weapons.forEach(id => event.add('cross_mod_fixes:combat_first', id))
    tools.forEach(id => event.add('cross_mod_fixes:adaptive_tools', id))
})
