// Dynamic Trees Aether 1.3.3 lists a block-only branch in its item tag.
// Leave the block tag and every other addon's contribution intact.
ServerEvents.tags('item', event => {
    if (Platform.isLoaded('dtaether') && !Item.exists('dtaether:imbued_skyroot_branch')) {
        event.remove('dynamictrees:branches_that_burn', 'dtaether:imbued_skyroot_branch')
    }
})
