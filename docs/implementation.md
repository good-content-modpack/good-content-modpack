# Implementation, ownership and performance

## Custom Mod Workspace

**Good Content** uses descriptive standalone mod names, not a default “Better” or “Good” prefix. Use matching lowercase kebab-case repositories, e.g. **First-Person Particle Culling** → `first-person-particle-culling`. See [display name mappings](custom-mod-name-proposals.csv) and [repository mappings](good-content-repo-renames.csv). Check `git remote get-url origin` for the actual owner and repository; proposed targets may differ.

Worklane checks out [Good Content](https://github.com/good-content-modpack/good-content-modpack) at `/home/dev/good-content-modpack` and independent custom mods at `/home/dev/mod_source/<checkout>`. Keep `mod_source/` beside the pack, never inside it. Use the canonical repository slug for each checkout and artifact base name. See `gradle/active-custom-mods.json` for build dependencies and runtime IDs. The Good Content namespace migration requires matching clients and servers and a fresh world. There is no automatic conversion of older saves or configurations; keep them with their original build.

### Build And Deploy

**For PT builds and qualification, start with the [operator runbook](releasing.md#start-here).** PT builds and checks freeze committed sources and stage providers in private checkouts. Do not manually deploy JARs into the live pack as a PT preparation step. The instructions below describe individual repository work and the separate flag-only route.

Run the listed validation and staging command from the custom-mod repository. `stageRuntimeJar` writes the deployable reobfuscated JAR to the canonical `build/libs/` path shown below.

Copy that JAR into `../../good-content-modpack/mods/` only when deployment is explicitly requested, removing a superseded version of that custom mod. Do not deploy development-mapped or sources JARs. Repository-local validation alone does not authorize deployment, packaging or pack-level testing.

For ordinary pack implementation changes, run `./gradlew test` and `git diff --check` as relevant. Local verification is separate from Smoke, Overworld Tele Soak, full Tele Soak and fresh-distribution acceptance; none automatically runs all source-repository suites. Packwiz refresh belongs only to explicit fresh-distribution preparation after deployment settles.

Bare `./release.main.kts` prints help. Use `./release.main.kts --runtime-tiers none` for [flag-only packaging](testing.md#fresh-distributions-explicit-optional-runtime-tiers) without runtime tiers. For a real all-source rebuild on the non-strict route, set `BC_RELEASE_FORCE_REBUILD_ALL=1` and supply the nonshipping ChemLib Hazards and Celestial Events API fixtures described there. That does not select [strict `--fresh-source-plan` qualification](testing.md#strict-qualified-fresh-source-candidate) or [independent visual review](testing.md#independent-visual-tier-optional-separate-invocation).

Cooking is retired. Candidate archives must exclude its old JAR; never mix it with the replacement owners. Historical pass-through evidence never qualified Cooking gameplay or World Condenser. The current source route rejects `--use-bundled-mods`. There is no `--skip-tests`, legacy Debug selector or targeted-release bypass.

The machine-readable active set is `gradle/active-custom-mods.json`. Its `dependsOn` graph orders typed providers before consumers; existing bundled providers seed release staging, and newly staged active providers replace them before consumers build. Optional compile-only fixtures can be supplied through `BC_RELEASE_COMPILE_FIXTURE_DIR`; they are recorded build inputs, never implicitly activated or deployed. Celestial Events is no longer active. Fonts, Spirit Commerce and World Management still compile against its optional API; use the [nonshipping fixtures](testing.md) rather than restoring the runtime mod.

Standalone `./test.main.kts smoke` and `./test.main.kts overworld-tele-soak` consume existing packaged artifacts and never build, deploy, refresh or package. The old Dev/Dist/Debug selectors, queue and scenario targets are removed. See [testing](testing.md#smoke-overworld-tele-soak-tele-soak-and-fresh-distributions) for the lifecycle and evidence contract.

### Reproducible Build Bootstrap

Every repository owns its official Gradle wrapper and a distribution SHA-256. Use `./gradlew`;
neither a global Gradle installation nor another checkout supplies the launcher. Java 17 is selected
through toolchain discovery, not a machine-specific installation path.

Typed provider consumers accept `BC_CUSTOM_MOD_JAR_DIR`, an explicit directory containing canonical
runtime artifact filenames. A blank override or missing required JAR fails during configuration;
it never silently falls back to another directory. With the variable unset, ordinary local builds
retain the canonical sibling `build/libs/` convention. Release builds pass their own staging
directory, which contains both reused and rebuilt providers in dependency order.

Repository CI checks out `good-content-modpack/good-content-modpack` as `good-content-modpack`. Use the **local checkout** column below for
`--repository`, provider dependency keys and artifact identities. In the Threads provider pins,
`github` is the remote owner/repository and `repository` is the stable checkout key.

The Python 3.11+ helper `.github/scripts/prepare-provider-jars.py --pack-root PATH --repository NAME --output DIRECTORY`
validates the provider closure, Packwiz SHA-256 entries and bundled source identities. It does
not build or download missing JARs. A checkout of current `main` alone cannot supply them.
Workflows need a reviewed immutable baseline (a pinned commit or `BC_CI_PACK_REF`) with the
required helper, matching inventory and provider artifacts. Updating the remote URL does not
qualify an old baseline for a newer API. Do not replace pins with a floating branch.

Plugin selectors are pinned to the versions resolved during hygiene remediation. RPG Stats and
Systemic Salience retain their previously resolved `1.2.0.7-dev-SNAPSHOT` Parchment plugin to avoid
an unrequested toolchain change. Snapshot content and full transitive dependency locking/verification
remain reproducibility limitations requiring a separate reviewed change.

CI Kotlin is SDKMAN-managed `2.2.21` under `$HOME/.sdkman/candidates/kotlin/2.2.21`, activated by
`source "$HOME/.sdkman/bin/sdkman-init.sh" && sdk use kotlin 2.2.21` and exposed through
`$HOME/.local/bin`. Pack workflows use Packwiz `v0.0.0-20260906154125-ef87d964f8cb`, matching the
workspace inventory. Heavyweight workflow steps invoke `test.main.kts` and acquire its normal lock;
they are manual-only and are not a routine consequence of a hygiene change.

### Reflection Boundary

Custom Java and Kotlin source must use typed APIs, Forge events, or narrow mapped Mixin
accessors/invokers. Runtime reflection remains a source-ownership concern for narrow diagnostic adapters and their direct tests. The pack no longer scans all sibling checkouts or bytecode as a release prerequisite; regression and API-boundary checks belong to the owning repositories.
Optional integrations use explicit loaded-mod and supported-version guards. Missing optional mods
remain inert, while API drift in an expected pinned integration is a visible validation failure.

The fresh-dist flow also performs a local-only source revision check before building. Each bundled
custom JAR records its repository, mod ID, and source `HEAD` in
`META-INF/better-content-source.properties`. The release evidence reports whether each local
checkout is unchanged, changed, or based on a legacy JAR without an identity. Production input fingerprints detect dirty runtime changes as well as committed revisions; test-only edits do not require a runtime rebuild. This check never fetches, pulls, merges, or contacts a remote. Exported source trees without `.git` use an explicit `source-snapshot-sha256:<production fingerprint>` identity instead of claiming a Git commit. Their production files are enumerated directly, excluding build/cache/test/runtime-evidence trees; missing or incomplete source trees fail closed. Snapshot identities do not satisfy the strict qualified fresh-source contract. Source-identical annotated JARs are reused; changed or legacy JARs are staged without an implicit verification sweep, and every staged release artifact retains source metadata.

### Canonical Active Inventory

Maintain [Custom mod origins](custom-mod-origins.md) alongside the active manifest. It distinguishes original projects, maintained forks and unresolved source histories.

The next-source candidate has **52 custom projects** (51 shared and one client-only) in `gradle/active-custom-mods.json`. Nuclear Engineering is restored with Industrial Heat and ZeroCore. Seasonal Daylight and Mining Lamp remain removed. Arena Trials, Buried Encounters, Celestial Events and Exploration Load Control remain outside the runtime. The seasonal sky clock no longer adjusts the daylight fraction or extends the day; do not reset the Serene Seasons calendar. Keep the nonshipping Celestial Events API fixture for the three consumers above. This is not a save migration or a qualified distribution. Keep prior builds and full backups together. Do not load an existing world with missing reactor blocks, fluids, inventory items or encounter state without a recovery review on a copy. Electrochemistry and Arena Trials were removed from the active checkout on 2026-11-17 at the user's request; their source repositories and previous distributions are preserved. Only the Electrochemistry JAR and its two recipes are retained under Packwiz-excluded `disabled/electrochemistry-arena/`. This is not an existing-save migration: do not load a save with reserved Electrochemistry inputs, its registered fluids/items, Arena blocks/rewards or pending match snapshots without a separate recovery review. The candidate also excludes Dynamic Trees Dimension Compat, includes Seasonal Trees, and retains experimental Abyssal City. Better Spaceflight is retired; the old local JAR is kept outside the export under `disabled/better-spaceflight/` and the merged source archive is private. Creating Space 1.7.21 is a pinned third-party download, not an active custom build. Abyssal City uses `verifyGeneration` and a controlled reobfuscated output. All included source-owned JARs, including unchanged providers, require a fresh isolated rebuild with source/provider/artifact provenance for this consolidation. Finite Water and Undergarden remain excluded. No gameplay qualification, world migration or source-test result follows from manifest membership.

| Local checkout | Mod ID | Runtime artifact | Local validation and staging |
|---|---|---|---|
| [staaaaaaaaaaaack-fork-dynamic-item-load-management](https://github.com/good-content-modpack/staaaaaaaaaaaack-fork-dynamic-item-load-management) | `staaaaaaaaaaaack` | `staaaaaaaaaaaack-fork-dynamic-item-load-management-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar`; replaces upstream on both sides. ItemPhysic Lite is a separate client-only download. |
| [first-person-particle-culling](https://github.com/good-content-modpack/first-person-particle-culling) | `first_person_particle_culling` | `first-person-particle-culling-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar`; client only. Never ship the separate `-Pfixture` test driver. |
| [tinkers-construct-and-create-machine-parts-and-performance](https://github.com/good-content-modpack/tinkers-construct-and-create-machine-parts-and-performance) | `machine_parts` | `tinkers-construct-and-create-machine-parts-and-performance-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar`; Build 199 checkout cache stamp `d1cbfaebbe`, not a gameplay qualification |
| [powered-chunk-loaders](https://github.com/good-content-modpack/powered-chunk-loaders) | `powered_chunk_loaders` | `powered-chunk-loaders-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [malum-spirit-shard-trading](https://github.com/good-content-modpack/malum-spirit-shard-trading) | `spirit_shard_trading` | `malum-spirit-shard-trading-1.0.1.jar` | `./gradlew verifyFull stageRuntimeJar`; resident/settlement simulation and Player Stalls removed from the source candidate; private [better-villager-society](https://github.com/geraldsummers/better-villager-society) is a non-compiling, non-packaged preservation snapshot, not an active dependency |
| [complicated-bees-visible-foraging](https://github.com/good-content-modpack/complicated-bees-visible-foraging) | `visible_foraging` | `complicated-bees-visible-foraging-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar`; deploy with the BC Fixes build that no longer registers colony particles. Roll back both JARs together. |
| [cross-mod-fixes-and-tweaks](https://github.com/good-content-modpack/cross-mod-fixes-and-tweaks) | `cross_mod_fixes` | `cross-mod-fixes-and-tweaks-0.1.9.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [hud-notification-library](https://github.com/good-content-modpack/hud-notification-library) | `hud_notifications` | `hud-notification-library-1.0.1.jar` | `./gradlew verifyFast stageRuntimeJar` |
| [threads-discovery-cards-and-lessons](https://github.com/good-content-modpack/threads-discovery-cards-and-lessons) | `threads` | `threads-discovery-cards-and-lessons-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [the-bumblezone-seed-nurseries](https://github.com/good-content-modpack/the-bumblezone-seed-nurseries) | `seed_nurseries` | `the-bumblezone-seed-nurseries-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [smoldering-and-charred-blocks](https://github.com/good-content-modpack/smoldering-and-charred-blocks) | `smoldering_blocks` | `smoldering-and-charred-blocks-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [inventory-and-status-journal](https://github.com/good-content-modpack/inventory-and-status-journal) | `status_journal` | `inventory-and-status-journal-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [scout-your-spawn](https://github.com/good-content-modpack/scout-your-spawn) | `scout_your_spawn` | `scout-your-spawn-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [lineage-world-succession-and-inheritance](https://github.com/good-content-modpack/lineage-world-succession-and-inheritance) | `lineage` | `lineage-world-succession-and-inheritance-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` with reviewed World Axiom API fixtures |
| [automated-excavation-fuel](https://github.com/good-content-modpack/automated-excavation-fuel) | `automated_excavation_fuel` | `automated-excavation-fuel-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar`; automated digging fuel and break payouts |
| [unsolicited-advice](https://github.com/good-content-modpack/unsolicited-advice) | `unsolicited_advice` | `unsolicited-advice-0.1.0.jar` | `./gradlew verifyFast stageRuntimeJar`; visits, leaflets and starter guidance |
| [create-speed-based-train-fuel-use](https://github.com/good-content-modpack/create-speed-based-train-fuel-use) | `speed_based_train_fuel` | `create-speed-based-train-fuel-use-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [create-transmission-losses](https://github.com/good-content-modpack/create-transmission-losses) | `transmission_losses` | `create-transmission-losses-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [depth-scaled-cave-encounters](https://github.com/good-content-modpack/depth-scaled-cave-encounters) | `depth_scaled_cave_encounters` | `depth-scaled-cave-encounters-0.2.1.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [timed-dimensional-expeditions](https://github.com/good-content-modpack/timed-dimensional-expeditions) | `timed_expeditions` | `timed-dimensional-expeditions-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [deaths-door-injuries-and-treatment](https://github.com/good-content-modpack/deaths-door-injuries-and-treatment) | `deaths_door` | `deaths-door-injuries-and-treatment-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [auto-fading-survival-hud](https://github.com/good-content-modpack/auto-fading-survival-hud) | `auto_fading_survival_hud` | `auto-fading-survival-hud-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [dynamic-trees-for-hexerei](https://github.com/good-content-modpack/dynamic-trees-for-hexerei) | `dthexerei` | `dynamic-trees-for-hexerei-1.0.1.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [dynamic-trees-for-goety](https://github.com/good-content-modpack/dynamic-trees-for-goety) | `dtgoety` | `dynamic-trees-for-goety-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [dynamic-trees-for-malum](https://github.com/good-content-modpack/dynamic-trees-for-malum) | `dtmalum` | `dynamic-trees-for-malum-1.0.1.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [create-heat-pipes-and-coolant-loops](https://github.com/good-content-modpack/create-heat-pipes-and-coolant-loops) | `heat_pipes` | `create-heat-pipes-and-coolant-loops-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [immersive-weathering-chunk-catch-up](https://github.com/good-content-modpack/immersive-weathering-chunk-catch-up) | `weathering_chunk_catchup` | `immersive-weathering-chunk-catch-up-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [nuclearcraft-neohaul-fork-create-fission-reactors-and-turbines](https://github.com/good-content-modpack/nuclearcraft-neohaul-fork-create-fission-reactors-and-turbines) (private) | `fission_reactors` | `nuclearcraft-neohaul-fork-create-fission-reactors-and-turbines-0.1.0.jar` | `./gradlew check stageRuntimeJar` after Industrial Heat; use the same provider JAR as the pack |
| [oc2r-create-machine-controls](https://github.com/good-content-modpack/oc2r-create-machine-controls) | `oc2r_machine_controls` | `oc2r-create-machine-controls-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [oc2r-wireless-cards-and-relays](https://github.com/good-content-modpack/oc2r-wireless-cards-and-relays) | `oc2r_wireless` | `oc2r-wireless-cards-and-relays-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [pillager-scouts-and-hunting-parties](https://github.com/good-content-modpack/pillager-scouts-and-hunting-parties) | `pillager_scouts` | `pillager-scouts-and-hunting-parties-0.5.4.jar` | `./gradlew verifyFull verifyWorld stageRuntimeJar` |
| [player-footprints-and-death-echoes](https://github.com/good-content-modpack/player-footprints-and-death-echoes) | `footprints_and_death_echoes` | `player-footprints-and-death-echoes-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [bouquet-designer](https://github.com/good-content-modpack/bouquet-designer) | `bouquet_designer` | `bouquet-designer-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [rail-beetle-automatic-track-layer](https://github.com/good-content-modpack/rail-beetle-automatic-track-layer) | `rail_beetle` | `rail-beetle-automatic-track-layer-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [ore-deposits-and-surface-samples](https://github.com/good-content-modpack/ore-deposits-and-surface-samples) | `ore_deposits` | `ore-deposits-and-surface-samples-0.3.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [rotavision-realistic-block-physics-and-realistic-physics-block-support-preview](https://github.com/good-content-modpack/rotavision-realistic-block-physics-and-realistic-physics-block-support-preview) | `block_support_preview` | `rotavision-realistic-block-physics-and-realistic-physics-block-support-preview-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [unearthed-tillable-regolith](https://github.com/good-content-modpack/unearthed-tillable-regolith) | `tillable_regolith` | `unearthed-tillable-regolith-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [rehooked-starter-hooks-and-mob-grappling](https://github.com/good-content-modpack/rehooked-starter-hooks-and-mob-grappling) | `starter_hooks` | `rehooked-starter-hooks-and-mob-grappling-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [per-life-rpg-stats](https://github.com/good-content-modpack/per-life-rpg-stats) | `per_life_rpg_stats` | `per-life-rpg-stats-1.0.1.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [recipe-exports-and-server-tick-monitor](https://github.com/good-content-modpack/recipe-exports-and-server-tick-monitor) | `recipe_exports` | `recipe-exports-and-server-tick-monitor-0.1.0.jar` | `./gradlew build stageRuntimeJar` |
| [farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning](https://github.com/good-content-modpack/farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning) | `spices_and_seasoning` | `farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [diet-nutrition-and-metabolism](https://github.com/good-content-modpack/diet-nutrition-and-metabolism) | `nutrition_and_metabolism` | `diet-nutrition-and-metabolism-0.1.1.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [tinkers-construct-part-affixes-and-reforging](https://github.com/good-content-modpack/tinkers-construct-part-affixes-and-reforging) | `part_affixes` | `tinkers-construct-part-affixes-and-reforging-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [village-walls-and-gates](https://github.com/good-content-modpack/village-walls-and-gates) | `village_walls` | `village-walls-and-gates-1.0.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [thirst-was-taken-water-collection-and-purification](https://github.com/good-content-modpack/thirst-was-taken-water-collection-and-purification) | `water_collection` | `thirst-was-taken-water-collection-and-purification-1.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [dynamic-trees-and-fruits-delight-wild-fruit-trees-and-berry-bushes](https://github.com/good-content-modpack/dynamic-trees-and-fruits-delight-wild-fruit-trees-and-berry-bushes) | `wild_fruit_trees` | `dynamic-trees-and-fruits-delight-wild-fruit-trees-and-berry-bushes-0.1.1.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [low-and-high-yield-tnt](https://github.com/good-content-modpack/low-and-high-yield-tnt) | `yield_tnt` | `low-and-high-yield-tnt-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar` |
| [the-deep-void-the-sleeper](https://github.com/good-content-modpack/the-deep-void-the-sleeper) | `the_sleeper` | `the-deep-void-the-sleeper-0.1.0.jar` | `./gradlew test stageRuntimeJar`; review destructive encounter settings before deployment |
| [underwater-city-dimension](https://github.com/good-content-modpack/underwater-city-dimension) | `underwater_city` | `underwater-city-dimension-0.1.0.jar` | isolated `scripts/verify_generation.sh` → reobfuscated output; gameplay unqualified |
| [midgard-fork-overworld-biomes](https://github.com/good-content-modpack/midgard-fork-overworld-biomes) | `midgard`, `dtmidgard` | `midgard-fork-overworld-biomes-1.3.1.jar` | `./gradlew verifyFull stageRuntimeJar`; fresh worlds only, replaces RU and DT–RU. Keep the generated preset in sync with `minecraft:normal`. |
| [serene-seasons-blooms-and-cut-flowers](https://github.com/good-content-modpack/serene-seasons-blooms-and-cut-flowers) | `seasonal_blooms` | `serene-seasons-blooms-and-cut-flowers-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar`; the separate harvest fixture is not a runtime mod. |
| [dynamic-trees-and-serene-seasons-seasonal-foliage](https://github.com/good-content-modpack/dynamic-trees-and-serene-seasons-seasonal-foliage) | `seasonal_foliage` | `dynamic-trees-and-serene-seasons-seasonal-foliage-0.1.0.jar` | `./gradlew verifyFull stageRuntimeJar`; new-world activation pending gates |

### Manufacturing ownership and implementation status

**Current pack boundary:** the ChemLib-dependent PLA/PP acquisition and casting
routes are retired; the existing Manufacturing material registrations remain to
protect saved worlds. Earlier candidate validation notes below are historical
receipts, not claims that those routes still load in the active pack.

The active scope is part-based machine variants, replacing the broader chemistry/recovery program.
`mod_source/tinkers-construct-and-create-machine-parts-and-performance` owns crafting-time calculation and native behavior hooks. The pack
owns recipes, progression and explicit role-specific ratings. Outputs store only versioned
`machine_parts:settings`: calculated properties, output identity and material labels. Parts are
consumed normally; no retained parts, wear, refunds or qualification-transfer history are used.
Material reload changes future crafts, not existing machines. Missing/invalid settings use native baseline.

The player-facing model is [power infrastructure plus fitted parts](progression.md#power-progression-at-a-glance):
one processing apparatus can be driven by different energy systems, while its crafted properties remain
independent of the source. This documentation framing changes no recipes, registry IDs, save data or
acceptance status. It does not authorize moving most machines into Hand Workshop or replacing specialist
pressure/chemical/electrical processes with Create recipes.

#### Power and fitted-part implementation cross-reference

Local Java paths below are relative to
[`tinkers-construct-and-create-machine-parts-and-performance/src/main/java/com/goodcontent/machineparts/`](../../mod_source/tinkers-construct-and-create-machine-parts-and-performance/src/main/java/com/goodcontent/machineparts/).
These are source-inspection references, not evidence that every optional family works in the assembled pack.

| Surface | Recipe/config evidence | Native behavior hook / boundary |
| --- | --- | --- |
| Rated Press/Mixer and inherited Whisk | `kubejs/server_scripts/progression/20_powered_works.js` | `recipe/PartVariantRecipe.java`, `api/NumericEvaluator.java`, `mixin/WorkshopRateMixins.java`, `integration/create/KineticVariantBehaviour.java`: capture numeric settings, adjust native work and persist the configured machine; power source is not part of the rating. |
| Construction-only parts | `20_powered_works.js`, `30_precision_factory.js`, conditional Create recipe JSONs | Ordinary shaped/shapeless recipes consume parts but do not confer ratings; do not infer performance from an ingredient alone. |
| Steam → SU | `30_precision_factory.js`: Precision Mechanism plus Tough Handle piston rod, not a Brass Machine Block | `integration/createbulk/BulkNative.java`, `mixin/CreatebulkSteamShaftMixin.java`: adjust available shaft capacity within the rated conversion/mechanical limit; retain native boiler efficiency, heat/water supply and speed steps. Heat Sync owns its separate heat buffer, not stored SU. |
| SU → compressed air | `40_thermal_pressure.js`; `defaultconfigs/compressedcreativity-server.toml` | `mixin/CompressedConversionMixin.java` and `mixin/CompressedKineticCostMixin.java`: rated air production pays corresponding kinetic stress. Native pressure/storage rules remain. |
| Compressed air → SU | `kubejs/data/compressedcreativity/recipes/crafting/compressed_air_engine.json`; same server config | `mixin/CompressedConversionMixin.java`: output respects the native 256-RPM ceiling; sub-baseline working output reduces running air cost correspondingly, while higher ratings do not discount air at unchanged capped output. Idle/overstressed accounting remains native. |
| Electricity → SU | `kubejs/data/powergrid/recipes/mechanical_crafting/electric_motor.json`; `defaultconfigs/powergrid-server.toml` | `mixin/PowergridMotorLeverageMixin.java`: the Tough Handle rotor's drive rating adjusts native coil resistance. PowerGrid circuit power determines output; batteries, wiring and thermal behavior remain PowerGrid-owned, not an independent free-SU multiplier. |
| Kinetic transmission | `config/transmission_losses-common.toml` | Separate `create-transmission-losses` mod: `network/NetworkScanner.kt` sums component/RPM loss; `mixin/StressCalculatorMixin.kt` adds it to network stress. No shaft-material loss rating or gradual RPM decay is implied. |

Pressure and electrical storage buffer their own medium before conversion. Their capacities, supply
thresholds, charging/discharging behavior and losses must be checked against the pinned implementations;
there is no universal efficiency, runtime or interchangeability promise. Short local shaft runs can avoid
some kinetic transmission demand, but that alone does not establish an air/electric layout as more efficient.

#### Functional acquisition audit boundary

Native cost comparisons below describe inputs before pack rewrites. The [brass list](../kubejs/config/brass_inputs.json) and [workshop exceptions](../kubejs/server_scripts/compat/reviewed/bronze_workshop.js) run before the [stock rewrite](../kubejs/server_scripts/compat/reviewed/stock_identity.js). Remaining ordinary iron ingots, nuggets and storage blocks (including tags in queued recipes) become bronze. This does not change plate, machine or equipment IDs. The [English names](../kubejs/assets/zz_lineage_workshop/lang/en_us.json) call Create's `iron_sheet` a **Bronze Sheet** even though recipes still reference `forge:plates/iron`.

The [Create/addon family ledger](progression.md#create-and-addon-acquisition-audit--source-only-not-a-retier)
reconciles native recipe IDs, pack JSON overrides, KubeJS removals/replacements,
and conditional Manufacturing/fallback branches at **source level**. Its
[93 Create + 73 addon coverage entries](../kubejs/data/machine_parts/coverage.json)
are selections for fitted parts (including six excluded entries), not verified
survival acquisitions or a count of recipe edits. Horse Power and Aquatic
Ambitions require separate scrutiny, while decorative Create Deco variants are
not individual manufacturing gates. Construction-only TCon ingredients do not
inherit ratings; the separately configured kinetic transmission cost is not
computed from those parts. The Mixer is not gated by the name of its
`20_powered_works.js` script. The [approved hand mill exception](design.md#create-power-and-capability-retier)
allows wood-and-stone small Cogwheels, Hand Crank and Millstone while retaining
shaft costs for the Horse Crank and large-cog upgrade. Local-wood water/wind
roots remain deferred.
No candidate-matched loaded full-pack acceptance establishes the entire roster,
its alternate recipes or the Horse Crank's usable output. No gameplay edits or
runtime validation followed from this documentation audit.

#### Existing validation record

The first wave authored candidate settings-bearing recipes and native hooks for Create/Sifter,
PNCR/Compressed, fluids/heat, Power Grid, Clockwork, vehicles and other selected families, plus
construction-only exact-ID overrides. Candidate JSON counts do **not** establish effective
acquisition or native performance. Wave-two owners are validating those families against actual
optional mods and loaded recipes. The earlier isolated Create/Sifter core checkpoint passed
21/21 native GameTests, compilation and JUnit, but did not load optional families. Polymer
processes and casting were also authored; PLA/PP production, downstream consumers, bootstrap
and combined Hazards propylene identity remain unverified. Generic plastic alternatives remain.

Shared `20_powered_works.js` retains millstone stone, the press block (bronze after rewriting), and all four alloys
in the mechanical-pump root while adding consumed working parts where applicable. Mixer
consumes and binds its **configured native whisk** rather than discarding whisk settings or
adding another handle. The no-Manufacturing shapes remain pack progression but have **not**
been loaded in the bounded native profile. Six isolated Node unit checks (6/6 on
2026-11-02) cover authored gates, construction-only harvester, real PLA/PP TCon
head/handle stat assets, removed legacy rating data, source-order masking and
both conductive-casing branches;
they do **not** load recipes or the mod runtime. A separate actual Create/20
native profile passed 31/31 required GameTests with real KubeJS scripts, pack wood policy,
RecipeManager `byKey`/`matches` of selected active20 recipes and configured whisk inheritance;
31 tests do **not** mean 31 roster outputs or every mounted JSON route was accepted.
Instant crop harvesting has no fabricated work rate; plough debris breaking and roller
excavation retain native work candidates. The later Font ecology script still removes
thermopneumatic plant output before adding its Nether-magma root; the earlier
advanced-tube definition is authored but **not established as effective**. Do not
reopen it based on source presence alone: loaded recipe-manager evidence and progression
review are pending. The later Font script's dead `jet_boots_upgrade_5` end-rod substitution
was removed as a **no-op cleanup**: the earlier 5-bar pressure recipe already consumes
upgrade4, vortex cannon, elytra and dragon breath in both branches, with no end rod to
replace. This does **not** add an Aether gate or establish newly validated acquisition.
The temporary copper/rock `diesel_conversion` entries and all six bespoke
machine-rating JSON files were **removed** after family readers cut over and core
disconnected the engineering catalog reload/network path. The intended diesel and
other machine properties derive from consumed native TCon part stats using bounded
per-machine formulas; this source migration is not a loaded diesel result.
Advanced/custom Sifter mesh acquisition stays closed.

The coverage roster contains 462 selected IDs and five excluded IDs; original 205
material-dependent / 257 recipe-only labels are not final dispositions. The primary
Create shaft/cogwheel/large-cogwheel shaped roots consume handles with Manufacturing,
but pinned native cutting one alloy → six shafts in 200 ticks and deploying
shaft+planks → cogwheel / cogwheel+planks → large cogwheel remain obtainable in
both modes. The former absent-only suppressions were withdrawn. Recipes-create then saved three
exact-ID conditional alternatives: with Manufacturing, sequenced assembly keeps the
original cutting/deploying operation, inputs and six-shaft/200-tick yield where
applicable, then consumes a TCon handle; without Manufacturing it retains the pinned
native one-/two-input recipe. Create's own transitional NBT isolates each recipe ID,
but loaded serializer/RecipeManager behavior is unverified. Native
`create:sequenced_assembly/precision_mechanism` separately has weighted cogwheel
(chance 5) and shaft (chance 2) byproducts. Recipes-create saved an exact-ID
conditional adaptation adding one **consumed handle per native loop (five handles
per five-loop batch)** while retaining the gold plate, five each of cogwheel,
large cogwheel and nugget (bronze after stock rewriting), all 15 original operations, all nine weighted
results and the unchanged no-Manufacturing recipe. That five-handle cost is an
explicit new gameplay tradeoff, not a one-time handle charge. Its isolated pinned
Create-archive source unit passed 2/2; it does **not** prove Forge condition
selection, loaded RecipeManager precedence, physical consumes or native yields.
The shaft/cogwheel rows are source-only construction candidates, not fully
accepted acquisitions. For example,
`create:mechanical_harvester` is reclassified construction-only (ordinary consumed blade),
`pneumaticcraft:pressure_chamber_valve` remains partial while its native assembly alternate
and consumed physical blank await runtime validation. `powergrid:conductive_casing`
is now a source-only construction route: the shared script still removes the cheap native
andesite/zinc item application; with Manufacturing its existing copper casing + red-wire
first deploying step makes an inert blank, then blank + consumed Tinkers large plate
makes the casing. Without Manufacturing the unchanged pack one-step copper/red-wire
route remains. This adds no saved performance setting and has no loaded acquisition
proof. The stationary
and vertical PowerGrid generator housings are construction-only plain Blocks, not
rated settings/BE machines; their current electrical-block/conductive-casing root
and two orientation conversions remain in shared script 50 until the future
recipes-tech exact-ID handoff. `powergrid:empty_circuit` is construction-only: its pinned native cutting
uses one wooden slab for two circuits in 50 ticks; the Manufacturing-only
same-species prepared-slab route pays a physical part while retaining that
cutting yield and work. No material-performance rate is invented. Loaded
acquisition remains unverified. No new PowerGrid acceptance is implied. A
missing direct recipe does not prove unavailability: `powergrid:transformer_small`
is assembled in-world from a paid plated core; `create:small_bogey`,
`pneumaticcraft:drone_interface`, OC2R gateway and the electric compressor/heater
still require acquisition evidence before any exclusion. No invented acquisition
is authorized. `trackwork:simple_wheel` has a
resolved source ownership boundary: the shared transport script currently
removes its family exact-ID recipe and substitutes a KubeJS route without the native
`simple_wheel_part` predecessor. That part itself requires five-wide mechanical crafting,
while Create mechanical crafters are gated at precision_factory; replacing the working
powered_works wheel route with that predecessor would move wheel acquisition a full era.
The working shared route remains unchanged. The vehicle owner aligned the shadowed
family JSON's Manufacturing branch with the same H/kelp/copper shape and part role as
a dormant fallback; `event.remove` still masks that exact ID, so this is **not a second
effective route**. Neither route is newly accepted. Clockwork's `gas_heater`, `steam_generator`
and `blade_controller` are now **construction-only** in source: their exact conditional
Manufacturing recipes consume the prior Tinkers parts as ordinary shaped crafting,
without saved performance settings; native heat/boiler/manual-pitch behavior remains
upstream and no-Manufacturing branches remain shaped. `vs_clockwork:duct` retains its
configured gas-engine component role; exhaust's new paid native-speed response hook is
a source candidate, not a loaded result. Loaded acquisition and runtime behavior have not
been revalidated. The Complicated Bees
`mellarium_temp_unit` and `mellarium_hydroregulator` are construction-only **source
candidates**, not material-rate conversions: native categorical tolerance and product
chance do not support an honest throughput rating. Recipes-other saved the exact
Manufacturing hydro shape with one consumed TCon handle and all original prismarine,
nautilus and base costs; the full nine-slot temperature shape now yields the registered
inert blank, consumed with one handle for the native unit. No-Manufacturing exact-ID
recipes retain pinned originals. Native fuel, chance, yields and settings are unchanged;
its two isolated pinned-JAR source units passed, but neither loaded acquisition nor
biology was revalidated. The adjacent `mellarium_base` has a new **source-only**
Manufacturing recipe using a 4×3 Create mechanical-crafting grid: its eight native
panels and log remain, with one consumed handle and one large plate. This avoids
adding a thirteenth component or silently reducing the native panel cost, but
changes the Manufacturing route from hand crafting to powered mechanical crafting;
review its progression position before acceptance. The conditional no-Manufacturing
branch retains the native eight-panel 3×3 craft. No loaded recipe selection,
mechanical-crafter operation, other output route or multiplayer acquisition has
been checked after this change; do not mark the base verified. The excluded Backpack
hoppers and Clockwork gas tank/vent/sealer stay excluded, not converted. Per-ID candidate/source-route
handoff is maintained with the wave-two pack owner; neither authored overrides nor an
absent route count as accepted conversion.

`mellarium_base` remains explicitly held from acceptance: its cost-preserving
mechanical route is authored, but progression/alternate acquisition and loaded
behavior have not been checked. Do not add a thirteenth
blank or claim the full Manufacturing roster complete from source authoring alone.

Pretty Pipes speed/extraction and high-module construction have source-only
cost-preserving revisions. All seven high modules now have Manufacturing branches
using a 3×4 Create mechanical craft: each keeps its full previous Certus-gated
3×3 ingredient grid and pays one physical part in the extra row. The five
construction-only modules consume a large plate; high speed/extraction consume
a handle and use a bounded native-ID serializer that bakes new settings while
retaining the medium predecessor's unrelated native NBT. Medium speed likewise
uses that serializer to keep its full-grid ingot/sugar cost and consume a
handle; the partly empty low speed/extraction and medium extraction grids retain
their native counts by moving the displaced ingredient into a free slot. The two
medium recipes take brass ingots after the pack rewrite. Medium extraction also copies the low predecessor's native NBT. The
without-Manufacturing hand crafts are unchanged. The mechanical-crafter
dependency, compiled serializer, metadata preservation and all alternate module
routes require progression and loaded-recipe review before any ID is promoted.

Source-only Create recipe cost repairs also keep the native iron/stone/copper inputs
alongside consumed parts for drill, saw, millstone, press, whisk, harvester,
fluid tank, both fluid-pipe orientations, hose pulley, fluid valve, plough and
propeller. The actual powered-works whisk override also retains its second
ingot beside the handle (bronze after rewriting). In the four-blade
propeller grid the native four iron plates occupy the cardinal positions and
four blades occupy the corners. All changed part-slot bindings and extra-cost
routes remain uncompiled and unloaded; do not infer effective acquisition,
network behavior or accepted progression from these JSON edits.

The source-only full-grid repair uses a bounded Create mechanical part-variant
serializer for 3×4 or 3×5 late-stage crafts: it preserves every original
3×3 ingredient and consumes physical working parts in an extra row while
baking the owner-specific settings. Candidates now include the Eureka engine,
Trackwork medium/large track upgrades, Industrial Heat heat pipe/exchanger and
boiler heater, diesel huge engine/turbocharger, Compressed Creativity empty
mesh/industrial blower/engine rotor, and the Clockwork air compressor. The
actual Font-of-the-Nether boiler heater and thermopneumatic plant script
overrides were repaired too: the Manufacturing plant retains six native slabs,
two strict-empty tanks, a pressure tube, magma and its liner part. The
pre-existing no-Manufacturing Font route deliberately stays at its pack cost;
it was not rewritten to match the native recipe. Clockwork's existing 5×5 gas
thruster mechanical branch now retains both the native D/B/S/C/P bill and its
previous Aether/circuit/pressure gates alongside the working parts. All new
mechanical-crafter dependencies are source-only progression decisions, not
loaded availability proofs.

Earlier powered-works constructs are not silently moved to precision_factory:
the actual propeller override now consumes its four native iron plates in
addition to four real blades and the shaft. With Manufacturing, [each wheel](../kubejs/server_scripts/progression/20_powered_works.js)
takes four Skyroot logs, three bronze ingots and a Tool Handle around a shaft
(small) or the small wheel (large). The windmill bearing takes two Skyroot logs,
a casing, shaft and binding. No marked log is needed. Two [optional world axioms](../kubejs/server_scripts/99_world_axioms.js)
also fit their parts directly: `eternal_engine` uses seven planks and a binding
around the small wheel's center, and `captive_hearth` uses seven bricks, a furnace
and a Large Plate for a rated thermal firebox.

The [Manufacturing Sifter recipes](../kubejs/data/createsifter/recipes/) require no marked precursors.
The early Sifter takes two sticks, a Nether Brick, two Tool Handles, two planks,
an Andesite Casing and a Cogwheel. Each mesh takes four sticks, four handles and
its center material. The Brass Sifter consumes the predecessor, two handles,
one brass plate, four brass ingots and redstone. Check part retention in game.

The three PNCR drill-bit thermo exact-ID branches now require their original
ingot/block tag paid together with a pick head, retaining original lubricant,
pressure, temperature, speed and air multiplier. The diamond→netherite path
keeps the native netherite ingot and assembly-drill program; PNCR-specific
source hooks carry bounded configuration across the native outputs rather than
paying a second head or allowing stock input to create a configured bit.
Twenty-seven further PNCR source recipes use route-specific, same-item cost
bundles for native ingredients displaced by parts, while the effective Font
thermopneumatic plant is covered by the six-slab mechanical recipe described
above. These are authored source routes, not executed native-accounting
receipts; any other loaded alternate acquisition remains unreviewed.

AE2 source-only exact-ID alternatives now cover both native energy-acceptor
roots and the cable-to-interface/pattern-provider conversions with consumed
plates while keeping their original input costs. With Manufacturing, Pretty Pipes' pressurizer takes four brass ingots,
four high-speed modules, Sky Stone and a rated Tough Handle in a 3×4 craft.
Quark's crafter consumes a Mechanical Crafter, crafting table, redstone, Tool Handle,
Large Plate and five brass ingots. The [assembly pass](../kubejs/server_scripts/progression/assembly_lines.js)
turns the first ingot into a stonecut blank and deploys the remaining inputs;
[brass substitutions](../kubejs/server_scripts/compat/reviewed/ingot_rewrites.js) apply to both steps. The
`workshop/iron_shaft` batch consumes two bronze ingots and one tool handle
for eight shafts; workshop cogwheel and large-cogwheel alternatives pay their
native shaft/planks and an additional handle. The effective workshop
mechanical-bearing branch now keeps its slab, casing and shaft while consuming
an additional handle. No-Manufacturing workshop roots
remain unchanged. The extra handle requirement does not establish the loaded
TConstruct-part bootstrap and must be reviewed before pack use.

Clockwork source-only fixes retain pinned native inputs and previous pack gates
for the gas thruster, air compressor and several bearings/gyro. A narrow
pre-consumption Deployer recipe filter rejects part-free reactionwheel item
applications while the configured flywheel path keeps native work and settings
inheritance. Gas engines now use the upstream shaped recipe with two configured ducts. A Clockwork-only marked-plank source
craft now consumes one same-species native-tag plank plus three/two real broad
blade and tough-handle pairs; the exact native Create cutting IDs retain their
100-tick work and three/two outputs. The saw hook rejects malformed or unmarked
inputs before consuming them and transfers each pair's bounded rating to one
blade, with the native initial BladeLength of one. The finishing route retains
native blade NBT and rejects malformed explicit lengths; legacy stock blades
retain their safe native fallback. Saw-hook composition, source tag expansion
and subsequent self-cutting remain **unverified**, not acceptance evidence.
Three WIP IDs (heater, OC2R gateway and monitor)
remain active and unresolved without an invented route or unsupported exclusion.
In OC2R 2.2.12, gateway and monitor were registered blocks
with implementation classes and assets, but neither occurs in the complete
native recipe or block-loot-table sets; the effective pack has no identified
recipe or removal for either. That static absence does not prove a negative
about every in-world/dynamic acquisition, so both remain selected pending
source/loaded resolution. The pinned Compressed Creativity heater is registered
and has a block-drop loot table but no established direct native recipe; a drop
from an already-placed block does not establish first survival acquisition. Clockwork 0.5.7.2 now provides `vs_clockwork:crafting/kinetics/copter_bearing`;
this establishes a static recipe, not a loaded acquisition test.
PowerGrid source-only gauge conversion variants now pay a part while retaining
the native one-gauge input; source review found winding placement from a paid
copper coil, transformers assembled from paid plated cores, and CRT encasing
of a paid CRT as in-world predecessor-dependent outputs. Create encasing of
six shafts/cogwheels also starts from part-paid predecessor crafts; its
encased-fluid-pipe route carries the precursor's rating through the existing
`FluidPipeConversionsMixin` and `FluidVariantBehaviour`. Legacy unrated world
blocks may still be encased via native fallback, and none of these interactions
has been loaded or verified. Its `circuit_board` lacks a demonstrated initial direct source
route and is not silently made available. Rail Beetle's chassis now uses 3×4
mechanical crafting to retain native compass/rails/furnace/minecart, the pack's
electron tubes/casing/barrel and two rated working parts. The electrical and
pneumatic motor branches retain their existing pack progression predecessor
alongside their machine-block gates; no no-Manufacturing script was changed.
Little Logistics' conditional source routes keep native outputs and costs;
both docks pay displaced stone through a marked existing spring before their
original two-output crafts. Native-item NBT and full-pack route behavior are
not asserted from these source edits. OC2R's nine available recipe-only roots
now use BM-only 3×4 Create crafts containing their full pinned owner bills,
two construction parts, and the computer's original flash-memory NBT; the
no-Manufacturing recipe bodies remain unchanged. Four early Sophisticated
Storage/Backpacks roots use route-marked same-identity material bundles to pay
one missing native ingredient and both parts without changing the final
crafting-table station; the native controller-to-three-links alternative also
consumes parts alongside its original controller and ender pearl. Source-only
serializer, conditional loading, item-enabled settings and predecessor
configuration still require later validation.

Complicated Bees' source pass now supplies marked, native-cost ingredient
preparations for its early full-grid gyrofuge/frame/analysis routes, preserving
the original crafting-table station. Seven later Mellarium-dependent recipes
retain their full native bills and predecessor blocks in 3×4 Create crafts;
the gyrofuge panel's native smithing template/base/addition still apply, with a
part-paid marked redstone torch. A tiered gyrofuge consumes its physical
predecessor and keeps unrelated native NBT, while fresh working parts replace
the prior Manufacturing rating. These are source-authored, not loaded or
accepted; the 45 selected Bees no-Manufacturing branches were source-compared with
pinned native recipe bodies, including the formerly leaking Manufacturing-only
serializer in tiered units; runtime loading and acquisition remain unverified. Compressed Creativity and diesel source review
found the existing eight-step mesh filling still retains its native water work
and NBT-transfer hook; the additional basin lid and bulk fermenter recipes pay
parts without dropping their native inputs. The effective thermal-pressure
rotational-compressor override now uses a marked aerogel bill that pays its
previously displaced second compressed-iron gear and brass casing, retaining
the prior pack progression, pressure tube, seal and both physical parts; the
no-Manufacturing route is unchanged. Native bracketed pressure-tube world
applications and frozen mesh swaps are not asserted loaded or verified.

PLA and PP are **ordinary Tinkers materials**. Their actual TCon head/handle stats
are distinct and must flow through the same part-in-machine formulas as other
materials, with no extra material-to-machine rating/opt-in table, polymer-only
permission layer or synthetic role scores. The obsolete pack engineering material JSON files (`iron`, `wood`, `rock`, `copper`,
`pla`, `polypropylene`) and their 52 machine-trait keys/shape opt-in lists are now
removed following core's compiled disconnect of the active engineering catalog and
all direct recipe-reader migrations. Real TCon material definitions, native stats,
casting and acquisition remain. Dormant historical Java codec/evaluator sources are
not a live material rating authority; loaded behavior and EMI remain unverified.
No new PLA/PP or other roster acceptance is implied. Source-local wave-two checks
include six focused shared-script/native-stat-asset units. The
historical independent Create/actual20 native run has a scoped 31/31 passing Forge userdev receipt
(`tinkers-construct-and-create-machine-parts-and-performance/build/gametest/856c112d-b73d-41ba-8897-654be127fbe8/execution.json`,
`full_roster_accepted=false`). This bounds demonstrated Create/Sifter craft, settings,
work/stress, Steam supplied-shaft and lifecycle cases; it does **not** prove complete
crushing-wheel processing-tick throughput, full boiler water/heat budgets, optional
PNCR/fluid/thermal families or every alternative acquisition route. Required Bumblezone/85
harvester startup remains blocked by the pinned Bumblezone refmap/mapping problem; the
independent profile explicitly excludes that branch. Full-roster acceptance, polymer chain
qualification, pack deployment, client/full-pack launch, Packwiz refresh and packaging
have **not** occurred. Current user direction permits production implementation and
**isolated unit tests only**. The updated pack script, retired legacy data and TCon
stat assets passed six Node source unit checks. Java native-stat migration remains in progress without
family-wide unit coverage; no new native behavior is verified. No integration/end-to-end/native tests, Forge GameTests, loader/client/server
launches, smoke runs or aggregate qualification are authorized by the historical receipt. Existing broader
historical coverage gates remain unmet; no incomplete-Manufacturing packaging exception
applies. For the scope and limits of the source tests, see the [Manufacturing source assessment](../../mod_source/tinkers-construct-and-create-machine-parts-and-performance/docs/playtest-qualification.md).

### Recipe-only Cooking policy

`kubejs/config/cooking_recipes.json` retains the historical `better_cooking:recipe_policy.v1` schema as pack-owned recipe data, **not** as an active Cooking gameplay qualification. `84_cooking_recipes.js` is the sole installer; `83_culinary_policy.js` is inert and its former source is archived under `docs/historical/`. The exhaustive `culinary_policy.json` is historical data, not read by the live installer. `84_cooking_recipes.js` checks only the recipes it changes (including queued creamy fig chicken), validates all definitions before mutation and preserves exact queued-object removal. The new pack-owned pure source check is `scripts/check_cooking_recipes.py`; the former Cooking repository tooling remains historical, not a required active mod or cookbook compiler. No source check proves live serializer acceptance or runtime tag membership.

The pack's recipe policy defines **85 exact-ID redirects**: 26 deterministic knife cuts (104 pack-owned model stages), one `fruitsdelight:cutting/pineapple` cut (six slices, no planting stock), 21 stockpot routes, 20 wok routes, 15 flour/dough or dependency redirects, plus **two distinct fixed KC wok ports** of pineapple fried rice and market fried rice. Each preserves its own six paid ingredients, explicit bowl carrier and one original feast-block output. KC oil/stirring and native XP differ from FD cooking-pot processing; no feast-serving quality inheritance is claimed. Specialist/conditional/bulk alternatives and already KC-gated recipes remain unchanged. Verify the policy in the exact packaged pair before attributing these definitions to a runtime result.

Flour/dough producers use Kaleidoscope items with old-stock alternatives and additive wheat flour/dough tags. Slime-ball and Power Grid circuit-board consumers accept canonical dough without changing nonfood outputs, sequence steps or loops. Native retention is recipe-specific: probabilistic cuts, competing native cut formats, wild-crop acquisition, axe cuts, baking mats, distinct desserts/beverages/feasts, final plating, specialist processes, drying and nonfood infrastructure are preserved. Pineapple fried-rice routes retain their required bowl rather than silently losing it through Kaleidoscope's implicit stir-fry carrier lookup. Retained routes record source facts and same-output comparisons; unknown serializers fail review rather than receiving a blanket fallback. Registered items and FD/addon infrastructure stay installed. No new food properties, preservation/canning, intake profiles, custom preparation stages or physiology gates are introduced.

### Explicit Activation Dependencies And Boundaries

Dynamic Trees Dimension Compat and its required Undergarden dependency are excluded from the candidate. Independent Dynamic Trees integrations remain. Their old source and evidence are retained outside the active manifest.

Celestial Events and its Thin Veil biome tags are quarantined under `disabled/celestial-events/`, outside the pack index. Celestial Almanac and Chosen Omen retain their saved IDs but are unavailable without the mod. Release any existing draft points for them before staging succession. For an existing installation, back up first, let any special night end and return from active Font expeditions before upgrading both sides. Test a copy and preserve the original save and matching pack for rollback.

This consolidation requires fresh isolated outputs for every included source-owned JAR and the existing source/unit checks, followed by one exact-artifact Smoke on a non-strict experimental candidate. Historical bundled bytes cannot satisfy that fresh rebuild. Smoke proves its recorded startup, client join, save and shutdown lifecycle only; it does not qualify Abyssal City, Spaceflight gameplay, seasonal behavior, combat, visual quality or an existing-world upgrade.

`better-finite-water` remains source-only and must not be deployed implicitly. Future cloned sources likewise require explicit activation; presence under `mod_source/` is not pack membership.

## Source changes and remaining checks

These changes are in source or pack data. The checks below concern preparation, not release qualification or results from the friends’ Lineage playtest. Use disposable worlds for runtime checks.

### Saves and multiplayer

- **The Sleeper — before the friends’ Lineage world.** The [internal testing override](../defaultconfigs/the_sleeper-server.toml) enables a fixed 20-second delay. Confirm whether to enable the encounter and restore `wakeDelaySeconds = 0` for randomized 60–90-second timing before shared play. On disposable copies check moving targets, multiplayer handoff, excavation cost, drops, interrupted grabs and spectator entry. Players can lead it through another base. Back up first: disabling it cannot restore terrain, machines or inventories.
- **Heart Fragments and Blood Magic.** Verify the candidate actually contains both source fixes from `per-life-rpg-stats`: capture the greater of peak and current XP before reset, and block victim sacrifice even with existing equipment. Peak 30 → spend down to 10 → reconnect → final death must pay 28 fragments once, not 4. Check a last-moment gain, no payment on revival, fresh peak next life and preservation of outstanding entitlements. Test first slate access without deliberate death, a minimum heart in a fresh altar versus piped throughput, Incense Altar self-sacrifice, mob and automated sacrifice, dependent runes and Sacrificial Tradition. Preserve existing hearts, LP, transfers and saves.
- **Manual machine crafting — unresolved.** Obtain the failing build, grid and part materials for [row 11](backlog-source-handoff-2026-11-16.md). Build 71 did not reproduce the failure with supported presses and sifters. The wooden large plate was unsupported; do not relax material checks on that evidence.

- **Fresh worlds only.** Keep older worlds with their original distributions. Midgard, Ironstone removal, the wild fruit handoff and finite extraction do not provide backfill or migration. Do not regenerate explored chunks. Compare watershed settings and old/new terrain seams on disposable copies before considering any upgrade.
- **Upgrade safety.** Back up the stopped server’s world, config and distribution together. For compatible anchor upgrades, merge only `[loading]` from `defaultconfigs/powered_chunk_loaders-server.toml` into the corresponding world `serverconfig`; preserve buffers and saved hardware. Review `coordinateScale` in `config/timed_expeditions/fonts/nether.json` (1.0 for the new mapping); preserve existing arrival sites. Rehearse on a stopped copy. Restore matched backups rather than removing registered blocks or seasonal foliage code from a live save.
- **Drops.** Before reverting the item-load fork, recover dropped piles; upstream may expire them on load. Check multiplayer pickup, sustained item load, TaCZ rendering and frame times. Resolve the ItemPhysic Lite 1.6.13 license discrepancy (Forge JAR LGPL-3.0-only versus Modrinth LGPL-2.1-only) before redistribution.
- **World and progression checks.** Follow the [Midgard checklist](world-and-player.md#midgard-biome-integration-checklist). Verify terrain and guarded encounters on walking routes, shared versus personal loot after restart, field repair and swap duplication, and two-client synchronization of combat, harvests and seasonal regrowth. Check all three nuclear fuel-to-shaft paths, decay cooling, destructive failures, multiplayer and restart on disposable worlds. Check assets and redistribution rights separately. Validate spaceflight recipes, arrival clearance and relaunch at each destination, including two-player return and restart with craft and cargo intact.

- **Ore margins and cores — fresh worlds only.** Old shared-state cores have no migration. Restore the matching pre-update pack and save together for rollback. The [processing rules](progression.md#processing-depth) distinguish standalone cores from host-specific margins. The `ironstone/split-04` probe and Smoke `20261214T005947Z-4141225` used disposable fixtures; Smoke replaced the geology JAR in Build 131. The 18 intact-core recipes were checked in a recipe dump, not by running the machines.
- **Scout Your Spawn.** Check operator and console permissions, multiplayer recovery and persistence across restart. Restore only verified stacks to empty slots of their online owner. With two clients, check first-life marker visibility, particle readability and comfort, multiple nearby markers and deactivation. After relocation, verify delayed conversion to crying obsidian across restart, only in loaded chunks and never for another owner’s marker (including offline owners) or a replaced block. Restore a pre-update backup to undo conversions.
- **Death’s Door and Scout Your Spawn.** Use the same Scout artifact on both sides. `ClassSelectorNetwork` at `38bbd7f974` requires protocol **13** in both directions. The Build 199 checkout's cached `scout-your-spawn-1.0.0.jar` (`95b58a05c9`) uses **9**; the filename alone does not establish compatibility. Test watch entry and failure recovery, reconnects and restart with two clients and pack inventories. Watching must not transfer items. K returns home with retained gear. Shift+K starts irrevocable scouting from home and leaves that gear in a public cache there. Invalid landings must preserve scouting and the cache. Check distant terrain, immediate flight and private cues without position resets or repeated cues on reconnect. Before rollback, finish watches and reselections, back up the save and revert both mods together.
- **Last body.** Check that two clients see the same skin and placement on ejection and after reconnect, only for online owners in loaded chunks within 64 blocks in the same dimension. Check replacement on the next death and dimension changes. Revert both sides together for owner-only rendering.
- **Encounter debugging.** Check full-pack timing and a mid-run restart for [Depth Director](../../mod_source/depth-scaled-cave-encounters/docs/playtest-qualification.md) and [Pillager Campaigns](../../mod_source/pillager-scouts-and-hunting-parties/docs/playtest-qualification.md). The isolated campaign checks used staged route evidence. Stopping a debug run cannot undo damage.

### Gameplay and presentation

These changes are in source. Isolated Forge fixtures and screenshots do not qualify a packaged client/server pair.

- **Windmills.** Check smoothed Weather2 capacity, brief lulls, sustained calm shutdown, sail-based RPM while turning and restart on a shared Create network near capacity.
- **Prestige paperwork.** Verify one anonymous seven-item clipboard per player on initial arrival and in each successor world. Check opt-out, full-inventory retry and no repeat on disposal, death, reconnect or restart.
- **Exposure.** Verify mechanical camera assembly regardless of generator, silver dust for every film, optional plastic yields, extra color processing and manual/Create development without brewing. Check stock, referrals, old rolls, image data, printing, copying, albums and multiplayer sharing.
- **Overworld bee nests.** Check species coverage, duplicate placements, valid nests and search distance on new terrain. No guarantees per tree, retrofits or changes to cave, dimensional or bred bees.
- **Local Market.** Six client scenes reviewed. Verify Get/Pay, merchant and availability at supported scales, eight-block range and selection followed by purchase. Test stale results, competing buyers, departing merchants, persistence, prices and inventory.
- **Shared stamina.** The native server fixture covered ParCool/Epic Fight balance, restoration, exhaustion and cooldown. Check actual action packets, dash and combat costs, Diet, mode changes, lag, reconnect and respawn. Expect one ParCool bar, one recovery clock and no duplicate charges or stale overwrites.
- **Saturation recovery.** A registered survival player exercised hunger-first healing, direct writes, clamping, depleted reserves, Regeneration, stacked Instant Health pulses and the first 80-tick recovery on the rebuilt Diet/Death’s Door pair. Check one saturation per actual hunger point or HP, one ordinary point per 80 ticks, gamerules, eating at full hunger, magic, fractional drinks, repeated Instant Health doses, spice and nested writes. Keep brewing disabled. Verify injury locks, treatment, revival, respawn and no charge for blocked gains, saved state or initialization.

- **Dimensional Fonts.** Test sustained group fueling without the Pourer cap and tank persistence after restart. Expect 48 charge per mB and 1,000 mB water per basin batch.
- **Progression.** Check [Part Builder costs](progression.md#prelude--primitive-workshop) and repairs in game, including two matching shards per unit. Run the wood-and-stone Create Millstone, small Cogwheels and Hand Crank in world. See [metal finishing and crushed grout](progression.md#processing-depth) and the [lining split plan](crushed-lining-split-plan.md) for the 92 ordinary sift inputs and four added whole-obsidian Wheels routes. Check actual consumers and reassembly loops.
- **Commerce.** The eight affected vanilla jobs use existing profession-appropriate goods, prices and stock limits. Preserve valid saved trades, including exhausted rows.
- **Creating Space.** Flight and pacing remain unverified. Measure first-build production separately from scouting and repeat expedition costs. The target is multiple sessions for an established factory, not a fixed ore bill or time gate. The [Build 115 sample](overworld-ore-coverage-plan.md) measured ore in place, not mine yield.
- **Two-way ladders.** Isolated Forge checks covered anchor removal and restart. Before rollback, add backing to unsupported spans or recover detached ladder items.
- **Wild nests.** Check cosmetic trips to loaded blocks matching the default flower gene and circling without a match. Keep scan and particle budgets unchanged. Rollback restores nest loops.
- **First-Person Particle Culling.** Isolated checks covered hiding within 0.5 blocks, fading through 1 block and unchanged third-person rendering. Custom renderers may ignore opacity. Remove the client JAR to roll back.
- **Rail Beetle.** See the [crawler comparison](../../feature-labs/rail-beetle-visual/evidence/crawler-comparison.png), [isolated rendering fixture](../../feature-labs/rail-beetle-visual/evidence/crawler/metadata.json) and [26 approved upgrade icons](../../feature-labs/rail-beetle-visual/upgrade-icon-review/contact-sheet.png). Reverting the renderer and textures requires no world rollback.

- **Grounded melee.** Cross-Mod Fixes verified [the iron-tool correction](progression.md#weapon-balance-philosophy) on all 39 items and 87 measured phases with the pack’s actual definitions. The fixture checks native contact distances, damage-source output, sprint and airborne exclusions and unchanged tool stacks. Before release, check actual damage to armored targets, skill and alternate-style selection, throws, Bonk, projectile speed and the sprint signature on the packaged pair. Removing only `cross_mod_fixes:combat/grounded.json` restores native budgets after reload.

### Returning trees

Wild Fruit Trees stores an optional `earnedThrough` game-time watermark beside each root’s existing credit. Missing history starts on observation; wall-clock time and repeated same-tick loads do not buy fruit. The cap stays at two replacements. Only successful native placements spend credit. Back up the entire world before upgrading: older strict root-ledger readers may reject the added field. Restore the matching save and mod versions together rather than editing the ledger.

Seasonal Foliage’s `work.treeReturnLimit` is **zero by default**. Use a disposable copy for opt-in. The Overworld allowlist is oak, birch, cherry, apple oak and tropical acacia. The pack sets apple oak to `UNCHANGED`: it can record structural work without joining the seasonal canopy queue. Wild Fruit Trees still owns fruit credit; this does not enable leaf changes or blossom overlays. Each chunk tracks up to 16 interior roots with bounded wood (at most 24 connected branch blocks). Sampling follows native section selection and growth folding for at most 24,000 missed ticks; larger gaps, rate changes, inconsistent season clocks and dormant intervals do not earn structural work. The chunk stores root identities, seeds and cursors. A pending interval takes priority over new work. One native growth call per server tick may use spare canopy budget, only with the surrounding 5×5 chunk area already published. Missing neighbors defer; invalid wood or soil cancels the attempt. Evergreen controls remain native.

In 36 oak pairs after eight opportunities each, loaded controls added 112 vertical branch blocks and returning trees added 108. This compares matched native opportunities, not elapsed-time multiplayer growth. A separate two-JVM `partialGrowth` fixture saved a half-used interval, resumed exactly one remaining charge, checked for replay and verified birch spring restoration. The first server tick may resume sampled work while the season clock is stationary; it cannot mint work. Birch and cherry shared a chunk in the native fixture; spruce stayed outside the scheduler.

The isolated `-PwithReturnFixture=true verifyNativeLog` run loaded the pack’s `UNCHANGED` apple-oak profile and Unloaded Activity 0.6.3. Its random-tick handler recognized wheat but not the apple root. Apple oak deferred without loading a missing neighbor and resumed when the ring was available. A missing cursor and a severed trunk both invalidated the receipt. Acacia used a savanna biome and the wet-season clock. A separate fixture released its tick ticket for 4,096 game ticks, checked actual unload, then recovered all 16 oak identities and settled 21 sampled opportunities. That count varies with root identities; the fixture does not inject clocks or expected work. Before rollout, qualify real multiplayer travel, the full pack’s fruit and foliage interactions, interrupted saves, canopy damage, server costs and client visibility. Disable structural catch-up by setting the limit to zero, **not** by removing Seasonal Foliage from a world with outstanding canopy restoration.

## Current Implementation Manifests

These manifests describe the checked-in implementation. They are maintenance
indexes, not migration instructions or substitutes for recipes, registries, or
custom-mod source. When a row disagrees with executable content, fix the row and
the closest living design document in the same change.

Complicated Bees forage flights and wild-nest loops are owned by `complicated-bees-visible-foraging`, not BC Fixes or KubeJS. The legacy particle IDs are unchanged. A client with a customized swarm density can copy `complicatedBees.swarmDensity` into `visible_foraging-client.toml`.

### Executable KubeJS surface

KubeJS executes JavaScript recursively under `kubejs/client_scripts`,
`kubejs/server_scripts` and `kubejs/startup_scripts`. The current candidate has
**145 executable-root JavaScript files**: 10 client, 111 server and 24 startup.
See the [script summaries](../kjs-script-summaries.md) for their roles. This is a file inventory, not a claim that every loaded script installs a
live recipe: the duplicate logistics path is inert, and some scripts are conditional.
The current aerospace script is active with Creating Space.

**Exploration loot** has [one nonshipping authoring directory](../scripts/loot/README.md). Edit its location records, [reward assignments](../scripts/loot/rewards.json), [placement rules](../scripts/loot/placements.json), provider bindings and actions. Do not hand-edit the projected loot JSON, generated NBT overrides, exploration reward script, starter hook / found Beetle scripts or mechanic-house loot block. The global progression and raw-metal filters retain independent ownership. `python3 scripts/loot check` verifies the committed projections without launching Minecraft; the archive audit and loaded-definition comparison are separate checks.

The `compat/retained` and `compat/reviewed` names classify ownership history;
they do not disable execution. `kubejs/inactive_review` is outside every active
script root and remains non-executable. No action-named directory is treated as
a staging area inside an active root.

### Progression and ownership

| Surface | Runtime authority | Pack-owned boundary |
| --- | --- | --- |
| Five power-centered technology eras and Machine Blocks | Pack KubeJS | Cumulative workshop supply options; exact cross-mod capability roots, transition items and optional transport gates remain unchanged; Creating Space expeditions belong to Electrical, not a sixth era |
| Fitted working parts and conversion hardware | Tinkers' Construct & Create: Machine Parts & Performance + native TCon parts | Pack supplies recipes/roles; selected settings affect native machines, construction-only ingredients do not imply ratings; acceptance remains family-specific |
| Pressure/electrical supply to Create | PneumaticCraft + Compressed Creativity / PowerGrid | Pack gates access; native storage, networks and conversion supply existing kinetic machines rather than replacement processing blocks |
| Kinetic transmission demand | Create: Transmission Losses | Pack config sets component/RPM costs; no material-dependent shaft loss |
| Geological deposits and processing | Realistic Ores | Era inputs only; see [`progression.md#realistic-ore-processing`](progression.md#realistic-ore-processing) |
| Pollution and radiation environment | Pollution of the Realms / AdPother and other retained native systems | ChemLib Hazards simulation is retired; independent emission, detection, and protection remain native to their owners |
| Industrial heat | Heat Sync | Era placement and integrations; Heat Sync owns storage, transfer, ambient mapping, and Create boiler heat |
| Dimension Fonts | Dimension Drink | Recipes and learning references only; Dimension Drink owns obelisks, charge, sessions, tickets, and arrival sites |
| Vanilla vessel durability and recipes | Cross-Mod Fixes & Tweaks (recipes, threshold and drops) + Tinkers' Construct & Create: Machine Parts & Performance (part ratings, chest upgrades and placement) | No boat mutation or hiding script |
| Credited-kill spirit release, five core shard markets, vanilla village jobs and matching wandering offers | Malum: Spirit Shard Trading | No parallel KubeJS spirit source, trade catalogue, profession conversion, or kill-drop script; pack policy only retires old coin/equipment surfaces |
| TConstruct affixes and Epic Fight mapping | Tinkers' Construct Affixes | Pack supplies no parallel material-affix catalogue |
| World succession | Lineage: World Succession & Inheritance | Active provider; the pack owns the dedicated-server supervisor. Membership is not save-migration evidence. |
| Persistent footprints and notes | Player Traces | Pack supplies runtime configuration and deploys its independent JAR |

The five active Machine Block IDs are:

- `kubejs:andesite_machine_block`
- `kubejs:copper_machine_block`
- `kubejs:brass_machine_block`
- `kubejs:airtight_machine_block`
- `kubejs:electrical_machine_block`

The former `kubejs:space_machine_block` stays retired; Creating Space uses the existing electrical control and pressure machinery.

Old Machine Casing identities, generic washed/tailings forms, duplicate ore
catalogues, and universal recipe-introspection scripts have no active owner.

### Dimension Font charge contract

An unmodified obelisk has 15,000 maximum charge, a 600-charge start cost, no join
cost, and 1.25 passive charge per inactive tick, refilling the base capacity in ten
in-game minutes. `RunRegistry.tickActiveRun` drains only the modified
base amount (80 per second), independent of party size. Capacity and efficiency
may change run length; a full unmodified Font supplies 180 active seconds
after its start cost. Starting and joining charge is deducted only after the
backend accepts the transition; exhausted charge returns participants and closes
the run. The origin chunk is ticketed for the active run. Arrival sites have no
resource-fluid storage, input slot, compatibility item, or resource scatter.

### Settlement Roads retirement

New chunks no longer receive Settlement Roads routes. Gorgon temples, graveyards and mausoleums use Ice and Fire's own structure placement. Existing terrain is not regenerated. Back up and test a copy before upgrading an existing save.

### Validation and deployment

Custom-mod repository, artifact, and command ownership is canonical in
[`implementation.md#custom-mod-workspace`](implementation.md#custom-mod-workspace). A source change is complete
only after that repository's documented validation passes. Deployment uses the
reobfuscated runtime JAR from `build/libs/` only when explicitly requested. Pack-local checks use `./gradlew test` separately from runtime acceptance.
The [flag-only distribution route](testing.md#fresh-distributions-explicit-optional-runtime-tiers) refreshes Packwiz and packages once; by default it runs no runtime tier. `package-ready.json` is not acceptance. `ready.json` requires Smoke and every other selected tier to pass on that unchanged pair. [PT qualification](releasing.md) requires fresh Smoke for each new distribution and the full applicable checklist, not just the flag-only tiers.

## Performance And Mods

This document records current pack state and operational constraints. Active downloaded mods are
the current `mods/*.pw.toml` files; active Good Content JARs are the machine-readable
`gradle/active-custom-mods.json` inventory documented in [Custom Mod Workspace](implementation.md#custom-mod-workspace).
Generated runtimes and old profiling directories are not authorities for active state.

### Active integration state

Bumblezone 7.20.1 remains an active Font expedition realm; Rats 8.1.3 remains installed but
normal Ratlantis player access is retired. `seed_nurseries` owns Bumblezone food flora and
propagation. Ordinary Rats resources and creatures remain; Ratlantis rehoming into Overworld coastal or cave biomes is removed.
Better Ratlantis Logistics, its custom components, bait restriction, abyss and vaults are removed. With Midgard (fork): Overworld Biomes, Hexerei owns mahogany
wood and progression; `dthexerei` restores dynamic Hexerei mahogany, willow,
and witch hazel trees. The CurseForge Dynamic Trees addons for Aether and Twilight Forest remain
active, along with `dtmalum`.

[TaCZ 1.2.0-hotfix2](../mods/timeless-and-classics-zero.pw.toml) is active with playerAnimator and client-only Accelerated Rendering. Create Armorer,
Applied Armorer, and Immersive Armorer remain external gun-pack ZIPs under `tacz/`. Manufacture
weapons, ammunition, attachments, ammo boxes, and turret hardware in PneumaticCraft Pressure
Chambers. Build the base Gunsmith Table in the chamber, then use its **Misc** tab to issue a
paper work order for the desired variant. Load the order and the materials listed in the
chamber recipe. Large bills return an updated order for the next pressure step. A paid
step carries the exact bill, gate, output, and conditions that issued it; it cannot pay
for a newer bill. Unpaid phase-zero orders still start at the first step and pay the
whole current bill. Do not discard or recycle an unmatched paid order: keep the paper
and its source/phase NBT for recovery. There is no automatic refund for old or changed
bills. An operator should compare the exact prior distribution's recipe and payment
steps before authorizing a replacement or reimbursing verified materials; if necessary,
inspect the old recipe on a disposable copy, not by rolling back the shared world.
The table never manufactures equipment; ammo boxes and benches have direct chamber recipes.
The gates remain brass for base TaCZ, precision assemblies for Create Armorer, electrical
instrumentation for Immersive Armorer, and AE logic for Applied Armorer and turrets. Shared
technology recipes, such as PowerGrid's Mechanical Crafter recipe for integrated circuits,
are unchanged. Existing items and placed benches keep their IDs, and the spawn bonus chest
no longer grants a starter gun. Candidate validation checks the three gun-pack ZIPs against
their manifests.

The pinned Valkyrien Skies transport family is active on both sides:

- Valkyrien Skies `valkyrienskies-120-2.4.11.jar` (original pinned upstream artifact);
- Eureka `eureka-1201-1.6.3.jar`;
- VS: Clockwork `clockwork-0.5.7.2.jar` with standalone `kelvin-1.20.1-0.5.2.jar`; the shaped gas engine inherits the mean transfer rating of its two configured ducts;
- Trackwork `trackwork-1.20.1-1.2.4.jar`.

ParCool 4 and Valkyrien Skies resolve their original JARs on both sides. Epic Fight remains in battle mode; `camera_mode = "ALWAYS_BACK"` removes its detached shoulder rotation. Pack defaults disable ParCool Dodge and leave both dodge inputs unbound. There is no Epic ParCool bridge or bridge-specific Mixin cancellation. Cross-Mod Fixes & Tweaks' `DashClient` handles double-taps of left, back and right. It uses ParCool's one-move velocity override and reports dash cost to the shared server pool, leaving position updates to vanilla. Verify multiplayer displacement, exactly one 200-point debit and normal forward sprint. It never starts a roll; its sound and particles are local. `DodgePolicy` rejects Epic Fight dodge-slot casts on both sides, not knockdown recovery. Cross-Mod Fixes & Tweaks retains the narrowly bound VS MixinSquared cancellations and its vibration bridge. Earlier locally modified JARs remain only in historical builds/commits and recovery, not the active Packwiz index.

Eureka owns primitive post-Part-Builder wooden watercraft, Trackwork is a peer of Create trains,
and powered Eureka/Clockwork flight progresses through Aether, Airtight lift, PneumaticCraft gas
hardware, and PCB-controlled stabilization. Automated pack tests own startup and broad
compatibility only; helm control, camera behavior, rendering, specialized add-on mechanics,
observer synchronization, and ship persistence remain manual-playtest surfaces. Epic Fight's
optional third-person combat camera remains player-controlled.

Complicated Bees, EMI Ores, Forgotten Ruins, Ice and Fire, Hexerei, Malum, Occultism,
Goety, Ars Elemental, Ars Creo, Ars Energistique, Polymorph, Supplementaries, Amendments, Genetic
Animals, Fowl Play, Advanced Chimneys, and Realistic Block Physics are active. Farmer's Delight,
Ube's Delight, Farmer's Respite, and Brewin' and Chewin' are the active Delight food-and-drink
set. The Journal inventory owns Sort, Quick Stack, and Trash with Undo; the previous separate
inventory utility mods are removed. The maintained `config/adchimneys/` definitions cover active furnace,
burner, smeltery, and generator emitters.

Weapons of Miracles is added as a pinned candidate input. Its Epic Fight and tooltip
ownership must be reconciled against the exact installed version; manifest
presence does not qualify broad combat behavior. Electrochemistry's optional branch
is retired; PneumaticCraft native petroleum, plastic and PCB etching remain. ChemLib acids and the custom PLA/PP acquisition chains are retired; Manufacturing's existing material registrations remain for save continuity. Seasonal Daylight is removed. Seasonal Trees remains in the fresh-world candidate;
[Simple Day Length Extender](../config/simpledaylengthextender-common.toml) controls day length.
Preserve existing saved calendar state.

Create Sifting 1.8.6 is active with Create 6.0.8. String-mesh hand sifting is the
pre-power ore separation path; standard and Brass Sifters automate the same recipe
language. Advanced and custom meshes are hidden and unobtainable. Create fan-based
Bulk Washing has no recipes; water treatment belongs to Spouting.

Claustrophobic Dungeons, Dungeon Crawl, Create Big Cannons, Reliquary, Undergarden, Lost Cities, Deeper Darker,
Temperature Bands, the standalone coolant mod, the redundant fission-reactor mod, and Create New Age remain retired.
Forbidden and Arcanus, Roots Classic, Mahoutsukai, Eidolon, Theurgy, Psi, and Hex Casting have no
active Packwiz manifests and are inactive unless deliberately reintroduced.

FTB Quests, its Good Content integration, FTB Teams, FTB XMod Compat, and FTB Filter
System are retired. FTB Library remains required by Satako, and independent FTB Backups
remains active. Learning is owned by Threads, loading lessons, hover, and native surfaces.

### Runtime and memory policy

`release.main.kts` separates packaging from testing. [PT](releasing.md#start-here) and
[flag-only distributions](testing.md#fresh-distributions-explicit-optional-runtime-tiers) can reuse
verified inputs; packaging alone runs no runtime checks. Runtime fixtures extract the unchanged pair
and change disposable EULA, authentication, and port settings, plus disable FTB Backups'
scheduled backups inside the fixture. The production backup configuration is unchanged.
The production server profile
uses the root 4 GiB initial and 16 GiB maximum heap baseline.

Full-pack memory pressure is primarily a content/profile question. Do not remove active content or
promise a low-memory target without a new measured comparison against current manifests. Model,
texture, atlas, native/render, worldgen, and decorative surfaces must be measured together; JVM
flag changes alone do not establish a smaller supported profile.

Runtime recipe-audit and block-hardness diagnostics ship disabled. An explicitly requested
`server` or `all` suite invokes the packaged runtime-data dumper, requires a complete snapshot, and
atomically refreshes ignored `generated/runtime-dumps/`. Incomplete snapshots never replace the
last complete one.

### Shader defaults

Oculus starts with [Mellow v3.5.1](https://modrinth.com/shader/mellow/version/PBhzx8fG) enabled.
`shaderpacks/Mellow-v3.5.1.zip.txt` supplies its settings; the basename must match the bundled archive.
Rebuild with `python3 scripts/mellow_particles.py STOCK.zip OUTPUT.zip` using the original
3.5.1 download. The held-light patch reads the brighter hand's emitted level, uses warm torch light for unmapped emitters and assigns Ambrosium torches the vanilla torch palette. Compare each hand against an unlit item with shaders on and off. The other change adds an Overworld particle pass. Weather2 uses the particle shader;
Mellow's stock textured-lit fallback discards particles beyond the terrain handoff even over
empty sky. The new pass checks opaque DH depth instead, using the projected particle position.
Check a distant storm head-on and behind a ridge with Mellow and DH enabled. The historical
terrain and water changes stay retired. For archival reproduction only, use
`python3 scripts/patch_mellow.py STOCK.zip HISTORICAL.zip` with an output outside `shaderpacks/`.

**Historical patched shader (Build 145).** The archive had a local Overworld
`gbuffers_particles` pass: it reuses `gbuffers_textured_lit`
without the Distant Horizons terrain-distance discard, since DH does not replace Weather2 cloud
particles with LODs.

The patched ZIP was paired with the Cross-Mod Fixes & Tweaks build containing `MellowLodProgramMixin`.
On Oculus 1.8.0 / DH 3.4.1 / Embeddium 0.3.31, DH draws first. Before the DH passes the
client supplies `bcVanillaSections`: a camera-relative 16³-block section map from Embeddium's
main-view geometry lists and visible mesh faces. Solid/cutout and translucent availability
are separate. The DH shaders use the interpolated position inside the owning face, not a
jittered pixel or the depth of a seabed in a neighboring chunk. Without the bridge the DH
side uses the stock near discard, so the ZIP alone cannot provide the close fallback.

The reverse check combines live `dhDepthTex0` with a frame-cleared R8 marker (`colortex10`)
for DH terrain, translucency, water or a sole opaque surface. An opaque floor isn't evidence
of water. A DH terrain sample more than one block below vanilla terrain isn't a replacement
just because the two occupy the same column. Where the fade selects opaque DH terrain, the
shader also rejects later terrain and water behind it, even across a chunk boundary. Mellow
keeps the original 8-block dither, DH bias and `DH_CUTOFF` of 16. Section availability isn't
a per-block guarantee and cannot recover LODs clipped or never submitted.
Check in-game: ascend over a ledge with water and terrain below it, looking straight down
and obliquely through the handoff. Approach cached terrain before vanilla draws, repeat with
an empty LOD cache, inspect leaf cutouts and shallow water across chunk edges, and check Weather2 clouds.
Compare the normal handoff to stock 3.5.1 using the same camera and settings.

Keep rigid host blocks and assemblies out of plant-motion mappings. Ordinary ores, including
SubWild-hosted deposits, should not glow; Mellow maps only lit redstone ore states to a light class
(`scripts/test_shader_ore_glow_disabled.py`).

The optional EV substrate data in Ore Deposits & Surface Samples covers SubWild's full terrain lining blocks and
its vanilla surface palettes except snow blocks and regular, packed and blue ice. These four exclusions
retire 36 EV IDs relative to Build 132; check a backup copy of existing saves before updating.
The current private lining type matches only the eight geological deposits. The Build 132 comparison predates Ironstone retirement.
Gravel, blackstone and basalt reuse their existing EV IDs and retain their other type. No ore
placement frequencies or height bands change. Registration alone does not prove natural exposure beside a matching host. The owning mod's
`tools/check_subwild_chunks.py` still requires Ironstone on its reference seed; it cannot qualify the eight-family candidate.

The Ore Deposits & Surface Samples client integration with BetterGrassify 1.4.4 treats vanilla grass, `config/bettergrass.json5`
`moreBlocks` and their grassy ore margins as connected turf in FANCY mode. Keep that list limited to grassy
terrain, not plants or the EV margins themselves: the ore model uses BetterGrassify’s slope test but draws its
own tinted grass beneath an untinted mineral layer. Registering ore IDs directly would repaint the minerals.

### C2ME, Distant Horizons, and world generation

After Build 152 the fresh-world candidate enabled paired async I/O and replacement storage (rolled back after Build 226) in both `config/c2me.toml` and `server-config/config-overrides/c2me.toml`. Parallel features are enabled separately following Cataclysm retirement. GC-free serialization stays off for Architectury. These are source settings, not runtime qualification.

**Build 155 aquifer equivalence failed.** On fresh disposable seed `2035470883242020178`, `lineage-aquifer-kr4u3hjz` and `lineage-aquifer-_yirg909` compared C2ME `optimizeAquifer` off/on, with Better Caves present in all four launches and the optimizer mixins verified only when enabled. The 27 chunks (3×3 from each of `-80/-160`, `10000/0`, `320/448`) had 1,105,920 cells at Y −128 through 31. Counting exact water and lava block IDs, 2,568 then 2,844 cells differed. Repeats also varied (704 off/off, 342 on/on), but 2,211 cells changed identically in both pairs, including 1,021 neither-to-lava and 1,067 neither-to-water. The third comparison (`lineage-aquifer-p3qyicd9`, with the server calendar fix) differed at 2,591 cells. Across all three pairs, 2,156 cells changed in the same direction. This is not proof of corruption or attribution to a specific mixin. Do not assume seed parity. **Decision: leave `optimizeAquifer=true` in both configs.** The strict comparison remains a diagnostic, not an assertion that different terrain is broken. Revisit for reported underground gameplay problems or a demonstrated technical failure. Record seed, build, position and fluid behavior; compare fresh fixtures, not changes to a shared world. No change to paired async I/O is implied.

**Restart continuity is a separate check.** On modified Build 155 with optimization enabled, the first quick restart (`lineage-aquifer-continuity-pwch9q1k`) added six water and four lava blocks, all flowing, with 13 fluid ticks still scheduled in the sample after shutdown. `lineage-aquifer-continuity-kzn5p7bb` allowed a fixed minute of simulation before taking the baseline. At 1,205 additional ticks no fluid updates were pending in the sampled sections; all 1,105,920 mask cells matched after reboot. This is a one-seed observation, not an underground gameplay assessment.

**Parked Create couplings (after Build 155).** Create 6.0.8 still iterates parked minecart controllers after entity ticking ends. Its rail read can renew FULL chunk tickets, including around Rail Beetle sidings. Cross-Mod Fixes & Tweaks skips a coupling physics step only on the server when both carts exist and neither position is entity-ticking. Checking simulation status does not read blocks or request chunks. Leave active pairs, boundary pairs with a ticking end, client simulation, controller persistence and ticket expiry to their owners. See [Lineage diagnostics](testing.md#follow-up-lineage-diagnostics-modified-build-155-fixtures).

`config/DistantHorizons.toml` sets the client LOD render radius to 256 chunks
(`client.advanced.graphics.quality.lodChunkRenderDistanceRadius`). This is not a server
request limit. The pack leaves generation and sync limits, bandwidth and LOD transparency
to DH's defaults. Check the generated config for effective settings on existing installations.

After Build 141, the standalone Exploration Load Control mod is retired. Remove its old JAR
when updating both replacement mods. `recipe_exports` reads the existing
`better_exploration_load_control-common.toml` and monitors the tick budget without setting or
clearing any DH generation override. DH manages its own throttling via `limitIfServerUnhealthy`.
`/better_exploration_load_control performance_status` reports p50/p95/p99/max and the base DH
setting. `wouldPause` is the old policy's hypothetical decision, not DH's generation status.
The automated pack-session client disables distant generation, so its soak results cannot establish
that unseen terrain fills in beyond vanilla render distance on a normal installation.

The controlled exploration acceptance budget is measured after 60 seconds of warmup over a
ten-minute fresh-terrain route: median at most 40 ms, p95 at most 50 ms, p99 at most 100 ms, and no
tick above 250 ms. Pauses, saves, maintenance commands, and dimension transitions are separate
scenarios. C2ME already prioritizes chunk tasks by ticket level and distance; a strict global
near-player-first guarantee is not claimed because dependency chunks, synchronous player-critical
loads, forced tickets, and cross-dimension work must remain starvation-free. Keep the paired C2ME
IO compatibility settings above unchanged unless separately validated.

Performance evidence must use fixed candidate hashes, seed, route, view/simulation distances, DH
and C2ME settings, forced-ticket inventory, and host-load notes. Capture the same loaded-terrain
control and fresh-terrain route with `spark profiler start --timeout 600 --thread *
--ignore-sleeping`, plus a server-thread spike capture with `--only-ticks-over 50`. Store the
profiles, measurements, and sorted SHA-256 manifest under
`workspace_artifacts/evidence/performance-fonts/<UTC>/`; do not treat paused time, maintenance
commands, or the pre-event-driven Heat Sync profile as a gameplay baseline.

#### Guarded C2ME async I/O

Cross-Mod Fixes & Tweaks snapshots Dynamic Trees' mutable Poisson bytes under the provider monitor and detaches C2ME alpha.13 cached NBT before completing a pending read. The supervisor waits for native shutdown instead of forcing a second flush or killing a live successor writer. A failed Forge exit with a pending reset leaves `control/failed-reset-exit`; verify the stopped source world before manually clearing that veto.

**Rolled back after Build 226.** In a disposable Industrial Heat run, both elevated test platforms and their machines were absent from the saved chunks after rapid unload and return. This does not isolate the faulty writer. Keep `ioSystem.async` and `ioSystem.replaceImpl` off together. Do not change generation scheduling or assume the rollback repairs previously lost data. Back up stopped worlds and check known builds and inventories before continuing. Before any reactivation, verify the guards load and stress concurrent chunk reloads, ordinary restart and a supervised successor transition in disposable fixtures. Check saved chunks and tree data for hangs, loss and cross-world leakage.

Creating Space has range-gated Earth-orbit routes to Twilight Forest, Fallout Wastelands and Abyssal City. The Ruined Citadel encounter was retired with Cataclysm. The Flesh That Hates is temporarily excluded pack-wide; its pin, configs, assets and both sets of structure overrides are under `disabled/tfth/`. Back up before opening older saves: removing the mod can lose registered blocks, items and entities. For the Sleeper test, In Control denies mob spawn checks in `the_deep_void:deep_void` and first joins of native Deep Void mobs there. Stalkers and falling corpses are switched off at source. This is not a purge of saved mobs. The Sleeper uses a non-mob grip and remains enabled.

`datapacks/hyle_deep` owns the exhaustive Hyle/Unearthed deep-stone pass beginning at Y -64.
`cross_mod_fixes` moves Hyle and SGI terrain conforming to decoration tail, completes only
leftover replaceable bottom-section host blocks during generation. Do not add a chunk-load
replacement sweep: it could rewrite player-placed stone.

`cross_mod_fixes` owns Dynamic Trees soil aliases for Immersive Weathering (including farmland
and mulch), Unearthed (plain and grassy regolith and overgrown stone), and Unearthed: Tillable Regolith
(tilled regolith). They reuse registered Dynamic Trees rooty dirt, grass, or mud; removing a tree
may leave the substitute rather than restore the original soil. Ordinary species restrictions still
apply. Dirt-like aliases may admit trees in newly generated chunks as well as player planting;
there is no existing-chunk sweep. Do not put these definitions under `datapacks/*/trees` (Dynamic
Trees 1.4.11 does not load them from there) or restore references to unregistered `rooty_unearthed_*`
blocks.

Realistic Block Physics gives narrow Create transmission blocks an anchored-network profile.
Create clipboards, Framed item frames and Hexerei drying racks use support-only wall attachment. Hexerei fluids,
functional furniture, and internal multiblock/model-state blocks are excluded from structural
physics; its windows, fabric blocks, and shaped fabric carpets use glass, wool, and carpet profiles.
Pollution of the Realms ash layers are excluded from solid physics. Every custom Realistic Ores deposit covered by
stone configured features must retain a matching Excavated Variants gravel definition.
Generated RBP assignments are registry-exact and mutually exclusive. Loose sand physics are reserved
for granular blocks rather than pickaxe-mined masonry; full blocks, slabs, stairs, and walls use
material-appropriate construction or wood profiles with shape-scaled mass and support.

RotaVision 1.0.2 shows a translucent context-oriented ghost for every held BlockItem, even before a
manual rotation is selected. Cross-Mod Fixes & Tweaks asks the server for a rate-limited, read-only RBP
evaluation of the proposed states: teal is supported in the current server snapshot, pulsing amber
predicts a fall or crushing failure, red remains vanilla-invalid placement, and white means the result
is unmanaged, unavailable, pending, or stale. This is an advisory snapshot rather than a future
stability guarantee; it never blocks placement, schedules physics, or mutates RBP stability data.
Beds, doors, and double plants include their companion state. Building Gadgets and Create schematic
systems are intentionally outside the v1 preview scope.

### Custom compatibility ownership

`lineage` owns dedicated-server succession and the persistent schematic library.
`footprints_and_death_echoes` owns world-local, bounded movement and annotation data under the active save; it
does not composite the viewport or import server-root legacy data across generations.

`cross_mod_fixes` owns the active compatibility repairs for Dynamic Trees/Aether, Hyle,
Unearthed soil and farmland, Smoldering & Charred Blocks ground, C2ME safe-random noise, Weather2 fog under Oculus,
PVJ Nether groundcover, TFTH proximity audio, and Dimension Font bounded placement. Dynamic Trees
falling trees remain item-drop only. Dimension Font layout version 3 is new-world data and does not
deserialize old pieces.

`pillager_scouts` bounds its loaded-column sampling, route search, and spawn production; it must
never load terrain to seek a route. Village fortifications likewise keep tick work
bounded and clean transient state. `scout-your-spawn` owns first-join spectator scouting and permanent spawn locking.
The [pack Embark config](../config/scout_your_spawn/embark.json) selects `progression`, not the bundled `none` template. Generation zero without perks is spawn-only; Lineage perks govern later class and Embark access.
The active pack includes World Management and launches the dedicated server through its
supervisor for succession. Generation zero uses normal Minecraft/Forge spawn selection;
the custom initial-spawn search is not shipped. The supervisor still refuses automatic
startup on a legacy `.lineage/initial-spawn/active-v2.tsv` marker. Back up the whole server first. Inspect the protected attempts, original `server.properties.before`, final world name and any player data/login marker before manual recovery. Restore the original properties bytes if interrupted; never clear the marker blindly, promote an attempt by hand, or delete an established save to retry. Do not open old single-player staging folders as normal saves. Successor-world landing behavior is separate and unchanged. Back up the complete server directory
and review save compatibility before opening an existing world with the restored mod.

### Heat and pollution authority

`heat_pipes` owns industrial heat storage, transfer, pipes, ambient bridging, hot water, and coolant
exchange. Create: Power Grid retains its electrical and device-overheat simulation; its optional
`ThermalBehaviour` adapter exposes that temperature to HeatSync without creating a second heat API.

ChemLib, ChemLib Hazards, and Better Airtight Machines are absent from the active
pack. Their contained-gas, criticality, decay-heat, and radiation hooks do not
run. AdPother independently owns its configured pollutant movement, impacts,
detection, protection, emitters, chimneys, filters, and cleanup. PneumaticCraft
retains native pressure, thermo-plant, petroleum/plastic and PCB etching behavior.

Rebuild and deploy custom JARs through [Custom Mod Workspace](implementation.md#custom-mod-workspace). Run pack
suites only when explicitly ordered, following [Testing and fresh distributions](testing.md#smoke-overworld-tele-soak-tele-soak-and-fresh-distributions).

## Distant Horizons 2.4.5 render geometry audit

**Historical only.** The [current pin](../mods/distant-horizons.pw.toml) is 3.4.1. The geometry below was inspected on the following older Forge 1.20.1 artifact and has not been established for 3.4.1:

- File: `DistantHorizons-2.4.5-b-1.20.1-fabric-forge.jar`
- CurseForge project/file: `508933/7375280`
- Packwiz SHA-1: `ce3814dd5971edda4d04c3a42ef0df5c6cf8e10d`
- Inspected copy: retained multiplayer fixture at `generated/test-evidence/20260913T220011Z-357174/multiplayer/fixture/client-1/mods/`

### Transform path

`LodRenderer.setShaderProgramMvmOffset` computes the LOD origin relative to
`RenderParams.exactCameraPosition` on all three axes and supplies that camera-relative
position through `IDhApiShaderProgram.setModelOffsetPos` (and the corresponding event).
The standard vertex shader adds `uModelOffset` to the local vertex position, then applies
`uCombinedMatrix`. `DhTerrainShaderProgram.fillUniformData` forms that combined matrix as
projection multiplied by model-view. `RenderUtil.createLodModelViewMatrix` returns its
matrix copy without changing camera rotation or translation.

`RenderUtil.createLodProjectionMatrix` copies the active projection and changes only the
depth clip-plane terms through `Mat4f.setClipPlanes` (`m22` and `m23`). The horizontal and
vertical projection scale terms (`m00` and `m11`), which carry aspect/FOV, are retained.
The DH fade path inverts projection-times-model-view to reconstruct view-space positions
from depth; it uses the same matrix composition as terrain rendering.

### Source conclusion and boundary

The inspected source shows consistent camera-relative translation, preserved model-view
rotation, preserved FOV/aspect scale, and matching terrain/fade matrix composition. No
incorrect translation, rotation, FOV, or depth transform is evidenced in this exact artifact,
so this source audit records the existing geometry rather than introducing a speculative
transform patch. This is not a runtime visual acceptance: camera movement, FOV changes,
Oculus/shader combinations, terrain seams, and depth/fade appearance still require the
separate candidate/runtime visual review.

The earlier `DISABLED` transparency override is no longer in `config/DistantHorizons.toml`.
DH remains enabled. Test `COMPLETE` and `DISABLED` separately: only `COMPLETE` draws the
separate transparent terrain pass on DH 3.4.1. This is independent of the transform finding above.
