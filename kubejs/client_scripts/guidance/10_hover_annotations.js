// One item-local annotation surface for inventory and recipe viewers. Resolve
// exact guidance before tag hints and apply one budget to the real hovered stack.
var BC_HOVER_CATEGORIES = {
    correction:true, lifecycle_state:true, hidden_composition:true, general_uses:true,
    capability_root:true, process_authority:true, operation_contract:true, requirement_limit:true,
    provenance:true, scope_boundary:true, persistence_consequence:true, economy_semantics:true, combat_handling:true
}
var BC_HOVER_ORIGINS = {core:'Ars Nouveau', hexerei:'Hexerei', occultism:'Occultism', blood_magic:'Blood Magic', malum:'Malum', goety:'Goety'}
var BC_COMBAT_TYPES = {
    'epicfight:axe':'Axe', 'epicfight:fist':'Fist', 'epicfight:greatsword':'Greatsword', 'epicfight:pickaxe':'Pickaxe',
    'epicfight:shovel':'Shovel', 'epicfight:sword':'Sword', 'epicfight:hoe':'Sickle', 'epicfight:bow':'Bow',
    'epicfight:crossbow':'Crossbow', 'epicfight:dagger':'Dagger', 'epicfight:longsword':'Longsword',
    'epicfight:spear':'Spear', 'epicfight:tachi':'Katana', 'epicfight:trident':'Trident',
    'epicfighttinkercompat:longbow':'Longbow', 'epicfighttinkercompat:crossbow':'Heavy crossbow',
    'epicfighttinkercompat:swasher':'Light crossbow'
}
var BC_COMBAT_ALTERNATES = {'war_charge projectile':'charge projectile', 'charged Bonk':'charged Bonk',
    'returning throw':'returning throw', throw:'throw'}
var BC_HOVER_EXACT = Object.create(null), BC_HOVER_TAGS = [], BC_HOVER_SEEN_TAGS = Object.create(null)

function bcHoverOwn(object, key) { return Object.prototype.hasOwnProperty.call(object, key) }
function bcHoverObject(value) { return value !== null && typeof value === 'object' && !Array.isArray(value) }
function bcHoverWarn(message) { console.warn('[hover-annotations] ' + message) }

function bcHoverText(raw) {
    // Permit boxed Rhino/JS text, never arbitrary objects with a toString method.
    if (typeof raw !== 'string' && Object.prototype.toString.call(raw) !== '[object String]') return null
    var value = String(raw)
    return value.trim().length && !/[\r\n\u0085\u2028\u2029]/.test(value) ? value : null
}
function bcHoverId(raw) {
    var value = bcHoverText(raw)
    if (!value || !/^[a-z0-9_.-]+:[a-z0-9_./-]+$/.test(value)) return null
    var parts = value.split(':')
    if (parts[0] === '.' || parts[0] === '..' || parts[1].split('/').some(function (part) {
        return part === '' || part === '.' || part === '..'
    })) return null
    return value
}
function bcHoverRead(file, schema) {
    try {
        var data = JSON.parse(String(JsonIO.readString(file)))
        if (!bcHoverObject(data) || (schema && data.schema !== schema)) throw new Error('unexpected object or schema')
        return data
    } catch (error) { bcHoverWarn(file + ': ' + error); return null }
}
function bcHoverWords(lines) { return lines.join(' ').trim().split(/\s+/).length }
function bcHoverLines(raw, label) {
    if (!Array.isArray(raw) || raw.length < 1 || raw.length > 2) {
        bcHoverWarn(label + ' must define one or two lines')
        return null
    }
    var lines = raw.map(bcHoverText)
    if (lines.some(function (line) { return line === null }) || bcHoverWords(lines) > 24) {
        bcHoverWarn(label + ' has invalid line text or exceeds the 24-word stack limit')
        return null
    }
    return lines
}
function bcHoverAvailable(id, label) {
    try { return Item.exists(id) }
    catch (error) { bcHoverWarn(label + ' could not resolve ' + id + ': ' + error); return false }
}
function bcHoverPut(id, lines, tone, concept, label) {
    if (bcHoverOwn(BC_HOVER_EXACT, id)) { bcHoverWarn(label + ' duplicates target ' + id); return }
    BC_HOVER_EXACT[id] = {lines:lines, tone:tone, concept:concept}
}

