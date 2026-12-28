var BC_CRAFTING_POLICY = global.bcReadCraftingPolicy()

var bcLoadedNamespaces = Platform.getList().toArray()
var bcUnknownNamespaces = []
for (var i = 0; i < bcLoadedNamespaces.length; i++) {
    var namespace = String(bcLoadedNamespaces[i])
    var classification = BC_CRAFTING_POLICY.namespaces[namespace]
    if (!global.bcValidCraftingClassification(classification)) {
        bcUnknownNamespaces.push(namespace)
    }
}
if (bcUnknownNamespaces.length > 0) {
    bcUnknownNamespaces.sort()
    throw new Error('[crafting-policy] unclassified loaded namespaces: ' + bcUnknownNamespaces.join(', '))
}
console.info('[crafting-policy] classified all ' + bcLoadedNamespaces.length + ' loaded namespaces')
