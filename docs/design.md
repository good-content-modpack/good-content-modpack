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

Five active technology eras and a primitive prelude provide a broad spine, but each capability follows its own material and manufacturing requirements. Opening one category does not impose every other category's gate. The older sixth aerospace era is deferred. The table groups current capabilities by intended power era, rather than imposing new recipe unlocks; consult the [source acquisition audit](progression.md#create-and-addon-acquisition-audit--source-only-not-a-retier) for actual ingredients and the [deferred retier](#create-power-and-capability-retier) for the unapproved direction. Neither the table nor the proposal changes today's recipes.

| Stage | Intended capability and character |
| --- | --- |
| Primitive workshop | Handworked wood, rock, flint, bone, hides, fibers and rope; hearth materials; simple copper/iron fittings; local carrying, storage and transport |
| 1. Hand workshop and Tinkers' Construct | Hand separation of geological chunks, underground-rock refractory materials, modular tools, Seared metallurgy, and basic hand-driven Create processing including iron Press/Mixer routes |
| 2. Powered workshop | Hand-cranked milling, Skyroot-gated water/wind generation, Nether-gated powered Sifter entry, and scalable Certus-rooted physical logistics |
| 3. Steam and precision | Brass composition, precision mechanisms, steam, rail systems and high-throughput separation |
| 4. Compressed air and Heat Sync | Pressure, sealed chemistry, process heat, maximum geological recovery and petroleum capabilities; conversion to Create rotation |
| 5. Electrical power and More Red | Electrical generation, conductive casings, wiring, motors, sensors and circuits; conversion to Create rotation |
| Deferred aerospace proposal | Rocket structures, thermal materials, guidance, propellants, life support and space processing are not an active survival progression route |

The primitive workshop should be useful before dimensional expeditions: shelter, cooking, temperature preparation, rustic storage, boats, minecarts, ziplines, gliders and simple wooden ships. Local chutes and hoppers are not a requesting network. Cave starts should be able to gather primitive materials without a guaranteed onboarding cache.

Independent material branches create reasons to travel:

- Mill three different eligible cave-lining rocks in the Kaleidoscope mill, then combine their crushed aggregates with one clay ball for three ordinary grout. Surface finds count; starter metallurgy does not require a Font visit.
- Skyroot is **currently required** for the first water wheel, large water wheel and windmill bearing. The deferred retier would permit local wood on all three; Skyroot can still matter in Aether-specific engineering and stable flight.
- Either Millstone can start with wood and stone and gives one feed per geology ore chunk. Nether Brick still gates powered Sifting and Crushing Wheels.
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

Machine, Toughened, Precision, Airtight, Electrical and Space assemblies represent physical structure. Small devices, open frames, bearings, controls and compact vehicle modules use appropriate manufactured parts, not an entire cubic machine block hidden inside them. A full apparatus assembly belongs where the machine's housing actually warrants it; the recovered design kept one Space assembly in each Air Liquefier.

#### Transport is an engineering branch

Eureka/VS ships, Clockwork aircraft, Trackwork vehicles and Create trains supplement the ordinary factory spine. Primitive wooden ships and rough mechanical experiments can exist early. Precision controls, pressure systems and electrical sensors develop later. Aether materials distinguish stable high-performance flight, not the bare possibility of a ship or low-performance aircraft.

The Rail Beetle is practical baseline machinery, not a useless shell awaiting advanced upgrades: a fuel engine, survey, rail laying, bridge work and a short consist. Alternative engines and modules broaden its applications. Freight remains physical cargo. Found rail-work sites should tell a material story through parked vehicles, reserves, ruined timbers and an extinguished hearth, rather than only an extra generic loot chest.

### Geology and processing depth

The ordinary world offers nine recognizable deposits and a separate Oil Seep. A deposit's morphology and immediate promise should communicate its broad use before the player learns an exact assay.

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

1. Hand String-Mesh Sifting gives early access to canonical primary products.
2. Milling and crushing improve feed recovery.
3. Dry Sifting and waterlogged Sifting distinguish primary recovery from appropriate coproducts.
4. Spouting prepares feeds; it is not itself separation.
5. Pressure processing recovers the complete geological assay.

Nonmetals do not need ceremonial smelting. Physical and magical processing converge on shared products with different costs. Ordinary terrain recovery supplies appropriate bulk constituents, not a concealed metal or precious-gem generator. Geological depth should make the same deposit more interesting over time.

Future chemistry should follow visible causes, but the former ChemLib acid and gas-containment chains are retired from the active pack. PneumaticCraft's native petroleum, plastic and PCB etching remain; heat transport, pressure and electricity are related but not interchangeable costs.

### Food, water and valuable places

Food has three separate roles: immediate restoration, temporary nutrition and long-term variety-based maximum health. Diet classifications, per-life development and maximum-health discovery do not collapse into one progression meter.

The Overworld supports exploration with animal food, wild fruit, berries and finite vegetable/rice patches. Picking wild food is not automatically acquiring renewable planting stock. Bumblezone nurseries provide renewable non-space food seed stock; edible produce is not itself a seed.

Rare fruit trees and berry fields are valuable **places**. Their renewable harvest supports returning, settling or building transport. Direct planting and easy propagation should not turn every discovery into an inventory portable farm. Protected forage retains real growth, seasonal, soil and geometry limitations; it is not an indestructible or guaranteed-output resource. Ordinary trees and non-protected plants keep their separate roles.

Decorative flowers distinguish relocation from multiplication. Moving a flower is allowed; multiplying planting resources is centered on Bumblezone. Existing one-use seed stock is not confiscated.

#### Nutrition and development complement one another

Six ordinary nutrients offer benefits continuously from the first positive amount, without a deficiency punishment. Nectar and Booze are optional temporary loads, not requirements for dietary completeness.

| Aspect | Life development | Food identity | Geological identity |
| --- | --- | --- | --- |
| Impact | Strength: knockback and stagger | Flesh: melee damage | Ghostpitch and Embercrown |
| Tempo | Hand Speed: attack/use cadence | Nectar: amplification with faster expenditure | Copper Bloom |
| Work | Tool Handling: productive reach | Grain: correct-tool mining speed | Tin Quartz |
| Mobility | Athletics: stepping and breathing | Fruit: movement and swimming | Brassroot |
| Endurance | Endurance: stamina capacity | Tallow: resource conservation | Coal Measures and Highland Skarn (shared cue, separate familiarity) |
| Robustness | Hardiness: knockback resistance | Earth: temperature protection | Unassigned after Ironstone retirement |
| Renewal | Preservation: beneficial-effect preservation | Cream: harmful-effect recovery | No current deposit |
| Control | Marksmanship: projectile handling | Booze: protection with impairment | Black Shale |

These are recurring meanings, not shared state. Tinkers' materials remain outside this identity matrix. Names, morphology, glyphs, readable value structure, motion and sound complement color; hue alone does not carry meaning.

RPG allocations are committed for a life and lost at final death. Their diminishing-return curve rewards specialization without letting one category stand for every benefit. Food variety retains its independent maximum-health progression through death.

Nectar amplifies benefits while accelerating hunger, thirst, stamina expenditure and nutrient consumption. Booze protects while impairing control and work, with blackout at extreme load. Stronger is not automatically better. Nutrition's sustained benefits and higher-level abilities should remain distinct from RPG capabilities rather than duplicating them.

#### Drinking and spoilage

Water has a clear dirty/purified distinction. Carrying or equipping a vessel does not purify its contents; treatment converts finite supplies, and transfers preserve quality.

Supported Drinks-slot beverages are paid for before fractional sipping. Hydration, nutrition and timed effects are released proportionally; completion actions such as cleansing are not replayed on every sip. Manual-only special actions remain distinct from passive compatibility. Ordinary plant juice is nourishment and hydration, not an automatic copy of its source fruit's magical effect; named brewed specialties carry those effects.

Rotten produce has a composting role and rotten meat a basic fishing-bait role. Spoilage should create consequences and alternative uses, not just anonymous inventory waste.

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

