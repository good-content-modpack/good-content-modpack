# Wilderness finds

The [surface POI inventory](../../docs/overworld-surface-pois.md) explains the problem: too few opportunities to open a container, not too little in each one. This is a bounded pre-playtest change. The friends' world has not been used to test it.

## What ships

- [30 original neutral templates](../../datapacks/wilderness_finds/data/good_content/structures/wilderness) in 12 families, each 3–6 blocks across with at most three layers above the ground. [The source plans](templates.py) use installed blocks, not borrowed structure pieces. Eighteen have a raised barrel and twelve expose the lid at ground level beside a clue such as a split wall, discarded gear or loose stone. No digging puzzle, extra reward rolls, fixed inventory, spawn pool or new table. These are ordinary barrels with `LootTable`. All nine supply tables are [excluded from Lootr conversion](../loot/README.md#shared-supplies-and-personal-treasure), so new finds have one shared inventory. This does not undo past conversions.
- Three independent random-spread grids, not 30. Travel (9 chunks), stores (10) and remnants (12) are equivalent to roughly 5.84 chunks of **aggregate candidate** spacing before biome, terrain, collisions and placement failures. Separate salts allow nearby pairs; they don't attract sites to each other. The flatness limit is one block. On the stores grid the two 3×3 dropped-supply variants are one family with weight 1 versus 4 each for the other families; small footprints more readily pass the terrain check. `beard_thin` adapts the local footprint in new terrain. No world-preset or terrain-generator replacement.
- [Placement source](generate.py) and [effective overrides](../../config/structurify.json): keep overlap prevention enabled. Extra padding is 0/1/1/2/4 chunks for traces/small buildings/medium/large/destinations. Zero padding is not opting out. The 46 explicit existing grid overrides bypass the global 1.4142 multiplier; the remainder retain existing placement settings. Shipwrecks retain their shared ocean grid. Structurify disables all villager totems (inland, mountain, shore and ocean) for new generation; existing statues remain. Firewells and Black Assemblies use 32-chunk grids and Wilden dens 34 to favour smaller hostile encounters over forts. Trail ruins, disabled structures, underground sites, other dimensions, meteorites and fonts are not tuning levers. Changed neighbouring sites can still affect collision outcomes.
- Full camps are medium even when abandoned. Villager camps use 21 chunks and 1:1 occupied:abandoned; pillager camps use 40 and 1:2. Fortified camps:Bastilles retain 6:1 and the 80-chunk grid. Swamp and mangrove ruins favour the smaller option 16:3. Vanilla/IVP and Towns and Towers settlements use separate 88- and 104-chunk grids. Weights only compete where eligibility overlaps.
- Midgard additions use structure-specific biome tags or additive Structurify whitelists, not broad biome classification changes. Every active Midgard biome has 7–10 eligible families and all three grids. Aspen/maple and pine woods, forest edges, steppe, scrub, monsoon forest, snowy hills, arid peaks, white shore and riverbank are not interchangeable. No new eligibility for the five inactive IDs. Swamp, mangrove, deep desert and other specialists without a matching habitat are not forced into unrelated regions. Fishing sites use shore habitat, not a guaranteed adjacent water block. Village tags explicitly restore steppe and boreal/pine coverage lost to Towns and Towers replacements. IVP shares those selectors.

## Guarded alternatives

[30 contested plans](guarded.py) in 12 families share the existing structure IDs, habitats, salts and grids. Each pool splits its 120 tickets into 60 neutral, 36 easy, 18 moderate and 6 dangerous. These are intended difficulty bands, not observed fights. Each replacement keeps the exact shared barrel table of its parent pool. It embeds one persistent resident, no UUID, AI override, respawn logic or spawner. The guard clearing has four supported cells. Some undead shelters rise four layers above ground for shade. The offline renderer below covers the neutral designs only.

A staged Forge client placed the individual NBTs in a disposable forest clearing. Screenshots use posed mobs, not naturally located structures. Untamed Wilds reselects species during structure initialization: bears and cats appeared in forest but were discarded in plains. Do not assume every wildlife site has a resident or that a bird or spider attacks on sight. Check daylight survival, roaming and persistence with live AI. Compare actual guarded share and total discoveries against matched routes, including nonforest Midgard biomes. Check duplicate entities on two-player arrival and reload, loot sharing, loaded entity counts and tick cost before qualification.

For rollback, restore the prior neutral pool JSONs for future generation. Keep the template resources available for existing starts, back up saves before updating and do not regenerate explored terrain. Already placed blocks and mobs remain.

## Density adjustment after Build 190

**Critical — enjoyment blocker:** the owner still finds structures too rare. Relative to the Build 190 placement settings, target **4×** miniature finds (3.99× across the three grids), **2.5×** small civilized stops, **2×** medium sites and **1.5×** large landmarks. These are candidate rates, not observed discoveries. Spacing and separation scale by the inverse square root of the target, rounded to chunks. No extra rolls, template changes or terrain-check relaxations.

Leave village and epic grids untouched, including structures that share them. The Towns and Towers outpost grid uses the large multiplier; swamp and mangrove ruins share a grid per habitat so their relative weights change as well. The miniature increase is specific to the new finds, not fixed-inventory graves, scenery or other existing traces. Check fresh land routes for missed finds, excessive repetition and hostile share before calling this resolved.

## Ruined workshops

The [28 original NBTs](../../datapacks/wilderness_finds/data/good_content/structures/workshops) are the editable source artwork, not generated by `templates.py`. They are cropped, weathered workshops, not complete photography lots. Edit in an isolated world, export without entities or saved machine state, and review inventories, access and rotation before replacing a plan. [Placement and habitat membership](generate.py) are generated. Each row below adds **one** random-spread grid, not one per plan. Existing trace, settlement and epic grids are unchanged.

| Tier | Families (number of plans) | Spacing / separation | Extra padding |
|---|---|---:|---:|
| C | Wayside (2), prospecting (1), draught (1) | 28 / 7 | 1 |
| M | Timber (3), craft (4), provisions (3), water trade (3), stone (3) | 34 / 10 | 1 |
| L | Wind (3), metal (3), guild (2) | 64 / 18 | 2 |

All distances above are chunks. Families are weighted by plan count, then the pool picks one plan uniformly. Eligibility varies by habitat; each tier covers vanilla biomes and all 17 active Midgard biomes collectively. Combined candidate density is about one opportunity per 419 chunks, **not** a promised encounter rate. Rigid, single-piece sites use `beard_thin`, a three-block flatness limit and overlap rejection. Check slopes, access, vegetation intrusion, wilderness gaps and generation time on fresh pack terrain before adoption.

- Equipment and salvage are the main reward. One modest, fixed barrel per ruin plus selected bench inputs and casts are shared and finite. The ruins do not add loot-table rolls. Stored flour avoids handing out wheat that could mill into seeds. No staged tools, molten stock, paid ratings, contraptions, glued entities or sustained generators are imported.
- The Assay Cabin and Prospector’s Assay House each supply one Tin Quartz chunk, a String Mesh, wooden handle and binding, a crank mill, a stocked Part Builder and a Tinker Station. Remove the sample planks, use the pattern with flint from dry sifting, then fit the head. Test again after salvage with locally gathered inputs. This is an optional shortcut, not a replacement for self-crafting.
- At casting sites, mount the supplied faucet on the melter, drain or alloyer above the table or basin. Installed Tinkers’ faucets failed to rotate with 1.20.1 structures. The three wind ruins keep damaged sail frames and no bearing. Redcap and Kingfisher have hand drives; Cistern House is a dry restoration project. No water wheels. Press, mixer, pump, foundry masonry and cast salvage are intentional; review actual recovery value in survival.
- **Requires the Machine Parts basin class-loading repair.** The tank segment interface must live outside its mixin package. Older builds can crash on creating a basin, including during generation. Never try an old provider against a play world to check this.

For acceptance, compare matched walks to a maintainable pick and first metal work, including a second visitor. Check current pack recipes, fitted parts, affixes, structural physics and restored wind in calm and moving weather. Test old/new chunk borders on copies. Back up the whole world and matching pack first. After adoption, stop future starts via placement settings while keeping registered IDs and placed blocks; do not erase generated regions or remove live structure definitions as rollback.

## Reproduce from the pack root

```sh
python3 scripts/wilderness/generate.py             # byte-check, no writes
python3 scripts/wilderness/test_wilderness.py
python3 scripts/loot check
python3 scripts/loot audit                          # requires pinned archive cache
python3 scripts/wilderness/render.py                # Pillow, Liberation fonts, warm pack cache
```

Edit `templates.py` and `generate.py`, then use `generate.py --write`. Review obsolete outputs and remove only owned entries. Review the [loot input lock](../loot/inputs.lock.json) against `build/loot/inputs.lock.json` after auditing changes. The renderer reads the exported NBT and local models/textures. `build/wilderness-review/` contains an index, two variant sheets and four views per design. These are orthographic previews with simulated lighting, tint and ground, **not** client screenshots. Keep them local.

### Disposable landscape survey

The following is a diagnostic, **not** an exact-artifact release test. Use a trusted local server archive from before this change. The runner starts a fresh loopback server with a test-only mod, local config/datapack overlays, reduced view distance and no clients. Never install the fixture on a shared world. Run separately with `--baseline` to omit source overlays; keep the seed, side and archive identical. Prefer several seeds before making balance claims.

```sh
(cd test-support/forge && ./gradlew --offline reobfWildernessFixtureJar)
./pack-test-lock.main.kts run test wilderness -- python3 scripts/wilderness/survey.py \
  dist/build-188/server/good-content.zip --seed 424242 --side 160 --samples 16 --accept-eula
# Only after successful save/stop; supply the printed path (and --baseline for a baseline).
python3 scripts/wilderness/landscape.py generated/test-evidence/<run-id>/good-content-server/sites.tsv
```

Use `--samples 0` for grid-only evidence, or `--samples 1..256` to request fully generated finds. The numeric seed must fit a signed Java long and the report must confirm the actual seed. The [Forge fixture](../../test-support/forge/src/wildernessFixture/java/com/goodcontent/wilderness/Survey.java) logs effective grids, weights, biome membership, template barrels and valid starts. It completes terrain for a deterministic sample of finds. `landscape.py` checks saved block-entity tables without opening them. See the run-specific `build/wilderness-review/` subdirectory for the map, `habitats.csv` and `review.json`. Biome shading samples Y=96 and is not a surface census. Map dots use start chunks, not precise bounding boxes. Pair counts use a 96-block radius. Transects count start centres within 30 blocks of east–west lines spaced 64 blocks apart, including water. The short sightline check casts east/west rays at barrel centres from 1.62 blocks above the motion-blocking surface at 30 and 60 blocks. A player may see the rest of the build without seeing its barrel.

**Do not equate these proxies with encounters.** Walk matched routes in new chunks, separating Midgard-heavy and vanilla-heavy land. Count recognizable stops, reachable inventories per kilometre (a double chest is one), hostile encounters, nearby pairs and stretches without buildings. Review whether roughly one encounter in three is hostile, large villages feel special, inset lids are discoverable and finds stay grounded after physics updates. Check Lootr separately with two players. Avoid increasing rewards per container to compensate for missed stops.

## Earlier preparation evidence, before the post-190 density change

Build 188 server plus source overrides, seed `424242`, disposable survey `wilderness-nz_leb83` (160 × 160 chunks, centred on 0/0). Server finished and saved. Earlier diagnostics included a spawn stall and a watchdog stop during repeated remote loads. The completed survey paced remote loads and explicitly loaded the viewpoint chunks; discard earlier sightline readings from unloaded chunks.

- Registry: all 30 templates, 12 habitat selectors, 30 explicit grids and configured weights matched. Compared with the unmodified Build 188 registry, 64 existing surface IDs gained eligibility, all additions in the 17 active Midgard biomes. No habitat removals or changes outside the land index. The meteorite, font, archaeology, totem and shipwreck grids matched the baseline.
- 42 miniature starts (34 Midgard and 8 vanilla by Y=96 sample), 6 pairs within 96 blocks, 6.4 starts/km² including ocean. Of 78 indexed surface starts including the new sites, 18 were classified likely hostile, 57 neutral and 3 uncertain. Only two were large and none were medium or epic. This forest/coast sample is not a reliable estimate of the overall mix or of village rarity. The earlier 80 × 80 baseline sample is **not** a matched density comparison for the larger survey.
- All 16 fully inspected finds had a supported barrel with its expected loot table after save. Fifteen had air directly above. The remaining inset shrine had the corner of a Dynamic Trees maple trunk shell above it (X/Z 1266/1170); verify in-client interaction. No barrel centre was directly hit in 16 rays across four sites. This measures terrain/foliage occlusion of the container, not recognition of the whole site. Straight transects passed within 30 blocks of 0.29 finds/km, including ocean. No actual player walks were measured.
- **Open:** Supplies accounted for 21 of 42 starts despite lower selection weight. Check repetition and whether more visible clues or a smaller footprint for other designs would help. Test additional seeds and walking routes before declaring the loot-delivery blocker resolved. Recheck placement if the [Midgard height limits](../../docs/world-and-player.md) change.

## World safety

Only generate new terrain. Do not regenerate existing chunks. Before adoption, back up the entire save and matching pack, and test a copy across old/new borders. Spacing changes can shift future starts and produce uneven seams. Before any world has used the new IDs, revert the datapack and config together. Once starts exist, retain the registered structures and templates; suppress further placement via the three new sets rather than removing registry entries from a live save. For a complete rollback, restore a matched backup after preserving intervening progress separately. No automatic migration or reset.
