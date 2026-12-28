// priority: -100012
// Only enabled two-metal Tinkers charges, after the stock identity passes.
// Honor allowIngotlessAlloys: a molten charge does not require a stock ingot.
ServerEvents.recipes(event => {
    const bill = [
        ['copper',1,'zinc','brass'], ['gold',1,'silver','electrum'], ['copper',1,'gold','rose_gold'],
        ['copper',1,'nickel','constantan'], ['copper',3,'tin','bronze'], ['bronze',2,'nickel','invar'],
        ['aluminum',3,'copper','duralumin']
    ]
    const idFor = metal => 'tconstruct:smeltery/alloys/molten_' + metal
    const target = new Set(bill.map(row => idFor(row[3])))
    const active = new Map()
    function select(recipe) {
        if (!recipe.removed && target.has(String(recipe.getId()))) active.set(String(recipe.getId()),recipe)
    }
    target.forEach(id => event.forEachRecipe({id:id}, select))
    if (event.addedRecipes) event.addedRecipes.forEach(select)

    function expectedCharge(entry, metal, amount) {
        if (!entry || typeof entry !== 'object' || entry.amount !== amount) return false
        return Object.keys(entry).length === 2 && (entry.tag === 'forge:molten_' + metal || entry.fluid === 'tconstruct:molten_' + metal)
    }
    bill.forEach(row => {
        const first = row[0], units = row[1], second = row[2], metal = row[3]
        const id = idFor(metal), recipe = active.get(id)
        if (!recipe) return
        const staged = []
        try {
            recipe.serialize()
            const source = JSON.parse(String(recipe.json))
            if (source.type === 'unknown') source.type = String(recipe.getType())
            function route(recipeData, mixer) {
                if (!recipeData || typeof recipeData !== 'object') throw new Error('missing alloy leaf')
                if (recipeData.type === 'forge:conditional') {
                    if (!Array.isArray(recipeData.recipes) || !recipeData.recipes.length) throw new Error('empty alloy wrapper')
                    return Object.assign({},recipeData,{recipes:recipeData.recipes.map(branch => {
                        if (!branch || !Array.isArray(branch.conditions)) throw new Error('invalid alloy branch')
                        return Object.assign({},branch,{recipe:route(branch.recipe,mixer)})
                    })})
                }
                const inputs = recipeData.inputs, a = 90 * units, b = 90
                if (recipeData.type !== 'tconstruct:alloy' || !Array.isArray(inputs) || inputs.length !== 2 ||
                    !expectedCharge(recipeData.result,metal,a+b) || !((expectedCharge(inputs[0],first,a) && expectedCharge(inputs[1],second,b)) ||
                        (expectedCharge(inputs[1],first,a) && expectedCharge(inputs[0],second,b)))) throw new Error('unexpected loaded charge or yield')
                const fluid = (m, amount) => ({fluid:'tconstruct:molten_' + m,amount:amount})
                const out = fluid(metal,a+b), primary = fluid(first,a), secondary = fluid(second,b)
                const tank = entry => Object.assign({type:'pneumaticcraft:fluid'},entry)
                const result = mixer ? {type:'pneumaticcraft:fluid_mixer',pressure:2,time:300,
                    input1:tank(primary),input2:tank(secondary),fluid_output:out} :
                    {type:'create:mixing',heatRequirement:'heated',ingredients:[primary,secondary],results:[out]}
                ;['conditions','forge:conditions'].forEach(key => { if (recipeData[key]) result[key] = recipeData[key] })
                return result
            }
            const plan = [['mixing',route(source,false)],['fluid_mixer',route(source,true)]]
            plan.forEach(def => {
                const built = event.custom(def[1])
                if (!built || built.json === null) throw new Error('unsupported ' + def[0] + ' serializer')
                staged.push(built)
                built.id('kubejs:geology/' + def[0] + '/' + metal)
            })
        } catch (error) {
            staged.forEach(built => { built.removed = true })
            console.warn('[ore-alloys] skipped both mirrors for ' + id + ': ' + error)
        }
    })
})