function bcHoverCompileStatic(data) {
    if (!data) return
    if (!Array.isArray(data.annotations)) { bcHoverWarn('registry annotations must be an array'); return }
    data.annotations.forEach(function (row, i) {
        var label = 'static entry ' + i
        if (!bcHoverObject(row)) { bcHoverWarn(label + ' is not an object'); return }
        var category = bcHoverText(row.category), concept = bcHoverText(row.concept_id)
        var domain = bcHoverText(row.domain), owner = bcHoverText(row.owner)
        if (!category || !bcHoverOwn(BC_HOVER_CATEGORIES, category) || !concept || !/^[a-z0-9_.]{3,96}$/.test(concept) || !domain || !owner) {
            bcHoverWarn(label + ' has invalid authoring metadata'); return
        }
        var lines = bcHoverLines(row.lines, label)
        if (!lines) return
        var mod = row.required_mod === undefined ? null : bcHoverText(row.required_mod)
        if (row.required_mod !== undefined && (!mod || !/^[a-z0-9_]+$/.test(mod))) { bcHoverWarn(label + ' has invalid required mod'); return }
        if (mod && !Platform.isLoaded(mod)) return
        var selector = row.selector
        var kinds = bcHoverObject(selector) ? ['item','items','tag'].filter(function (kind) { return bcHoverOwn(selector, kind) }) : []
        if (kinds.length !== 1) { bcHoverWarn(label + ' must define exactly one selector kind'); return }
        var tone = row.tone === 'warning' ? 'warning' : ''
        if (kinds[0] === 'tag') {
            var tag = bcHoverId(selector.tag)
            if (!tag) { bcHoverWarn(label + ' has malformed tag'); return }
            if (bcHoverOwn(BC_HOVER_SEEN_TAGS, tag)) { bcHoverWarn(label + ' duplicates tag ' + tag); return }
            try {
                var ingredient = Ingredient.of('#' + tag)
                BC_HOVER_TAGS.push({ingredient:ingredient, lines:lines, tone:tone, concept:concept})
                BC_HOVER_SEEN_TAGS[tag] = true
            } catch (error) { bcHoverWarn(label + ' could not resolve tag ' + tag + ': ' + error) }
            return
        }
        var items = kinds[0] === 'items' ? selector.items : [selector.item]
        if (!Array.isArray(items) || !items.length) { bcHoverWarn(label + ' has invalid items'); return }
        items.forEach(function (candidate) {
            var id = bcHoverId(candidate)
            if (!id) { bcHoverWarn(label + ' has malformed item selector'); return }
            if (bcHoverAvailable(id, label)) bcHoverPut(id, lines, tone, concept, label)
        })
    })
}

function bcFormalGlyphId(raw) {
    var value = bcHoverText(raw)
    if (!value) return null
    if (/^[a-z0-9_]+$/.test(value)) value = 'ars_nouveau:glyph_' + value
    return bcHoverId(value)
}
function bcHoverCompileFormal(data) {
    if (!data) return
    if (!Array.isArray(data.glyphs) || !Array.isArray(data.addon_glyphs) || !Array.isArray(data.quarantined_glyphs) || !bcHoverObject(data.origin_overrides)) {
        bcHoverWarn('malformed formal catalogue or quarantine'); return
    }
    var quarantined = Object.create(null)
    for (var q = 0; q < data.quarantined_glyphs.length; q++) {
        var row = data.quarantined_glyphs[q]
        var id = bcHoverObject(row) ? bcHoverId(row.id) : null
        if (!id || bcHoverOwn(quarantined, id)) { bcHoverWarn('untrusted formal quarantine entry ' + q); return }
        quarantined[id] = true
    }
    data.glyphs.concat(data.addon_glyphs).forEach(function (spec, i) {
        var id = Array.isArray(spec) && spec.length >= 3 ? bcFormalGlyphId(spec[0]) : null
        if (!id) { bcHoverWarn('malformed formal glyph entry ' + i); return }
        if (bcHoverOwn(quarantined, id) || !bcHoverAvailable(id, 'formal glyph')) return
        var glyph = id.substring(id.indexOf(':') + 1).replace(/^glyph_/, '')
        var origins = bcHoverOwn(data.origin_overrides, glyph) ? data.origin_overrides[glyph] : [spec[2]]
        if (!Array.isArray(origins) || !origins.length || origins.some(function (origin) {
            var key = bcHoverText(origin)
            return !key || !bcHoverOwn(BC_HOVER_ORIGINS, key)
        })) { bcHoverWarn('invalid formal origins for ' + id); return }
        var labels = origins.map(function (key) { return BC_HOVER_ORIGINS[String(key)] })
        var line = (labels.length === 1 ? 'Origin: ' : 'Origins: ') + labels.join(' · ')
        var lines = bcHoverLines([line], 'formal glyph ' + id)
        if (lines) bcHoverPut(id, lines, '', 'formal.' + id, 'formal glyph')
    })
}

