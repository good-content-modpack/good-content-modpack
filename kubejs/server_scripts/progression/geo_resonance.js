// Survey the deposit margins, not the surface clues or the rich cores.
// Native and Excavated Variants margins share the family suffix.
var seismicFamilies = [
    'black_shale', 'brassroot', 'coal_measures', 'copper_bloom',
    'embercrown', 'ghostpitch', 'highland_skarn', 'tin_quartz'
]

ServerEvents.tags('block', function (event) {
    seismicFamilies.forEach(function (family) {
        event.add('good_content:seismic/' + family, new RegExp(
            '^(ore_deposits:(deepslate_)?|excavated_variants:.*_)' + family + '$'))
    })
})

ServerEvents.recipes(function (event) {
    // Replace the stock equipment and all add-on detectors. No survival projector,
    // chest/spawner finder or single-metal shortcuts around specimen calibration.
    event.remove({ mod: 'creategeoresonance' })

    // Pressure-chamber manufacture (70_transition_components.js), bench assembly.
    var assembly = 'kubejs:brass_utility_assembly'
    event.shaped('creategeoresonance:seismic_hammer', ['TA', 'S ', 'P '], {
        T: 'create:copper_backtank', A: assembly, S: 'create:shaft', P: 'create:sturdy_sheet'
    }).id('kubejs:survey/seismic_hammer')
    event.shaped('creategeoresonance:seismic_station', ['SCT', 'MRP', 'UBI'], {
        S: 'create:shaft', C: 'create:railway_casing', T: 'create:electron_tube',
        M: 'create:mechanical_press', R: 'create:precision_mechanism', P: assembly,
        U: 'create:sturdy_sheet', B: 'create:brass_sheet', I: 'create:iron_sheet'
    }).id('kubejs:survey/seismic_station')
    seismicFamilies.forEach(function (family) {
        var module = Item.of('creategeoresonance:custom_module', { GeoModule: 'good_content:' + family })
        event.shaped(module, ['SA', 'TC'], {
            S: 'create:sturdy_sheet', A: assembly, T: 'create:electron_tube',
            C: 'ore_deposits:small_ore_chunk_' + family
        }).id('kubejs:survey/' + family)
    })
})