World succession can preserve discoveries, plans and meaningful continuity without making ordinary death a world reset. Schematics are knowledge for rebuilding, not transported inventories or free construction resources. The World Condenser is the bridge to a successor; it does not implement the proposed [optional late-game threats](#optional-late-game-threats).

### Provenance

Consolidated from the pre-removal documentation at modpack commit `6004642691c0`: the former documentation index, progression, content systems, crafting and muted-content descriptions, food/physiology, death, weapon philosophy, dimension ecology, celestial events, learning/art direction and lineage design. Numerical implementation inventories, code maps, development policy and verification procedures are intentionally not restored here.

## Aspirational features

Keep unresolved proposals here. Source implementation does not establish release readiness. See [remaining checks and rollback notes](implementation.md#source-changes-and-remaining-checks) and [testing procedures](testing.md).

- **Unattended PT qualification and fast development retries — shadow validation pending.** Build 206 was deliberately interrupted after disk exhaustion risk, repeated startup failures and live-checkout drift. See [PT commands](releasing.md#local-workflow-shadow-validation-publication-disabled). Keep [PT safeguards](releasing.md#evidence-and-safety), shadow validation and publication policy intact.
  - **Diff:** compare against the latest successfully qualified RC, never a failed, interrupted, superseded or merely packaged build. Rebuild affected components and dependents; run the complete required diff suite cleanly, not a collection of partial retries. Expand conservatively on unknown impact. Without a trusted baseline, bootstrap with Full. Separately, keep allocating versions from the consumed package ledger, including failed RCs.
  - **Full:** rebuild every active source component from scratch and execute every applicable suite fresh, including both complete soaks. No inherited passes. Neither request authorizes publishing.
  - **Smoke first in both modes:** after necessary preflight and server-kit checks, run fresh Smoke on every new exact ZIP pair. If it fails, stop the run, preserve evidence and fix it first. Unrun suites remain unrun; neither mode can pass early.
  - **Retry:** select an individual test, suite, mod, failed set or affected dependency closure. Require a relevant changed commit for behavioral retries; explicitly identify infrastructure incidents or flakiness investigations instead of retrying to green. Use only clean committed inputs, record exact revisions and providers, and use fresh isolated outputs and worlds. Diagnostics consume no PT version and confer no qualification or publication credit. Exact-pair tests require real packaged bytes. Keep same-serial resume separate, validating all inherited proofs; it is not a fresh Full.
  - **Status and concurrency:** show serial, elapsed time, active suite, last activity, result counts, estimates with unknowns, disk headroom and grouped failures with individual logs. Isolate the frozen run from ongoing development; queue conflicting workloads and continue to detect real tool/provider drift. Automatically supersede obsolete qualification when a replacement RC takes over, not on unrelated worktree edits. Drain owned processes safely, preserve results and never promote a superseded run.
  - **Retention:** preflight disk capacity and stop safely before exhaustion. Maintain a complete canonical dump for the latest passing RC: server and applicable client registries, resolved recipes and tags, loot tables, world generation, mod inventory, configuration and artifact hashes, and source commits. Verify completeness and identity before atomically replacing the baseline. Never prune the last good dump. Automatically reclaim owned disposable installs, test worlds and rebuildable intermediates after success; retain failed fixtures until resolved. Preserve logs and receipts indefinitely, signed state, referenced evidence, distributions, real worlds and active work. Never share writable files between live fixtures.
  - **Acceptance:** exercise interrupted and superseded runs, changed providers, missing proofs, partial diagnoses, Smoke failure, low space, incomplete dump promotion, cleanup boundaries and concurrent development. Prove a failed intermediate RC cannot narrow Diff or reuse a consumed version. Validate against a fresh full shadow run before enabling any narrower qualification policy.

- **Larger hostile landmarks — deferred — not approved for implementation.** Reconsider increasing the frequency of large hostile destinations, without increasing villages or peaceful sites, if equipped explorers still cannot find a visible fight after the miniature encounter changes.

- **Wind-dependent Create windmills — deferred — not approved for implementation.** Make changing weather matter to workshop planning by scaling windmill stress capacity with smoothed Weather2 ambient wind while leaving sail-based RPM unchanged. Preserve a reliable minimum so brief lulls don’t repeatedly stall machinery. Defer until play shows constant output makes power-source choices uninteresting; check network stability near the load limit before adoption.

- **Prestige paperwork — deferred — not approved for implementation.** A fresh seven-item clipboard on each successor world would let friends compare new assignments and imply that management outlasts the universe. Leave the author unnamed and ordinary deaths and reconnects unchanged. The first world needs no reissue; revisit before the group’s first prestige if they want the joke to recur.

- **Sparse structure clusters — deferred — not approved for implementation.** Give explorers several nearby discoveries followed by long stretches of wilderness. Group selected existing surface structures into rare regions without increasing overall density. Preliminary testing suggests players favour exploring. Compare useful finds per trip and uninterrupted wilderness stretches after the [Overworld loot check](#loot-worthwhile-table-owned-exploration-rewards). Investigate clustering if rewarding individual stops still feel too isolated; check existing configuration first. Custom placement remains deferred because the cause is unconfirmed and changes affect newly generated terrain.
  - **Scope for review:** Overworld surface only, explicit whole-set opt-in, unknown or mixed sets unchanged. Compare one village with nearby smaller civilian sites against multi-village clusters. Leave pillager towers and witch sites independent, not disabled. Check indirect village exclusion zones before moving anchors. The existing `worldgen.json` inventories structures, not effective structure sets or generated starts. Artifacts tunnel campsites are rewarding per preliminary feedback; keep them unchanged and out of surface statistics.

- **Developer workspace setup — deferred — not approved for implementation.** Help contributors reproduce the pack’s source layout on a clean machine. Use `gradle/active-custom-mods.json` and verified remote URLs to clone missing active repositories into their expected `mod_source/` paths. Report mismatches without changing existing checkouts. Defer during Lineage preparation unless onboarding or workspace recovery blocks development; players do not need source checkouts.

- **Exposure as a PneumaticCraft-era payoff — deferred — not approved for implementation.** Keep basic black-and-white photography available for early knowledge sharing. Consider using PneumaticCraft plastic as film stock for a higher-yield color film recipe, so industrial chemistry makes routine color field reports affordable. The knowledge-transfer exception does not cover progression changes. Revisit if players ration color film enough to discourage sharing or the industrial era lacks a tangible payoff outside the factory.

- **Adaptive terrain generation throttling — deferred — not approved for implementation.** Keep players in loaded areas responsive while others explore by limiting only noncritical generation when the server falls behind. This is separate from [guarded async I/O](implementation.md#guarded-c2me-async-io). Reconsider only if repeatable queue pressure still blocks play after configuration and targeted compatibility fixes, without delaying required chunks or saves.

- **Heart Fragment payout correction — approved, in source.** `per-life-rpg-stats` captures the greater of `lifePeakLevel` and the current XP level before reset, including a last-moment gain. Keep the payout formula and outstanding entitlements unchanged. Regression: peak 30, spend down to 10, reconnect, then final death pays 28 fragments once (not 4). Check revival pays nothing and the next life starts with its own peak.
  - **Design shorthand, not a payout formula:** XP ≈ engaged playtime. Heart-generated LP ≈ accumulated engaged playtime × total time the hearts spend producing. Past lives determine the production rate; time in a ticking altar with room for LP determines how much that capacity yields. The slate + XP glyph recipes combine that inheritance with the current life’s experience.

- **Lichdom as a costly escape from mortality — deferred — not approved for implementation.** The preferred direction is now recurring demand for Malum spirits (see Goety powered by Malum spirits below). Set aside the extra one-time LP and XP bill. Consider instead ongoing Blood Magic LP upkeep while the lich is online, with Goety Soul Energy spent on actual effects such as healing and rescue. Revisit only if spirit costs alone leave sustained protection trivial. Check whether upkeep competes with ordinary slate production, distinguish supply outages from death, and avoid offline penalties. Keep the native ascension ritual as the baseline and assess `lichNoSERemove` separately. Revisit if ascension proves routine or exhausted liches cannot die. Verify the transformation death, funded and depleted Arca, Death’s Door, final-death payouts and respawn in a disposable world before changing balance.

- **Hearts first, self-sacrifice later — approved early magic change, in source.** Keep Still Beating Hearts as the early LP source. Retain self-sacrifice as the only other generation route: it costs the living player time. Preserve the Incense Altar workflow; the current Sacrificial Dagger already requires a Tier III Imbued Slate. Blood Altar recipe (top to bottom): Bone / Bowl / Bone; empty / Bone Block / empty; three Cobblestone. Keep entry easy and leave complexity to later tiers. Target a few minutes for a minimum heart to supply a Blank Slate. Distinguish solo startup from steady supply through piped altars. Tune LP throughput separately from inheritance: keep the fragment payout curve and the value of each additional fragment. One LP per fragment every ten server ticks. At 20 TPS a four-fragment heart generates 8 LP/s. A fresh unpiped altar fills its 1,000 LP output buffer before retaining 1,000 LP in the basin: about 250 seconds for the first charge, then 125 seconds per slate plus 10 seconds of processing. In a separate generator, the base 20 LP/s transfer limit exceeds the minimum heart’s output but bottlenecks a 28-fragment heart (56 LP/s). The processing altar also has its own buffer. These are calculations from the installed implementation, not timed play. Revisit if early slates are trivial or inaccessible. Check first access without deliberate death, higher-tier throughput, mob and automated sacrifice, dependent runes and Sacrificial Tradition. Preserve hearts, stored LP, transfers and saves.

- **Nuclear production balance — deferred — not approved for implementation.** Compare the material costs and pacing of reactor, cooling-loop and turbine construction with [spaceflight](#valkyrien-skies-physical-motion-and-spacecraft) once players can run a plant through ordinary survival routes. Keep the first plant independent of spaceflight; its construction time need not match a spacecraft’s.

- **Trade between spirit workshops — deferred — not approved for implementation.** If Malum, Goety and Occultism players find little worth exchanging, try one exact recipe or workshop service rather than another mandatory school. Candidates include a fixed-yield Occultism crusher route for Malum raw Soulstone, an empty Hexerei Herb Jar as a vessel for a Malum Spirit Jar (retain Hallowed Gold), or a neighbour’s spirit fabric for part of the Grave Glove or Soul Hunter Robe lining. Goety cloth could also supply prepared wrappings for Occultism’s mummy familiar; retain the native ritual and binding requirements. Leave the leather-and-string Spirit Pouch alone. No global fabric tag or currency conversion. Revisit after player evidence of isolated workshops; inspect effective recipes, acquisition costs and unlocks first.
  - **Goety powered by Malum spirits — deferred — not approved for implementation.** Make sustaining a lich an industry best supplied by non-liches. Hunters and processors who need no resurrection reserve can sell more of what they collect. Aim for this advantage through surplus, not a class bonus or a ban on self-supply. Non-liches may still spend spirits on trade, Malum and other Goety uses. Compare net saleable surplus, what a newcomer’s short hunting trip buys toward one rescue, and whether established liches actually place repeat orders. Let Goety consume the five core shards, rewarding distinct types actually spent together with more energy per shard. Limit the proposed integration to generation. Any single core spirit can produce Soul Energy; variety improves yield. Leave Goety’s existing consumers and recipes unchanged. Revisit if parallel rewards make spirit choices irrelevant or trivialise upkeep. Check the first ritual before Arca access, alternative generation, existing balances and competition with trade and Malum crafting before changing the economy.
  - **Direct typed spirit consumption in Goety — deferred — not approved for implementation.** Outside the generation-only integration. If diversity bonuses still leave individual spirits feeling interchangeable, revisit a Control Spirit binding spent on an Ominous Idol revival or an Endurance thread that frays as the Soul Menderer repairs equipment.

- **End-to-end log support — deferred — not approved for implementation.** Let aligned logs act as a stronger continuous timber only where both cut ends touch. Keep bark-side support unchanged and diagonal attachment off. RBP settings apply per block, not per joint. Defer custom physics unless ordinary aligned trunks or beams demonstrably break apart too easily and block-wide tuning would overstrengthen side joints.

- **Tree-specific wild bee nests — deferred — not approved for implementation.** If replacing vanilla Dynamic Trees nests still leaves surface starter bees hard to find, let a few recognizable trees that lack a nest feature host existing wild species: for example, forest on aspen, plains on apple oak, jungle on mahogany and desert on palo verde. Start with new Overworld worldgen only; compare valid nests and search distance in the relevant habitats before widening the host list. Keep cave, dimensional and bred bees on their existing acquisition paths.

- **Manual machine crafting — unresolved.** Obtain the failing build, grid and part materials for [row 11](backlog-source-handoff-2026-11-16.md). Build 71 did not reproduce the failure with supported presses and sifters. The wooden large plate was unsupported; do not relax material checks on that evidence.

### Deep Void hunter

**Open gameplay decision:** Should the Sleeper be enabled for the shared world? The [new-world defaults](../defaultconfigs/the_sleeper-server.toml) enable it and start the rise after 20 seconds for trailer recording. The intended random 60–90 seconds requires `wakeDelaySeconds = 0`. Confirm both settings before deployment. Test pursuit of moving players, multiplayer handoff, excavation cost, inventory drops, interrupted grabs and spectator entry only on disposable copies. Players can lead it through another player’s base. Back up the world first: disabling the encounter cannot restore destroyed terrain, machines or inventories.

### Further aspect presentation polish

**Deferred — not approved for implementation.** Beyond the source-complete [five-aspect identity mapping](world-and-player.md#canonical-identity-matrix), retain the earlier aspiration for context-sensitive audio mixes and more legible non-colour cues. The smallest useful scope is a targeted cue adjustment supported by observed confusion, not another identity merger or new shared infrastructure. Defer optional audiovisual redesign while preparing the friends' world; reconsider if actual players cannot distinguish important cues using the existing motifs, badges and teaching surfaces. The separately approved gameplay consolidation below does not authorize this optional presentation polish. Geological deposits and the owning systems' resource pools remain independent.

### Five gameplay categories for Diet, Life development and commerce

**Physiology, Drinking Water and Spicy Farmers consolidation — deferred — not approved for implementation.** Consider sharing consumption handling to reduce missed or duplicate serving effects, preserving existing mod and registry IDs. A merger would affect other mods’ event hooks, pack recipes and saved content. Revisit only if recurring integration failures cannot be fixed at the existing boundaries; restoring native Diet groups does not require consolidation.

**Deferred — not approved in this implementation pass:** catalogue goods/prices and final balancing, and recipe-specific cross-mod substitute selection where a reagent distinction is lost. Preserve exact affected recipes for coordinated follow-up. The [five-market catalogue research](spirit-commerce-five-market-catalogue.md) is a proposal with held rows, not approved runtime data. The independent foundation cannot be a release candidate until these decisions and qualification are resolved. Optional presentation redesign and adjacent features remain deferred.

Revisit new goods or price changes for ordinary village jobs only if a specific missing trade blocks play.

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

### A visiting celestial body beside the moon

**Deferred — not approved for implementation.** Make rare nights easier to spot: keep the normal moon and its phase visible and show the existing event artwork as a separate body drifting nearby until dawn. Change only the sky presentation, not timing or effects. Celestial Events has been removed from the pack. Revisit only if the mod is reconsidered and its events still prove hard to recognize.

### Death stats screen color overhaul

**Deferred — not approved for implementation.** Revisit the death stats screen's color palette so the recap is easier to read and its visual emphasis better supports the transition from final death to a new life. Keep the smallest useful scope to screen colors and contrast; do not change death mechanics, tracked statistics or save data. Defer while the friends' playtest prioritizes continuity and blockers. Reconsider if players report that the screen's colors obscure important information or detract from the death/respawn experience, or when visual polish is explicitly prioritized after stabilization.

### Survival Journal screenshot review

**Deferred — not approved for implementation.** Open discussion list from the full Build 92 client at 1920×1080, GUI Scale 2, in a disposable Survival world. These are visual review observations, not findings from the friends' playtest.

- [ ] **Eliminate cream from the Journal chrome.** Start with the cream backing behind the crafting arrow: remove it or replace it with a dark surface from the shared Journal palette, keeping the arrow easy to read. Check adjacent controls for the same cream treatment. This applies to UI chrome, not item art or intentional gameplay colors. The screenshot does not establish which asset or draw path supplies the backing.
- [ ] **Excess space at the bottom of both panels.** The Record and EMI panels have more blank space than they need, even allowing room for EMI Favorites. Compare the layout with empty and populated Favorites, keeping the Scale 2 benefit of showing the full fresh-player Record without scrolling. Don't add filler content just to use the space.
- [ ] **Attribute rows don't communicate their roles.** Power, Motion, Endurance, Renewal, and Control look like a generic list of labels and numbers. Explore distinct motifs or icons that suggest what each actually does, with a short explanation where the visual cue isn't enough. Check the cues against current mechanics; no changes to effects or balance.

Keep these as presentation work while the playtest prioritizes blockers. Revisit if contrast or attribute confusion interferes with play, or when Journal polish is explicitly prioritized.

**Better Party entry point — deferred — not approved for implementation.** Check whether the native button is visible and usable on the Journal’s Curios screen. Fix overlap as a compatibility issue. Revisit a styled shortcut only if the existing control is inadequate for forming groups.

### Cached Curios preview while the Journal inventory opens

**Deferred — not approved for implementation.** Make pressing E feel immediate on a remote server by briefly displaying the last confirmed Curios inventory appearance, including cached item icons, while the next native menu is in flight. The smallest useful scope is a visibly loading, display-only preview: no slot clicks, item moves, crafting or packets based on cached contents; replace it with the server-authoritative Curios screen on receipt, and discard stale snapshots on disconnect, player/world change or incompatible layout. The present implementation waits for the server's Curios reply before drawing that inventory, so steady 20 TPS does not rule out a noticeable round trip. Defer this new UI behavior during the friends' playtest freeze: the reported small delay has not yet been shown to block meaningful play, and stale icons could mislead players or complicate cancellation and late-reply handling. Reconsider if measured E-open delays or actual player feedback show a material enjoyment problem that a smaller immediate vanilla-inventory fallback cannot address; require a narrow exception and multiplayer, cancellation and inventory-integrity checks before implementation.

### Epic ParCool poses in battle mode

**Deferred — not approved for implementation.** Reproducing Epic ParCool’s exact Dodge and Hang On choreography can wait: the Forge bridge targets ParCool 3 and asset reuse terms conflict. Revisit if players still struggle to recognize these moves or a compatible, authorized release becomes available.

### One ParCool-owned stamina pool for movement and combat

**Deferred — not approved for implementation.** Players should be able to read and manage one stamina resource across ParCool movement and Epic Fight combat, with ParCool stamina as the source of truth and Epic Fight's separate stamina pool and display suppressed. The smallest useful scope is consistent costs, eligibility, recovery and HUD behavior for existing actions; do not add moves, progression or a new stamina system. The pack now uses ParCool 4 without Epic ParCool. ParCool's built-in Epic Fight stamina option runs in the opposite ownership direction, and Diet: Nutrition & Metabolism currently targets Epic Fight stamina. Defer the integration while preparing the friends' shared world rather than risk combat, multiplayer synchronization or save continuity for an unverified benefit. Reconsider if actual players report that two pools materially obstruct movement/combat or make stamina feedback confusing, or after stabilization if this becomes an explicitly approved priority. First check existing configuration and compatible add-ons against the pinned versions; any implementation needs server-authoritative behavior and safe handling of existing saved stamina.

### Seasonal flowering shrubs and flowers

**Deferred — not approved for implementation.** The broader proposal is exclusive pack ownership of naturally occurring Overworld flowers and flowering shrubs, with original artwork and one seasonal lifecycle. Let players pick a non-plantable cut flower without uprooting the living plant, preserve Bumblezone seed propagation and prevent repeat harvest by replanting. Flowers are intentionally outside current progression in anticipation of this replacement. Keep seasonal availability optional; no progression redesign or new flower requirements. Revisit world generation and harvest changes after stabilization or if narrower seasonal visuals prove insufficient. Target a fresh Lineage world, not a legacy garden migration. Leave existing saves untouched. Hide fully retired flower items from EMI using the same explicit replacement list; disabling Overworld generation alone is not retirement. Keep seasonal, preserved and still-obtainable plants visible. Check that recipes show obtainable replacements and that pollinator forage remains available. Across vanilla and every affected mod, replace only explicitly reviewed ornamental flower IDs. Preserve non-flowering and unclassified plants, including their placement chances in mixed patches; never disable an entire vegetation feature or infer eligibility from a broad tag or base class. For example, keep Nature’s Spirit lush fern in Flowering Shrubland and Untamed Wilds junegrass alongside yarrow. Leave inseparable patches native. Review magical flowers, food and medicinal plants, bouquets, automation and multiplayer reloads separately.

### Deferred Dynamic Trees unloaded-time growth and seasonal reconciliation

**Deferred — not approved for implementation.** Let established Dynamic Trees advance plausibly while their chunks are outside simulation distance, without keeping chunks loaded or replaying every missed tick. On return, an undisturbed tree should have had a chance to grow, shed leaves, leaf out or blossom appropriate to elapsed world time; proximity to a player should not be the only way a remote woodland changes. The smallest useful scope is supported, living Dynamic Trees roots plus the existing Dynamic Trees & Serene Seasons: Seasonal Foliage foliage/blossom catalogue. This is a proposal, not present pack behaviour or a prerequisite for starting the friends' world. Defer because there is no demonstrated playtest blocker, structural catch-up risks changing saves and player-built surroundings, and the existing seasonal addon already owns seasonal foliage. Reconsider after measured absence/return observations show that frozen remote forests substantially harm exploration or timber supply, or if the user explicitly prioritizes this after stabilization; implementation still needs the freeze exception if undertaken during the freeze.

**Ownership and baseline.** Keep structural growth separate from the existing seasonal foliage integration. Audit native growth chances, root lifecycle, soil depletion, canopy work and Unloaded Activity eligibility before choosing a model. Only one system may charge missed growth to a root.

**Implementation sequence, contingent on approval:**

1. **Clock and identity.** Persist a versioned last-*simulated* game-time watermark per eligible root or chunk and a stable root incarnation, dimension and species identity. Stamp only after loaded simulation or a committed catch-up interval, not on mere chunk save; charge only time when the server's game clock actually advanced while that root was outside simulation distance. Bound the elapsed interval and explicitly define behavior for server pause, time jumps, random-tick-speed/config changes, reloads and absent history. Existing trees with no trustworthy watermark start from observation, not world age. Never use wall-clock absence to create growth.
2. **Sample native growth opportunities, not finished trees.** After confirming Dynamic Trees' real trigger and growth law, derive the count of missed eligible root updates from that trigger's distribution (e.g. a binomial count of random-tick selections where applicable), with a stable seed from world/root/interval and a configurable hard cap. This is a hypothesis to validate against native loaded-run outcomes, not permission to substitute vanilla random-tick math for Dynamic Trees' own rules. Process sampled opportunities in chronological, bounded batches using native growth checks where feasible: soil/energy use, species geometry, biome, light, available space and dormancy must remain authoritative. A proposal that simply assigns an age or generates a mature canopy is out of scope. If native updates cannot safely run on loaded state with these invariants, stop rather than approximate structural edits or force neighbor chunks.

3. **Reconcile seasons separately.** Let Seasonal Foliage handle the current canopy and blossoms. Respect pruning and native dormancy. Do not invent past weather or growth opportunities where calendar history is unavailable.

4. **Bound and commit.** Enqueue only roots whose chunks are already fully loaded; check the entire required growth/leaf neighborhood without promoting or loading chunks. Apply per-tick and per-return limits shared with, or explicitly subordinate to, the seasonal addon's existing 64-mutation/2,048-inspection defaults. Persist a resumable interval cursor and seed before/alongside mutations so restart cannot double-charge, reroll or silently erase deferred work; define transaction/recovery order for partial saves. Invalidated roots, damaged branches, changed species or missing neighbors are skipped/deferred under explicit policy, never repaired into a new tree. Publish server-authoritative state to clients with bounded lighting/model refreshes; catch-up may take multiple ticks rather than promise an instantly mature canopy on first sight.
5. **Compatibility and rollout.** Start with one ordinary deciduous species and an unchanged evergreen control; add blossom and tropical profiles only after the native baseline is safe. Gate by config, report counts of admitted/charged/deferred/failed roots and exhausted budgets, and document interaction with Unloaded Activity, Dynamic Trees addons, soil systems and the seasonal addon. Do not register new blocks, species or worldgen. Back up worlds before opt-in; disabling structural catch-up must leave valid native trees and durable seasonal-restoration obligations. Never delete Dynamic Trees & Serene Seasons: Seasonal Foliage as a rollback for a world with shed foliage.

**Acceptance before any world rollout:** distribution and seeded-restart checks against a loaded-run reference; real server/client chunk-return tests across spring leaf-out, autumn shedding, cherry blossom, tropical dry/wet and evergreen controls; player-pruned/burnt/obstructed leaves and player-built structures remain untouched; no duplicate growth with Unloaded Activity; saved root/clock migration, two-process restart during a partial queue, repeated load/unload and cross-chunk missing-neighbor recovery; measured tick, lighting and save costs for many roots under budget; multiplayer sees one authoritative result. Separate a disposable-world acceptance from any existing-world migration, and keep the pack's exact-artifact Smoke/release gates. Tests may be authored as part of an approved implementation, but their execution needs the applicable explicit human approval. No test, deployment or distribution is authorized by this backlog entry.

### Real Villager Economics: understandable trading and standalone ownership

**Deferred — not approved for implementation.** Make nearby villager trading understandable at a glance and, as a separate ownership change, move its Local Market UI into its own mod instead of leaving it inside Malum: Spirit Shard Trading. The reported problem is that the trading GUI is not intuitive or self-explanatory; this is user feedback, not a verified result from the friends' playtest. A player should be able to tell what they give and receive, which villager has the offer, whether it is available, what selecting it does, and how to complete the trade. Keep the smallest useful UX intervention distinct from a wholesale economy redesign; a demonstrated trading blocker may warrant a narrow stabilization fix before any mod split.

**Inspection (source only):** `../mod_source/malum-spirit-shard-trading/` implements this as `LocalMarketScreen`, `LocalMarketClient`, `LocalMarket`, and `LocalMarketNetwork`. A button on the vanilla merchant screen opens a searchable, paged list of available offers from nearby merchants within eight blocks. Each row shows result, payment, merchant coordinates and remaining uses, but labels its action **Trade** even though pressing it asks the server to reopen that merchant's vanilla screen and select the offer; the player must still complete the transaction there. The screen does not explicitly explain that two-step workflow or the nearby-only scope. Server-side selection rechecks distance, stock and offer identity; local tests cover validation and snapshot/display data, not whether a player understands the UI. No visual or multiplayer session was run for this inspection.

**Split boundary, if approved:** A standalone villager-economics/trading-UI mod should own discovery, explanation, browsing, navigation and client/server selection; Malum: Spirit Shard Trading should retain its spirit currency, authored offers and stock policy. Define a narrow compatibility seam for its stock rules rather than copying them or moving the economy into a generic UI mod. Preserve existing merchant offers and saved stock, avoid duplicate screens or competing ownership during migration, and require matched client/server versions. Reconsider the split if a focused UX repair proves insufficient, or the UI needs independent reuse and maintenance; before rollout, check readable trade flow with players, stale/disconnected merchant behavior, multiplayer authority, trade/inventory integrity and old-world save continuity. This is separate from the [proposed asynchronous player-to-player market](#a-custom-asynchronous-player-trade-system); it does not authorize implementing that market.

### Social goals: different ways to contribute and belong

**State:** Design direction clarified in discussion on 2026-10-28, not an implemented social contract or evidence of player outcomes. The comparison below reflects that discussion's read-only inspection of the local workspace and selected Build 10 artifacts. Source, recipes and technical acceptance can establish capabilities, not enjoyment, sustained participation, actual division of labour or cultural adoption. The comparison is intentionally dated rather than a claim about every subsequent pack revision.

The central goal is a world where people have different things worth doing, becoming good at and sharing, and where participation does not depend on matching everyone else's progression or schedule. Friends developing a shared world, solo players sharing discoveries and builds, newcomers supplying straightforward work, experienced specialists, and independent hosts and organisers should all have legitimate places. A giant public server, compulsory multiplayer, permanent professions and comprehensive historical recording are not assumed.

Recognisable culture should grow from practice: player-created terminology, reputations, techniques, places and stories. Adding records, professions or a market does not by itself establish that culture.

#### Shared crafting foundations and meaningful progression

**Basic Create and Tinkers' Construct are a common practical foundation, neither inherently technology nor magic.** Toolmaking, basic metallurgy, mechanisms and workshop infrastructure can serve many disciplines. That foundation can be substantial and enjoyable in its own right, not merely a tutorial to rush through.

**Access to useful work is not the same as access to advanced capabilities.** Progression can require earlier disciplines, expeditions and shared infrastructure. The test is whether a new or less involved player can contribute something economically valuable to an advanced server, not whether every branch can be developed independently.

**Inspected foundation:** early construction, local handling, toolmaking, metallurgy and mechanisms already support several activities. Rail Beetle module slots and family restrictions enforce configuration choices; cultivation has environmental and harvest-versus-propagation decisions; ore processing offers several routes to common products; programmable spells offer space for invention.

**Blood Magic is the magical backbone.** Blank Slates lead into Malum; Demon Slates lead into Goety ritual infrastructure. Ars uses Blank Slates and thematic ingredients for ordinary glyphs; book upgrades still accept several kinds of magical proof. Occultism deliberately combines Hexerei preparation with materials associated with the three active Fonts (Aether, Nether and Bumblezone). These dependencies and the later AE2 convergence are intentional progression, not defects to flatten.

Check continuing decisions and practical dominance, not only recipe counts or dependency edges. The inspected sauces contribute to a common Spice quantity rather than distinct Spice-effect profiles; apparent variety need not create enduring production niches. Ore routes share useful outputs, but their practical non-dominance was not established. Automation may free a practitioner for more interesting work or finish the practice for them; its presence alone settles neither interpretation.

#### Useful contribution without progression catch-up

**A newcomer joining a late-game world should be able to spend about half an hour doing straightforward work and return with something established players genuinely want.** This is a different layer from specialist professions. The specialist supplies knowledge, equipment and processing capacity; the newcomer can supply time, materials or execution. Experienced players wanting an undemanding session should have the same opportunities.

Equivalent beginner-collected material should not be intrinsically inferior. Progression may improve collection speed, comfort and access while experts obtain more value from the same underlying input.

**Low-barrier work to check:** prospectors locate deposits from surface samples, cooks provision expeditions, woodcutters supply timber, builders expand settlements and workshops, and anglers bring back food and catches. Ask what established players actually use, value or trade for, including services rather than just items. These are candidate contributions, not measured demand from the friends' world.

**Divergence/open work:** mature-world demand, stockpiles, collection rates and competing automated supply have not been established. Candidate activities include accessible prepared-site extraction, geological surveying, woodcutting and timber supply, selected consumed botanical ingredients, scouting, marked construction and deliveries. Treat these as proposals to evaluate, not guaranteed permanent occupations. Automated farms already compete with some generic collection work; resident gathering belonged to the extracted, inactive society code. Better recovery can reduce input demand for a fixed output; it does not automatically create more employment.

Recurring commodity supply and expansion-generated jobs have different lifetimes. A delivery route becoming obsolete when its railway is finished is acceptable if expanding activity creates other useful work. Do not preserve every individual job artificially. Botanical supply needs selected accessible sources, useful ordinary returns and repeated consumption; abundant plants or one-time seed acquisition do not establish enduring demand.

##### Woodcutting and forest surveying

**Promising contribution loop:** find mature timber → assess species and access → harvest and collect → deliver against real demand → replant and/or survey the next stand. Basic tools can make the work accessible; established players can supply better axes, safe access, transport and funded timber requests without requiring the cutter to understand the factory, ship or building that will consume the wood. This is an available activity, not a locked profession.

Dynamic Trees' slower growth makes mature standing woodland a potentially valuable stock accumulated over time, rather than treating logs as a generic rapidly renewable farm output. Replanting does not immediately replace a felled mature stand. Surveying old-growth woodland, identifying desired species and recording practical access can therefore complement logging: a short outing can return useful timber and information about future stands. Particular species, distance and access can distinguish a mature remote forest from a newly planted local grove. Logging camps, paths, boats and freight routes can make those places usable; harvesting depletes the immediate opportunity while regrowth takes time.

**Verification still needed:** measure effective growth and harvest rates under the pack's actual settings, species and conditions, alongside mature-world timber demand. Check Create harvesting and other active integrations for bypasses; resident gathering is currently outside the pack. Automation can remove harvesting labour without eliminating growth time or land requirements; its existence alone does not establish that timber demand is already saturated. Conversely, slow growth alone does not guarantee useful employment if stockpiles or plantation throughput cover consumption. The aim is useful work grounded in ecology and geography, not a blanket ban on forestry automation or an artificially protected permanent occupation.

#### A custom asynchronous player-trade system

**Wanted:** connect players with resources but little time to players with time but little progression, without requiring both to be online together. This is player exchange, distinct from NPC commerce and from specialist progression.

Centre the design on funded procurement, alongside stocked sell offers:

- A visible deliverable, accepted item identity, quantity, exchange rate and destination.
- Real deposited payment or stock, rather than an unfunded promise.
- Useful partial fulfilment, so a large request supports short independently rewarding sessions.
- Settlement without the requester being online, with proceeds available for later collection.
- Accessible directions and necessary basic equipment; no hidden novice-quality penalty.

Automatically verifiable item exchanges and human-reviewed construction or surveying commissions need different promises. Do not present subjective work as guaranteed automatic completion. Escrow, acceptance and staged payments for commissions remain design choices, not a solved trust system.

**Historical inspected foundation, now extracted:** The former Player Stall machinery handled offers, stock and proceeds for resident buyers, not an asynchronous player-to-player procurement market. Its code is preserved privately in the non-compiling `better-villager-society` source snapshot and is absent from the active pack.

**Divergence/open work:** the proposed bridge from mature-player demand to newcomer work is missing. A possible spatial policy is broad visibility of requests with physical exchange at chosen local markets, preserving freight and meaningful places. This is not settled: newcomer access must not depend on a dangerous cross-world delivery, and global instant delivery should not silently replace transport logistics. Currency versus barter, discovery, exchange locations and commission rules remain open.

The market exposes and coordinates demand; it cannot manufacture genuine demand. Server-generated buyback must not masquerade as evidence that established players value a commodity. A useful acceptance question is whether a mature settlement voluntarily exchanges something meaningful for what a lightly equipped player can obtain in a short session.

#### Sophisticated food through a coherent cooking practice

**Direction:** normalise sophisticated finished dishes around Kaleidoscope Cookery's active cooking model, rather than letting every food mod offer a separate shortcut to equivalent premium meals. The aim is good food that takes meaningful preparation, human labour and time, and remains worth eating, sharing and buying. This complements simple gathering work; it is not a compulsory chef profession or heavy industrial progression.

**Cooking recipe scope (later user decision):** The remaining task is to reconcile the edible list, make explicit equivalent-recipe decisions and finish/check the recipe migration under the [pack's recipe-only Cooking policy](implementation.md#recipe-only-cooking-policy). The previously cited Better Cooking `IMPLEMENTATION.md` is absent from the selected source tree; the pack policy records the current migration routes and checks. The older work/quality/hydration, observation-backend, guidance/acquisition and gameplay-validation proposals below are historical design context, **not requirements or acceptance gates for this recipe task**. This decision does not change the pack's independent packaging/Smoke requirements or activate the incomplete Cooking policy. Kaleidoscope Cookery `1.6.0-forge+mc1.20.1` is a pack input; Extra Delight is not. New preservation/canning/drying remains [deferred](#deferred-preservation-selective-drying-and-industrial-provisions); existing drying recipes, food properties, aging clocks and storage rates stay unchanged.

The proposed kitchen structure is **growing/gathering → prepared ingredients and intermediates → an appropriate final culinary process → finished food for consumption or trade**. Basic Create and Tinkers remain common workshop literacy, not compulsory advanced industrial specialisation. Bulk ingredient handling, fermentation, baking, drying and fluid/container work can complement active cooking where their function is genuinely distinct. Use the existing apparatus inventory before considering another mod: Extra Delight is an investigated option, not a prerequisite or a commitment to add its workstations. Exact roles depend on the consolidation pass below; this is not a commitment to keep parallel cutting boards, equivalent pots or every overlapping food catalogue.

Normalise the experience, not every dish into one pot. Stir-fries, soups and steamed dishes can use suitable Kaleidoscope surfaces; bread should still be baked and a finished pie should not require an artificial extra pot step. The intended rule is a coherent preparation process with worthwhile human involvement, not universal use of one final machine.

##### Consolidate cooking surfaces, starting with Farmer's Delight / Kaleidoscope redundancies

**Recipe consolidation still in scope:** choose and check equivalent recipe routes, not a new hands-on gameplay or consumption system. Farmer's Delight and Kaleidoscope are the immediate overlap, but they are not the full boundary: other food addons, ordinary crafting, Create, Tinkers, Rats, PneumaticCraft and specialist magic recipes can provide equivalent outputs. Audit cutting boards and tools, cooking vessels, ingredient identities, crops, intermediates, finished dishes and serving/container interactions across the pack. Choose a canonical surface or item for equivalent functions, with Kaleidoscope owning the intended sophisticated-cooking interactions; retain complementary processes where their work or purpose is genuinely distinct, not merely because they come from another mod.

###### Decisions and migration required

For each food family, record **input acquisition → preparation/intermediates → final processing → portioning/containers → consumption**, including alternate recipes, loot/trade acquisition where relevant, and automation. Give each equivalent route an explicit disposition: canonical, redirected, genuinely complementary, deliberately different industrial output, justified specialist exception, or removed. A route is not redundant merely because it is automatable, and automation is not acceptable merely because it was supplied upstream.

An ordinary crafting, FD-pot, rat-operated or industrial alternative must not silently produce the same sophisticated result while bypassing its intended preparation, handling or quality rules. If equivalent outputs are deliberately retained, specify what is preserved and what differs; otherwise redirect or remove the recipe rather than merely hiding it in EMI. Deliberate industrial processed-food routes remain legitimate and useful, with explicit outputs and trade-offs rather than a blanket ban on mechanisation.

Redirect retained recipes, tags and addon consumers to canonical ingredients/surfaces. Check acquisition, recipe discovery, Ponder/guidance and container handling together. Review supported tool tags alongside Tinkers' tool ownership instead of assuming a second set of equivalent kitchen tools is necessary. Test actual dispenser/fake-player/rat interactions where the selected human boundary depends on them; neither a manual-looking block nor recipe removal alone proves that boundary.

The approved source plan selects Kaleidoscope-led equivalent food cutting/pot routes, Kaleidoscope flour/raw dough and FD-family knife compatibility through tags, while retaining required FD/addon infrastructure and existing registered items. Raw cultivated crops retain FD/Bumblezone acquisition authority; explicit native magic-enhanced basic-food exceptions remain legitimate. Deleting dependencies is not the objective. Baking and other intentionally non-pot processes still need an explicit relationship to the working preparation labels below rather than being silently reclassified. Complete recipe migrations and existing-item handling remain subject to the explicit policy and qualification audit; this note does not itself change any recipe, item, mod or automation path.

##### Premium meals, human work and finite kitchen heat

**Deferred — not approved for implementation.** Reserve the *meal* category for substantial, high-value finished dishes; ordinary food, snacks, drinks and ingredients are not meals just because they are cooked or come from a Delight mod. Maintain an explicit output list, including actual portions and benefits of placed feasts. Keep everyday food accessible and permit bulk ingredient preparation. The smallest useful follow-up is a source-only audit: classify FD and installed addons' outputs, trace all equivalent producers, identify which work actually requires a player, and map heat consumers before changing gameplay. Reconsider if playtest evidence shows cheap equivalents devalue substantial cooking, or parallel kitchens make the intended workflow hard to discover or use.

If separately approved, converge equivalent FD-family surfaces on Kaleidoscope while preserving registered blocks, old stock and nonculinary functions until their dependencies and migration are accounted for. The first candidate for a meal gate is meaningful wok stirring, not loading fuel, chopping on a dispenser-compatible board, waiting for a stockpot, or merely collecting a finished dish. For soups, steaming and feasts, look for a suitable required preparation or finishing step rather than routing every dish through a wok. Any human-only claim must hold for every production route, including fake players and direct automation; prepared inputs should be usable by other players but must not credit more batches than were paid for.

Treat fuel as a separate cost from player work. Investigate the existing Create: Heat Pipes & Coolant Loops Thermal Firebox as the common kitchen heat provider, not a mandatory factory tier; time-limit campfires that cook or heat cookware and require new fuel to relight them. Kaleidoscope's wok checks `LIT` before consulting its heat tag in the pinned JAR, so tag pruning alone cannot enforce this boundary. Verify all kitchen consumers, legacy stoves and alternative heaters, as well as campfire smoke, warmth, world-placed instances and restart behavior. This proposal does not change the recipe-only migration contract, reopen Better Cooking as an active mod, or rebalance all ambient/industrial heat.

###### FD block and cooking-heat migration map (pinned JAR inspection)

| Farmer’s Delight block | Proposed canonical route | Preserve or verify before retirement |
| --- | --- | --- |
| `farmersdelight:cutting_board` | `kaleidoscope_cookery:chopping_board` | Knife/tag compatibility, tool wear, chance/byproducts, non-food and axe cuts, and automation. Keep unmatched cuts functional until there is an equivalent. |
| `farmersdelight:cooking_pot` | `kaleidoscope_cookery:stockpot` for soups/stews, `:pot` for stir-fries, `:steamer` for suitable steamed dishes | Port by recipe, not by block substitution. Check carriers, portions, output identity, and hopper/chute workflows. Keep feast serving blocks and existing contents. |
| `farmersdelight:skillet` | Fueled campfire or smoker for basic foods where equivalent; `kaleidoscope_cookery:shawarma_spit` for batch roasting **only after it requires fueled heat**; `:pot` only for actual stir-fries | Placed and handheld skillet both use campfire recipes. The handheld check accepts being on fire or nearby FD-tagged blocks without checking `LIT`. No one-for-one Kaleidoscope portable replacement. |
| `farmersdelight:stove` | Common fueled kitchen heater; assess `heat_pipes:thermal_firebox` | The stove also cooks food directly; map that to the fueled roasting/basic-cooking routes. Audit its Create passive-boiler tag and warmth separately. `kaleidoscope_cookery:stove` is not the fueled replacement as shipped. |

FD cabinets/baskets, crops, crates, soil, utility blocks, and placed meals are not redundant cooking stations. Keep registry IDs and drain/recover existing station inventories before any exchange; do not silently replace placed block entities. Addon-only workstations are separate disposition decisions, not part of the four-block FD map.

| Current heat path | Proposed disposition |
| --- | --- |
| `minecraft:campfire`, `minecraft:soul_campfire` — direct roasting and cookware heat | Keep as the early fueled hearth. Persist a finite burn budget, and require additional fuel to relight after exhaustion. Preserve smoke/signaling and check warmth and world-placed campfires. |
| `minecraft:fire`, `minecraft:soul_fire`, `minecraft:lava`, `minecraft:lava_cauldron`, `minecraft:magma_block` — accepted via FD/Kaleidoscope tags | Stop granting cookware heat; keep their vanilla world functions. FD's `tray_heat_sources` is also used for pot support visuals, not a separate paid heat check. |
| `minecraft:furnace`, `minecraft:smoker`, `minecraft:blast_furnace` | Keep native fuel mechanics (blast furnace is not a food route). Do not accept them or arbitrary `LIT` blocks as external heaters merely because they are lit. |
| FD and Kaleidoscope stoves; addon tag entries `ubesdelight:kalan`, `brewinandchewin:fiery_fondue_pot`, `brewinandchewin:heating_cask` | Remove implicit cookware-heat authorization; retain independent addon functions. FD checks its source tag then `LIT` where present, optionally through hopper/Create chute. Kaleidoscope wok, stockpot, steamer and teapot check `LIT` **before** the fallback tag that imports FD sources. Route consumers through an explicit fueled-heat check. |
| Kaleidoscope shawarma spit | Separate bypass: uses campfire recipes but ticks when **redstone-powered**, without a fuel/heat check. Require fueled heat as well, or leave it out of the replacement set. |

This is a native input map, not a runtime inventory of merged tags or a tested migration. Recheck pack overrides and all remaining consumers (including legacy handheld skillet, addon compat, and Create processing where relevant) before claiming the fuel boundary is closed.

##### Internal food terminology and thirst coverage

**Working internal labels only:** these are for design discussion and the food audit. There is currently no intention to expose them as in-game categories, names, badges or a prescribed player glossary. Investigate their boundaries before treating them as a completed classification.

Use two independent axes:

| Axis | Internal label | Working meaning |
| --- | --- | --- |
| Hydration | Wet | Food that contains water and provides thirst replenishment when eaten. This includes water-bearing solid food, not only drinks or visibly liquid dishes. |
| Hydration | Dry | The non-hydrating side of this distinction; exact thresholds and edge cases remain to be investigated. Do not automatically impose thirst loss merely because a food is dry. |
| Preparation | Simple | Food that has not been crafted. This describes preparation, not usefulness, nutritional quality or the player's level. |
| Preparation | Sophisticated | Food made through the integrated Kaleidoscope-led preparation practice, including appropriate complementary baking/roasting surfaces. This is not a single-mod-exclusive label, a synonym for all crafted food or its highest quality tier. |
| Preparation | Processed | Mass-production food; prospective industrial canned/dried products belong to the separate deferred preservation aspiration. This is not a blanket label for every item that has undergone any transformation. |

A food's preparation category does not determine its hydration: simple fruit can be wet, industrial food can be wet or dry, and sophisticated dishes need hydration assessed individually. Canning does not imply drying. Kaleidoscope execution quality is a separate property, not another preparation class. Ordinary non-Kaleidoscope crafting, cooking and preparation intermediates, ambiguous recipes and identical outputs obtainable through different routes need explicit decisions in the audit rather than silent classification.

**Historical hydration proposal — not part of the remaining recipe task:** inventory all edible items and actual consumption routes, including water-bearing solids, drinks, placed portions and nested vessels. Per 250 mB, water/unsweetened tea provides **4 thirst / 5 quenching**; juice/milk 3/4, fermented alcohol 3/3, spirits 1/0 and mixed alcohol 2/2. Food-serving defaults are juicy melon/citrus or liquid soup 4/5; fruit/salad/thick stew 2/2.5; moist vegetables/cooked grain 1/1.25; meat .5/.625; soft bread/pastry .25/.3125; explicitly dry food 0/0. Explicit overrides and composite ingredient moisture plus added water/retention/actual yield take precedence; do not add derived and direct credit together. These were proposed defaults, not a recipe-migration requirement or proof of complete coverage. Preserve water purity/safety, paid drink reserves, partial sips, effects cadence and container accounting. Food hydration has no quality multiplier or paid reserve, and fractional credit must survive reconnect. New drying/rehydration and baseline shelf-stability choices are outside this implementation and remain deferred.

Everyday survival food should remain accessible and adequate, with automation where appropriate. Prepared cuisine and excellent execution can offer desirable nutrition, variety or effects without making kitchen labour compulsory to avoid punishment. Better execution should come from supported ingredient proportions and handling, not an exclusive personal chef-level permission.

**Inspected foundation:** Kaleidoscope's published 1.20.1 source includes a stir-fry sequence with required stirring, a serving window and burning; flexible pot/stockpot recipes evaluate ingredient proportions into quality. Extra Delight's inspected backport offers broader intermediate preparation and elapsed-time processes, including staged fermentation. These are source capabilities, not observations that a cooking session is enjoyable or profitable. Flexible-recipe quality is not automatically a meaningful property of every imported food or surface, and its world-seeded proportions can be learned and shared rather than providing endless unexplored mastery.

**Historical broader gameplay proposal (outside the recipe task):** choose which valuable transformations require an actual player, distinguish active labour from passive maturation, and audit alternative crafting/Create recipes and interaction automation so they do not silently bypass the intended work. Neither mod has been established as inherently non-automatable. Avoid making labour merely hundreds of identical clicks: a useful batch can combine purposeful preparation and finishing with simmering, resting or fermentation between interventions. Existing drying remains available unchanged; redesigning it is not a required current kitchen step.

For recipe changes, retain existing cultivation rules while reconciling overlapping ingredients and utensils. The earlier proposal to map nutrition, food variety, hydration and effects to physiology is outside the narrowed recipe task. Future async trade should preserve and explicitly match any meaningful dish quality, not accept a lower-quality result merely because its item ID matches. Equivalent novice-collected raw materials remain equivalent; output quality should reflect the actual preparation, not a hidden penalty for a new player.

##### Historical preparation and quality proposal (not a recipe-migration gate)

There is no chef XP or work currency. For a reference batch of **eight actual edible portions**, approved active-work targets are straightforward **20–40 seconds (30 target)**, substantial **60–120 seconds (90 target)** and elaborate **180–300 seconds (240 target)**. Preserve original input/output ratios and native portion counts, prevent whole-stack noodle bypasses, and distinguish real connected-player work from passive cooking time. Shared/tradable preparation and persistent stage progress must not become owner-locked. Valid tool/reach/target and action cadence, reject-before-debit, interruption, full-output and break recovery all need actual lifecycle tests; these target values are not observed session results.

Approved quality factors are **Poor .75 / Standard 1 / Excellent 1.15 / Superb 1.30**. Preserve the existing seeded flexible-formulation evaluator; fixed formulations are Standard unless carrying real preparation quality. Never reroll, compound quality or launder poor preparation. Apply quality once to hunger, **total saturation** (not nutrition and saturation modifier twice) and ordinary lasting nutrient entitlements. Ingredient provenance is divided by actual yield; direct tags are fallback, not extra credit. Water, sugar, alcohol and actual Spice dose are not quality-multiplied. Ordinary work-class base defaults are 6/.5, 8/.7 and 10/.9 nutrition/saturation modifier, with staple/special exceptions retaining base properties. Newly applied compatible benefits are capped at level I / 60 seconds without weakening preexisting stronger effects; harmful probabilities remain intact. Disable shield and suppress Kaleidoscope vigor/vitality/preservation/projectile_dodge/hinder/instant_smelting/warmth benefits; tundra_strider/sulfur/mustard remain allowed under the caps. These values were part of an earlier, broader source proposal; they are not required for the narrowed recipe migration.

Industrial preservation remains a worthwhile complementary ambition, but its complete design, material loops and acceptance checks are now in the standalone [deferred preservation section](#deferred-preservation-selective-drying-and-industrial-provisions), not current cooking implementation requirements.

##### Historical optional kitchen-session study (not recipe acceptance)

If a separate future gameplay study is authorised, representative workflows could include: **a stir-fried meal, a flexible soup, a baked or fermented product**, alongside an accessible automated staple as the comparison. Distinctive brewing/fermentation/aging apparatus remain legitimate. Bulk canning and redesigned drying are deferred and are not current cooking acceptance gates. These are optional future gameplay-study questions, not technical or play-observation gates for the recipe migration.

- Measure acquisition/setup burden, purposeful interventions, repeated inputs, passive elapsed time, useful batch yield and cleanup/container returns. More clicks or a longer timer do not by themselves establish satisfying work.
- Compare complete alternatives, including ordinary crafting, FD/addon recipes, Create, Tinkers, delegated cooking and interaction automation. Confirm the chosen canonical path and each deliberate exception; do not infer success from a clean recipe browser.
- Check consumption and physiology across portions, quality tiers and container forms: hunger, nutrients, hydration, age, saturation and special effects need distinct oracles. Verify actual completion once, preview/cancellation zero, no duplicate Diet/Spice/physiology intake and matching tooltip values. All culinary transforms, including nonedible prepared batches, must retain oldest settled input age without a freshness reset; existing drying recipes/properties/clocks/storage rates remain unchanged.
- Check whether a learned formulation and its apparatus can be explained, copied and adapted by someone else without specialist catch-up or hidden personal chef permissions. Recipe sheets can transmit proportions; their preview is not evidence that the author successfully cooked the dish.
- Observe repeat demand and competing supply, including whether another player voluntarily values a kitchen batch. Do not substitute NPC buyback, recipe complexity or runtime acceptance for that evidence. Industrial-provision demand checks belong to the deferred preservation work.

A successful short kitchen session should produce useful food and room for judgment, not a compulsory daily chore or hundreds of identical clicks. Both the solo player using adequate staples and the group valuing a cook's work should remain viable; industrial provisions should have real uses without erasing cuisine.

References: [Kaleidoscope Cookery](https://modrinth.com/mod/kaleidoscope-cookery), [selected Forge 1.20.1 release](https://modrinth.com/mod/kaleidoscope-cookery/version/Ghp0qCKY), [Extra Delight unofficial 1.20.1 backport](https://modrinth.com/mod/extra-delight-unofficial-port). The remaining recipe contract concerns catalogue reconciliation, route decisions and migration checks; earlier work/quality/hydration and gameplay gates are not prerequisites.

#### Expertise should expand others' agency

A communal workshop is desirable. Someone constructing it first is not automatically monopolising play. The desired result is that its tools let others begin distinct projects with their own decisions, not that everyone waits for one expert's next unlock and then follows predetermined assembly steps.

**Inspected foundation:** shared apparatus and transferable resources can lower participation costs.

**Divergence/open work:** many capabilities reside in items and apparatus; one expert may establish several branches while others merely operate them. Source complexity is not evidence of satisfying specialisation. Examine acquisition, construction, judgment, operation and adaptation separately. No observed division of labour yet establishes that infrastructure distributes rather than concentrates agency.

#### Emergent vocabulary and transmissible knowledge

Do not prescribe a strategy glossary. Explain rules clearly, then let players invent or repurpose language for recurring distinctions they find useful. The desired loop is **discover a distinction → develop a method → communicate it → another person acts on or adapts it**. Independent groups need not invent identical words, and vocabulary volume is not a success metric.

**Inspected foundation:** vehicle configurations, cultivation arrangements, spell compositions, expedition preparation, geology and processing supply potential distinctions. Specific authored Ponder demonstrations, contextual learning and item information explain mechanisms; player constructions can demonstrate solutions; Traces can carry situated instructions, warnings, claims and memories. These surfaces are complementary, not interchangeable.

**Divergence/open work:** no candidate-linked human observation establishes that these surfaces routinely transmit methods, develop shared language or alter recipients' decisions. Recording fidelity alone is insufficient; understanding and adaptation matter. The inspected custom Ponder integration demonstrates particular mechanisms, not a general player-method publishing system.

#### Multiple legitimate modes, including optional lineage

Solo play, continuing shared worlds and lineage succession should all be legitimate. **Lineage is a chosen mode, not the intended eventual fate of every world.** It can offer consequential loss, inheritance and renewal without universal appeal or identical rewards across modes.

**Inspected foundation:** succession perks chiefly affect successor-world setup; the inspection did not establish resets as a requirement for ordinary industrial or magical advancement.

**Divergence/open work:** the inspected succession support is dedicated-server dependent and schematic publication is operator controlled, with publisher attribution not necessarily identifying the designer or contributors. Evaluate continuity, preservation and renewal among people choosing lineage play rather than treating succession as every community's required rhythm. The proposed [optional late-game threats](#optional-late-game-threats) are not implemented by these foundations.

#### Social-design priorities and validation

Technical reliability, accurate prose and completed distribution remain necessary work. Known work-in-progress issues are not the main unresolved social-design thesis. The substantive priorities are:

1. Check whether newcomers and occasional players can meet real demand in a mature world without catching up.
2. Preserve meaningful progression above the shared Create/Tinkers foundation.
3. Provide asynchronous player exchange that makes actual demand visible and dependable.
4. Check that common infrastructure opens agency rather than making one expert indispensable.
5. Observe whether people communicate, reuse and value one another's work.

Audit actual capability routes before writing branch contracts. Trace AND/OR acquisition channels, alternative recipes, apparatus, world access, loot and bypasses; then assess effort, continuing judgment, transferability, dominant alternatives, solo viability and late-game usefulness. A dependency graph is necessary but insufficient, and a recipe prerequisite is not automatically an all-channel bottleneck.

Small independent observations of a solo newcomer, friends, a late joiner and a returning player can test these questions. Neither technical Smoke acceptance nor source breadth demonstrates enjoyment, retention, successful specialisation or wider adoption. The broader social discussion does not authorise implementation, recruitment or playtest launches; the narrow cooking mod-addition authorisation is recorded separately above.

### Deferred preservation: selective drying and industrial provisions

**State — DEFERRED, 2026-10-28 09:50 UTC:** a standalone aspiration, not part of the currently authorised coherent-cooking implementation or its acceptance gates. No new canning, drying, preservation recipe, property or aging mechanic is implemented or authorised by this section. **Existing drying recipes, dried-food properties, spoilage/aging clocks and storage rates remain unchanged.** The criteria below describe prospective redesign, not current runtime guarantees.

#### Selective drying and baseline shelf stability

The future design would make an eligible wet food shelf-stable through drying, but only selected wet foods should have drying routes. Do not provide a universal drying transformation for every wet food. Audit all foods to identify which should be shelf-stable to begin with, independently of their wet/dry or preparation labels; dry does not automatically mean shelf-stable, and wet does not automatically mean perishable. The intended new drying trade-off reduces **both nutrient contribution and hunger restoration** compared with the source food; shelf stability would be bought at that loss, not obtained as a free equivalent copy. Record baseline stability, drying eligibility and the intended preserved output per food. Exact loss rates, portion yields, shelf-life behaviour, eligible foods and recipes remain to be designed. Reevaluate existing Hexerei/Kaleidoscope drying routes only under that separate scope, not by silently modifying them during cooking integration.

#### Industrial-scale canned and dried foods

Automated preservation and bulk production should be a worthwhile complementary practice, not an accidental bypass or necessarily inferior substitute for actively prepared cuisine. Potential uses include expedition provisions, remote worksites, settlement reserves and asynchronous trade. Consider coherent chains such as ingredient preparation → filling containers → heat treatment and sealing, or preparation → controlled drying → packing; these are proposals, not existing recipe integrations. Packaging materials, equipment, energy, throughput and distribution can give the industrial route its own costs and decisions while using the same agricultural inputs.

**Prospective canning contract:** canning would preserve the food's **nutrient contribution and hunger restoration**, unlike the intended drying losses. It requires **food, cans and lids**, with a **Create mechanical press used for sealing**. A sealed can must be opened using **either a can opener or a Create mechanical saw before consumption**; no alternate consumption or unpacking route may silently bypass that requirement. This supplies manual and mechanised opening alternatives without making every recipient build a processing line. Existing Create pressing is not evidence that this sealing process already exists.

#### Unresolved quantities, material loops and effects

Exact drying losses, food quantities per can, portion yields, shelf-life behaviour, storage/transport convenience, hydration handling and any rehydration stages, can/lid materials and reuse or recycling, opener durability, processing times, equipment, energy and throughput remain unsettled. Hunger restoration and nutrient contribution are distinct; **saturation and special-effect handling need separate decisions**, not assumptions imported from those terms. The current cooking work/quality/hydration defaults do not silently settle preservation-specific numbers or effects.

Do not claim that a new spoilage model or canning process is already implemented, duplicate can contents for free, or silently copy every premium fresh-dish effect into an unattended recipe. Equally, preserved food need not always be poor food: both industrial provisions and actively prepared meals should have genuine uses without universally dominating one another. This direction is not a blanket industrial-cooking ban, a promise to install another mod or authorisation to change existing food stability now.

#### Eventual preservation-specific checks

When separately authorised, include a complete bulk canned-food workflow and a selected dried-food workflow in integration and demand checks. Verify food/portion/container accounting, intended nutrient/hunger conservation for cans, both intended drying losses, quality/saturation/effect decisions, and that sealed cans cannot be eaten or unpacked around the opener-or-saw requirement. Test material return/reuse/recycling and opener wear without duplication, actual storage/transport behaviour and equivalent alternate routes. Observe whether industrial provisions have useful demand alongside cuisine; technical recipe/runtime acceptance, NPC buyback or unattended throughput alone does not establish human value. These are deferred requirements, not tests run or passed.

### Broader Kaleidoscope millstone drivers

**Deferred — not approved for implementation.** Let players drive the culinary millstone with more of the animals they can find locally. The pinned Kaleidoscope Cookery 1.6.0 JAR already gives eligible unlisted mobs a default rotation speed; its speed datamap is not an allowlist. The binding code requires a living entity at least one block tall and rejects blacklisted entities, riders, and saddle-controlled mobs. Try an adult cow or sheep before widening eligibility.

No Lineage access blocker has been established. Reconsider if a required milling route is hard to access with existing drivers in the intended start area. Start with specific common ground animals that fail the height check, retaining the normal binding safeguards, speeds, recipes and outputs rather than making all mobs eligible. Before adopting a change on a shared world, verify binding, grinding, release and restart behavior in a disposable multiplayer world, including after reverting the change.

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

### Player and horse-powered Create stress

**State:** Early-game aspiration, not a claim that the new generators or their balance are implemented. Create already includes hand cranks. Create Horse Power has a 1.20.1 Forge Packwiz entry, but its inclusion in an accepted runtime and its place in progression still need verification.

Make manual and animal-powered rotation useful before self-running power without turning repetitive input into the best permanent factory strategy. All outputs should be usable **Create stress capacity (SU) at a defined RPM**, with clear input conditions and behaviour when the player or animal stops.

- **Hand crank:** Keep Create's built-in hand crank as the straightforward baseline; do not duplicate it with a new block. Use it as the reference for effort and early recipes.
- **Walking/running treadmill:** A conveyor-belt-style reskin or mechanical variant that converts the player's *forward movement relative to the belt* into rotation. Forward speed should affect output within a bounded range. Standing still, facing forward while motionless, or being carried by the belt must not generate free power; choose how sprinting, speed effects and exhaustion count.
- **Striking target:** A block the player can hit to drive a shaft. Reward actual valid strikes per second up to a cap; define whether tool type, attack cooldown and damage matter. Holding attack against a macro or abusing invulnerable targets should not create unbounded or costless output.
- **Jump-driven platform:** Convert repeated player jumps into rotation. Output should scale with actual jump height (and a completed landing or other physical work), within limits; simply holding jump or exploiting bouncing/flight should not produce infinite SU. Decide how jump boosts, fall risk and hunger expenditure enter the trade-off.
- **Horse crank:** Give Create Horse Power the same early-game treatment: accessible recipes, visible SU/RPM and realistic upkeep for a working animal. Compare sustainable output, space and care against hand cranking and player-operated machines. Do not assume its default config or recipes already fit the pack.

#### Ecology tokens for the recipes

Each proposed source should use a recognizable Overworld ingredient:

| Power source | Ecology theme | Ingredient and purpose |
| --- | --- | --- |
| Hand crank | Woodland | Planks for its wooden handle or frame. |
| Treadmill belt | Ocean/coast | Kelp for a belt-like flexible element. |
| Striking target | Desert | Sand to fill a strikeable sandbag target. |
| Jump platform | Jungle | Bamboo for a flexible springboard structure. |
| Horse crank | Grassland | A hay bale (wheat block) to represent feed for a working horse. |

These are the selected **recipe directions**, not a claim that the new devices or the horse-crank recipe already use them. The ingredient origins are thematic rather than strictly biome-exclusive: planks, sand and farmed wheat can all be obtained outside their named ecologies, and harvested kelp or bamboo can be grown elsewhere. If visiting distinct biomes must be mandatory, that requires a separate acquisition design; do not describe this table as enforcing it. Avoid rare drops or rare-biome components as early-game gates.

Progression should provide a reason to try each method: hand crank for a first workshop task, treadmill/striking/jumping as distinct active player contributions, then animal power for longer-running pre-engine tasks. Match recipes, throughput, food/stamina or care costs, and teaching/advancement cues to that arc. Active player power should remain useful when short on fuel or infrastructure, while later automatic generation earns its advantage without making the early methods mandatory chores. Multiplayer should count each participant's real contribution without duplicating power from one action.

Open choices: concrete SU/RPM curves, machine designs and animation, what movement counts as work, anti-exploit bounds, compatibility with Create kinetic networks, how horse-crank configuration and animal welfare interact with existing pack systems, and where each source unlocks. No numbers or implementation route are settled here.

### Tinkers' parts as widely usable manufacturing components

**State:** Many machines already consume Tinkers' Construct parts. Wider coverage is a design aspiration, not a claim that every product accepts parts or preserves their material identity.

**Steel follow-up — deferred — not approved for implementation.** Outside the brass plan. Leave existing steel production and uses unchanged. If later automation needs a cheaper bulk alternative, reconsider one-way steel substitution for general brass hardware and energy-intensive iron-and-carbon processing using PowerGrid’s Basin Heater. Check measured temperature and alternate steel sources before proposing a production change.

**TCon as the pack’s material authority — deferred — not approved for implementation.** Use one TCon identity for the same material across mods, extending TCon where an obtainable workshop material is genuinely missing. Follow TCon’s existing level of detail (e.g. ordinary wood); keep useful forms, native production steps and distinct building blocks. Basic Create and TCon are a shared workshop for all disciplines. A material need not occur in an industrial machine to belong: trace both what a practice contributes (metal, crystal, fibre, hide, wood) and what its own implements, garments or apparatus can use. For example, Malum already infuses soul-stained steel for its scythe while the pack closes its conventional tool recipes; Ars grows magebloom for fibre and robes. These merit assessment alongside brass, which can already be alloyed but lacks a checked part identity. Also compare Malum and Goety spirit fabric: both could fit the same binding role without making their ritual inputs interchangeable. Keep specialist abilities, acquisition costs, and unique finished objects with their native practice. The [Build 90 material unification audit](material-unification.md) distinguishes shared outputs, shared TCon part materials, operation-specific substitutes and distinctions to preserve. Check existing addon definitions and Almost Unified’s handling of same-form outputs before adding anything. Reconsider implementation if duplicate outputs or a missing material choice demonstrably obstruct workshop use, or when the freeze priority changes; preserve registered IDs and saved parts.

Tinkers' tool and component parts should be usable across a broad range of the pack's manufacturing, not confined to tool assembly. Machines, fixtures, vehicles, infrastructure and specialty products could be built from appropriately shaped parts wherever a real component relationship makes sense. The parts system should support a **wide variety of viable materials**, with recipes, casting/forming routes and interfaces that make those choices accessible and understandable; don't make one universal material the effective answer for every application.

A finished product **may** derive selected properties from the materials and parts used to make it, but it does **not have to**. Use inheritance when it creates an intelligible manufacturing choice. A product whose function is unchanged by its constituent material can simply consume the part without carrying dynamic stats. Do not automatically apply every property of every ingredient to every product.

**Replace generic machine tiers with material-property-based behaviour where it matters.** The intention is to treat Tinkers' existing material stats as the shared engineering vocabulary, or aliases for it, rather than inventing an unrelated second stat ladder. A machine's working capability, rate, precision, wear or response to loads can emerge from the relevant parts and construction instead of an arbitrary bronze → steel → advanced upgrade. A stronger frame need not improve a cutter's speed; a faster-moving part need not increase vessel capacity. Material traits may provide qualitative behaviours. Where a material-to-machine interpretation is not useful, no derived behaviour is required.

#### Material stats as machine-facing properties

These **proposed aliases** are short names for interpreting Tinkers' material data, not claims that machines already use the values:

| Tinkers' material stat | Machine interpretation |
| --- | --- |
| `durability` | Service life |
| `mining_speed` | Material removal rate |
| `mining_tier` | Workpiece hardness limit |
| `melee_attack` | Impact force |
| `melee_damage` | Impact force |
| `melee_speed` | Cycle rate |
| `accuracy` | Manufacturing precision |
| `draw_speed` | Tensioning rate |
| `velocity` | Launch speed |
| `armor` | Surface protection |
| `toughness` | Shock tolerance |
| `knockback_resistance` | Recoil stability |

Tinkers' material traits are separate from these twelve stat fields and could provide **special behaviours**. The same stat can be a base value on one part and a modifier on another: do not compare head durability directly with a handle durability adjustment, or confuse Tinkers' mining tier with a generic machine tier. A recipe should choose parts whose **actual supported stat roles** match the machine's job: heads for a drill's hardness limit and removal rate, limbs for a tensioner or launcher, plating for protective housing. Bindings and other parts with no relevant numeric stats can still be construction ingredients without pretending to determine precision or throughput. The machine-specific mapping and balance remain to be designed, but the stats themselves are intended to carry the material choices.

#### Making parts and showing their effects

- **Part Builder:** Select a part pattern and provide an eligible solid material to make a material-bearing part directly. This is the existing non-pouring path, not a basin that presses any solid into any shape.
- **Casting Table:** Place the matching sand or reusable *cast* (not a finished part), then supply an eligible molten material; the cast supplies shape and the fluid supplies material. Create 6.0.8 already registers explicit spout support for Tinkers' Casting Tables and Basins, and this pack's `defaultconfigs/create-server.toml` enables `allowCastingBySpout`. The spout checks the block's Forge fluid handler and fluid validity; it does not fill arbitrary tanks by default. The Basin generally serves larger cast outputs rather than being the ordinary tool-part press.
- **Other forming:** Pressing solid stock into eligible shapes could be an additional authored manufacturing route, not an existing universal Tinkers' recipe. Define which materials and part types genuinely support it.
- **EMI:** Show both how each eligible material becomes a particular part and how that *specific material–part combination* affects a particular machine. Display relevant input stat roles, resulting performance and trade-offs at recipe/part/machine lookup; casting recipes alone do not explain the machine outcome. Dynamic combinations may require generated displays or dedicated integration, not a claim that current EMI already shows them.

The interesting outcome is a network of trade-offs: raw-material availability, preparation and processing effort, efficiency, durability, weight, thermal or chemical limits, maintainability and recycling can favor different builds in different circumstances. Material alternatives should remain useful at different scales, from one-off hand-built equipment to repeatable factory production, without introducing free duplication or making high-end inputs categorically mandatory. If a product *does* inherit properties, represent its material choices clearly in recipes, tooltips and saved item/block state so those differences persist through placement, transport, repair and multiplayer use.

Open choices include which part forms and machines to support first, which properties merit inheritance, how material stats translate to non-tool products, how casts and assembly integrate with other mods, how equivalent parts are tagged, and how quality, costs and throughput are balanced. Broad support is the direction; an indiscriminate recipe for literally every item is not required. The [machine/material candidate index](design.md#machinematerial-candidate-index) groups inspected pack apparatus and existing upgrade systems for these decisions; it is a design inventory, not a verified acquisition graph or implementation commitment.

### Chilli and a saturation-backed health economy

**State:** Early discussion; core mechanics and numerical balance remain unsettled.

Spicy food should have a distinct dietary identity. Filling meals should fuel heightened performance and the recovery it costs, rather than merely leaving the player unable to eat for a long time.

#### Direction

- **Chilli is broader than peppers.** Culinary heat, pungency and tingling/numbing spice can include Sichuan pepper. Garlic, onion and clove contribute much less than chilli peppers. This is a food identity, not a capsaicin measurement; aroma alone need not qualify.
- **Seasoning applies broadly.** Adding spice to ordinary meals would add Chilli alongside their existing food groups. Application, item representation and division among servings remain open.

- **Trade actual HP for boosts.** Strong spice causes substantial direct damage, rather than reserving maximum HP. Mild pungency implies smaller exposure. The meal's stored food energy can fund recovery.
- **Saturation becomes the fuel for HP recovery.** Healing spends saturation, not merely checks that some is present. Time controls conversion speed, not unlimited free restoration. The zero-saturation, hunger-only natural-healing fallback would need reconsideration.
- **Other healing enters the same economy.** One discussed example converted Instant Health into roughly ten seconds of saturation delivery rather than direct HP. Ten seconds was illustrative: total yield and delivery rate both need limits. Regeneration, magic, lifesteal and other sources cannot silently remain free bypasses.
- **Nourishment and modifiers need distinct roles.** Conserving activity expenditure while still paying healing expenditure was one proposal. Faster recovery and more efficient recovery are different advantages. Stored saturation and the Saturation status effect are separate balance surfaces.

The desired loop is **seasoned meal → Chilli damage and boosts → spend food energy recovering → need food sooner**. A substantial meal can pay its own spice cost more effectively than a raw pepper. Separate restorative food can also support deliberate spice use. Healing counteracting the damage is intentional; maximum spice being free and always optimal is not.

#### Open choices

- Which boosts justify mild versus extreme seasoning? What are damage timing, scaling, duration, lethality and the role of a lasting group versus temporary load?
- What are saturation capacity, hunger requirements, conversion rate/cost, overflow and waste? Can the player eat when hunger is full but saturation is depleted? Damage alone does not guarantee the ability to eat.
- How do renewable/non-food healing, absorption, damage mitigation and damage-triggered effects interact without free loops?
- How are arbitrary seasoning, food-group inheritance and bodily recovery divided among the existing systems?

### Plant drinks: plain juices, teas and botanical brews

Compare the [drink catalogue](../../mod_source/thirst-was-taken-water-collection-and-purification/src/main/resources/plant_drinks.json) and [pack recipes](../kubejs/server_scripts/progression/plant_drinks.js) against these goals. Only gaps in coverage, preparations or effects remain proposals.

One coherent plant-drink system should cover fruit, berries, leaves, herbs, flowers, vegetables, roots, grains, coffee, cocoa, sap and suitable otherworldly botanicals. Every fruit gets a plain juice and a brewed specialty. Existing teas, milkshakes, cocktails and specialist benefits retain distinct identities rather than being erased by normalization.

#### Drink roles

| Role | Meaning |
| --- | --- |
| Hydration | Untreated/dirty water, with its penalties |
| Hydration+ | Purified water and plain plant drinks whose extra value is nutrition, calories or sugar |
| Buff | A distinct functional effect: healing, cleansing, protection, an ability or a specialist action |

Contents determine role, not vessel, workstation or the fact that a drink came from a keg. Nectar amplification alone does not turn a juice into a Buff drink. Milk and honey remain Buff drinks through cleansing, even though they are outside this plant-led expansion.

Safe plain juices do not inherit healing, cleansing, potion effects or chorus teleportation. Those benefits belong in separately named brewed specialties. Not every leaf or seed needs an artificial “juice,” but unpleasant is not unjuiceable: onion, garlic, potato and kelp juice are deliberate inclusions. Milk and honey can remain ingredients; plant-led does not mean every mixed drink is vegan.

#### Production model

| Preparation | Intended process and yield | Remaining distinction |
| --- | --- | --- |
| Hand juice | One standardized edible portion and a bottle → one 250 mB plain juice | Ordinary juicy fruit needs no mandatory water, sugar, starter or cooking |
| Create juice | Same portion, mechanical press over a basin → 250 mB | Automation rather than a yield multiplier |
| Bottling/emptying | One serving ↔ 250 mB and the appropriate vessel | Conserve volume and return vessels once |
| Fresh tea/infusion | Water and leaves/herbs/flowers, heated steeping | Kettle or cooking-pot identity, not everything in a keg |
| Primary fruit brew | 1,000 mB juice and a common safe starter flower → 1,000 mB named brew | Eight minutes at temperature band 3 was the selected direction in later source descriptions |
| Developed tea | Prepared tea and further brewing inputs | A reason for the extra stage; retain kombucha's identity |
| Specialist brew | Named base and exceptional agent | Explicit unusual/cursed preparation, not a silent common-recipe substitution |
| Secondary brew | Existing specialty, extra agent and keg time | Four additional minutes was the starting direction, not an automatic upgrade for every drink |

Whole fruits, small berries and slices need comparable edible portions, not blindly identical item counts. Grain/seed milks and starch-based alcohol retain appropriate processing rather than being renamed raw juices. “Brew” includes steeping, infusions, cordials and developed preparations; it is not proof of alcohol or literal yeast fermentation. Booze is explicit per drink.

#### Agents

- Ordinary non-harmful flowers form an interchangeable common starter pool; the fruit determines the result.
- Wither rose belongs in explicit death-themed specialties such as Grimberry Rush, not the common pool.
- Chorus flower belongs to the chorus specialty.
- Nether wart and crimson/warped fungi can have selected secondary or unusual preparations, not universal advanced-brewing requirements.
- A few magical/dimensional recipes can justify specific magical flowers.
- A flower used as someone else's starter does **not** grant its own infusion's effect.
- No mandatory new yeast, mushroom or sugar input is needed for ordinary fruit brewing. The flower convention replaced an earlier brown-mushroom idea.

Cooked or steeped vegetable preparations can coexist with raw juices. Plant milks should follow available ingredients, not invent almond, oat, soy or coconut stock just to fill a category. Multi-base alcoholic drinks such as Salty Folly and Saccharine Rum retain a place even without a single-plant row. Brief Nausea for unpleasant juice remained a possible drawback, not a settled effect.

#### Remaining design questions

- Complete ingredient coverage and aliases, including borderline produce, torchberries, magical plants and mixed drinks.
- Final names, serving sizes, nutrition/Nectar doses, hydration, quenching, drawbacks and intentional alcohol. A repeated specialist effect is preferable to a forced new mechanic.
- Cleansing, mana and blink behavior under fractional sipping: one completion action, not a full action per sip. Short effects need to remain useful at real drinking cadence.
- Safe passive handling of existing orange/lemon cleansing and other bespoke actions. Check passive-slot compatibility separately.
- How old specialist juices become distinct plain/brewed preparations without duplicate effect shortcuts. The later source direction chose a fresh-world catalogue rather than promising legacy identity compatibility; existing inventories and paid reserves were not to be bulk-rewritten.
- Reconcile direct-healing specialties with the proposed saturation economy if that separate idea is adopted.

### Loot: worthwhile, table-owned exploration rewards

**Critical — enjoyment blocker.** The user reported four problems during Lineage preparation, each of which undermines the incentive to explore. These are not results from the friends' playtest. Specific offending sites and causes are unconfirmed.

| Reported problem | Impact | What to change and check separately |
| --- | --- | --- |
| Full chests with nothing useful | Sorting costs more than the haul is worth. | Identify duplicate additions and low-use clutter. Compare occupied slots with what a player would take and what they could actually do with it. |
| Nearly empty chests | Searching or clearing a site can feel wasted. | Trace lost rolls and small quantities. Check the worst ordinary outcomes for each role after filters; distinguish a single valuable find from an actual dud. |
| No compelling finds | Little reason to make another trip. | Name a desirable existing find and why it matters at the expected stage. Check its chance across a visit and whether it motivates a trip even after basic equipment is secured. |
| Little connection to the location | Destinations feel interchangeable. | Give each site a recognizable purpose. Compare unlabeled hauls: could a player tell where they came from and choose where to go for a particular find? |

**Overworld follow-up — preliminary testing, not the friends’ world.** Players reportedly favour exploring. **Critical — enjoyment blocker:** (1) explorers need usable Tinkers’ tools away from the workshop; verify the expanded field-equipment assignments yield repairable tools after filters. (2) Long trips need more worthwhile loot without sacrificing pristine wilderness; measure empty-handed visits and useful take-home stacks per surface trip, not just container counts. Compare existing multi-container destinations first, preserving manufacturing gates and personal loot. Whether the problem is distance, payout or both remains open.

**Wilderness glyphs and the first spell book — approved acquisition fix, not gameplay-qualified.** The [Novice Spell Book](../kubejs/server_scripts/compat/retained/refactor__balance__127_ars_manuscript_progression.js) uses three paper between six Archwood planks. Discover individual Tier I glyphs, never books, in [shared wilderness supplies](../scripts/loot/README.md#reward-plan). The same roots also serve village and campsite stock. Target several finds per toolkit; independent form and effect rolls allow occasional pairs. No starter unlocks, Harm, Ignite, Amplify, AOE or Tier II Pierce. Keep Break’s bronze-head inscription. Check first casts, trading duplicates, environmental combat, ore drops and protected blocks with two players. Reverting recipe and reward data affects future crafts and rolls, not existing items or learned spells. No new registries, structures or saved data.

**Magic acquisition — Critical - enjoyment blocker (owner report during preparation).** The goal is to start as a mage rather than first pursue an unrelated playstyle. The retained baseline required Refractory Alloy for the book and parchment for inscription, with no starter glyphs or glyphs in exported loot tables. Changing only the book would leave a new mage without a spell. Check both paths in play: assemble a first working spell through exploration, then inscribe a chosen glyph without having to build an Ars manufacturing chain. This is not a friends’ playtest result.

**Introductory magic — approved scope, in source; pack play pending.** Includes acquisition, glyph origins and inscription, Blood Magic access and LP, and the per-life peak XP correction. Preserve advanced discipline gates. Defer work on the [major manufacturing targets](#major-manufacturing-targets), including the wider lichdom overhaul. Move all proposed Goety spirit conversion and balance work to the deferred lichdom and remote presence plan, not this patch.

**Lichdom and remote presence — separate endgame plan, deferred — not approved for implementation.** Let a player project into one of several undead bodies stationed around the world while their original body remains vulnerable. Move control, not items: a vessel uses local equipment and leaves its inventory where it stands. Explore mutually exclusive uses of the same Arca bond: concentrate it in the original body for Goety’s personal protection or distribute it across prepared vessels for remote presence. The choice should be visible in the ritual and persist after returning home, not switch freely when threatened. Revisit if the two paths feel unrelated or one makes the other redundant. A schematic drone is a separate possible use of the same [possession prototype](https://github.com/good-content-modpack/remote-control-possession-core/blob/main/REPORT.md), not a prerequisite for lichdom. The experiment demonstrated same-dimension control and return, not inventory isolation or production body handling. Revisit after the freeze or if travel demonstrably prevents friends from joining distant activities. Start with one same-dimension vessel; verify local inventory ownership, origin injury and final death, vessel loss, disconnect and restart recovery before considering multiple vessels. Keep freight and physical expeditions necessary. **Mobile bases — deferred, not approved for implementation.** A friend could carry a prepared vessel on an expedition, or a Create train could deliver several players’ vessels and local kits together. Revisit if distant groups want to join one another without bypassing freight. Start with dormant cargo and deployment at a stop, not possession in motion. Check that assembly, unload and disassembly preserve exactly one vessel, binding and inventory.

**Slate-based glyph inscription — approved early magic change, in source.** Of 106 reviewed glyphs, 105 now use a physical catalyst and one matching specimen at 27/55/160 XP. Conjure Terrain joins Conjure Water and Rewind in quarantine: the installed implementation places permanent terrain without consuming it. Use one tradeable Tier I Blank Slate as the writing surface, not an additional payment alongside parchment or duplicate proof. Keep the distinctive costs in thematic ingredients and XP. Harm takes a Heart Fragment, a bone, a Blank Slate and 27 XP at the Scribe’s Table. Check whether a new group can obtain its first heart and altar without forced deaths or a long workshop detour, then supply several inscriptions per visit. Revisit if advanced Ars infrastructure still blocks introductory inscription. Verify advanced gates separately before expanding; avoid cheapening unrelated slate uses. Prefer mundane objects for grammar and other disciplines for effects (e.g. Motion Spirit for movement). Avoid generic Ars prerequisites. Draw from the pack’s fruit trees, preparations and wildlife first. Avoid making players use Ars to procure a specimen for learning Ars. No Wilden drops or Ars fruit are required. Check indirect dependencies too. Keep Ars equipment and specialist hybrids separate.

#### Centralization plan

**Remaining scope — approved exploration reward overhaul.** Resolve external contributions and missing table references where they prevent [location-based reward authoring](../scripts/loot/README.md). Keep substantial destinations distinctive without changing unrelated drops, progression gates or existing inventories. The four reported problems remain open until actual expeditions show improvement.

#### Centralization acceptance

- **Coverage and parity.** Report managed, baseline-only, excluded and unresolved consumers separately. A table count alone does not prove full control. Compare [loaded definitions](../test-support/forge/src/main/java/com/goodcontent/playtestsupport/EffectiveInventory.java), modifier order and actual opens against the same pinned baseline in disposable worlds. Include generated sites, carts and barrels. Preserve items, counts, odds, conditions, NBT, map functions, intentional empties and all existing progression restrictions.
- **Protect multiplayer and saves.** Check two real players' independent Lootr inventories, removal, reopen and restart, not whether random results differ. Verify no progression leaks, added rolls on helpers, changes to intentional failures or material opening-time regression. Existing rolled, prefilled and cached inventories stay untouched; unopened containers and new personal rolls can use the new definitions. Keep IDs stable, back up before deployment and revert the pack to stop future changes. A pack revert cannot undo rolls already made; retain the matching save backup for recovery. No world reset.

**Overhaul acceptance:** compare complete expeditions and actual hauls against the Build 131 baseline for all four reported problems, including low-end results and repeat visits. Substantial sites need a reason to explore; not every individual container has to pay. Progression exceptions remain out of scope.

#### Separate proposal: magical loot

**Mods — deferred — not approved for implementation.** Mods are magical loot that players bind into their bodies, either as additions or as replacements for body parts. Smallest useful scope: two place-specific finds with different abilities that compete for the same bodily site, rather than another tier of stat bonuses. Preferred death rule: bound mods die with the host and are destroyed, not dropped. Unbound mods follow ordinary item retention. Respawn restores the ordinary body, not a prepared slot. For an arm replacement, removal is easy; fitting the mod while one-handed is hard. A restored arm can feel unwelcome because the player has to manage that one-handed interval again. Make the loss clear before binding. Defer this new system during Lineage preparation; revisit if players report that expedition loot stops offering interesting choices once equipped.

### Reach-based melee recalibration

**State:** Previously chosen direction, not activated balance. The old catalogue described missing complete measurements and unresolved coupling to alternate attacks. This is a Tinkers' melee proposal, not a balance pass for every native Epic Fight or Weapons of Miracles weapon.

Use actual damage-weighted reach in ordinary grounded mainhand combos to select relative melee output, with Sword at 100 and a continuous 80–120 range. Shorter-reach chassis receive higher output; longer reach trades some output for safety. Slow swings keep their per-hit compensation through speed normalization, not a second speed-derived tier adjustment.

For strike reaches `r_i` and frozen pre-retuning damage weights `d_i`, effective reach is:

`R = sum(r_i × d_i) / sum(d_i)`

With Sword reach `S` and roster endpoints `Rmin`, `Rmax`:

- Below Sword: `100 + 20 × (S − R) / (S − Rmin)`.
- Above Sword: `100 − 20 × (R − S) / (Rmax − S)`.
- Equal reach gives equal tiers; all-equal reach gives 100 throughout.

The intended melee reference would return to the former same-material Sword scale, rather than the legacy 0.9 scale. Ranged budgets remain separate. Throws, charged Bonks and other coupled alternate attacks should not accidentally gain or lose their own established damage budgets; compensation must not alter projectile velocity merely to change damage. Native Pierce/Estoc armor interactions need their actual models rather than the older approximate coefficients. The Minotaur Axe sprint signature stays an explicit exception.

The unresolved design inputs are actual connecting reach across the roster, special-model integration and item-scoped alternate-damage separation. Weapon names, model size or an old tier are not measured reach. Dash, air, mount, skills, charges, casts, throws and optional dual variants are outside the proposed neutral-melee comparison.

### Fixed-location forage extensions

**First-party fruit-tree integration — deferred — not approved for implementation.** For recognizable bark through the whole crown and distinct silhouettes, consider owning the thirteen core DT families, branch models, shape pools and tree-specific harvest/propagation rules together. Reuse Fruits Delight foliage, products and vanilla wood drops. Keep berry fields and unrelated forage separate. Replacing the addon changes registry and root storage assumptions; the approved trunk fix does not require it. Revisit if fruitless trees remain hard to identify in realistic stands or after stabilization. First prove a pear beside ordinary birch, including multiplayer harvest and replenishment across reload/restart, without duplicate worldgen or lost production credits, in a disposable world.

**Optional tree coverage.** Verify native harvesting, growth and propagation restrictions for saguaro and ancient trees, and for coconut only where its provider is present. Distinguish food placement from germination and protected saguaro origins from unrelated mega cacti. See the [qualification record](../../mod_source/dynamic-trees-and-fruits-delight-wild-fruit-trees-and-berry-bushes/docs/playtest-qualification.md).

A separate unresolved yield choice was whether mature off-origin source-marked crops should occasionally return a second propagule. Older prose mentioned a ten-percent chance, while the recorded implementation returned exactly one. Neither historical sentence settles the desired rule here.

### Lineage endgame: entropy caching and Condemnation

**State:** Durable endgame concept. The old documentation identified no complete entropy economy, Condemnation system, authored curse roster or curse-specific assets. World succession and the Condenser were foundations, not this finished loop.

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

**Deferred — not approved for implementation.** Generate a separate Good Content world, hand-build a working station into the terrain and bound the playable area around it. The station need not be in space. Give each map its own visual and technological identity by choosing which parts of the pack furnish daily life. The crew might deliver supplies by exposed catwalk on a dieselpunk sea fort or by candlelit procession through a mountain abbey. Choose each location for its distinct in-world boundary and the decisions it creates: an island makes the crew budget for a return crossing; at a fortress under modern drone siege, the walls still stand but open sky is the boundary. A Maunsell Sea Forts–inspired cluster puts departments in separate towers linked by exposed catwalks. Even carrying supplies to the infirmary becomes a crew decision. A lost bridge should force improvisation, not strand a player for the rest of the shift. A possible siege variant replaces fighter planes with hostile Valkyrien Skies zeppelins: a slow, visible threat gives the crew time to argue over what to save. Revisit moving craft only if multiplayer can handle them alongside structural damage. Let crews decide when to risk a trip outside as reserves dwindle and emergencies escalate. Start with overlapping jobs, one recoverable power outage and scarce supplies that force a choice about what to keep running. The fun is in well-intentioned mistakes: one crew member’s improvised fix should give someone else an interesting, recoverable problem without requiring a traitor. Revisit after Lineage stabilization, once we can trace how the pack’s systems interact in multiplayer: what fails, who notices, and how another player can put it right. Require a crew to finish short-handed after a disconnect, rejoin or server restart, and restore a clean shift without touching Lineage saves.

**Stuck — deferred — not approved for implementation.** A workplace accidentally stored with its crew inside an AE2 Spatial Storage Cell. The boundary is the exact cut through the building. With no countryside to scavenge, decide which rooms to dismantle to keep the others running. Revisit alongside station shifts only if the crew can recover from a disconnect or restart without anyone operating the cell from outside.

### Valkyrien Skies: physical motion and spacecraft

**Physical spacecraft transfer — deferred — not approved for implementation.** A pilot should be able to take a connected vessel, passengers and cargo between worlds without splitting the assembly or losing state. Revisit if existing rocket travel cannot support the intended journeys. Require safe arrival, multiplayer synchronization and recovery after an interrupted transfer.

**Deferred — not approved for implementation: dark-to-planar world approaches.** The goal is for space to feel dark at a distance and for an approaching pilot to encounter an infinite world plane without a visible gate. Geometry is unresolved: six infinite planes can enclose a box, but only finite patches of those planes bound its interior. Do not treat the box as a settled layout. Revisit if gate-based approaches undermine the feeling of piloting to another world.

Vehicles and moving contraptions should have understandable sources of motion and Newtonian responses, including equal-and-opposite reactions. Player-built spacecraft would use that same physical model, replacing Creating Space's spacecraft rather than maintaining a disconnected second flight system.

- Engines provide power; wheels, propellers, control surfaces, thrusters and mechanisms apply forces through contact, a medium or expelled reaction mass. Power alone is not thrust. Internal mechanisms cannot accelerate an isolated craft's center of mass for free.
- Pushing, towing, docking, collisions and mounted mechanisms produce corresponding reactions. Momentum transferred to terrain, air, water or exhaust can use practical approximations without simulating every particle.
- Mass, inertia, force locations and torque matter. Loads change acceleration; off-center thrust rotates a craft; braking and attitude changes need physical means.
- Craft coast without unexplained stopping, drag or reactionless steering. Vacuum propulsion uses appropriate finite propellant/reaction mass; atmospheric propellers and aerodynamic control surfaces do not work in vacuum without a separately justified mechanism.

Open choices include simulation limits, controls, explicit supernatural exceptions, construction, atmosphere/space transitions, gravity, travel scale, persistence and multiplayer behavior. **Orbital simulation is unresolved**, not assumed. Replacing Creating Space spacecraft also leaves a separate decision about its non-spacecraft content and existing progression dependencies.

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

### Hydrology: complete and integrate finite water

**Deferred — not approved for implementation.** Finite extraction and river currents are not conserved water volume. Reconsider simulation if dams, drainage or pumps need behavior that the current extraction rules cannot provide.

The intended water system should make finite bodies behave as accounted-for volumes: downhill flow, connected-level and pressure equalisation, real damming and drainage, and meaningful interaction with excavations and future pumps. The ordinary vanilla water view should follow a server-owned volume ledger; one block equals 65,536 integer quanta internally, while rendered/block fluid levels remain coarser. Only **proven natural ocean connections** may act as unquantified sources or sinks at sea-level head. Unknown terrain must remain unresolved rather than silently supplying or swallowing water, and simulation must not generate distant chunks merely to discover an answer.

#### Generated rivers and responsive currents

Use world generation for channels and let currents respond to player edits. Flow-driven terrain erosion, sediment transport and deposition are no longer goals. Before any adoption, assess old/new chunk seams, existing rivers and settlements; do not enable replacement generation on an existing world without a transition plan.

Completion requires, at minimum:

- **Native scale and ordinary terrain:** demonstrate the 4,096-cell sheet and measured full-server latency under realistic terrain and edit loads. Agree on a latency budget before qualification.
- **Safety and continuity:** preserve exact conservation, ocean exchange accounts, pending water and hydraulic provenance across real chunk unload/reload, edits and normal restarts without force-loading/generating terrain. Corrupt or incompatible existing saves must refuse safely; any player-world migration needs an explicit design, not guessed water origins or a reset.
- **Supported interactions:** deliberately qualify or safely reject waterlogging, sponges, freezing/melting, pistons, block displacement, entities and modded pumps, pipes, tanks or machines before calling the system pack-compatible. The current narrow guards for selected unsupported actions are not general integrations. Future water-related mechanics should participate in the ledger instead of duplicating or deleting water.
- **Pack adoption:** establish compatibility and a world-transition policy before qualifying an exact distribution. Isolated tests do not replace Smoke or Soak.

Open design choices include the desired scope beyond first-support water, visual/physical fidelity, water-machine interfaces, acceptable simulation cost under large bodies and edit storms, and whether/how the Abyssal City hydraulic loop should use the same foundation. The Dynamic Waters experiment does **not** authorize changing the finite-water qualification contract, deploying to the pack or promoting old evidence.

### Optional late-game threats

**State:** Aspirational, not implemented by the current world-succession system.

Players can opt into serious late-game threats capable of ending their world in exchange for powerful rewards. These should pose meaningful risks to survival, settlements and infrastructure, rather than merely increasing enemy stats. Taking on greater danger should offer greater rewards, with the stakes clear before players commit.

The specific threats, rewards, activation and consent rules, and consequences of victory or world loss remain open design choices. No particular currency, reward formula, named system or cross-world persistence mechanic is prescribed.

### Better plastics and connected chemical industries

**State: deferred — not approved for implementation.** The ChemLib-dependent PLA/PP chains are retired; Tinkers material registrations remain only for save continuity. PneumaticCraft's native plastic remains. For the [industrial proposal](audits/industrial-manufacturing.md#optional-pneumaticcraft-and-plastics), treat it as plentiful after setup and offer cheaper or better alternatives for shared industrial parts, never a unique required feedstock. This does not reopen custom chemistry. The smallest useful future scope would be a verified, obtainable polymer input and one useful native-compatible part, without a new chemical complex. Reconsider only if friends' playtest evidence shows a meaningful progression blocker that cannot be addressed through native plastic or a smaller fix; recycling, printing and the wider connected-chemical-industry aspiration remain deferred.

Plastics should be materials made through understandable chemical processes, with different feedstocks and polymer properties—not a single generic oil-to-plastic recipe. A player might refine or ferment feedstocks, make monomers or resin precursors, polymerise or cure them, then choose how to shape the result. Recovered feedstocks and recycled scrap should have deliberate costs and limitations rather than becoming free loops.

- **Casting:** Where a polymer can be processed as a melt, route molten plastic through a spout into compatible Tinkers' Construct casts to form parts. Define which materials and casts qualify, melt/processing temperatures, cooling or curing, required volumes, and whether casts survive reuse. Not every resin is remeltable: thermosets and light-cured materials need distinct processes rather than pretending they behave like thermoplastics.
- **3D printing:** Printers consume suitable filament, pellets or printable resin, plus power, time and any necessary supports or finishing inputs, to produce shaped parts. Printing should offer different geometries, small-batch flexibility or precision—not a universally cheaper substitute for casting. Layered deposition and light-cured resin printing need not share the same feedstock or machine behavior.
- **Material identity:** Different polymers can trade toughness, flexibility, chemical resistance, heat tolerance and insulation. Fibres, rubbers, coatings and adhesives can share upstream chemistry without all becoming the same item. Outputs and byproducts must conserve material across fluid, cast, printed and recycled forms.

Chemistry spans the classical branches—organic, inorganic, physical, analytical and biochemistry—but these overlap rather than forming five isolated tech trees. Organic chemistry is broadly carbon-compound chemistry; polymer chemistry crosses organic synthesis, physical/materials chemistry and sometimes biochemistry. PLA, for example, can connect biological feedstocks, organic intermediates, polymer processing and material properties.

Organise gameplay primarily around **interconnected production families**, not academic labels: petroleum refining and cracking; organic synthesis; polymers, rubber and fibres; industrial biotechnology; inorganic acids, alkalis, salts and fertilisers; electrochemistry; metallurgy; ceramics and glass; industrial gases and syngas; and specialty chemicals such as silicones, fluorochemicals and catalysts. Analytical chemistry can make identification, purity and quality control meaningful across these families, while environmental chemistry can give waste treatment and recovery a purpose. The families overlap in feedstocks, apparatus and outputs.

A mature chemical complex should share gases, acids, solvents, catalysts, intermediate chemicals and recycled byproducts instead of being ten disconnected recipe lines. Industrial inorganic and gas chemistry are promising backbones: sulfuric acid could serve fertiliser production, metal processing, petroleum refining and cellulose chemistry; hydrogen and syngas could link fuels, ammonia, methanol and polymer feedstocks. Cross-industry dependencies should reward integration without forcing every product through the entire complex.

Open choices include the first useful polymer roster; real versus simplified reaction steps; how purity and yields affect play; safety and waste handling; compatibility with existing mod fluids, Tinkers' casting and machine recipes; and whether printed parts gain any unique function. The [machine/material candidate index](design.md#machinematerial-candidate-index) identifies possible consumers of cast or printed parts, including existing tier and upgrade systems; none has a validated polymer-part integration. No specific recipe, machine integration, property balance or progression gate is settled here.

### Provenance

The Valkyrien Skies, Threads, Abyssal City, plant drinks, Chilli, loot, melee reach, fixed-location forage and lineage aspirations were recovered from modpack history, including commit `6004642691c0`. The plastics and chemical-industry direction above was added later. The social-goals section records the 2026-10-28 discussion, its clarified shared Create/Tinkers foundation, the proposed asynchronous player market and a dated implementation comparison; it is not a report of observed social outcomes. Links above point to separate work-in-progress directories and notes, not to accepted pack features.

## Machine/material candidate index

**Design inventory, 2026-10-28; not an implementation or survival-acquisition report.** This is a *family-level* index of machines, powered apparatus, processing multiblocks, vehicles and infrastructure in the pack that could inherit Tinkers' material-bearing parts or have an existing tier/upgrade replaced. Variants of the same mechanism are grouped; decorative blocks, ordinary storage furniture, weapons, armour, and non-machine creatures are not individually enumerated. The scope includes the 244 `mods/*.pw.toml` pack inputs, the 50 local custom-mod JARs visible during the inspection, their cached upstream JAR language/registry names, pack scripts/configs and selected local sources. A named upstream block is **not** proof that it is obtainable, active in a previously accepted ZIP, or appropriate for replacement. A runtime recipe/registry and owning-mod behavior audit is still required before implementing any entry. This document does not activate sibling-source-only mods.

Read with [Aspirational features](design.md#tinkers-parts-as-widely-usable-manufacturing-components), [Progression](progression.md#progression), [Balance policy](progression.md#balance-policy-register), [Content ownership](world-and-player.md#content-ownership) and [Crafting policy](progression.md#crafting-graph-policy). The proposed material vocabulary is **Tinkers' existing stat roles and traits**, applied only to relevant part types; do not equate mining tier with a general machine level or invent physical properties that those stats do not represent.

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
| Future spacecraft parts | Materials and propulsion remain design questions for later Spaceflight work; the available source baseline is feasibility-only and supplies no survival flight route. | H |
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
