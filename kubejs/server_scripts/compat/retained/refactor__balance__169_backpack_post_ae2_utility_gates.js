// Backpack automation that changes body logistics is post-AE2. These are explicit
// recipes rather than broad input replacement so the gates remain visible in EMI.

function bcBpRecipe(event, output, pattern, key, id) {
    var required = output
    try {
        if (!Item.exists(output)) return // Optional installed surface is genuinely absent.
        required = 'Create mechanical crafting provider'
        if (!Platform.isLoaded('create')) throw new Error('missing Create')
        Object.keys(key).forEach(function (symbol) {
            required = key[symbol]
            var available = required.charAt(0) === '#' ? Ingredient.of(required).itemIds.length > 0 : Item.exists(required)
            if (!available) throw new Error('missing required ingredient')
        })
        required = 'Create mechanical crafting serializer'
        var recipe = event.custom({type:'create:mechanical_crafting', acceptMirrored:false, pattern:pattern,
            key:global.bcRecipeKey(key), result:{item:output}})
        if (!recipe || recipe.json === null) throw new Error('registration refused')
        try { recipe.id(id) }
        catch (error) { recipe.removed = true; throw error }
    } catch (error) {
        // An installed output must never bypass the reviewed AE2 gate merely
        // because the replacement failed. Preserve other outputs and recipes.
        event.remove({output:output})
        console.error('[backpack-gate] ' + id + ': cannot install ' + required + ' (' + error + '); unpriced route disabled')
        return
    }
    event.remove({output:output})
}

ServerEvents.recipes(function (event) {
     bcBpRecipe(event, 'sophisticatedbackpacks:feeding_upgrade', [
        'FDF',
        'CAC',
        'FDF'
    ], {
        F: 'farmersdelight:roast_chicken_block',
        D: 'sophisticatedbackpacks:upgrade_base',
        C: 'ae2:engineering_processor',
        A: 'kubejs:ae_logic_package'
    }, 'kubejs:sophisticatedbackpacks/feeding_upgrade_post_ae2')

     bcBpRecipe(event, 'sophisticatedbackpacks:advanced_feeding_upgrade', [
        'SQS',
        'UCU',
        'SQS'
    ], {
        S: 'kubejs:sky_steel_sheet',
        Q: 'kubejs:sky_steel_sheet',
        U: 'sophisticatedbackpacks:feeding_upgrade',
        C: 'ae2:engineering_processor'
    }, 'kubejs:sophisticatedbackpacks/advanced_feeding_upgrade_post_ae2')

     bcBpRecipe(event, 'sophisticatedbackpacks:alchemy_upgrade', [
        'ESE',
        'CAC',
        'ESE'
    ], {
        E: 'bloodmagic:etherealslate',
        S: 'ars_nouveau:source_gem_block',
        C: 'ae2:engineering_processor',
        A: 'sophisticatedbackpacks:upgrade_base'
    }, 'kubejs:sophisticatedbackpacks/alchemy_upgrade_post_ae2')

     bcBpRecipe(event, 'sophisticatedbackpacks:advanced_alchemy_upgrade', [
        'SQS',
        'UCU',
        'SQS'
    ], {
        S: 'kubejs:sky_steel_sheet',
        Q: 'kubejs:ae_logic_package',
        U: 'sophisticatedbackpacks:alchemy_upgrade',
        C: 'ae2:engineering_processor'
    }, 'kubejs:sophisticatedbackpacks/advanced_alchemy_upgrade_post_ae2')

     bcBpRecipe(event, 'sophisticatedbackpacks:tool_swapper_upgrade', [
        'TQT',
        'CAC',
        'TQT'
    ], {
        T: 'create:mechanical_arm',
        Q: 'kubejs:sky_steel_sheet',
        C: 'ae2:engineering_processor',
        A: 'sophisticatedbackpacks:upgrade_base'
    }, 'kubejs:sophisticatedbackpacks/tool_swapper_upgrade_post_ae2')

     bcBpRecipe(event, 'sophisticatedbackpacks:advanced_tool_swapper_upgrade', [
        'SQS',
        'UCU',
        'SQS'
    ], {
        S: 'kubejs:sky_steel_sheet',
        Q: 'kubejs:ae_logic_package',
        U: 'sophisticatedbackpacks:tool_swapper_upgrade',
        C: 'ae2:engineering_processor'
    }, 'kubejs:sophisticatedbackpacks/advanced_tool_swapper_upgrade_post_ae2')

     bcBpRecipe(event, 'sophisticatedstorage:alchemy_upgrade', [
        'ESE',
        'CAC',
        'ESE'
    ], {
        E: 'bloodmagic:etherealslate',
        S: 'ars_nouveau:source_gem_block',
        C: 'ae2:engineering_processor',
        A: 'sophisticatedstorage:upgrade_base'
    }, 'kubejs:sophisticatedstorage/alchemy_upgrade_post_ae2')

     bcBpRecipe(event, 'sophisticatedstorage:advanced_alchemy_upgrade', [
        'SQS',
        'UCU',
        'SQS'
    ], {
        S: 'kubejs:sky_steel_sheet',
        Q: 'kubejs:ae_logic_package',
        U: 'sophisticatedstorage:alchemy_upgrade',
        C: 'ae2:engineering_processor'
    }, 'kubejs:sophisticatedstorage/advanced_alchemy_upgrade_post_ae2')
})
