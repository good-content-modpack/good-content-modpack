# Design and future directions

Established direction, proposed features and candidate inventories are distinct; proposals below are not current runtime claims.

## Gameplay design choices

Recovered design intent for Good Content: what the world should make possible, what choices should matter, and why its systems fit together. This is not an inventory of proven runtime behavior. The companion [Aspirational features](design.md#aspirational-features) separates future proposals, unfinished extensions and unresolved decisions from these established directions.

### A world of interacting causes

Good Content is an expert pack built around systems natural to its world. **Matter, Place and Life** make expected reality mechanically present; **Blood, Fonts and Traces Into Lineage** introduce distinct supernatural premises. **History** is persistence through play. **Society** emerges from actors, resources and consequences.

Technology, magic and adventure are player-facing packages, not separate causal universes. Geological resources, processing, bodily needs, spirit markets, dimensional expeditions, discoveries and death connect them. A magical route may solve a physical problem differently without inventing a second, incompatible material economy.

The world should reward understanding and preparation rather than collecting abstract permission tokens. Materials can be shared or traded. Personal exploration flags are not a substitute for possessing the actual capability or resource.

### Finite matter, bounded space and coherent alternatives

- Nonliving matter should consume finite substrate. Biological growth and breeding can remain renewable.
- Storage may be powerful, expensive and spatially unusual, but not infinite or universally accessible from anywhere.
- Parallel routes should offer distinct costs and affordances, not duplicate every system or erase its constraints.
- Conventional modular tools belong to Tinkers' Construct. Unique weapons, bows, armor, creature gear and material integrations can retain separate identities. Wood is useful for handles, bindings and other fittings, not tool heads.
- PowerGrid provides stationary electrical generation. Kinetic power, pressure, heat, gas networks, storage, electrical consumers and computation remain distinct engineering systems.
- Vanilla potion delivery is removed as a redundant family. Plain water, food effects, status effects and independently owned flask systems remain meaningful.
- The vanilla End is inaccessible. Needed End-like materials and ecology need specifically chosen accessible alternatives in cultivation or dragon ecology; no orbit route is active in this candidate.

The old design explicitly acknowledged incomplete closure of finite matter: vanilla water/lava renewal and renewable stone loops remained exceptions. A strict finite-fluid replacement was deferred, not already achieved.

“Muted” content can fit the pack while lacking ordinary survival acquisition. Historical End-only fishing examples do not define the current acquisition rules; consult the active progression and recipe sources. Muting is neither deletion nor a promise of a future unlock.

### Progression through manufacturing and place

**Non-tech global crafting vocabulary.** Tinkers’ Construct and early Create are ordinary ways to make things across the pack. A farmer, mage or explorer can shape parts, cast metal, mill or press stock without committing to a technology branch. Judge a workshop by what people make there and what it lets them do, not by which mod supplied the bench.

After the primitive and hand workshops, water and wind support a shared Create workshop. **Steam, compressed air and basic electricity are parallel branches**, not three successive unlocks. The numbers below identify power options; industrial fabrication depends on the parts and processes a recipe requires, not a particular generator. The separate sixth aerospace era is deferred. See the [source acquisition audit](progression.md#create-and-addon-acquisition-audit--source-only-not-a-retier) and [remaining power proposals](#create-power-and-capability-retier).

| Stage | Intended capability and character |
| --- | --- |
| Primitive workshop | Handworked wood, rock, flint, bone, hides, fibers and rope; hearth materials; simple metal fittings as stock becomes available; local carrying, storage and transport |
| 1. Hand workshop and Tinkers' Construct | Hand separation of geological chunks, underground-rock refractory materials, modular tools, Seared metallurgy, and basic hand-driven Create processing including bronze Press/Mixer routes |
| 2. Powered workshop | Hand-cranked milling, Skyroot-gated water/wind generation, Nether-gated powered Sifter entry, and scalable Certus-rooted physical logistics |
| 3. Steam and precision | Brass composition, precision mechanisms, steam, rail systems and high-throughput separation |
| 4. Compressed air and Heat Sync | Pressure, sealed chemistry, process heat and petroleum capabilities; conversion to Create rotation |
| 5. Electrical power and More Red | Electrical generation, conductive casings, wiring, motors, sensors and circuits; conversion to Create rotation; [Creating Space expeditions](progression.md#electrical-workshop--creating-space-expeditions-source-candidate) (authored, crewed round trip unverified) |

The primitive workshop should be useful before dimensional expeditions: shelter, cooking, temperature preparation, rustic storage, boats, minecarts, ziplines, gliders and simple wooden ships. Local chutes and hoppers are not a requesting network. Cave starts should be able to gather primitive materials without a guaranteed onboarding cache.

Independent material branches create reasons to travel:

- Mill three different eligible cave-lining rocks in the Kaleidoscope mill, then combine their crushed aggregates with one clay ball for three ordinary grout. Surface finds count; starter metallurgy does not require a Font visit.
- The ordinary water wheel, large wheel and windmill bearing require Skyroot. The selected-world `eternal_engine` axiom adds a plank alternative for the small wheel only. The deferred retier would permit local wood on all three; Skyroot can still matter in Aether-specific engineering and stable flight.
- Either Millstone can start with wood and stone and gives two feeds per full geology chunk. Nether Brick still gates powered Sifting and Crushing Wheels.
- Growable Certus anchors scalable routing intelligence.
- Aether, Nether and Bumblezone resources attach to particular themed capabilities, rather than serving as universal dimensional proof tokens.

#### Major manufacturing targets

These are **major endgame manufacturing barriers with consequences**. Ask what players must manufacture to cross the barrier and what changes once they do. A railway can span a continent or an Aethereum network can run indefinitely without qualifying on scale or upkeep alone. This is a living, non-exhaustive list of design priorities, not a sequence of mandatory unlocks or a claim that costs are balanced. When reviewing a target, distinguish the first build, what gets consumed each time, and what keeps it running.

| Target | What players work toward | Where the manufacturing effort belongs |
| --- | --- | --- |
| [Spaceflight](progression.md#electrical-workshop--creating-space-expeditions-source-candidate) | Build, fuel and launch a spacecraft, then sustain expeditions. | Engines, tanks, specialist alloys, ground equipment and propellant. Creating Space’s first launch is distinct from the deferred sixth technology era. |
| [Nuclear reactors](audits/industrial-manufacturing.md) | Commission a working fission plant for exceptionally efficient power (design target, not measured performance). | The intended efficiency justifies the complexity of manufacturing and integrating reactor components, cooling loops and turbines. Supply fuel during operation. Keep first flight and reactor construction independent. |
| [Lichdom](#aspirational-features) | Achieve and sustain Goety ascension. | Proposed focus: supplying Goety with Malum spirits for ascension and subsequent rescues, rather than adding a large LP and XP bill to the single-use potion. The Arca is reusable infrastructure. |
| [AE2](progression.md#industrial-manufacturing-source-candidate-not-runtime-qualified) | Establish and expand a working ME network. | Processors, the Energy Acceptor’s Impossible Support Matrix, storage and crafting capacity; budget for both electricity and Ars Source during operation. |
| [Tome of Blood](../kubejs/server_scripts/compat/retained/refactor__balance__166_tome_of_blood_post_ae2_gates.js) | Combine Blood Magic and Ars spellcasting with advanced manufacturing. | Post-AE2 tomes, sentient glyphs and living mage armour draw on specialist magical materials and manufactured components. |
| [World Condenser](progression.md#era-1--hand-workshop) | Prepare a successor world for the Lineage. | Building the Condenser and mounting it above a replanted Font lets players configure succession. Only an operator commits the permanent reset on a supervised dedicated server. [Entropy caching and Condemnation](#lineage-endgame-entropy-caching-and-condemnation) remain aspirations. |

#### Machines are fitted structures

Machine, Toughened, Precision, Airtight and Electrical assemblies represent physical structure. Small devices, open frames, bearings, controls and compact vehicle modules use appropriate manufactured parts, not an entire cubic machine block hidden inside them. A full apparatus assembly belongs where the machine's housing actually warrants it. The recovered design's Space assembly in each Air Liquefier is historical, not a current first-flight requirement.

#### Transport is an engineering branch

Eureka/VS ships, Clockwork aircraft, Trackwork vehicles and Create trains supplement the ordinary factory spine. Primitive wooden ships and rough mechanical experiments can exist early. Precision controls, pressure systems and electrical sensors develop later. Aether materials distinguish stable high-performance flight, not the bare possibility of a ship or low-performance aircraft.

The Rail Beetle is practical baseline machinery, not a useless shell awaiting advanced upgrades: a fuel engine, survey, rail laying, bridge work and a short consist. Alternative engines and modules broaden its applications. Freight remains physical cargo. Found rail-work sites should tell a material story through parked vehicles, reserves, ruined timbers and an extinguished hearth, rather than only an extra generic loot chest.

### Geology and processing depth

The ordinary world offers eight recognizable deposits and a separate Oil Seep. A deposit's morphology and immediate promise should communicate its broad use before the player learns an exact assay.

| Deposit | Immediate identity |
| --- | --- |
| Ghostpitch | Deep uranium pipes located by surface samples |
| Embercrown | Scattered thorium deposits in shallow bands |
| Copper Bloom | Responsive copper mechanisms |
| Tin Quartz | Productive toolmaking, quartz and later gem-bearing assays |
| Brassroot | Zinc/brass for moving machinery |
| Coal Measures | Stored fuel for sustained work |
| Highland Skarn | Tungsten for carbide tooling; molybdenum for high-grade aerospace alloy |
| Black Shale | Redstone control, soul contamination and precious traces |

Processing develops recovery rather than merely replacing one furnace with another:

1. Six families can be melted directly for 1 mB per small chunk or 10 mB per full chunk, without coproducts.
2. Mill a full chunk for two feeds, or use Crushing Wheels, Ars Crush or an advanced Occultism crusher for four.
3. Sift each feed by hand or machine. [Mesh and water state](ore-sifting.md) select a guaranteed secondary alongside the primary, plus independent 10% and 5% supplementary rolls. Spouting and pressure are not family separation steps.

Nonmetals do not need ceremonial smelting. Physical and magical processing converge on shared products with different costs. Ordinary terrain recovery supplies appropriate bulk constituents, not a concealed metal or precious-gem generator. Geological depth should make the same deposit more interesting over time.

Future chemistry should follow visible causes, but the former ChemLib acid and gas-containment chains are retired from the active pack. PneumaticCraft's native petroleum, plastic and PCB etching remain; heat transport, pressure and electricity are related but not interchangeable costs.

### Food, water and valuable places

Food has three separate roles: immediate restoration, temporary nutrition and long-term variety-based maximum health. Diet classifications, per-life development and maximum-health discovery do not collapse into one progression meter.

The Overworld supports exploration with animal food, wild fruit, berries and finite vegetable/rice patches. Picking wild food is not automatically acquiring renewable planting stock. Bumblezone nurseries provide renewable non-space food seed stock; edible produce is not itself a seed.

Rare fruit trees and berry fields are valuable **places**. Their renewable harvest supports returning, settling or building transport. Direct planting and easy propagation should not turn every discovery into an inventory portable farm. Protected forage retains real growth, seasonal, soil and geometry limitations; it is not an indestructible or guaranteed-output resource. Ordinary trees and non-protected plants keep their separate roles.

Decorative flowers distinguish relocation from multiplication. Moving a flower is allowed; multiplying planting resources is centered on Bumblezone. Existing one-use seed stock is not confiscated.

#### Nutrition and development complement one another

The five [Life choices](progression.md#life-attributes--five-choice-source-candidate-not-gameplay-accepted) share teaching cues with [Diet groups and deposits](world-and-player.md#systemic-salience). A balanced diet includes all five groups.

| Aspect | Life development | Diet group | Geological identity |
| --- | --- | --- | --- |
| Power | Impact, mining speed and block reach | Protein | Ghostpitch, Embercrown and Tin Quartz |
| Motion | Safer falls, swimming and stepping | Fruit | Copper Bloom and Brassroot |
| Endurance | Stamina capacity and temperature tolerance | Grains | Coal Measures and Highland Skarn |
| Renewal | Stamina recovery, mana regeneration and lower soul costs | Vegetables | No current deposit |
| Control | Projectile accuracy, recoil and casting time | Dairy | Black Shale |

These are recurring meanings, not shared state. Tinkers' materials remain outside this identity matrix. Names, morphology, glyphs, readable value structure, motion and sound complement color; hue alone does not carry meaning.

RPG allocations are committed for a life and lost at final death. Their diminishing-return curve rewards specialization without letting one category stand for every benefit. Food variety retains its independent maximum-health progression through death.

Sugar, spice and alcohol are [temporary effects](world-and-player.md#nutrition), not Diet groups. Sugar amplifies benefits and alcohol penalties at the cost of faster expenditure. Spice trades health for faster mining and movement. Alcohol protects while impairing control and work, with blackout at extreme load. Stronger is not automatically better. Nutrition's sustained benefits and higher-level abilities should remain distinct from RPG capabilities rather than duplicating them.

#### Drinking and spoilage

Water has a clear dirty/purified distinction. Carrying or equipping a vessel does not purify its contents; treatment converts finite supplies, and transfers preserve quality.

Supported Drinks-slot beverages are paid for before fractional sipping. Hydration, nutrition and timed effects are released proportionally; completion actions such as cleansing are not replayed on every sip. Manual-only special actions remain distinct from passive compatibility. Ordinary plant juice is nourishment and hydration, not an automatic copy of its source fruit's magical effect; named brewed specialties carry those effects.

Rotten produce has a composting role. Spoiled meat is no longer a pack-supplied bait. Spoilage should create consequences and alternative uses, not just anonymous inventory waste.

**Lineage fishing — native Starcatcher 5 trial, fresh worlds only.** Use upstream catches, rods, tackle boxes, bait, food and rewards. The previous regional flotsam, hand-picked fish treasures, satchel substitutions, spoiled-meat bait and fish-specific cooking and nutrition changes are retired. Keep earlier saves on their original builds. Evaluate native fishing and Selling Bin payouts during play before proposing changes.

**Known collection limit:** `starcatcher:catch_every_biome` requires one of ten End catches. All ten definitions require the End, which is closed in ordinary pack progression. This limits optional completion; no mandatory pack recipe was identified that depends on the advancement. Do not silently relocate fish or supply rewards. Revisit if this blocks progression or materially undermines fishing in play.

### Combat: credible choices, readable threats

Every supported weapon chassis needs credible general combat output. Utility, rarity, difficult manufacture and bonuses against one narrow enemy family do not replace a viable baseline.

- Normalize clean chassis, not every upgraded build. Materials, traits, affixes and execution can create later differences.
- Slow attacks pay out per connection because misses, interruptions and overkill cost more.
- Ordinary cleave is combat texture, not a second damage bar that demands a large baseline tax.
- Generic armor interaction and unconditional damage effects count toward a weapon's effective output; narrow mob bonuses do not.
- Throws, charged strikes, projectiles and counters have separate budgets from ordinary grounded melee.
- Distinct animation identities need viable carriers. Work-first tools can fight well without becoming weapon-first items.
- First- and third-person controls should not unexpectedly change the player's chosen perspective.

The recovered reach-normalization proposal belongs in [Aspirational features](design.md#aspirational-features): it was not the active numerical balance.

Ordinary encounters should be readable, counterable and intentionally imperfect. Underground threats express nearby geology, darkness, depth and physical approach. Surface campaigns have geographic movement, scouts and warnings rather than being unexplained spawn-near-player events.

Campaigns should chiefly threaten places where a player has spent real living Survival time, not punish a newly visited region because the world is old. Familiarity persists across visits without accumulating offline. Already physical enemies can still pursue beyond a familiar region.

#### Pacing is local, not universal

Where constant trickle makes an event lose meaning, the rhythm is **accumulate → discharge → recover**: pressure builds, a legible event occurs, then a genuine quiet interval follows. Cave surges and warned campaigns suit this structure. Continuous hunger, hydration, heat and machine throughput do not need to become waves. Credited kills release physical spirits immediately rather than waiting for an artificial reward cadence.

### Death: pressure, release and a fresh decision

The desired rhythm is **travel and pressure → danger at Death's Door → release on final death → reinvigoration on respawn**.

Death's Door leaves the player able to move, fight and use inventory while injuries make the danger concrete. It is not a mandatory crawl, bleed-out timer or demand for a multiplayer rescuer. Injuries need treatment; restoring positive health is a separate matter. Catastrophic and explicit special-kill cases can bypass this intermediate state.

**Distance is asymmetric by design.** Players should have to find a way out to a distant place, but death can bring them home with everything they carried, including expedition loot. This lets them push farther, take risks and get back into play when lost, without a corpse run or a compulsory return trek. Judge the value of transport by how it helps players get back out there, supply a site and move more than they can carry. Losing life allocations and XP still gives players reasons to make it home alive. Ordinary death, a contained arena match and world succession are different events.

The respawn moment should feel like a new choice, with a recognizable return place and sound/particles. The recap gives the life a readable conclusion through cause, injury history, bests and milestones—not an invented reconstruction of unrecorded play or another reward ledger.

### Spirit commerce and emergent society

Spirits are physical consequences of credited kills, delivered through visible homing entities. They are not awarded for reading lessons, completing a checklist or unlocking a Thread. Spawner-origin or already-soulless victims and economy actors do not become a currency exploit.

Eight market identities connect sacred, wicked, arcane, aerial, aqueous, earthen, infernal and Tempo spirits to recognizable traders, outfits, stations and campfires. Eldritch and Umbral remain outside ordinary commerce.

Two economies remain distinct:

- **Wandering traders** bring themed authored goods, spirit prices and finite stock. Visits can follow the player's recent actual spirit acquisitions while retaining a surprise chance. Reopening a menu does not reroll a trader or refill stock.
- **Village residents (deferred, outside this pack)** would barter real goods through local supplies and nearby recipes. That former Commerce implementation, together with resident needs, gathering, settlement generation and Player Stalls, is preserved in the private `geraldsummers/better-villager-society` source-only repository; it is not an active mod or pack component. In the active candidate, villagers instead use Commerce's spirit-priced merchant offers.

Camps are real visits with finite lifetimes, not permanent magical vending machines. Purchased campfires are belongings; temporary trader scenery is not free renewable block stock. Shops, resource use and travel should make society emerge materially.

#### Five-spirit recipe follow-up (release hold)

**Stabilization candidate, not release acceptance.** The prior loaded graph had
ten matching pairs after core-spirit consolidation. Native `getRecipe` returns
the first match; counts are minima, and pedestal extras are not selectors.
`compat/reviewed/malum_selection.js` differentiates the following original pairs.

| Native recipe family (prefix) | Exact recipe suffixes | Lost distinction / retained cost |
| --- | --- | --- |
| `malum:spirit_crucible/` | `prismarine_shard` / `quartz` | 2 Endurance plus 2 Motion / 2 Power respectively; outputs remain 8 shards / 4 quartz |
| `malum:spirit_crucible/` | `glowstone_dust` / `redstone` | 1 Renewal / 1 Control; neither shadows 4 Power for blazing quartz |
| `malum:spirit_infusion/` | `aqueous_spirited_glass` / `earthen_spirited_glass` | Aqueous / Earthen become Endurance; each retains its distinct 16-glass output |
| `malum:spirit_infusion/` | `arcane_spirited_glass` / `infernal_spirited_glass` | Arcane / Infernal become Power; each retains its distinct 16-glass output |
| `malum:runeworking/` | `rune_of_aliment_cleansing` / `rune_of_reactive_shielding` | Tainted-rock tablet + 16 Endurance |
| `malum:runeworking/` | `rune_of_fervor` / `rune_of_reinforcement` | Tainted-rock tablet + 16 Power |
| `malum:runeworking/` | `rune_of_igneous_solace` / `rune_of_spell_mastery` | Void tablet + 16 Power |
| `malum:runeworking/` | `rune_of_toughness` / `rune_of_twinned_duration` | Void tablet + 16 Endurance |
| `malum:runeworking/` | `rune_of_loyalty` / `rune_of_warding` | Runewood tablet + 32 Endurance |
| `malum:runeworking/` | `rune_of_the_arena` / `rune_of_the_seas` | Soulwood tablet + 32 Endurance |

Glass primaries are blue/brown and purple/red stained glass respectively.
Use the ordinary tablet for the first rune, or inlay the same tablet in the
crafting grid for the second: bronze nugget (tainted rock), lapis (void), gold
nugget (runewood), clay ball (soulwood). `secondaryInput` still pays 16/32
spirits. No new item IDs or changes to saved stock. **Release hold remains**
pending independent machine, recipe-viewer and restart checks plus catalogue
review. In particular, compare the new glowstone and redstone spirit choices
with existing Armorer and toolsmith/cartographer offers; a trade is not proof
of a personal manufacturing step. No merchant prices changed.

### Exploration rewards belong to their locations

**Exploration is the first plateau, before any tools.** During preparation the owner observed players spending much of their first hour or two following the scenery. Let them keep wandering on land; rivers and oceans are riskier routes. Finding a useful tool can turn a walk into a building project without making loot mandatory. The next plateau is the freedom to explore and build together with maintainable stone tools. Night can draw friends back to a settlement to catch up, not impose a shelter deadline.

**Primitive field tools — authored, pack runtime validation pending.** The [field equipment assignments](../scripts/loot/rewards.json) apply once per selected root, not per visit or nested stock table. All 178 starter-hook tables independently roll for each of 16 assembled tool types and 24 global loose part profiles at the old per-prototype hook rates (normally 3% each). Several can succeed together. The base Starcatcher’s Rod rolls independently at the same rate and wear, with native hook and bobber. Another 64 surface structure tables get all 17 tool rolls in the Overworld, including warehouses, temples, map rooms and treasure chests, without inheriting general hooks, parts or drinks. All 242 equipment tables also give a separate same-rate chance of 1–4 filled terracotta bowls of purified water (equal stack-size chances). This follows the table even into a cellar or a shared underground placement. Hooks now roll at half their old per-prototype rates. Tools start at 80–90% durability. Additional local Overworld rolls: households have a 25% tool roll, selected workshops 50%, smiths 75%. Of local loose part rolls, 95% target the rolled tool’s slots (or the site’s tool list if none dropped), 5% draw from the broader Overworld pool. This selects the part shape, not a guaranteed beneficial affix. Smiths and simple dungeons roll one part plus a 25% chance of a second. Artifacts campsite chests retain a 30% roll for an axe, pickaxe or knife; barrels gain the general equipment rolls. Independent local rolls add rods at fisher houses (1 in 6), camps and coastal supplies, and purified bowl stacks at village houses (5%), camps, kitchens and provision stores. These use the odds of one comparable local tool and stop at 27 stacks. Crowded surface boxes rotate the first general equipment roll so rods and bowls are not always last. Selected sites replace generic cache and flux rolls with independent loose affixed part and reagent chances. Check actual first-hour access, repeated loot, personal inventories, fit and repair.

Loot should preserve the identity of a location and its special rewards. Supply, encounter and treasure roles can guide individual tables, but there is no universal bundle budget or automatic compensation for an empty roll.

Quantity changes belong to selected tables and pools, with their actual consumers in mind. A mob-carried reward or helper table is not a chest simply because it uses a chest-like loot context. Existing item state and intentional scarcity matter. Progression-filtered rewards need not be replaced with generic filler, and already-rolled inventories are not silently rewritten.

### Fonts, rare nights and expeditions

Dimensional Fonts are bounded expeditions rather than permanent costless portals. Stored charge, participants and time make preparation and a safe return meaningful. Destination-themed libations can extend a visit through a visible overhead Pourer. Harvesting a natural Font breaks its expedition binding; the unbound object has a separate role beneath the World Condenser.

Fonts should be discoverable as physical places through recognizable courts, destination palettes, maps and occasional guidance. Their materials attach themed dimensions to actual engineering and cultivation capabilities.

**Retired from the active pack.** The quarantined Celestial Events mod offered these four rare nights:

| Night | Intended opportunity |
| --- | --- |
| Thin Veil | Sparse surface spirit encounters in suitable forests and marshes |
| Spirit Fair | An extra themed trader visit with ordinary prices and finite stock |
| Wandering Lights | Directional hints toward indexed natural Fonts; players choose a safe route |
| Open Ways | Charge-free Font travel until dawn, followed by normal costs and safe extraction if needed |

These nights follow the Overworld clock and are not skipped by sleeping. They do not replace cave ecology, multiply drops or create event-only progression items. Witching Moon was not implemented.

### Learning without a quest ledger

The player learns through useful action and visible consequences, not an achievement graph or transferred quest rewards.

| Surface | What it teaches |
| --- | --- |
| Loading lessons and Lessons reference | Spoiler-free fundamentals and changed mental models |
| Contextual Threads | A broader rule discovered through actual experience and remembered across a lineage |
| Item hover | Concise facts attached naturally to the item, consistent in inventory and EMI |
| EMI, Ponder and native guides/screens | Exact recipes, apparatus, multiblocks and operation |
| HUD, events and the world | Immediate controls, warnings and context-dependent guidance |
| Death recap | What happened in the life, without tips |

Possessing a machine is not the same discovery as operating it. Cosmetic Thread facsimiles are not currency or progression gates. Player-authored Trace notes remain distinct from curated instruction.

Clear mechanical explanations coexist with restrained lore. A useful tooltip does not need an invented myth. The broader story can imply before explaining: repeated names, equipment, behavior and functioning systems are stronger discoveries than an exposition dump. Other actors can have independent interests and incomplete knowledge.

Thread illustrations show a concrete cause and visible consequence. Their etched/copperplate archive language uses physical focal points, mineral accents and legibility at small size. Card and loading/Lessons scenes exclude humanoid figures, body parts and text baked into art; framing and typography belong to the interface.

### Ordinary lives and persistent lineages

Solo play, continuing shared worlds and lineage succession should all be legitimate. **Lineage is a chosen mode, not the intended eventual fate of every world.** It can offer consequential loss, inheritance and renewal without universal appeal or identical rewards across modes.

Succession perks chiefly affect successor-world setup. Ordinary industrial and magical advancement should not require a reset. Succession depends on a supervised dedicated server. Operators control schematic publication; the publisher need not be the designer or sole contributor.

World succession can preserve discoveries, plans and meaningful continuity without making ordinary death a world reset. Schematics are knowledge for rebuilding, not transported inventories or free construction resources. The World Condenser is the bridge to a successor; it does not implement the proposed [optional late-game threats](#lineage-endgame-entropy-caching-and-condemnation).

**Design shorthand, not a payout formula:** XP ≈ engaged playtime. Heart-generated LP ≈ accumulated engaged playtime × total time the hearts spend producing. Past lives determine the production rate; time in a ticking altar with room for LP determines how much that capacity yields. The slate + XP glyph recipes combine that inheritance with the current life’s experience.

### Provenance

Consolidated from the pre-removal documentation at modpack commit `6004642691c0`: the former documentation index, progression, content systems, crafting and muted-content descriptions, food/physiology, death, weapon philosophy, dimension ecology, celestial events, learning/art direction and lineage design. Numerical implementation inventories, code maps, development policy and verification procedures are intentionally not restored here.

## Aspirational features

Keep unresolved proposals here. Source implementation does not establish release readiness. See [remaining checks and rollback notes](implementation.md#source-changes-and-remaining-checks) and [testing procedures](testing.md).

- **Unattended PT qualification and fast development retries — shadow validation pending.** Build 206 was deliberately interrupted after disk exhaustion risk, repeated startup failures and live-checkout drift. See [PT commands](releasing.md#local-workflow-shadow-validation-publication-disabled). Keep [PT safeguards](releasing.md#evidence-and-safety), shadow validation and publication policy intact.
  - **Diff:** compare test coverage against the latest successful promotion. Run the complete required diff suite cleanly, not a collection of partial retries. Expand tests conservatively on unknown impact; without a promotion run every check fresh. Build providers independently from their own production inputs and verified cache, not consumer reachability. Allocate versions from the consumed package ledger, including failed RCs.
  - **Full:** rebuild every active source component from scratch and execute every applicable suite fresh, including both complete soaks. No inherited passes. Neither request authorizes publishing.
  - **Smoke first in both modes:** after necessary preflight and server-kit checks, run fresh Smoke on every new exact ZIP pair. If it fails, stop the run, preserve evidence and fix it first. Unrun suites remain unrun; neither mode can pass early.
  - **Retry:** select an individual test, suite, mod, failed set or affected dependency closure. Require a relevant changed commit for behavioral retries; explicitly identify infrastructure incidents or flakiness investigations instead of retrying to green. Use only clean committed inputs, record exact revisions and providers, and use fresh isolated outputs and worlds. Diagnostics consume no PT version and confer no qualification or publication credit. Exact-pair tests require real packaged bytes. Keep same-serial resume separate, validating all inherited proofs; it is not a fresh Full.
  - **Status and concurrency:** show serial, elapsed time, active suite, last activity, result counts, estimates with unknowns, disk headroom and grouped failures with individual logs. Isolate the frozen run from ongoing development; queue conflicting workloads and continue to detect real tool/provider drift. Automatically supersede obsolete qualification when a replacement RC takes over, not on unrelated worktree edits. Drain owned processes safely, preserve results and never promote a superseded run.
  - **Retention:** preflight disk capacity and stop safely before exhaustion. Maintain a complete canonical dump for the latest passing RC: server and applicable client registries, resolved recipes and tags, loot tables, world generation, mod inventory, configuration and artifact hashes, and source commits. Verify completeness and identity before atomically replacing the baseline. Never prune the last good dump. Automatically reclaim owned disposable installs, test worlds and rebuildable intermediates after success; retain failed fixtures until resolved. Preserve logs and receipts indefinitely, signed state, referenced evidence, distributions, real worlds and active work. Never share writable files between live fixtures.
  - **Acceptance:** exercise interrupted and superseded runs, changed providers, missing proofs, partial diagnoses, Smoke failure, low space, incomplete dump promotion, cleanup boundaries and concurrent development. Prove a failed intermediate RC cannot narrow Diff or reuse a consumed version. Validate against a fresh full shadow run before enabling any narrower qualification policy.

- **Developer workspace setup — deferred — not approved for implementation.** Help contributors reproduce the pack’s source layout on a clean machine. Use `gradle/active-custom-mods.json` and verified remote URLs to clone missing active repositories into their expected `mod_source/` paths. Report mismatches without changing existing checkouts. Defer during Lineage preparation unless onboarding or workspace recovery blocks development; players do not need source checkouts.

- **The Sleeper after feeding — deferred — not approved for implementation.** Let late-arriving spectators still see the giant. Play the swallow once, then keep the Sleeper visible until everyone leaves the Deep Void or it acquires a new eligible target. Never target spectators or delay pursuit for a slow client. This would not itself recover a missed swallow. Prioritize the spectator handoff during Lineage preparation; revisit if the abrupt disappearance still spoils encounters after that fix.

- **Lichdom as a costly escape from mortality — deferred — not approved for implementation.** The preferred direction is now recurring demand for Malum spirits (see Goety powered by Malum spirits below). Set aside the extra one-time LP and XP bill. Consider instead ongoing Blood Magic LP upkeep while the lich is online, with Goety Soul Energy spent on actual effects such as healing and rescue. Revisit only if spirit costs alone leave sustained protection trivial. Check whether upkeep competes with ordinary slate production, distinguish supply outages from death, and avoid offline penalties. Keep the native ascension ritual as the baseline and assess `lichNoSERemove` separately. Revisit if ascension proves routine or exhausted liches cannot die. Verify the transformation death, funded and depleted Arca, Death’s Door, final-death payouts and respawn in a disposable world before changing balance.

- **Endgame production barriers — deferred — not approved for implementation.** Compare the [major manufacturing targets](#major-manufacturing-targets) by the components, processing capacity and supply chains each demands and what completing it enables. Once survival routes are usable, compare reactor, cooling and turbine construction with spacecraft, ME networks and magical manufacturing. Investigate disproportionate bottlenecks, not equal build times. Keep the first plant independent of spaceflight.

- **Interdependence between magical disciplines — deferred — not approved for implementation.** If Malum, Goety and Occultism players find little worth exchanging, try one exact recipe or workshop service rather than another mandatory school. Candidates include a fixed-yield Occultism crusher route for Malum raw Soulstone, an empty Hexerei Herb Jar as a vessel for a Malum Spirit Jar (retain Hallowed Gold), or a neighbour’s spirit fabric for part of the Grave Glove or Soul Hunter Robe lining. Goety cloth could also supply prepared wrappings for Occultism’s mummy familiar; retain the native ritual and binding requirements. Leave the leather-and-string Spirit Pouch alone. No global fabric tag or currency conversion. Revisit after player evidence of isolated workshops; inspect effective recipes, acquisition costs and unlocks first.
  - **Goety powered by Malum spirits — deferred — not approved for implementation.** Make sustaining a lich an industry best supplied by non-liches. Hunters and processors who need no resurrection reserve can sell more of what they collect. Aim for this advantage through surplus, not a class bonus or a ban on self-supply. Non-liches may still spend spirits on trade, Malum and other Goety uses. Compare net saleable surplus, what a newcomer’s short hunting trip buys toward one rescue, and whether established liches actually place repeat orders. Let Goety consume the five core shards, rewarding distinct types actually spent together with more energy per shard. Limit the proposed integration to generation. Any single core spirit can produce Soul Energy; variety improves yield. Leave Goety’s existing consumers and recipes unchanged. Revisit if parallel rewards make spirit choices irrelevant or trivialise upkeep. Check the first ritual before Arca access, alternative generation, existing balances and competition with trade and Malum crafting before changing the economy.
  - **Direct typed spirit consumption in Goety — deferred — not approved for implementation.** Outside the generation-only integration. If diversity bonuses still leave individual spirits feeling interchangeable, revisit a Control Spirit binding spent on an Ominous Idol revival or an Endurance thread that frays as the Soul Menderer repairs equipment.

- **Nearby respawn sound — deferred — not approved for implementation.** Help companions notice a player's return by playing the complete existing respawn sound sequence from the landing point, fading with distance over 64 blocks in the same dimension. The current sound targets the returning player; avoid playing it twice for them. No regrouping problem was reported. Revisit if groups regularly miss returns.

### Trace Sight layers

**Approved exception — in development.** Tap the bound Trace Sight key (default G) to toggle on release. Hold it to choose local visibility layers without changing whether sight is on or off, including while sight is already active. Group campaign chevrons and member tracks together. Hidden marks must not compete for crosshair identification.

### Pillager assaults that wait at the destination

**Approved exception — in development.** A proven assault continues to its fixed deployment on server time if participants leave. Preserve cadence regardless of route length and distinguish local from distant warnings without coordinates. Wait virtually for up to three Minecraft days. The first eligible player activating the deployment area becomes the kill target, including a nonparticipant. Use entity-ticking availability, not a separate trigger radius. Revalidate terrain, safe placement and local approach. Never force-load chunks, stack ambushes or announce an ambush on return.

### Encounter-based pillager intensity

**Approved exception — source implementation.** New players start at 0. An assault victory raises each participating fighter’s own intensity by one, a loss lowers it by one, bounded to 0–5. Elapsed time affects scheduling only. Scouts, failed dispatches, abandoned fights and expired ambushes do not change intensity. Shared encounters plan at the lowest participant tier with existing group-size scaling. A visitor takes over an already committed ambush at its planned strength; only the visitor’s outcome counts. Preserve existing positive outcome credit, floor negative credit at zero and do not reroll existing waves. This does not change encounter cadence or unlock new tiers.

### Following a pillager campaign after it splits

**Approved exception — in development.** Let anyone discover a campaign party’s approach chevrons and red footprints from its members’ actual movement. Apply player-footprint erosion and expiry to both; exclude unrelated patrols and outpost mobs. In Trace Sight, aiming at either mark should show a pillager face and “Pillagers” beside the crosshair. Use the existing nearby-trace notice for visible evidence with distinct wording (“Pillagers have passed this way”), not a live enemy alert. Show only completed travel: chevrons for the validated virtual approach, footsteps for observed movement. Keep trails bounded and never infer future steps or load chunks to draw them.

### Distinguishing overlapping player trails

**Approved exception — source implementation.** Following a friend through crossing trails matters for enjoyment; inspecting every footprint interrupts tracking. The approved expansion assigns contrasting colors in first-join order and persists each UUID’s RGB in world SavedData. Historical owners get a slot on first encounter. Send RGB only with existing owner entries, and remove age-based player coloring. In Trace Sight, count distinct owners of loaded footprints in enabled layers within 128 blocks of the viewer, excluding campaign marks. Keep campaign reds, existing privacy limits and subscriptions. No live player tracking. Multiplayer legibility and performance remain to be checked.

**Block-scale trail fields — approved performance fix, in development.** Replace the representation itself so repeated traversal no longer adds work to client ticks and rendering. Bound each player’s trace strength per supporting surface instead of accumulating individual shoes. Blend visible contributors’ colours by surviving strength so familiar groups leave familiar mixes and solo branches recover their own colours. Use **Path Drift 04 — Inferred centreline** to draw a narrow route through the block evidence rather than colouring the full width of every deviation. This is visual only: keep the evidence on the surfaces actually visited. Style the route as **Tide Lines 06 — Tidy**: a single continuous rim, smooth junctions without internal outlines, and a faint translucent wash that leaves the terrain visible. Preserve real forks and detours without bridging gaps or floors. In broad, uniformly travelled areas, let the paths open into one translucent field instead of drawing arbitrary routes across it. Recompute the visible centreline and blend when layers change. Aiming shows names and percentages from the same nearby evidence that shaped that section, not lifetime visits or timestamps. Keep the latest directional campaign tread per force per block and distinct approach chevrons. Validate erosion and crossings, and measure hidden ticks, visible ticks and frame costs independently of occupied area and contributor count. No existing worlds require a legacy footprint importer for this change.

Agreed defaults: widen and brighten trails from roughly half a block to 1.25 blocks, nearing saturation at 20 walking passages per contributor (sneaking ×0.25, walking ×1, sprinting ×1.5). Sheltered traces persist until disturbed. Replacing the support clears evidence; treat snow cover separately. Retire automatic annotation guidance and its XP, return discovery, ordered movement history, traffic calculations and the Foot Traffic Probe. Preserve authored annotations and committed-trace signals.

### Incursions: regional Hunting Parties and Assaults

**Approved exception — implemented in development sources; isolated Forge checks passed, not pack-qualified.** Replace the uniform pillager threat with regional forces. Hunting Parties try a quick player kill, switch on resistance to one exposed wandering trader if spotted, then break off within roughly 30 seconds of contact.

Make withdrawal unmistakable and final. Driving hunters off is a victory. No force resumes damaging attacks, retaliates, switches targets or doubles back to pursue anyone.

- Pillagers regroup while withdrawing at normal speed. While a pursuer is in range, one member at a time can repeatedly throw non-damaging Slowness II splash potions (30 seconds on a direct hit). Keep moving hit or miss. Prefer a shared cooldown and no refresh while the pursuer is already slowed.
- Ratlanteans alone get a withdrawal speed boost. Scatter immediately along separate escape paths rather than regrouping. No potions.
- Enderlings blink away several blocks at a time. Keep each landing on a walkable escape route, run normally when no safe landing exists and leave gaps in the tracks rather than inventing footsteps. No potions.

**Reported enjoyment blocker:** meeting the same enemies everywhere makes the world feel small. Let defenders learn which force threatens a place from its tracks. For both Hunting Parties and Assaults, give every 32 × 32 block Overworld cell one stable force using the highest of three equally weighted world-seeded smooth noise fields, with a roughly 1,024-block primary scale. Use the original target’s region for both encounter kinds; keep one force through route retries, border crossings, waves and visitor handoffs. Keep eligibility, intensity and frequency separate. No territorial simulation, extra attacks or reopened dimensions.

Regional rosters: Skirmishers, Pillagers and Vindicators; Ratlantean Ratbots as the ranged core, with no dedicated melee line; Watchlings and Blastlings, with Endermen as rare shock troops rather than line infantry. Keep Vindicators, Feral Ratlanteans, Endermen and Snarelings exclusive to assaults above intensity zero. Allow at most one active Snareling. Do not add incursion-specific loot suppression. The player found Feral Ratlanteans exceptionally dangerous and intimidating. Reserve them for rare assault shock troops, never routine infantry or hunting parties. Cap their numbers independently of the HP budget. Leave Pirats out: the player found their tiny, fast-moving bodies frustrating to hit and their damage punishing. Lower damage alone would not fix the aiming problem.

Keep each recruit’s native health. For the same encounter type, intensity and player count, adjust headcount so all forces bring roughly the same total HP. Spread an assault’s HP budget across its three waves. For a first balance pass, compare paper DPS across forces for each party or wave. Sum each recruit’s damage per full attack cycle divided by the cycle length in seconds, including reloads and cooldowns. Assume all hits land on an unarmoured target. Prefer adjusting the mix and headcount. Target ±10% of both budgets. The agreed campaign-only adjustments are Skirmisher strikes for 6 damage every 25 ticks and Ratbot lasers for nominally 4 damage every 24 ticks. Above intensity zero, budget a mix of basic crossbows and Tinkers’ launchers (nominally 6 damage every 40 ticks) rather than charging every shooter the basic crossbow rate. Keep HP unchanged. Leave accuracy, positioning and crowd control for playtesting.

Assaults lead with ranged units spreading fire across nearby defenders, threaten exposed assets in wave two and concentrate on the primary defender in wave three. A Hunting Party neither scouts for nor triggers an Assault. Trace Sight identifies Pillagers in red, Ratlanteans in amber and Enderlings in violet, including approach marks. The force travels with the evidence, not the viewer’s region. Physical invader prints have a notched tread distinct from solid player marks. Confirm clearance, escape, targeting, multiplayer cues, honest trail gaps and [stranded drops](audits/disabled-content.md) in the full pack on disposable worlds. Keep the existing mod IDs and saved wave plans; back up before upgrading and restore matching world and mod backups for rollback.

**Deferred — not approved for implementation.** More variety within a region can follow if repeatedly defending one settlement feels monotonous. Leave regional cosmetics, equipment redesigns and new reward pools out of this patch. No strategic simulation.

### Consumption handling and spirit catalogue follow-up

**Physiology, Drinking Water and Spicy Farmers consolidation — deferred — not approved for implementation.** Consider sharing consumption handling to reduce missed or duplicate serving effects, preserving existing mod and registry IDs. A merger would affect other mods’ event hooks, pack recipes and saved content. Revisit only if recurring integration failures cannot be fixed at the existing boundaries; restoring native Diet groups does not require consolidation.

**Deferred — not approved in this implementation pass:** catalogue goods/prices and final balancing, and any additional cross-mod reagent substitutions beyond the [ten authored selector repairs](#five-spirit-recipe-follow-up-release-hold). The [five-market catalogue research](spirit-commerce-five-market-catalogue.md) is a proposal with held rows, not approved runtime data. The independent foundation cannot be a release candidate until these decisions and qualification are resolved. Optional presentation redesign and adjacent features remain deferred.

Revisit new goods or price changes for ordinary village jobs only if a specific missing trade blocks play.

### Dynamic Trees unloaded-time growth and seasonal reconciliation

**Approved scope.** Established, supported Dynamic Trees should grow and bear fruit at approximately loaded rates over elapsed game time. Do not force-load chunks, replay every tick or bank missed harvests. Reuse existing fruit production credits and caps; compare returning trees with loaded controls and check for duplicate fruit across reloads.

**Remaining scope.** The [bounded implementation](implementation.md#returning-trees) covers interior juvenile trees, not larger or cross-border structures. Before expanding it, demonstrate that a native growth opportunity can be committed without forcing a neighbor or duplicating work after partial saves. Keep one owner per interval. Do not assign ages, invent past weather, repair damage or reconstruct crowns. If a larger structure cannot meet these constraints, leave it to loaded simulation.

**Acceptance before any world rollout:** distribution and seeded-restart checks against a loaded-run reference; real server/client chunk-return tests across spring leaf-out, autumn shedding, cherry blossom, tropical dry/wet and evergreen controls; player-pruned/burnt/obstructed leaves and player-built structures remain untouched; no duplicate growth with Unloaded Activity; saved root/clock migration, interrupted saves beyond the clean two-process restart fixture, repeated load/unload and cross-chunk missing-neighbor recovery; measured tick, lighting and save costs for many roots under budget; multiplayer sees one authoritative result. Separate a disposable-world acceptance from any existing-world migration, and keep the pack's exact-artifact Smoke/release gates. Tests may be authored as part of an approved implementation, but their execution needs the applicable explicit human approval. No test, deployment or distribution is authorized by this backlog entry.

### Create power and capability retier

**Workshop source candidate — not a distribution or playtest result.** Loaded Create source links now charge for transmitted work and trip on excessive throughput; selected processing machines pay up to 25% extra above 128 RPM. Direct attachment skips the intermediate stages. A horizontal air engine has three displacement ranges: empty-hand use steps down from 256 to 8 RPM and wraps, sneak-use reverses. Its neutral rating trades 256 × 4, 128 × 8 or 64 × 16 for the same 1,024 SU ceiling. The native 3-bar start has a 2.8-bar running cutoff; free spinning costs 10% of rated flow, stopped or overstressed costs zero. Fitted surfaces change heat transfer, not the thermal ceiling; pressure tiers use native limits. Hot water returns 200 of 400 heat per bucket at exchange, independent of distance. Chemical fuel is unchanged.

**Comparison and adoption checks.** Run `python3 scripts/test_workshop_power.py` with the pinned PowerGrid cache and `node --test src/test/js/pneumatic_workshop.test.cjs`. These are configured estimates and recipe checks, not proof of loaded routes. One neutral 128 RPM press needs 1,024 SU: two full compressors reserve 4,096 SU, versus approximately 1,424 SU via a modeled 80%-efficient generator and motor, or 6,566 SU via that generator, the FE bridge and a fully cooled Flux Compressor. Include actual excitation, wire, cooling and construction costs in live comparisons. Before adoption check simultaneous starts on shared lines, real two-player controls, chunk boundaries and restart, cold and loaded throughput, and server tick cost on a disposable copy. Existing worlds retain their server configuration; compare it with the new defaults. Stop and isolate old drives before retuning; long drives can stall. Roll back with the matched pre-change world, configuration and binaries together.

**Power economy and progression — critical enjoyment blocker (owner report during preparation; not a friends’ playtest result).** Cheap long shafts undermine fuel freight and the incentive to rebuild workshops. Pneumatic setup and stalled-air costs undermine the intended convenient alternative. At 32 RPM, 2,000 plain shafts cost only 280 SU regardless of load; the baseline air engine draws up to 80 mL/t below starting pressure versus 40 mL/t running. These are source calculations, not measured factory results. Compare local and 2,000-block delivery at equal useful load, then check the first and tenth pneumatic workstation against electrical drives. Review fitted pressure safety separately before pressurizing test installations.

**Workshop layouts and long-distance power — bounded Lineage exception approved for phased implementation, not qualified.** Let players rebuild from hand tools to shared mechanical drives, then choose individual pneumatic or electric drives. Kinetic machines always require rotation at the necessary RPM and sufficient SU. For direct drive, a motor or air engine sits immediately adjacent to the machine and supplies rotation through its shaft. Wires and tubes feed the drive, never the kinetic machine itself. Keep shafts, belts and chain conveyors local even at industrial scale. Before distribution, haul fuel or generate on site. When generation is plentiful and pressure supply is adequate, air should be the easiest way to add, move and run a workstation, even in an electrified factory. Test whether a player can tap a regulated line and get predictable rotation without tuning each drive. Keep cold starts, but avoid the current doubled draw below starting pressure or under overload. Distinguish a stopped drive from one spinning unloaded. If fixed-speed drives still require excessive gearing, compare pressure-based speed with light/medium/heavy speed–torque tradeoffs, not extra free SU. Check shared-line pressure dips and repeated restarts before adopting variants. Favor electricity for sustained efficiency and unobstructed cable routing. Compare the nominal 25% mechanical round trip before adopting a 10% target. At equal pressure and useful output, generating electricity to drive a Flux Compressor must cost more source power than driving a comparable compressor directly. The benefit is siting compressors near distant users, not better conversion. Keep the same air motors, measure source-to-tool costs including cooling and the FE bridge, and check for energy-positive loops. Make pneumatic recipes friendly and electrical recipes demanding. Gate basic shop air through part manufacture, not final assembly. Require simple Create machining of common stock (for example, pressing sheets or cutting a batch of blades), not precision assembly lines. Let players fit finished parts into compressors, tubes, rotors and air engines at a crafting bench. Keep tube and blade batches generous and the first compressor independent of existing pressure. Prefer native PNCR safety limits by tier, independent of fitted materials. Check existing installations, safety valves and the 5-bar recipes separately; show actual RPM, available SU and air draw rather than just material multipliers. Make each electric drive a real investment in copper windings, magnets and precision assembly that rewards automation. Keep electricity reachable without pneumatics. Compare the first installation and the tenth workstation separately, including upstream parts, compressor infrastructure and idle draw. Do not assume air wins on portable energy storage or give air engines oversized SU output. Reward high-voltage grids for sustained loads at 2,000+ blocks. Compare equal work, bursts and sustained throughput, including hot-fluid freight and slow gearing. Explore whether demanding high-speed work benefits from direct drive without gating ordinary recipes. Scope: mechanical transmission and demand, pneumatic manufacturing and motors, Manufacturing safety, electrical manufacturing and conversion balance, and thermal transmission versus freight. Exclude true AC/DC simulation, universal thermal decay and the broader documentation overhaul. Verify multiplayer, performance, save continuity and recovery on disposable copies before adoption. Retain prior distributions and matched backups; no release or shared-world change is authorized.

**Parallel power branches and industrial fabrication — critical enjoyment blocker (owner report during preparation); phased development approved, recipe candidate in source.** The owner reports that the current progression feels arbitrary and undermines the purpose of factory building. Let players choose steam, PneumaticCraft or basic PowerGrid from a common water/wind-powered Create workshop. Brass manufacturing need not mean running a boiler. Use bronze for strength and brass for precision. The [Build 185–186 audit and plan](audits/industrial-manufacturing.md) found that PowerGrid housings are optional for windings; retain the housing bill for ME entry but provide a non-pressure route. Make industrial capacity matter through real component volumes, freight, automation and concurrent loads. Require industrial fabrication for [advanced train and vehicle components](audits/industrial-manufacturing.md#advanced-transportation-manufacturing) across Create, Rail Beetle, Trackwork, Clockwork and diesel engines. Preserve basic mobility; exclude Eureka ships, minecarts and rails, including indirect repricing. Prefer machine assembly for generator hardware, not an arbitrary generator possession check. Reserve grid crafting for simple fittings and reorientation. Require machines for nuclear plant, spacecraft and propellant hardware, combining TCon stock, Create forming, PNCR pressure fitting and PowerGrid controls by function. Keep the engineer's design table hand craftable. Let factory scale drive the choice of water, wind and electrical distribution; do not enforce a specific power source or guarantee crank feasibility. Keep reactors operable without electricity and electricity generation optional downstream of the turbine. Preserve native fuel cycles, engine designs, yields and pre-space reactor access. Gate [Pretty Pipes](audits/industrial-manufacturing.md#pretty-pipes-early-technology-only-logistics) behind Hand Workshop and AE2 meteor materials, not precision automation, magic or an ME network. Make PNCR optional: mechanical routes first, efficient robotic assembly and plastic alternatives after the investment. The [computing proposal](audits/industrial-manufacturing.md#computing-audit-oc2r-and-ae2) uses PowerGrid electronics for OC2R with optional PNCR boards. Keep the Molecular Assembler for ordinary crafting patterns and use processing patterns for external production. [Retire new Charger, Inscriber and Matter Condenser acquisition](audits/industrial-manufacturing.md#ae2-production-machine-cutover) only alongside verified replacements. Manufacture Singularities by industrial compression instead of bulk water casting. Preserve early meteor access, ME storage and scheduling, installation of finished modules and existing saves. No gate requiring a prior Pretty Pipes network. The [scope, sequence and acceptance checks](audits/industrial-manufacturing.md#scope-and-order-of-work) separate machine-only fabrication from mandatory generator use. The owner approved phased development after reviewing the bounded plan. This does not authorize a release, a general freeze lift or changes to shared saves. The recipe candidate closes new machine acquisition after dedicated-server replacement checks. Preserve old blocks, inventories and fitted drops.

**Crushed sandstone — four inputs on hold.** Before selecting yields for smooth red sandstone and its hot, molten and mossy variants, check the [lining split plan](crushed-lining-split-plan.md) against actual recipe consumers, whole-block recovery, resource gates and reassembly loops. Keep sift outputs to loose items.

**Broader retier — deferred, not approved for implementation.** Give the common Create workshop a broader practical hand-powered range without moving autonomous precision, world-scale engineering or specialist processing into the first era. Nether materials continue to gate the Sifter and Crushing Wheels; brass-grade coproducts remain later. Replace Skyroot as a required log on the first water wheel, large water wheel and windmill bearing with locally obtainable wood, preserving the paid log/part bills and allowing Skyroot as an optional compatible wood. This proposal concerns access to existing machines only; it does not approve implementation or a new generator or machine tier.

The current Mixer, Press, Saw, Drill, Fan and Basin already have basic-material source routes; merely moving a script between era-named files would not unlock them. Keep later Brass Deployer/Crafter, pressure chemistry, PowerGrid and specialist transport roots distinct. The [source-only functional roster audit](progression.md#create-and-addon-acquisition-audit--source-only-not-a-retier) separately identifies early Schematicannon, Hose Pulley, mobile contraption combinations, stock logistics and Horse Crank performance as *impact questions*, not proven exploits or automatic retier targets. A TCon part in a construction-only recipe does not grant a performance rating; fitted work parts, air/electric conversion and kinetic transmission retain their own rules.

The broader retier remains deferred because no additional blocker has been identified. Reconsider if preparation evidence or actual players show that the hand-powered workshop cannot do useful work, that the Skyroot/Nether gates prevent meaningful progression, or that a specific cheap alternative seriously collapses intended choices. Before **any** recipe change during the freeze, make the narrow blocker/workaround case, name exact outputs and alternatives, obtain explicit approval after that case, then check loaded recipes in both Manufacturing modes, resource recovery, multiplayer operation, performance and save/restart continuity on disposable worlds. Preserve existing item/block identities and rollback by restoring the prior recipes, never by resetting the friends' world. Source inspection and backlog inclusion authorize none of those changes or test runs.

**Font resource identities — deferred — not approved for implementation.** Bumblezone already gives groups a clear reason to travel: bring back planting stock to turn foraging into renewable cultivation. Keep that identity; no storage gate proposed. Keep Skyroot as the Aether haul for water and wind power. For Nether bulk processing, consider replacing the single Nether Brick in each powered Sifter and each pair of Crushing Wheels with one cast cobalt ingot. The Brass Sifter already consumes a Sifter. Keep hand processing and Embercrown traces available; check that players can mine and cast enough cobalt for both machines without either machine or another expedition first. Retaining Skyroot for power would be an alternative to making all wheel and wind recipes local. Defer recipe changes unless preparation or play shows groups cannot identify a useful haul or routinely skip a destination. Check what one timed trip lets the group build and whether local substitutes erase that choice.

**Midgame construction costs — deferred — not approved for implementation.** Preferred one-time material uses: Nether for both Tinkers’ Anvils, automated crafting and steam; Aether for larger backpacks, mobile contraptions, wireless control and personal mobility. Keep reusable casts early and petroleum Overworld-based. These purchases alone do not give established groups a reason to return.

**Aethereum without Ars — deferred — not approved for implementation.** Consider a primitive fallback only if a deployment without Ars Nouveau is needed. The pack currently requires Ars.

**Dimensional block physics — bounded exception approved subject to independent stability qualification.** Candidate world definitions and eleven hive material profiles live only under `test-support/dimensional-physics/`, outside active config. Owner prefers matching Overworld Realistic Block Physics and chunk analysis in the Nether and Bumblezone, with individual hive material properties and the Aether exempt. Separate from the midgame gate. Before enabling, check native block coverage, ceilings, hive stability, Font arrivals, excavation and tick cost on disposable worlds and copies of existing terrain. Reconsider after safe profiles are established; reverting configuration cannot undo collapses. The one-client trial logged a physics worker exception before travel and hundreds of falling blocks in intact Nether samples. Direct teleport did not reach the Font-only Bumblezone. Neither profile qualified; see `test-support/dimensional-physics/README.md`.

### Loot: worthwhile, table-owned exploration rewards

**Critical — enjoyment blocker.** The user reported four problems during Lineage preparation, each of which undermines the incentive to explore. These are not results from the friends' playtest. Specific offending sites and causes are unconfirmed.

| Reported problem | Impact | What to change and check separately |
| --- | --- | --- |
| Full chests with nothing useful | Sorting costs more than the haul is worth. | Identify duplicate additions and low-use clutter. Compare occupied slots with what a player would take and what they could actually do with it. |
| Nearly empty chests | Searching or clearing a site can feel wasted. | Trace lost rolls and small quantities. Check the worst ordinary outcomes for each role after filters; distinguish a single valuable find from an actual dud. |
| No compelling finds | Little reason to make another trip. | Name a desirable existing find and why it matters at the expected stage. Check its chance across a visit and whether it motivates a trip even after basic equipment is secured. |
| Little connection to the location | Destinations feel interchangeable. | Give each site a recognizable purpose. Compare unlabeled hauls: could a player tell where they came from and choose where to go for a particular find? |

**Found Create and Tinkers’ Construct workshops — approved exception for the 28 existing ruins only; [source implementation](../scripts/wilderness/README.md#ruined-workshops), playtest acceptance pending.** Let explorers use a workshop before they can build it, then salvage it, bring work back or settle there. Mix both traditions wherever the trade calls for them. Allow Tinkers’ benches, parts, casts and small working Melters. No individual site may provide a complete Smeltery or Foundry, either controller, or enough materials to build one from that site alone. Count salvage across the entire ruin, including decorative blocks, fittings and stored inputs, against the smallest valid vessel. Draw tighter boundaries around Create: distinguish a hand-operated task from sustained power, automatic production and specialist processing. Review what players can take home and reconnect, not just what turns on arrival.

**Riverbank mill placement — deferred — not approved for implementation.** Let explorers find mills driven by the river itself. Try one existing workshop with a marked axle outlet, a bounded range of shaft lengths and a small set of wheel positions. Prefer straight connections; reject unsuitable banks rather than cutting a channel or faking torque. Revisit after the freeze or if playtesting shows a need for river-powered sites. Check actual Dynamic Waters torque, drivetrain continuity, bank fit and chunk boundaries before expanding.

**Horse-powered workplaces — deferred — not approved for implementation.** Two additional buildings with real Horse Cranks would show explorers how to use draft power. Aim for an attached horse at half of generated sites, or one staffed design and one empty. Prefer adapting the existing Horse Gin first if players struggle to learn or obtain early power. New buildings exceed the 28-ruin exception; reconsider with that playtest evidence or after the freeze. Verify actual worker attachment, clearance and persistence, not just a nearby horse.

**Critical — enjoyment blocker (owner report during preparation):** early progression needs to move faster for players who spend their opening hours exploring. The owner requests all 28 ruined workshops (16 Create, 12 Tinkers’ Construct). The aim is to turn a walk into useful work before players have built a base, not to require a lucky find. The time saved in the full pack is unmeasured. Treat the ruins as alternatives within the [existing surface tiers](../scripts/wilderness/README.md#density-adjustment-after-build-190), mostly medium stops with conspicuous mills and works as large landmarks, not 28 independent placement grids or miniature supply finds.

Test the Assay Cabin and Prospector’s Assay House first. Mill one full Tin Quartz chunk by hand crank, then [dry-sift both feeds](ore-sifting.md#tin-quartz) with a shared String Mesh for two flint and two tin nuggets. At the adjacent Part Builder, use a pattern and the flint or two [local pebbles](progression.md#prelude--primitive-workshop) to make a pick head. Fit the abandoned handle and binding at the Tinker Station. The three windmills retain damaged but working rotors. Finding one can grant wind power and a salvageable bearing before Skyroot; manufacturing replacements still requires normal progression. Cistern House needs water, not a new drive. Compare time to a maintainable pick and first metal work against matched walks with ordinary supplies, including what a second visitor can make after salvage. Check that quieter stretches remain, that recovery does not bypass later gates, and that new terrain generates reliably. Additional designs and mechanics remain deferred.

**Overworld follow-up — preliminary testing, not the friends’ world.** Players reportedly favour exploring. **Critical — enjoyment blocker:** (1) explorers need usable Tinkers’ tools away from the workshop; verify the expanded field-equipment assignments yield repairable tools after filters. (2) Long trips need more worthwhile loot without sacrificing pristine wilderness; measure empty-handed visits and useful take-home stacks per surface trip, not just container counts. Compare existing multi-container destinations first, preserving manufacturing gates and personal loot. Whether the problem is distance, payout or both remains open.

**Wilderness glyphs and the first spell book — approved acquisition fix, not gameplay-qualified.** The [Novice Spell Book](../kubejs/server_scripts/compat/retained/refactor__balance__127_ars_manuscript_progression.js) uses three paper between six Archwood planks. Discover individual Tier I glyphs, never books, in [shared wilderness supplies](../scripts/loot/README.md#reward-plan). The same roots also serve village and campsite stock. Target several finds per toolkit; independent form and effect rolls allow occasional pairs. No starter unlocks, Harm, Ignite, Amplify, AOE or Tier II Pierce. Break inscription uses hand-dug earth (`#kubejs:dirt_like`) instead of a bronze pick head. Check first casts, trading duplicates, environmental combat, ore drops and protected blocks with two players. Reverting recipe and reward data affects future crafts and rolls, not existing items or learned spells. No new registries, structures or saved data.

**Field magic loot — approved chest coverage, not gameplay-qualified.** Complete spell parchments and blank implements use the same [field equipment coverage](../scripts/loot/README.md#reward-plan) as Tinkers’ tools: 178 general tables plus 64 Overworld-only, with no duplicate rolls at the 22 overlapping local sites. Each eligible chest rolls once for a parchment (15%) and separately for a blank wand, mirror, bow or horn (5% total, space permitting). Weight the existing draws toward Excavation (7 tickets; all other spells 1 each) and the wand (12 tickets; all other implements 1 each). This gives a 7.5% chance of either mining spell and a 4% wand chance before space constraints. The disabled Enchanter’s Sword stays excluded. Parchments: Touch → Break (Excavation), Touch → Break → Pickup (Prospector’s Hand), Touch → Gust, Projectile → Light, Projectile → Gust, Projectile → Pull, Projectile → Launch, Self → Leap, Self → Bounce and Self → Launch. No Darkvision, Retrieval or Entanglement parchments; Pickup and Snare remain learnable. Parchments store spells, not direct casts. Only the nine shared wilderness supply tables roll glyph bonuses. Roll once for a form (5%) and once for another Tier I glyph (10%) after supplies and implements; skip wins without space.

**Inventory inscription — approved exception for the critical enjoyment blocker, in source.** Cross Mod Fixes adds a shapeless 2×2 recipe for one compatible found, traded or player-written spell parchment and one blank field implement. Consume one parchment, keep the implement’s other data and use native casting. Wands preserve Touch (especially Excavation) or use Projectile with Accelerate; bows use Projectile. Mirrors use Self; the horn accepts Self and applies the effects directly. Form-free effect recipes still use the tool’s normal delivery. Reject incompatible forms and already-programmed tools. This does not teach glyphs, change the Scribe’s Table or add a new item. The isolated server fixture uses the pack’s nonstarter Touch and Break settings. Two fake players cover separate crafting grids and duplicate glyph transfer; mining checks cover saved wand data, stone, andesite, granite, coal drops, break protection and mana. Real clients and naturally generated chests in the full pack remain to be checked. Removing the recipe stops new transfers; existing spells use Ars item data.

**Magic acquisition — Critical - enjoyment blocker (owner report during preparation).** Early magic is meant to be an alternative to Tinkers’ Construct for field tools. A mage must be able to obtain and use a working implement before the Novice Spell Book, independently of Tinkers’ primitive progression. Test the Excavation parchment (Touch → Break) with a block-targeting implement from a fresh start, without knapping, a knife or axe, a Scribe’s Table or prior glyph knowledge. Learning Break by inscription is a separate, later step; its earth catalyst does not require knapping. Compare fresh starts through harvesting three distinct cave linings, checking actual drops, time to a usable tool and sustained mana costs. Verify that a Touch → Break caster can target blocks; a melee hit trigger alone cannot replace a pick. The modeled median is 23 eligible chests for both pieces, matching the default single pickaxe roll with space available. This does not measure travel time, local profession bonuses, other Tinkers’ tools or the primitive crafting route. Check actual time to find both pieces before considering other acquisition changes. The inscription exception does not approve further mechanics or a replacement for Tinkers’ metallurgy. The retained baseline required Refractory Alloy for the book and parchment for inscription, with no starter glyphs or glyphs in exported loot tables. Changing only the book would leave a new mage without a spell. Check both paths in play: assemble a first working spell through exploration, then inscribe a chosen glyph without having to build an Ars manufacturing chain. This is not a friends’ playtest result.

**Introductory magic — approved scope, in source; pack play pending.** Includes acquisition, glyph origins and inscription, Blood Magic access and LP, and the per-life peak XP correction. Preserve advanced discipline gates. Defer work on the [major manufacturing targets](#major-manufacturing-targets), including the wider lichdom overhaul. Move all proposed Goety spirit conversion and balance work to the deferred lichdom and remote presence plan, not this patch.

**Lichdom and remote presence — separate endgame plan, deferred — not approved for implementation.** Let a player project into one of several undead bodies stationed around the world while their original body remains vulnerable. Move control, not items: a vessel uses local equipment and leaves its inventory where it stands. Explore mutually exclusive uses of the same Arca bond: concentrate it in the original body for Goety’s personal protection or distribute it across prepared vessels for remote presence. The choice should be visible in the ritual and persist after returning home, not switch freely when threatened. Revisit if the two paths feel unrelated or one makes the other redundant. A schematic drone is a separate possible use of the same [possession prototype](https://github.com/good-content-modpack/remote-control-possession-core/blob/main/REPORT.md), not a prerequisite for lichdom. The experiment demonstrated same-dimension control and return, not inventory isolation or production body handling. Revisit after the freeze or if travel demonstrably prevents friends from joining distant activities. Start with one same-dimension vessel; verify local inventory ownership, origin injury and final death, vessel loss, disconnect and restart recovery before considering multiple vessels. Keep freight and physical expeditions necessary. **Mobile bases — deferred, not approved for implementation.** A friend could carry a prepared vessel on an expedition, or a Create train could deliver several players’ vessels and local kits together. Revisit if distant groups want to join one another without bypassing freight. Start with dormant cargo and deployment at a stop, not possession in motion. Check that assembly, unload and disassembly preserve exactly one vessel, binding and inventory.

**Slate-based glyph inscription — approved early magic change, in source.** Of 106 reviewed glyphs, 105 now use a physical catalyst and one matching specimen at 27/55/160 XP. Conjure Terrain joins Conjure Water and Rewind in quarantine: the installed implementation places permanent terrain without consuming it. Use one tradeable Tier I Blank Slate as the writing surface, not an additional payment alongside parchment or duplicate proof. Keep the distinctive costs in thematic ingredients and XP. Harm takes a Heart Fragment, a bone, a Blank Slate and 27 XP at the Scribe’s Table. Check whether a new group can obtain its first heart and altar without forced deaths or a long workshop detour, then supply several inscriptions per visit. Revisit if advanced Ars infrastructure still blocks introductory inscription. Verify advanced gates separately before expanding; avoid cheapening unrelated slate uses. Prefer mundane objects for grammar and other disciplines for effects (e.g. Motion Spirit for movement). Avoid generic Ars prerequisites. Draw from the pack’s fruit trees, preparations and wildlife first. Avoid making players use Ars to procure a specimen for learning Ars. No Wilden drops or Ars fruit are required. Check indirect dependencies too. Keep Ars equipment and specialist hybrids separate.

#### Centralization plan

**Remaining scope — approved exploration reward overhaul.** Resolve external contributions and missing table references where they prevent [location-based reward authoring](../scripts/loot/README.md). Keep substantial destinations distinctive without changing unrelated drops, progression gates or existing inventories. The four reported problems remain open until actual expeditions show improvement.

#### Centralization acceptance

- **Coverage and parity.** Report managed, baseline-only, excluded and unresolved consumers separately. A table count alone does not prove full control. Compare [loaded loot definitions](../scripts/loot/README.md), modifier order and actual opens against the same pinned baseline in disposable worlds. Include generated sites, carts and barrels. Preserve items, counts, odds, conditions, NBT, map functions, intentional empties and all existing progression restrictions.
- **Protect multiplayer and saves.** Check two real players' independent Lootr inventories, removal, reopen and restart, not whether random results differ. Verify no progression leaks, added rolls on helpers, changes to intentional failures or material opening-time regression. Existing rolled, prefilled and cached inventories stay untouched; unopened containers and new personal rolls can use the new definitions. Keep IDs stable, back up before deployment and revert the pack to stop future changes. A pack revert cannot undo rolls already made; retain the matching save backup for recovery. No world reset.

**Overhaul acceptance:** compare complete expeditions and actual hauls against the Build 131 baseline for all four reported problems, including low-end results and repeat visits. Substantial sites need a reason to explore; not every individual container has to pay. Progression exceptions remain out of scope.

#### Separate proposal: magical loot

**Mods — deferred — not approved for implementation.** Mods are magical loot that players bind into their bodies, either as additions or as replacements for body parts. Smallest useful scope: two place-specific finds with different abilities that compete for the same bodily site, rather than another tier of stat bonuses. Preferred death rule: bound mods die with the host and are destroyed, not dropped. Unbound mods follow ordinary item retention. Respawn restores the ordinary body, not a prepared slot. For an arm replacement, removal is easy; fitting the mod while one-handed is hard. A restored arm can feel unwelcome because the player has to manage that one-handed interval again. Make the loss clear before binding. Defer this new system during Lineage preparation; revisit if players report that expedition loot stops offering interesting choices once equipped.

### Fixed-location forage extensions

**First-party fruit-tree integration — approved bounded freeze exception (enjoyment blocker), not yet qualified.** Own the thirteen core DT families, branch models and shape pools for recognizable bark through the whole crown and distinct silhouettes. Preserve existing harvest, seasons and propagation rules. Reuse the existing thirteen bark textures and Fruits Delight foliage and products. Keep trees rare and non-propagable. In each eligible habitat, including Midgard replacement stands, the custom tree must replace its counterpart, never generate alongside a static Fruits Delight tree or a second DT selection for the same species. Keep berry fields and unrelated forage separate. **Species-specific harvested wood — approved bounded extension, not yet qualified.** Preserve each tree’s identity through native felling, stripping and crafting: matching logs, stripped logs, wood, stripped wood and planks for all thirteen with species-specific textures, recipes and shared wood tags. No vanilla wood substitutions. Exclude decorative sets and new fruit. Replace the client trunk scan, retain species IDs and verify root storage before any world upgrade. First prove a pear beside ordinary birch, then all thirteen in disposable terrain, including fruitless/winter appearance, multiplayer harvest and replenishment across reload/restart without duplicate worldgen or lost production credits. Retain the prior pack and pre-upgrade save together for rollback.

**Optional tree coverage.** Verify native harvesting, growth and propagation restrictions for saguaro and ancient trees, and for coconut only where its provider is present. Distinguish food placement from germination and protected saguaro origins from unrelated mega cacti. See the [qualification record](../../mod_source/dynamic-trees-and-fruits-delight-wild-fruit-trees-and-berry-bushes/docs/playtest-qualification.md).

### Lineage endgame: entropy caching and Condemnation

**State:** Durable endgame concept. The old documentation identified no complete entropy economy, Condemnation system, authored curse roster or curse-specific assets. World succession and the Condenser were foundations, not this finished loop.

Players can opt into serious late-game threats capable of ending their world in exchange for powerful rewards. These should pose meaningful risks to survival, settlements and infrastructure, rather than merely increasing enemy stats. Taking on greater danger should offer greater rewards, with the stakes clear before players commit.

#### Worlds as production environments

**Entropy caching** is a persistent economy belonging to a lineage above individual worlds. Its structural inspiration is an idler economy, but its in-world substance is entropy, not antimatter. A world can become an expendable production environment.

**Condemnation** lets players irreversibly curse the current world to increase danger and lineage value. This wagers a world, rather than choosing a difficulty preset. Extreme escalation can make the world unsustainable and force succession.

The original shorthand was survival yield `Y = ∫ S(t) dt`: a curse is active and the world is still functioning, so meaningful survived time earns value. The accompanying intent was **convex reward versus severity**, so brief extreme risk can outvalue long safe farming; the actual severity-to-yield function remains unchosen. Fighting, retreat, repairs, evacuation and redundant infrastructure can all make survival meaningful. Banking on voluntary versus forced succession remains open.

#### Curses have agendas, not just stat multipliers

The model is **agenda → objectives → available actions → victory condition**.

A curse can be an apocalypse-scale actor, process or altered world rule. Strategic choices may involve territory, settlements, routes, energy, production, resources, defenses, other factions, entropy infrastructure and asset survival.

Ordinary pre-endgame combat remains readable and deliberately imperfect. Condemned actors can instead optimize for their own purposes: avoid losing fights, preserve assets, blockade, attack logistics, exploit absence, abandon obsolete objectives, cooperate temporarily or pursue world nonviability. Their unfairness comes from strategic agency, not arbitrary cheating or unreadable unavoidable damage.

Multiple curses coexist. They need not prioritize the player or regard each other as allies. Threats can destroy, feed on, flee from or temporarily cooperate against one another. Directional invasion remains important: geographic origin, travel, routes and perceptible approach—not enemies materializing next to the player because a menu changed.

#### Persistence as narrative

The player's lineage need not be the only one using caches or analogous cross-world mechanisms. Other actors have independent progress, interests, failures and incomplete knowledge.

A useful encounter is mutual recognition: the player enters an installation for another reason, recognizes an unexpected cache, and its owner reacts because that recognition reveals the player's capabilities. Both learn something surprising. A functioning cache conveys more than a book explaining one.

Repeated names, equipment, behavior, recovered technology and consequences can carry story across generations. Defeat advances knowledge without guaranteeing victory. Destroying a world need not erase its narrative significance. Explanations can remain uncertain between convergence, inheritance, common origin, independent discovery and cross-world contact; other actors use their own concepts rather than quoting player-facing rates and tiers.

#### The intended complete loop

Discover/build the Condenser → establish lineage caching → choose irreversible Condemnation → survive interacting world-scale threats → evacuate or lose the world → settle value and discoveries → enter a successor with meaningful new capabilities and consequences → encounter further mechanically grounded narrative.

A reset button, growing number, single boss or textual ending does not complete that loop. Existing schematic knowledge, discoveries and generation-funded perks give continuity but do not already constitute entropy-funded rewards.

#### Open design choices

| Question | Preserved direction or uncertainty |
| --- | --- |
| Shared-world consent | Who may condemn a world? Distinguish shared danger from personal lineage entitlement; account for griefing, late joiners and offline players. |
| Entry gate | Early successor access and dangerous entropy production need not unlock together. The meteor-material Condenser recipe did not establish late-game mastery. |
| Meaningful survival | Decide clocks, pauses, offline time, infrastructure requirements and anti-idle behavior; safe wall-clock waiting is not automatically production. |
| Severity | Choose a bounded convex curve and composition rule reflecting actual enacted danger. No numeric balance or roster was settled. |
| Cache ownership | Physical object versus abstract balance; capacity, destruction, theft, evacuation, spending and respec remain open. |
| Banking | Voluntary evacuation, intended forced world loss and failed succession are different outcomes. No double banking or spending through retries. |
| Rewards | Meaningful successor capabilities and consequences, not only larger rates; keep the existing generation-funded perk graph distinct unless deliberately redesigned. |
| Terminal conditions | Define each curse's victory and world nonviability, with warnings and possible recovery; a crash is not an intended apocalypse. |
| Platforms | Integrated single-player succession was disabled in the recorded foundation. Merely removing that guard is not a complete single-player design. |
| Breadth | Choose the first curse and launch roster; a second distinct curse is important to establish actual interaction, not only independent parallel waves. |

A useful development shape in the old design was one complete curse/caching/succession loop, then a second strategically different curse, then broader content and lineage rewards. The gameplay questions behind that sequence remain relevant: competing objectives, resource/territory contention, destruction of another actor's objective, retreat, cache loss, player absence and consequences that survive reloads and later generations. Permanent remote chunk loading was not intended as the hidden price of strategic simulation.

### Station shifts for small crews

**Stuck — deferred — not approved for implementation.** Try a 1–4 hour shift in a sealed workplace with finite supplies. What happens when the crew can improvise with everything in the building but nobody can go out for more?

Start with overlapping jobs and one recoverable power outage. Which rooms can the crew dismantle to keep the others running? Revisit after Lineage stabilization, when multiplayer testing shows how one player’s improvised fix can give another an interesting problem to solve. Keep shifts separate from Lineage saves and require short-handed completion and recovery after disconnects or restarts without outside help.

### Contextual Threads still wanted

**State:** Future teaching cards, not proposals for new movement or drinking mechanics. They were not intended to fill the four previously vacated active slots.

- **Water bottle:** preparation and carrying advice that complements the existing safe-water lesson.
- **Grappling hook:** acquiring/using the pack's hook and its traversal role.
- **Climbing:** explanation at a personal point of need.

Exact triggers, copy and scenes remain unchosen. These cards should explain an actual opportunity, not imply a future mechanic already exists.

### Abyssal City: hydraulic reclamation and finite ecology

**State:** The [Underwater City prototype](../../mod_source/underwater-city-dimension/) does not establish a playable hydraulic or ecological loop.

An explorable layered underwater city would combine dangerous mystery fluid, sealing and pumping, player reclamation, finite local Gatherer/Warden ecology and persistent travel between cities.

The prototype had planning/generation, structural fixtures and experimental traversal tooling. Generation readiness, hydraulics, actors and a complete playable loop remained unfinished.

The desired navigability model is compositional: meaningful pieces and connections, assembled-world routes without accidental obstructions, and representative journeys. Completion means reclaiming and inhabiting/traversing a working city under its hydraulic and ecological pressures—not merely generating attractive pieces or steering through an exhaustive tour.

Open choices include how reclamation changes access and danger, finite actor/resource behavior, multiplayer persistence, and whether/how the standalone experience eventually joins the main pack.

## Machine/material candidate index

**Design inventory, 2026-10-28; not an implementation or survival-acquisition report.** This is a *family-level* index of machines, powered apparatus, processing multiblocks, vehicles and infrastructure in the pack that could inherit Tinkers' material-bearing parts or have an existing tier/upgrade replaced. Variants of the same mechanism are grouped; decorative blocks, ordinary storage furniture, weapons, armour, and non-machine creatures are not individually enumerated. The scope includes the 244 `mods/*.pw.toml` pack inputs, the 50 local custom-mod JARs visible during the inspection, their cached upstream JAR language/registry names, pack scripts/configs and selected local sources. A named upstream block is **not** proof that it is obtainable, active in a previously accepted ZIP, or appropriate for replacement. A runtime recipe/registry and owning-mod behavior audit is still required before implementing any entry. This document does not activate sibling-source-only mods.

Read with [Fitted parts](progression.md#fitted-parts-what-the-workshop-is-made-from), [Progression](progression.md#progression), [Balance policy](progression.md#balance-policy-register), [Content ownership](world-and-player.md#content-ownership) and [Crafting policy](progression.md#crafting-graph-policy). The proposed material vocabulary is **Tinkers' existing stat roles and traits**, applied only to relevant part types; do not equate mining tier with a general machine level or invent physical properties that those stats do not represent.

**Disposition key:** **R** = existing explicit tier/upgrade or graded part is a serious replacement candidate; **E** = no verified material tier, but a promising material-sensitive machine; **H** = hybrid: preserve the distinct capability/interface while considering material-sensitive performance; **L** = low-priority/awkward; **X** = excluded by current pack policy or incompatible with this design. R and E are *proposals*, not claims that an API for dynamic machines already exists. For R, replacing the native system is conditional on preserving valid saves, inputs, recipes, UI and player choices. A material-aware ingredient alone is not machine inheritance.

### Shared workshop: Create and Tinkers

| Machine family (variant names grouped) | Existing surface / suggested part decision | Disposition |
| --- | --- | --- |
| Create millstone, crushing wheels | The pack has deliberate milling/crushing recovery steps; rotating abrasive/working part could affect rate or wear, **not** silently change geological yield. | E/H |
| Create Sifter / Brass Sifter and string/andesite/zinc/brass meshes | Existing meshes and wet/dry recipes change assay and coproduct eligibility; material-bearing screen could trade fineness, life and throughput while keeping assay rules legible. | R/H |
| Create mechanical drill, saw, roller | Cutter/head or roller material could affect allowable workpiece, removal rate and service life; preserve kinetic stress and recipes. | E |
| Create mechanical press, mixer and basin | Working die/whisk/liner could affect cycle rate or resistance to process inputs. Ordinary basin is already an open-processing authority; not every recipe requires a special vessel. | E/H |
| Create deployer, mechanical crafter, mechanical arm | Actuator/gripper or placement component might affect rate, precision or durability; avoid blanket material penalties on ordinary automation. | L/E |
| Create encased fan, spout, item drain | Impeller/nozzle/liner may matter for airflow or chemical/food compatibility; do not introduce arbitrary quality loss in basic recipes. | E |
| Create pump, smart/encased/glass/fluid pipes, valve, fluid tank, hose pulley | Impeller, seal or lining could trade pressure/throughput/compatibility. Basic fluid handling must remain usable before specialist chemistry. | E/H |
| Create hand crank, water wheels, windmill bearing, steam engine, blaze burner | Shafts/bearings/boiler fittings could change safe load, useful stress or fuel/wear, but protect early usable hand and renewable power. | E/H |
| Create shafts/cogwheels/encased variants, gearboxes, chain drives, speed controllers | Existing kinetic network has its own stress/RPM rules; optional part-dependent stress or wear must not force per-block NBT across every shaft by default. | L/E |
| Create belts, funnels, tunnels, chutes, smart chute, chain conveyor, item vault, portable interfaces | Logistics throughput, filters and transport are distinct capabilities; material variations belong on selected transport components rather than replacing every casing. | L/E |
| Create harvesters, ploughs and other contraption work heads | Replaceable working surface could influence harvest/work rate or wear without making cultivated output intrinsically inferior. | E |
| Create train bogeys, train controls, cart assembly, pulleys and bearings | Wheels, drawgear and bearings suggest load/speed/handling choices; modifying native train physics or data is much larger than changing recipe ingredients. | E/H |
| Create Schematicannon and redstone request/stock logistics | Precision or actuator materials could influence construction rate, but schematic correctness and request routing are functional systems, not grades of metal. | L/H |
| TCon Part Builder, Tinker Station/Anvils | These **create/assemble** material-bearing components; they are the manufacturing baseline, not themselves a candidate for recursive material-stat tiers. | H |
| TCon Melter/Heater, Smeltery, Foundry, Alloyer | Distinct heat, capacity and alloy apparatus already exist. Vessel/lining could eventually affect supported processes; preserve actual native multiblock structure and tiers. | E/H |
| TCon Seared/Scorched Casting Tables and Basins, faucets/channels/drains/ducts | Cast shape + valid molten material yields a material-bearing part. Table is the ordinary part-pouring surface, basin generally larger outputs. Could make wear/throughput sensitive, but **first make polymer-part casting work**. | H |
| TCon fuel/ingot tanks and Casting Tank | Refractory lining/capacity is possible, but avoid duplicating basic Create fluid-storage roles. | L/E |

### Pressure, petroleum, acids and process heat

| Machine family | Existing surface / suggested part decision | Disposition |
| --- | --- | --- |
| PneumaticCraft manual/air/liquid/advanced/flux/thermal/solar/electrostatic compressors | Explicit basic/advanced pressure limits and speed/heat trade-offs; vessel, piston, seal, impeller could determine safe pressure/rate versus consumption. Keep different *energy sources* distinct. Electric compressor needs separate compatibility check. | R/H |
| PneumaticCraft pressure tube, advanced/reinforced tube, tube junction and modules | Existing tube family has named material/pressure grades; manufactured pipe/seal could govern operating envelope without deleting functional regulator, sensor or valve modules. | R/H |
| PneumaticCraft Pressure Chamber walls/valves/interface | Pressure rating, seals and usable volume could derive from parts; maintain multiblock, pressure and recipe constraints. | E/H |
| PneumaticCraft Fluid Mixer and Thermopneumatic Processing Plant | Native pressure and heat behavior remains; the former ChemLib-gas Airtight Upgrade is absent. Any future polymer-seal candidate would require a new, separately approved and bounded justification. | R/H |
| Create Basin (former Better Airtight Machines upgrade) | The upgrade is absent; native open Basin mixing remains. Any future contained-reaction proposal is deferred — not approved for implementation. | R/H |
| PneumaticCraft refinery controller/output, oil processing | Canonical petroleum splitting is owned here; material vessel or lining might affect compatibility/throughput. Do not restore the removed Create Diesel crude-distillation bypass. | E/H |
| PneumaticCraft Assembly Controller, Drill, Laser, IO and Platform | Drill bit/lens could affect precision/rate within a working assembly system; retain controller and distinct assembly methods. | E/H |
| PneumaticCraft Etching Tank and UV Light Box | Acid-resistant liner or optical working part; preserve the native PCB process and PneumaticCraft's native etching acid. | E/H |
| PneumaticCraft Vacuum Pump/Trap, Vortex Tube, heat pipe/sink | Impeller/seal, heating or cooling envelope. Do not conflate vacuum, refrigeration and hot-reaction capabilities. | E |
| PneumaticCraft liquid/omnidirectional hoppers, small→huge fluid tanks, gas lift | Explicit container capacity grades and transport functions; parts could influence safe contents/throughput, but do not strand stored fluids on upgrade/migration. | R/H |
| PneumaticCraft Air Cannon, Sentry Turret, pressurized spawner/extractor, drone interface | Mechanical range, rate or containment may suit some parts. Entity/spawner/security functions are not a material stat. | L/H |
| PneumaticCraft Charging Station, programmable controller, sensor and logistics frames | Interface/electronics functions should stay functional; selective material effects only on genuinely mechanical subassemblies. | L/H |
| Compressed Creativity Rotational Compressor, Air Blower/Industrial Air Blower, Heater, Compressed Air Engine, bracketed tubes | Explicit industrial blower variant and pressure↔kinetic integration; rotors, seals and turbine parts could change rate/stress/heat loss. Confirm upstream limits first. | R/E |
| Create Diesel Generators Bulk Fermenter, burner, diesel engines (normal/huge/modular) | Retained fuels/engines may offer material/thermal or modular-part decisions; **extraction, scanning, pumping and crude-oil distillation are closed** by pack policy. Do not count those closed machines as candidates. | E/H |
| Heat Sync Heat Pipe, Coolant Exchanger, Thermal Firebox, Boiler Heater | Local source shows fixed/config-derived heat bounds and transfer logic; liner/pipe material could affect safe heat and transfer. Keep existing boiler heat-level contract. | E |
| Heat Sync Impossible Matter Transducer | Conversion/containment apparatus; a material-dependent housing could alter safe operation, but matter accounting and AE2 root are separate. | L/E |
| Complicated Bees Centrifuge and Autolyzer | Separation and analysis have plausible rotor/precision components. Avoid converting bee genetics into a mechanical mining-tier check. | E |
| Complicated Bees Gyrofuge base, basic/normal/advanced processing, speed, efficiency and extraction units; energy cell/hatches | **Especially clear explicit graded-unit system.** Material-bearing rotor, housing or extraction unit could replace some basic/advanced performance ladders; keep processing/speed/efficiency/extraction as separately configurable functions. | R/H |
| Complicated Bees Mellarium frame housings (basic/normal/large), temperature/hydro/rain/sky/temporal/mutator/energy/output units | Frame size and environmental controls are distinguishable; materials may alter capacity/insulation, not replace bee habitat needs or mutations. | R/H |
| Complicated Bees furnace/honey generators | Registered upstream but pack policy closes bee stationary electrical generation in favor of PowerGrid: **not current candidate inputs**. | X |

### Electricity, electronics and computation

| Machine family | Existing surface / suggested part decision | Disposition |
| --- | --- | --- |
| PowerGrid Generator Housing (horizontal/vertical), rotor, commutator, clutch, winding | Canonical stationary electric generation; already visually/component-assembled. Material-bearing rotor or winding could affect safe speed/output/wear while preserving electrical-network rules. | E/H |
| PowerGrid electric/constant-speed motor, servo, electric fan | Rotor/bearing could trade torque, speed, energy draw and precision; do not turn circuit functions into toughness. | E |
| PowerGrid battery, portable battery, capacitor, transformer small/medium/core, variac | Explicit size variants and electrical properties. Material container/insulation might affect safe capacity/handling; TCon tool stats alone do not encode electrical conductivity. | R/H |
| PowerGrid heating coil, Basin Heater, resistor/rheostat, electromagnet | Heat tolerance, response or service life on a fitting; preserve electricity/heat behavior and safety. | E |
| PowerGrid Plotter, Circuit Design Table, punch-card reader/CRT | Precision might matter at one manufacturing stage, but most value is information/control: not a default material-tier target. | L/H |
| MoreRed Soldering Table, wires and logic gates | Shared electronics construction, but gate truth tables should not vary by TCon material. | L |
| Quark Crafter | The pack places it downstream of Create's Mechanical Crafter; a mechanical contact/actuator could inherit material without bypassing that capability gate. | E/H |
| AE2 Inscriber, Charger, Growth Accelerator, Molecular Assembler | Late-game production apparatus; possible working part or efficiency upgrade, but maintain AE2 energy/channel and crafting semantics. | E/H |
| AE2 Crafting Co-Processing Unit, 1k/4k/16k/64k/256k Crafting Storage, storage cells, ME IO Port/Drive | Explicit compute/storage-size tiers; material-bearing housing is possible, but the kilobyte/coprocessor capacity ladder is informational, not a tool-material strength ladder. | R/H (low priority) |
| AE2 Energy Acceptor, Controller, interfaces, pattern providers and cable infrastructure | Late joint-project capability with a deliberately conjunctive pack root; materials may be ingredients, not a substitute for network/logic rules. Native AE generation is closed. | L/H |
| OC2R Computer, Charger, Disk Drive, Flasher, network/bus devices and robot/computer components | Device throughput or housing might vary, but software and data functionality should stay portable; potential cross-industry electronics consumers. | L/E |

### Logistics, storage, mobile work and vehicles

| Machine family | Existing surface / suggested part decision | Disposition |
| --- | --- | --- |
| Pretty Pipes pipe/pressurizer and low/medium/high speed and extraction modules | Explicit module grades and meteor Certus gates; material transport insert could set speed or rate while retaining module families. | R/H |
| Pretty Pipes low/medium/high crafting, filtering, priority, retrieval modules, terminals | Filters, crafting and routing choices are *functions*, not better alloys. Material may affect capacity within a function; preserve request logistics and current meteor Certus roots. | R/H |
| Sophisticated Storage barrels/chests/shulkers, copper/iron/gold/diamond/netherite grades and Limited Barrel I–IV | Explicit storage capacity/slot-size ladder; material-bearing frames could alter capacity if migration, NBT and portable-storage compatibility are solved. Not a first chemical-machine pilot. | R/H |
| Sophisticated Storage controller, Storage I/O/link and portable backpack tiers/upgrade modules | Functional upgrades and inventory safety dominate. Material effects only where a concrete mechanical role exists; do not break existing stocked containers. | L/H |
| Little Logistics Fluid Hopper/Rapid Hopper, Vehicle Charger and docks | Hopper throughput is a good candidate; the Rapid Hopper's current meteor Certus root is a meaningful logistics boundary. Docks/charger are mostly infrastructure. | R/H |
| Little Logistics tugs, barges, locomotives and train cars | Hull/propulsion/load materials could matter; assess vessel physics, cargo persistence and existing coupling before inheriting properties. | E |
| Rail Beetle engine cradle and fuel/steam/flux/air/magic drives | Distinct source-of-power capabilities share a cradle; a material drive part might change service limits **within** an engine, not make different energy domains interchangeable. | H |
| Rail Beetle I/II governor, recuperator, brake, adhesion, torque, drawgear, survey, dispatch and trestle modules | Source profile has fixed tiers and measurable caps. **Top explicit replacement candidate:** material-bearing working parts for governor/brakes/torque/drawgear, preserving six bays, one-per-family rules and baseline utility. Survey/remote/trestle require separate functional decisions. | R/H |
| Eureka ship engine, ballast, floaters and helm | Hull/propulsion parts could affect loads/handling. Direct native ship behaviour and physics integration must be verified. | E/H |
| Trackwork small/medium/large suspension/sprocket tracks, wheels, suspension controller | Explicit size families; material-bearing wheel/tire/spring could affect grip/ride/load, while physical size stays a geometrical choice. | R/H |
| Clockwork propeller/bearings, reaction wheel/gyro, wing/flap controller | Structure and aerodynamics matter; component material may alter strength or control response without overriding physics. Broader VS motion ambition remains separate. | E/H |
| Clockwork gas pump/valve/tank/heater, gas engine/thruster/compressor, combustion/steam devices | Fluid/heat/propulsion components could express pressure/heat/load. Confirm which are obtainable and whether the ongoing VS prototype changes their role. | E/H |
| Create Horse Power animal crank | Named pack input but not yet established in an accepted runtime; material drive/shaft could affect load without making animal welfare or output a mere material tier. | E (?) |
| Rats Rat Quarry, rat worktable, tube/logistics/energy transfer upgrades | Rat upgrades add jobs or transfer grades; material might govern a quarry bit or conduit rate, **not** rat skills. Verify current obtainable upgrades. | R/H |

### Food, biology, atmosphere, magic and specialist machines

| Machine family | Existing surface / suggested part decision | Disposition |
| --- | --- | --- |
| Kaleidoscope Cookery chopping board, stir-fry pot, stockpot, steamer, millstone, teapot, drying tray and spit | Newly added Packwiz input only; cookbook/quality/workflows are not yet accepted runtime behavior. Culinary handling and human work should not become a generic machine-quality ladder. A millstone could share a modest material part; audit cooking consolidation first. | L/H (?) |
| Farmer's Delight cutting board, cooking pot, skillet/stove; Ube's baking mat; Fruits Delight fruit/jelly cauldrons | Distinct or redundant cooking surfaces under planned consolidation. Resolve canonical recipes and human/industrial route first; material pots do not solve equivalent-output bypasses. | L/H |
| Brewin' and Chewin' keg/aging cheese; Farmer's Respite kettle; Hexerei drying racks; Rats curdling/chef setups | Fermentation, brewing, drying and delegated work. Containers could be material-bearing, but passive time and recipe identity are more important than quality tiers. | L/H |
| Farmer's Delight & Dynamic Trees: Spices, Sauces & Seasoning spice kettle, vanilla furnaces/smokers, Create cooking fan | Existing culinary processing; potential heat vessel decision only after the food audit. | L/H |
| Complicated Bees apiary, frame upgrades, Mellarium/bee sorter | Bee frames and environmental units already encode specialist choices; preserve genetics and habitats. Frames could gain materials when that has a clear meaning. | H |
| Blood Magic Altar and reinforced rune families; alchemy table/reaction chamber, Hellfire Forge | **Explicit rune modifiers**, but they are magical multiblock progression, not generic metal-grade upgrades. Only sensible material roles on containment/physical tooling; keep LP/rune mechanics. | L/H |
| Ars Imbuement Chamber, Enchanting Apparatus, potion melder, spell turrets and Source relays | Source/ritual/spell functions remain Ars; selected physical apparatus could consume parts without material-inheriting magical potency. | L/H |
| Hexerei Mixing Cauldron, Occultism bowls/ritual/mineshaft and Malum spirit apparatus | Independent specialist paths; do not force Create/TCon metallurgy across their progression. Occultism remote storage/mining and stabilizer ladder are closed by pack policy. | L/H (closed routes X) |
| Retired Creating Space chemical apparatus | Historical gas/cold production ideas can be adapted only through retained machinery and chemistry owners; this row is not an active recipe or machine inventory. | E/H |
| Future spacecraft parts | Materials and propulsion for proposed physical spacecraft are separate from the authored Creating Space expedition route. | H |
| Vanilla furnace/blast furnace/smoker, crafting grid and hopper/dispenser | Furnace process and hand/basic automation are accessible baselines. A refractory lining or hopper rate is conceivable, but don't material-gate staples or treat ordinary crafting as a machine tier. | L/H |
| Quark deepslate/blackstone furnaces, copper/encased pipes; Supplementaries bellows/faucets/pulleys/cannon | Functional or material-looking variants with limited early utility; manufacturing parts could influence rate/handling where real, but verify survival acquisition and avoid duplicating Create's fluid/kinetic roles. | L/E |
| Alex's Caves magnetic quarry, nuclear furnace and confection oven; Fallout Wasteland mixer/oven | Registered specialist machinery; candidate only if acquisition, safety, power and pack policy support actual use. Cave/story machines are not automatically factory infrastructure. | L/E (?) |
| Advanced Chimneys stone/metal pumps, Cold Sweat boiler/hearth/icebox, Thirst Was Taken: Water Collection & Purification rain collector | Environmental/survival apparatus; explicit stone/metal variants and rain collection may support material choices, but do not make potable water or survival heat depend on late polymers. | R/L |
| The Bumblezone: Seed Nurseries Living Pollen Nursery; Dimension Font Pourer/obelisks | Ecological propagation and expedition charge are special-purpose systems; an ancillary fitting may be crafted from parts, but don't replace growth, travel or obelisk charge with metallurgy. | L/H |
| Spirit-priced vanilla villagers | Vanilla job sites are unchanged; Malum: Spirit Shard Trading owns spirit-priced stock for all 13 employed vanilla professions, not industrial performance. The former Player Stall is preserved outside the pack and cannot establish active player trade demand. | L |
| Weather2 wind turbine/weather machine, custom magic chunk anchor and World Condenser | Weather control/energy or world lifecycle are policy-sensitive; wind/bee stationary electrical generation closed, Condenser is a lineage interface, not a mundane material-tier machine. | X/L |

### Cross-checks, priority and hard limits

1. **Best true tier-replacements:** Rail Beetle performance modules; Complicated Bees Gyrofuge graded processing/speed/efficiency/extraction units; PneumaticCraft compressors/tubes; Create Sifter meshes; Pretty Pipes speed/extraction. These *currently have* graded mechanisms; material integration must still preserve their functional axes.
2. **Best chemistry-to-part demonstrations:** an airtight seal/liner installed in the existing Basin/Fluid Mixer/Thermopneumatic Plant; a TCon-cast part used in Rail Beetle brakes/drawgear; a PowerGrid rotor/winding; a Heat Sync heat pipe or exchanger. These bridge actual chemistry to saved machine behavior rather than changing a recipe ingredient alone.
3. **Do not turn capability into a material number:** machine blocks are batched **root proofs**, not quality grades; pressure, electric supply, heat, topology, room size, program logic, surveying, bees' environment and magical rituals are distinct constraints. Early Create/TCon remains common workshop competence; keep independently deep practices accessible.
4. **Do not reactivate closed systems:** Create Diesel crude extraction/distillation, alternate stationary FE generators, native AE generation, Occultism remote/infinite storage/mining, capped flight upgrades, potion brewing and unlimited matter routes have explicit policy cuts. Their registration/localization in an upstream JAR is not an invitation to wire them back in.
5. **Pre-implementation evidence per row:** check exact registry ID and obtainable acquisition routes (recipes, loot, world finds, trades), owner/source/config, actual current tier behavior, safe part roles and stat base-versus-modifier mapping, save/placement/multiblock persistence, drop/recovery, existing upgrade coexistence/migration, EMI explanation and runtime effect. Map a polymer's qualitative fit to **existing TCon material stats or traits**; if heat/chemical resistance is desired, author and explain that additional role explicitly rather than pretending it is `mining_tier`.

Inspection sources: `mods/*.pw.toml`; cached upstream JARs under `/home/dev/.cache/bc/packwiz-downloads/mods/` (localized block/item names only); the [progression and balance policy](progression.md), [content ownership](world-and-player.md#content-ownership) and [aspirational features](#aspirational-features); `kubejs/server_scripts/progression/{20_powered_works,30_precision_factory,40_thermal_pressure,45_acid_chemistry,50_electrical_control,60_aerospace,81_pneumaticcraft_progression}.js`; `kubejs/server_scripts/transport/10_optional_engineering_roots.js`; `config/pneumaticcraft-common.toml`; local `rail-beetle-automatic-track-layer/.../upgrade/BeetleProfile.java`, `create-heat-pipes-and-coolant-loops/.../HeatPipeBlockEntity.kt`, and `ore-deposits-and-surface-samples/.../recipes/compat/createsifter/`. Exact snapshot provenance belongs to these files and the current checkout; this index is not an acceptance artifact.