function bcHoverCompileCombatGroup(rows, name, workFirst) {
    if (!Array.isArray(rows)) { bcHoverWarn('combat ' + name + ' must be a list'); return }
    rows.forEach(function (row) {
        var id = bcHoverObject(row) ? bcHoverId(row.item) : null
        if (!id) { bcHoverWarn('combat ' + name + ' has malformed ID'); return }
        if (!bcHoverAvailable(id, 'combat item')) return
        var split = id.split(':')
        var capability = bcHoverRead('kubejs/data/' + split[0] + '/capabilities/weapons/' + split[1] + '.json')
        if (!capability) return
        var type = bcHoverText(capability.type), preset = bcHoverText(row.preset)
        if (!type || !bcHoverOwn(BC_COMBAT_TYPES, type)) { bcHoverWarn('combat item ' + id + ' has no player-facing handling form'); return }
        var label = type === 'epicfight:tachi' && preset === 'twin_blade' ? 'Twin blade' : BC_COMBAT_TYPES[type]
        var line = 'Combat handling: ' + label
        if (row.alternate !== undefined) {
            var alternate = bcHoverObject(row.alternate) ? bcHoverText(row.alternate.mode) : null
            if (!alternate || !bcHoverOwn(BC_COMBAT_ALTERNATES, alternate)) { bcHoverWarn('unsupported combat alternate for ' + id); return }
            line += ' · alternate: ' + BC_COMBAT_ALTERNATES[alternate]
        }
        line += workFirst ? '. Also suited to gathering.' : '.'
        var lines = bcHoverLines([line], 'combat item ' + id)
        if (lines) bcHoverPut(id, lines, '', 'combat.' + id, 'combat item')
    })
}

bcHoverCompileStatic(bcHoverRead('kubejs/config/hover_annotations.json', 'bc.hover_annotations.v2'))
bcHoverCompileFormal(bcHoverRead('kubejs/config/formal_magic_domains.json', 'bc.formal_magic_domains.v3'))
var BC_COMBAT_DATA = bcHoverRead('kubejs/config/tcon_edps_catalogue.json', 'bc.tcon_edps_catalogue.v1')
if (BC_COMBAT_DATA) {
    bcHoverCompileCombatGroup(BC_COMBAT_DATA.tools, 'tools', true)
    bcHoverCompileCombatGroup(BC_COMBAT_DATA.weapons, 'weapons', false)
}
console.info('[hover-annotations] compiled ' + Object.keys(BC_HOVER_EXACT).length + ' exact and ' + BC_HOVER_TAGS.length + ' tag selectors')

ItemEvents.tooltip(function (event) {
    event.addAdvancedToAll(function (stack, advanced, tooltip) {
        var lineCount = 0, wordCount = 0, seen = Object.create(null)
        function add(row) {
            if (!row || bcHoverOwn(seen, row.concept) || lineCount + row.lines.length > 2) return
            var words = bcHoverWords(row.lines)
            if (wordCount + words > 24) return
            row.lines.forEach(function (line) { tooltip.add(row.tone === 'warning' ? Text.red(line) : Text.gray(line)) })
            seen[row.concept] = true
            lineCount += row.lines.length; wordCount += words
        }
        add(BC_HOVER_EXACT[String(stack.id)])
        for (var i = 0; i < BC_HOVER_TAGS.length && lineCount < 2; i++) {
            var row = BC_HOVER_TAGS[i]
            if (row.ingredient.test(stack)) add(row)
        }
    })
})
