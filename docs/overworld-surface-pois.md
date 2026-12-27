# Overworld surface POIs: where can more loot come from?

[Filterable index — one row per structure ID](overworld-surface-pois.csv) · [Reward policy](../scripts/loot/rewards.json) · [Structurify](../config/structurify.json) · [Existing cluster proposal](design.md#aspirational-features)

**Critical — enjoyment blocker, reported during Lineage preparation.** The owner likes the current reward per chest but finds too few chests on a walk. Raising structure density across the board costs too much wilderness. This is a source inventory for discussion, not a generation change or a friends' playtest result.

This is the **pre-change baseline**. See [Wilderness finds](../scripts/wilderness/README.md) for the implemented pass and verification limits.

## What fits the landscape?

Of 165 indexed IDs, **131 land candidates share 74 placement sets**. The rest are two protected progression sites, five boundary cases, six marine/hidden sites, 16 optional-biome variants and five configured off (including Supplementaries way signs, excluded after checking the server registry and mod config). A candidate is a definition, not confirmation that it generates. Count actual encounters, not these IDs, against the target of one hostile stop in three.

| Proposed visual impact | IDs | Likely neutral | Likely hostile | Unclear | Examples |
|---|---:|---:|---:|---:|---|
| W — wilderness trace | 30 | 25 | 4 | 1 | Graves, totems, Firewell |
| C — small but visibly occupied or built | 4 | 1 | 3 | 0 | Farm, swamp hut, secluded igloo |
| M — substantial diversion | 28 | 7 | 21 | 0 | Occupied and abandoned campsites, Wilden dens, swamp ruins |
| L — prominent landmark | 46 | 12 | 34 | 0 | Tall watchtowers, forts, libraries, inns, IVP small villages |
| E — destination | 23 | 17 | 6 | 0 | Large villages, covens, mansions, Bastille |

These are judgments about the visible site, not thresholds on template volume. Risk is based on residents, spawners, attached mob pools and encounter type. N means no expected hostile garrison, **not** trap-free. H includes likely combat even when a structure looks domestic. Owner feedback: the full campsites sound too big for frequent wilderness finds. All four are M: a 13×13 centre can have tents on all four sides, even when abandoned. That leaves **no general-purpose neutral W site with a directly tagged chest or barrel** in this scan. The optional vanilla igloo basement is a cold-biome exception via a marker.

### Small sites and the medium campsite alternatives

| Site | What a player might find | Discussion direction |
|---|---|---|
| It Takes a Pillage: abandoned villager and pillager campsites | Multiple table-backed chests/barrels, no occupied-centre mob pools. | Occasional medium stops, not the frequent wilderness layer. |
| It Takes a Pillage: occupied villager campsite | Varied stores; tent and storage tables also receive local equipment rolls. | Keep a substantial occupied share. More abandoned sites alone changes the type of reward. |
| Born in Chaos farm | One `farm_drop` chest in an 18×10×13 template. Villager plus a pumpkin spirit whose targeting goal selects monsters. | Second civilian option, in meadow, plains, savanna and sunflower plains. |
| Firewell / Goety Black Assembly | One tagged chest each, in 10×8×10 and 11×6×11 respectively. Firelight or heretic present. | Small hostile alternatives to adding another tower. |
| Goety secluded igloo | Four village-fisher barrels and one dungeon chest, plus a Cryologer pool. | Concentrated winter reward; not a peaceful cabin. |
| 19 Born in Chaos graves | Each has a fixed inventory: 18 double chests and one single across the family, plus a barrel at Carrion. No chest loot tables. Some include a sniffer egg, netherite scrap or a wither skeleton skull. | Don't multiply them as substitutes for randomized equipment rolls. The 19 sets also use narrow, different biomes. |
| Way signs, villager totems, Starbuncle shrine, Mound of Hounds | No chest/barrel table in the templates. The mound has a hostile spawner. | No reason to raise these to solve loot scarcity. Trail ruins and Buried Ritual are archaeology, not equivalent chests. |

### Four camps, two independent placement sets

Both sets currently weight occupied : abandoned **2:1**. Each of the ten centre templates has four side connectors. These are weighted **first-pick estimates of table-backed chest/barrel blocks** for one centre and four side slots, including empty choices. They are not world measurements or guaranteed individual inventories.

| Camp | Centre mean | Mean per side | Centre + four sides | Of those, eligible for additional local `fieldSite` rolls |
|---|---:|---:|---:|---:|
| Villager, occupied | 1/3 | 50/42 | 5.10 | 3.38 |
| Villager, abandoned | 2/3 | 74/42 | 7.71 | 0 |
| Pillager, occupied | 1 | 33/33 | 5.00 | 0 |
| Pillager, abandoned | 5/2 | 38/33 | 7.11 | 0 |

All four have the [shared surface equipment rolls](../kubejs/server_scripts/policy/exploration_rewards.js#L686). Only the occupied villager tent and storage tables also get [the extra local rolls](../kubejs/server_scripts/policy/exploration_rewards.js#L456): 1/3 + 4 × 32/42 eligible blocks in the same model. Abandoned tables have different native stock. The storage piece with five tagged barrels and one tagged chest in an abandoned villager camp is **one possible side selection**, not six guaranteed at every camp. The estimates omit extra attachments, failed fits, retries, block changes, double-chest merging and actual loot outcomes.

**Weight is not density.** Flipping both ratios to 1:2 at fixed placement rates raises modeled containers per villager camp from 5.97 to 6.84 and per pillager campsite from 5.70 to 6.40. It halves the occupied villager share and therefore the additional local roll opportunities per camp. Do not rely on dense camps to deliver the missing small finds.

**Geography matters.** The two `takesapillage:has_structure/*_campsite` biome tags list 12 villager and 11 pillager vanilla biomes, nine in common; neither names Midgard or a broader tag. The [normal preset targets 45–55% Midgard land](world-and-player.md#midgard-land-coverage-after-build-150). A spacing change alone won't make new biomes eligible. **Complete Midgard compatibility is required**, not a deliberately empty region. Check every land family against all 17 normal-preset Midgard biomes, matching comparable vanilla habitats rather than allowing every site everywhere. Distinguish existing tag coverage from missing selectors, terrain rejection and intentional exclusions. Track the [five inactive IDs](world-and-player.md#five-biomes-outside-normal-generation) separately; don't activate them. Compare vanilla and Midgard routes separately. All four definitions also specify `terrain_search_radius: 1` and `max_terrain_range: 5`.

**The two grids are not equally common.** Base spacing is 24 vs 40 chunks. In equally eligible terrain before rounding and placement failures, pillager campsites account for about 26% of candidates, and occupied pillager campsites about **18% of all campsite candidates**. That leaves some room for other hostile sites; it says nothing definitive about the overall hostile share. The two sets exclude vanilla village candidates within three and four chunks respectively. `takesapillage:pillager_camp` is a **different, fortified site** sharing a 32-chunk grid with Bastilles.

### What not to scale by name alone

- Goety's Blighted Shack starts at 32×26×32 with 15 tagged barrels/chests and four spawners; its basement piece has another eight containers. Ominous Blacksmith is 48×30×41 with **30** tagged containers. The Wind Shrine is a tower complex. These are not roadside details.
- Towns and Towers has 22 land outpost variants sharing **one** set, and 17 land settlement variants sharing **one** other set. The latter includes an inn, a farm and a villager outpost. A weight change has little leverage where only one variant can pass the biome check. Rarity by assembled village size is not a native per-ID switch.
- Improved Village Placement adds five smaller settlements to `minecraft:villages` through Lithostitched, confirmed in the disposable server registry. Same biome selectors and town-centre pools as their vanilla counterparts; see the matching vanilla rows for template measurements. Different assembly depth and terrain checks (40-block vs 64-block sampling radius) mean equal weights do not guarantee equal encounter counts.
- Keep AE2 meteorites and dimensional fonts separate for access. Surface dragon roosts stay out. Do not count underground Artifacts campsites, Wastelands, other dimensions, disabled portals/islands or features such as desert wells, fairy rings and dragon skeletons as surface structure-set opportunities. Malum's well specifies Y −50 to −20. Village walls modify existing sites, not the number of starts.

### What would settle the balance question?

Compare the same walking routes in fresh disposable terrain, separating vanilla-heavy and Midgard-heavy areas. Record visible stops, reachable table-backed inventories, hostile fraction, nearby pairs and the longest stretches without conspicuous buildings. Count a double chest once for player experience. Favor some excess clustering for the first comparison, but distinguish **allowing proximity** from actively creating clusters. Structurify padding and spacing do not attract unrelated sets. Keep the per-chest rules untouched.

## Reading the CSV

- Static snapshot of pack source `1f5a08db` (Minecraft 1.20.1). Used the [pinned archive checks and NBT reader](../scripts/structure_loot_inputs.py), local JARs, datapacks and `kubejs/data` template replacements. Followed `worldgen/structure_set` → structure → `start_pool` → direct template locations and onward via named jigsaw pools. The initial scan was offline; registry cross-checks subsequently identified the disabled way sign and five injected IVP entries. Optional, off and boundary rows aid review, not an exhaustive disabled-content list.
- `scope=land` is the discussion set. `impact` uses the table above. `risk` is provisional (N/H/?). `biomes` preserves declared selectors; `#` denotes a tag and unqualified IDs default to Minecraft. Semicolons separate alternatives. No guarantee of effective tag membership or terrain suitability.
- Spacing, separation and exclusions are **chunks**, repeated per member, before the [Structurify](../config/structurify.json) 1.4142 multiplier on affected sets. Frequency is the declared parameter, not an observed probability; `legacy_type_*` methods can interpret it differently. Towers use [pack config](../config/towns_and_towers/structure_rarity_new.json5) 32/12/0.5 rather than archive 48/24/0.2; verify runtime precedence. See also [variant switches](../config/towns_and_towers/structure_enable_or_disable_new.json5) and [Ice and Fire](../config/iceandfire-common.toml). Exclusions are not Structurify padding.
- `root_XxYxZ` is width × **height** × depth in blocks, not assembled size. `root_table_chest_barrel` counts chest/barrel blocks with `LootTable`, including modded names ending in chest/barrel. `of_which_tool_roots` matches those IDs against the 242 general equipment assignments. All 74 distinct direct chest/barrel table IDs found across 186 measured land start templates matched; this is eligibility, not guaranteed drops. `root_fixed_chest_barrel` counts nonempty `Items`; `root_other_table` includes archaeology and special containers. Ranges span direct alternatives, not sums.
- `other_piece_peak` is the highest table-backed chest/barrel count in **one** other template found via pool references. It neither predicts assembly nor caps a whole site. Blank = no measurement or no linked piece found. Zero = none in the measured category. Markers, coded placement, injected pieces, special pool elements, conditions, processors, depth and runtime mod behavior can change results. Seven land IDs lack a measured start template; their notes distinguish coded and marker-driven rewards.
