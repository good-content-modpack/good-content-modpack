# PT source planning

`./release.main.kts plan` is a read-only development preview, not a release request.
Run it in the pack beside `../mod_source/`. It inventories the pack and every repository in
`gradle/active-custom-mods.json`, checks Git roots and origins, and reports dirty trees and
classification failures together (exit 2). A missing top-level license notice needs review;
the filename inventory is not a redistribution grant. No versions, tags or releases are created.

`./release.main.kts plan --freeze` additionally clones the selected clean commits under
`~/.tmp/pt-sources-*` in detached checkouts. It copies only baseline mod JARs pinned by the
cloned Packwiz index and verifies SHA-256 before and after copying. Do not use partial snapshots:
`sources.json` is written last. This is source isolation, not a complete offline build cache,
a qualification receipt or permission to distribute. Protect the snapshot from subsequent edits.
The PT commands below repeat planning and freezing for themselves. A plan preview is never an
input to packaging. The existing flag-only package and strict qualification routes remain separate.

## Version proposals

`gradle/playtest.json` sets the shared iteration by explicit user direction. Planning uses the last
local signed packaged record. Without a baseline, it previews the first PT x.0.0 on every component;
it does **not** infer a free version from missing Git tags. For comparison, `--baseline FILE` accepts the last packaged component map,
including failed candidates, not the last public release. Format (abbreviated):

```json
{
  "schema": "gc.pt.packaged.v1",
  "components": {
    "good-content-modpack": {"commit": "<full Git SHA>", "version": "0.1.3"}
  }
}
```

Include every active repository. This file is a planning input, not trusted evidence. For each
commit since that baseline, include exactly one Git trailer `PT-Change: breaking`,
`PT-Change: marginal` or `PT-Change: none`. Until the first successful promotion, keep the pack
and mods on `x.0.z`: document breaking impacts and migrations, but advance `z` once per changed
component. Never relabel an existing package. If an unpromoted minor was consumed, resume after
the highest consumed `x.0.z` for that component. After promotion, a break takes precedence and
uses the next unused minor with `z` reset to zero. Otherwise marginal changes increment `z` once per candidate. Use `none` only after checking
that shipping inputs are unaffected. Test code inside `src/main` can ship. Pack changes are
classified separately; review the pack-level effect of dependency updates before packaging.
Versions are proposals until successful packaging. Development display suffixes describe the
checkout, not Forge dependency ranges or a change to upstream identity.

## Local workflow (shadow validation, publication disabled)

**Develop first, qualify separately.** `./release.main.kts --help` summarizes these choices.
Use `plan --brief` before choosing a route. A changed test does not by itself require repackaging.

1. **Prototype a fix.** With a sealed package and prior attempt, commit the relevant changes and
   use `failures --brief` → `retry --suite NAME --attempt ID`. While a failure is open, select
   **only that suite**. `verify-changes` previews broader diagnostics but `--run` is blocked.
   `plan --brief` shows the required isolated confirmations. See the repair gate below.
   Neither creates a dist, consumes a PT version nor earns qualification credit. With unchanged
   shipping inputs they use sealed providers; shipping edits can rebuild changed and typed providers
   plus dependents without packaging. Selected suites still compile and run. Exact-pair diagnostics
   require the actual packaged fix and explicit selection.
2. **Package only when needed.** `build` can reuse verified outputs from the last sealed package,
   even before the first promotion. A new package consumes versions. `diff` is **not** this shortcut:
   without a promotion it falls back to `full`, and shadow Diff always runs every check.
3. **Choose the evidence required.** On unchanged bytes, `resume SERIAL` may reuse verified matching
   passes; a shared harness change can invalidate them all. `test --force-test` runs every check fresh
   without rebuilding the distribution. Neither proves a fresh source rebuild. Only choose `full`
   when every mod must also be rebuilt. Forced same-version reproduction needs original mod commits;
   use a separate clean checkout for updated verification-only revisions.

```sh
./release.main.kts plan --explain         # projected changes, dependencies and ordered suites
./release.main.kts full --offline         # fresh source build + every suite, no publishing
./release.main.kts diff --offline         # last passing baseline, Full if none; no publishing
./release.main.kts status                 # also --attempt ID, --diagnostics
./release.main.kts stop --attempt ID      # graceful stop at next workload boundary
./release.main.kts storage                # dry run of checkout retirement
./release.main.kts storage --apply        # same guarded sweep as automatic retirement
./release.main.kts retry --suite repo-rail_beetle --attempt ID --offline
./release.main.kts retry --suite unit-heat_pipes --tests package.Class.method --offline
./release.main.kts build                  # package or return an identical candidate
./release.main.kts test                   # latest candidate, never publish
./release.main.kts review                 # exact assets and changelogs; no rights granted
./release.main.kts resume SERIAL          # latest serial only; publishes only if enabled and qualified
./release.main.kts release --force-all    # full rebuild + test; release intent
./release.main.kts recover                # reconcile interrupted successful packaging
```

Full and Diff are RC requests, not publication requests. After admission a replacement asks the
previous owner to stop, waits for its current workload to drain and takes the release lock. Stop
without an ID targets the current owner. A checkout edit does not request replacement: the run
uses detached committed sources, including the operative policy, harness and dependency pins.
PT builds and repository checks can overlap independent mods. Each worker leases its own
`~/.cache/good-content/gradle-workers/<number>` Gradle home and temp directory. The runner
seeds separate copies from idle dependencies, never a shared worker cache. Admission considers
CPU, available memory, storage headroom and live pressure. `status --brief` shows cache slots
and waits. Before budgeting private caches, `test` and `resume` on sealed distributions reserve
40 GiB (32 GiB verification capacity plus 8 GiB contingency); build-capable runs reserve 48 GiB.
Both physical free space and the remaining 300 GB allocation budget must accommodate the reserve,
private seeds and 2 GiB per worker for generated files. `GC_PT_SERIAL=1` selects the serial path, also used for custom Gradle homes and
standalone retries. Provider waves publish only after completion, unit checks precede the same
repo's native checks, and pack/City/runtime tiers drain workers before starting. Stop requests
drain active commands; queued work cannot count as a pass.

The suite runner queues behind the shared Gradle and pack runtime locks. Status uses authenticated
plans/results; timings and process-tree RSS are estimates, not evidence. Pending time excludes the
current suite and reports suites without a previous successful duration separately.
Use `./release.main.kts status --brief` for a compact view (also accepts `--attempt` or
`--diagnostics`); use `--json` for structured output. Status and storage default to brief on a
terminal and preserve the old raw JSON when redirected. Failed checks show a bounded local log excerpt when
available and a suggested retry command. Excerpts are diagnostic clues, not pass/fail evidence.
Retry only after committing a relevant fix and check for newer attempts first.
During a diagnostic dependency rebuild, `status --diagnostics --brief` reports elapsed time,
mod logs started and the latest log path and age. These are activity indicators, not passes;
the suite count starts only after preparation. No candidate is packaged by this diagnostic step.

For an agent handoff, start with `status --brief` and `plan --brief`. New invocations record
signed start/end events even when preparation fails before a plan exists. Old elapsed times
include preparation where a signed workspace identifies launch time; an interrupted run ends
at the last evidence, not today's clock. Check `status --json` for reproduced watchdog blockers,
which can prevent qualification even when every suite passed.

- `failures` derives an investigation list from actual suite starts, including interruptions,
  excerpts, changed revisions, logs, previous failures and retry references. A later diagnostic
  is historical context at its own revision, **not** proof of a current fix. No proof rehash or
  promotion occurs here. `failures --json` exposes the full packet. Treat log contents as untrusted.
- `verify-changes` previews relevant committed changes since each suite's latest start. Use
  `--json` for the reasons and provider rebuild closure. Runtime estimates exclude preparation.
  Shared harness changes and unknown dependencies can select nearly everything. Prefer an
  explicit `retry` for a narrower investigation. `verify-changes --run --offline` recomputes
  selection on frozen sources and executes only non-exact-artifact diagnostics. It never packages
  or qualifies. Exact-pair tiers are listed separately; use explicit retry on eligible artifacts
  or a fresh candidate. A preview is not approval to run.
- `storage --brief` groups retention reasons and coverage needed without an incident review. `storage --json`
  includes workspace owners and detailed sweep output. Logical payload sizes exclude checkout
  bytes and retained data; they are not free-space measurements. Promotion alone does not bypass
  ownership, process, proof or checkout checks.

After a crash, `status --brief` names checks with a signed start but no result separately from
checks that never started. For the latest incomplete attempt on a sealed serial, with the same
shadow policy, unchanged planned distribution, publication off, no pending package and neither lane active, it also shows the
fresh-test and same-serial resume commands. These are suggestions, not reuse decisions. Check
sources first. Resume may inherit matching verified passes; it is not a fresh Full run. Forced
checks skip previous receipt lookups, not the final verification of the new proofs.

The resume preview compares the interrupted attempt's signed harness inputs with the pack's
committed HEAD, not working edits. JSON status lists `prior_passes` and `harness_changed`.
A match is not a reusable pass: the runner still checks the latest start/result, serial,
dependencies, policy, environment, distribution where applicable and proof hashes. A new
repository fingerprint intentionally invalidates older keys once. Thereafter pack-only
`src/test/kotlin/` and Heat fixture edits no longer reset mod unit, compile or repository
checks. Shared runner changes still invalidate all of them. Full always runs fresh.

Diff compares with the latest signed promotion, not the last packaged serial. It rebuilds changed
providers and their build dependents. In shadow, **every** suite still executes; validated reuse
would additionally require the baseline's exact receipt and intact current proofs. Full forces all
builds and checks. Both start with server-kit then fresh Smoke; failure of either stops the run and
leaves remaining suites unrun. After these gates, the planner moves suites whose latest
completed RC result was unsuccessful to the front, including their unit/compile or City startup
prerequisites. A stopped run that never reached a suite and a passing diagnostic do not erase
that priority. `plan --explain` previews the order. This changes no suite selection, eligibility
or evidence requirements. **Every failure stops new suite admission**, including blocked or
unsupported checks. Already running peers finish and record their results. Everything not started
is unrun, never a pass. There is no automatic retry.

**Repair gate.** Before another package or qualification, each failed suite must pass twice in
consecutive separate `retry --suite NAME --attempt ID` runs against the same committed fix and
matching inputs. Use the failure ID or the latest retry ID reported by `plan --brief`. The runner
compares both runs to the failure and rechecks their signed records and proof hashes. A subsequent
failure resets the count. Filtered, grouped, standalone, `--incident` and `--flake` runs cannot
clear the gate. Neither stopping an attempt nor forcing a build or test bypasses it. Diagnostics
never count as RC checks. If **only** exact-artifact checks are pending and shipping changes need
new bytes, incremental `build` alone is permitted first; then verify those checks individually on
the new pair. Combined build-and-qualify commands remain blocked.

Retry selects `--suite NAME` (repeatable), `--mod ID`, `--closure ID` (affected repository lanes),
or `--failed` from a recorded attempt. `--tests` selects a JVM test within a single unit lane.
Use `--attempt ID` for the reference attempt, otherwise the most recent plan is used. Commit the
relevant fix first. Only use `--incident 'evidence ...'` for demonstrated infrastructure trouble
or `--flake 'investigation ...'` for intentional flakiness diagnosis. Unpackaged shipping changes
use a provider-only build; exact-pair diagnostics require a packaged fix. `diagnostics/` consumes
no serial and confers no credit. A diagnostic owns a separate lane and can run while an RC is
qualifying; conflicting builds and sessions queue at the shared workload locks. Use `status
--diagnostics` and `stop --diagnostics` to target it. Follow up with a clean Diff or Full.

`--force-build` applies to build and release, `--force-test` to test, release and resume.
`--offline` requests offline Gradle resolution for mod builds, repository tests and the Industrial Heat fixture. It is **not** a
network sandbox. Do not claim offline qualification without testing all external tools and caches.
New source inputs must be committed. Do not stash another developer's work or silently select old
sources. The approved iteration is 0. Increment once per component on successful packaging, not
qualification. `plan` reports an upper bound for provider changes through `dependsOn`. A dependent
with no direct bump retains its version when recompilation under its existing label produces
**exactly** the previous JAR digest. That edge stops propagating. Providers with additional
class-tree outputs stay conservative. The packaged ledger, not the preview, records actual versions. On a new distribution a changed compiled commit also
requires a direct version because the embedded source stamp changes even for test edits.
A test-only retry still uses the existing distribution. If a prior launcher packaged a new build
with only a commit-stamp collision under an immutable mod version, `recover` can seal that build
as **rejected**. It reports an error, preserves both proofs and the previous canonical mod bytes,
and requires `build --force-build` for the next serial. Never test, publish or reuse the rejected
pair. Other immutable-byte conflicts still stop recovery for investigation.
`src/main/resources/pt-mod-inputs.json` supplies the shared mod test-tree and verification-only
exclusions, typed providers and Lineage fixture list to the planner and Kotlin build. Keep
Forge ranges intact: `pt_version` and `pt_display` in `META-INF/better-content-source.properties`
are additional version fields. PT packaging appends `[PT x.y.z]` only to the primary mod's
`displayName` in the Forge Mods list. It leaves the original Forge version, dependencies, and
other mod declarations intact. Packaged records retain the resolved Forge version, declared
license, bundled notice paths and, for maintained forks, the upstream repository and revision.
These fields are inventory evidence, not permission to redistribute.

The PT local state is `~/.local/state/good-content/pt/`. Preserve the entire directory, including
its private receipt key, absolute paths, candidate trees and attempt history. Never commit it or
copy the key into a distribution. There is one packaging lock. An interrupted pending request
blocks another build. `recover` requires an intact package marker and checks the source-aware
inventory and exact digests. Each package also has a signed digest in `consumed/` so losing even
just the last package record cannot silently reopen a version. Only the matching pending request
can finish an interrupted digest write. Restore a missing ledger or digest from backup; these local
checks cannot detect rolling the entire state directory back together. Keep an independent backup.
If no marker exists, investigate the failed attempt and preserve the
request; do not fabricate a package or a passing result. Each verification attempt creates new
fixtures under `~/.tmp/`. Removing evidence there invalidates reuse. A development snapshot, a
shadow run and an ordinary `package-ready.json` confer **no** PT publication rights.

The workspace budget is **300 GB** (300,000,000,000 allocated bytes). `storage --measure` runs
one `du -sx -B1` traversal of the home filesystem under both workload locks. This counts hardlinks
once and excludes other mounts; it is not whole-drive usage or an atomic snapshot. Build, release,
Full, Diff, test and resume check this before heavy work and stop for investigation at the budget.
Targeted diagnostic retries remain available. Cleanup runs even below budget; pressure alone never
makes a protected file disposable.

Free-space admission reserves 48 GiB for packaging or 32 GiB for verification, then rechecks
18 GiB before runtime and 12 GiB before other checks. These are operating floors, not quotas.
After a new package is sealed the runner discards only private dependency-cache JARs that still
match an independent cache copy by SHA-256, never staged/proof JARs. Idle sweeps retry missed
package cleanup from signed history. The `storage` preview reports eligible file counts, logical
bytes and skip reasons, not measured disk savings. After a completed attempt
the runner removes allowlisted payloads and generated worlds only from
successful owned PT sessions. Shared verification caches and build intermediates require overall
success or verified retirement. Both `storage` and `storage --apply` require both PT lanes to be
idle, even for a dry run. Automatic sweeps defer rather than competing with an active lane;
per-run disposal also defers if the other lane is occupied. Run bulk disk inventories and external
cleanup only when both lanes are idle. At startup and exit, PT sweeps registered temporary clones and
signed attempts with an authenticated workspace identity. Successful, superseded and abandoned
snapshots are eligible when inactive. Crash orphans require promoted fresh interrupted and unrun
coverage or an explicit storage review.

**On version iteration**, the first idle sweep after a different nonrejected pack version is sealed
also checks older temporary verification and diagnostic provider workspaces. No separate cleanup
command is required. A proposal, same-version rebuild or rejected package does not advance this
trigger. The sweep retires eligible passed Smoke installations, local Maven/library copies, clean
tracked files and duplicate Git histories, plus allowlisted Gradle/Forge outputs and region files
from passing UUID GameTest fixtures without player data. It revisits signed retired checkouts once
for remaining outputs, excluding files added or changed after retirement. `storage --json` includes
`iteration` counts; completed sweeps record `iteration-cleanup/` receipts. Pinned versions, live
checkouts, independent caches, typed provider evidence and signed proof paths are not targets.

Additional idle cleanup is scoped to independent evidence:

- `preparations/` binds a snapshot directory to its inode and selected commits before cloning.
  If freezing stops before `sources.json`, only verified detached checkouts may retire. Unmatched
  `pt-sources-*` names appear as unmanaged in `storage` and never authorize deletion. A signed
  `retirement-intents/` entry lets a subsequent sweep skip **whole** repositories already removed
  during an interrupted checkout retirement. Damaged Git metadata still requires manual review.
- A successful forced same-version reproduction records its own proof paths and the original
  package identity in `reproductions/`, without a second consumption. Retire redundant detached
  checkouts, verified cache copies and unreferenced build outputs, not either ZIP, staged artifacts,
  typed providers or proof files. For older retained packages only pre-seal untracked build
  intermediates are eligible after version advancement. Source review uses the latest candidate.
- A signed `stopped` attempt has no summary. Even while a failure remains open, a verified
  **passing** runtime session from that attempt can release private installation JARs in `mods/`
  and `libraries/` predating its result. This exception does not touch worlds, failed sessions,
  the shared checkout, or the incident itself. `storage --json` shows both eligibility and retention.

A version change alone never resolves a failure. Without explicit review or fresh promoted coverage,
only disposable scratch from a terminal failure with **two matching isolated confirmations of each
failed suite** on the sealed repair can retire. Both must be the latest executions of that suite,
reference the original failure and have intact proofs. Failed installations, failed native worlds,
logs and the incident's package protection remain. This does not grant RC credit or write a review.

Keep complete failed installations while useful. After investigating **all** failures of one attempt,
preview `storage --resolve attempts/ID --because 'fix commits and why verification covers each incident'`
(or `diagnostics/ID`), inspect the selected executions, then repeat with `--apply` to write a private
signed storage decision. A repair needs a newer actual unfiltered pass for every affected suite with
changed inputs or revisions, finalized results and intact proofs. Never look past a more recent
interruption. Review the applicable fix and outcome, not just the suite name. Only if reproduction
is no longer meaningful (e.g. the affected implementation was removed) use `--unreproducible` and
explain the evidence instead. A single failed reproduction or an old date is not sufficient.
The decision itself removes nothing. Preview `storage` before `storage --apply`; subsequent idle
sweeps may also act. This is not qualification credit or incident waiver. Orphan payloads still need
manual review; successful and resolved session data are restricted to runner-owned paths.

Keep the latest development pair, the last two distinct promoted serials, and any serial with a
`pins/SERIAL` entry under PT state (decimal, no padding; pin before retirement). Before the first
promotion retain Builds 212/213 and the two newest nonrejected pairs. Unresolved consumers and
rejected pairs stay protected. An explicit operator retirement of a historical consumer's ZIP
hold requires an absent workspace, its signed `workspace-disposals/` record, and a separate
signed `retired-consumers/` decision binding the exact package, execution, disposal and incident. This
neither resolves the incident nor overrides another consumer, pin or rollback hold.

Once superseded by a newer nonrejected package, unpinned retained pairs (including rejected
pairs) can shed their detached checkouts under `package-checkouts/` with signed intent and
completion. The latest candidate retains its source for review and publication. No sealed ZIP,
proof or typed provider is removed by checkout retirement. When no holds remain, sealed pairs
and disposable build outputs retire under `disposals/` with signed intent and completion.
Archived versions, hashes, source manifests, staged providers, canonical inventories and
qualification records remain; an
expired ZIP is not available for execution. Do not interpret an absent archive without a matching
intent as retirement. In-flight or unbound
fixtures, legacy directories without identity, and unexpected
Git edits are retained. The sweep checks detached commits against the original repositories,
removes Git metadata and reproducible tracked inputs but leaves evidence at its absolute paths.
A remaining directory is not necessarily a checkout. Signed retirement receipts, logs, proofs,
player saves and retained distributions remain. Never manually prune a referenced checkout or
share writable live fixtures via hardlinks.

The explicit operator-directed purge of historical temporary snapshots is separate from
routine retention. `workspace-disposals/` binds removed roots and original proof paths to
hashes. `storage-proofs/` contains only deduplicated evidence, not runnable workspaces. Only
an existing storage decision may recheck an archived proof, with its signed path and digest
and the original workspace absent. The archive is not a source of new reviews, qualification
credit, repair confirmations or resume passes. Recreated paths are not disposal authority.

Smoke captures connected client and server registries, tags and loaded mods. The server also records
resolved recipes as Base64 vanilla recipe packet entries using the live serializers (not inferred
static output graphs), effective loot, dimensions and world-generation codec data. The separate
analytical `runtimedata dump` completeness contract is unchanged. Only after all gates and proof
checks pass does a signed `promotions/` record atomically select a `canonical/` inventory with
source commits, artifact identity and ZIP configuration hashes. Never delete the last good dump.
A complete shadow baseline **does not** enable validated reuse or publication.

### Dependencies

Local pinned inputs in `~/.cache/good-content/pt` are `installer` (Forge 47.4.29), `libraries/`
(the exact verified server library subtree), `fixtures/` (two compile-only API JARs), `maven/`
(reviewed compile artifacts, materialized files not symlinks) and `diet_bootstrap/` (the reviewed
nonshipping typed class tree for breaking the initial compile cycle). Their hashes are pinned in
`gradle/pt-inputs.json`. Trees use the SHA-256 of compact sorted JSON mapping relative names to
SHA-256. Never substitute a stale bootstrap or change a pin just to clear a gate. Check Packwiz
download hashes in `~/.cache/bc/packwiz-downloads` or `BC_PACKAGE_ARTIFACT_CACHE` independently.
Ore Deposits' `verifyBodyArt` needs Pillow. Set `GC_PT_ART_PYTHON` to the absolute path of its
Python interpreter, or install Pillow in `~/.venv/gc-pt-art` (otherwise `python3` is used).
The Powered Chunk Loaders native test needs `~/.cache/good-content/pt/powergrid/libpowergridNative7.so`
(or the same file in the directory specified by `GC_PT_POWERGRID`). Only the pinned solver is
copied to the attempt-local native library path. A missing solver blocks that test, not other
suites. The local Maven script is applied per mod command, never installed globally or leaked
into the pack's subprocess contract tests. Pack checks pair candidate JARs with the authenticated
post-packaging `index.toml` and `pack.toml` rather than the pre-build source index.

### Evidence and safety

`gradle/pt-policy.json` defaults to `shadow`: calculate reuse but run every suite for a new candidate.
An explicit `resume` can inherit completed, matching passes **only on the same serial** in shadow
mode. `test` repeats the full shadow run. Neither grants publication rights. Do not switch to
`validated` until full qualification and controlled invalidation checks pass.

A `reviewed` entry binds `unit-<modId>` and `repo-<modId>` to a source `head` and additional
`providers` (mod IDs). The verifier reads Git versions of Gradle declarations, launch scripts and
fixture descriptors to supplement the build DAG with literal references to other mods. Verification
edges may be cyclic. Their closure includes the owner, transitive providers and any additional
reviewed fixture edges. An absent or stale mapping anywhere falls back to the complete cohort
for all repository suites: an unreviewed owner might have introduced a new integration. An
`all_artifacts` mapping also expands its consumers. Unknown IDs fail planning. `plan --explain` shows these sets, not permission to skip a suite.
The attempt's signed `plan.json` records its actual graph, order and fingerprint inputs.
The complete policy is authenticated in the summary; individual keys bind their own review,
resolved dependencies and common policy fields. Updating an unrelated review is not a global
harness change. Unknown policy fields remain global. Solver and Pillow identities are local to
their respective aggregate suites. Changed, missing or incomplete start/result pairs cannot be reused.

Repositories with native profiles first get a separate `test` lane. Dynamic Trees for
Goety has no JVM tests at the reviewed revision, so its early lane verifies actual `compileJava`
execution rather than crediting `:test NO-SOURCE`. Both native cases remain mandatory. For other
owners an executed `:test` and non-skipped JUnit evidence are required. Only when the same
workspace has just passed that root test does the aggregate suppress its duplicate execution;
the earlier log and copied XML are rehashed and retained as proofs. Failed or inherited unit
results never authorize this. Gradle still resolves test dependencies, `check`, JaCoCo and
all manifest verification tasks. Only this paired native invocation can use Gradle's local
up-to-date checks for main/test compilation, resource processing and Forge mappings. Its other
tasks are forced, and build-cache loading stays disabled. Standalone checks, fresh unit lanes,
coverage-sensitive aggregates and source builds keep their original execution policies.
For Machine Parts, the unit phase also fingerprints the four nested owner commands and their
inputs and output trees under the sibling lease. Only the paired native phase with intact unit
proofs and matching fingerprints may omit those nested launches. Missing or changed state runs
all four producers again. This does not replace their own unit or native checks.
The aggregate explicitly requests each native entry point, even where `verifyFull` omits it. The reviewed native
minimums are lower bounds from actual required GameTest summaries, not claimed passes. Heat requires
separate summaries before and after its no-Cold-Sweat task, whose nested Gradle process inherits
the resolver script and offline setting. Metropolis scenarios have separate receipts. Underwater City's pure
generation tests use JavaExec main classes, not JUnit. The repository lane executes every
listed program and verifies its completion summary. After that fresh pass, the seven pure
`:planner` programs can be up-to-date within that frozen workspace only. Gradle checks program
inputs and local completion outputs; missing or changed state forces execution. Native proofs
include the repository log and each phase's planner outcomes, including both restart processes.
Standalone runs cannot import this result. No native scenario, palette, restart or physics
check is replaced.
Zero-case fixtures do not count.

PT monitors the native Overworld save and the first City physics pass between columns 800 and
900. If still active after 15 or 60 seconds (also 100 seconds for City), look beside the suite
execution log for `overworld-save-*.txt` or `city-physics-*.txt`. These are diagnostic snapshots
of I/O pressure and counters plus a bounded thread dump when one owned GameTest JVM can be
identified. They are not pass criteria or deadlines. Save completion, shutdown and physics
coverage requirements remain unchanged.
Malum and Timed Expeditions share an isolated flat directory containing the pinned Celestial
compile API plus candidate providers. Their optional Celestial runtime flags are explicitly off;
the fixture must never enter the active runtime stage. PT stops new suite admission on failure;
the strict route still requires its own qualified raw bytes.

Runtime
receipts bind both ZIP digests, launcher and harness inputs and environment. The opt-in
`reviewed_language_only` projection is for the two soaks only and is off by default. It ignores
only validated language data and the per-build identity (including the matching primary Forge
label suffix), not changes to Forge versions or secondary mod declarations. Smoke always
requires the exact pair. Inherited evidence retains its original attempt and paths. No stale,
failed, missing, interrupted or modified result is a pass. The two soaks normally run last,
subject to failure-first ordering. Unresolved reproducible watchdog signatures are listed
in the attempt summary. Resolution requires a reviewed `resolutions` entry keyed by that exact
incident set with a `reason`, a later revision and fresh successful evidence for affected suites.

The stock production watchdog is unchanged. Both Tele Soak fixtures use the stock 60-second
single-tick limit for fresh terrain generation. All other pack sessions retain the 30-second limit.
The external observer follows the same limit via an opt-in binary tick pulse. A Tele Soak stall at
30 seconds triggers diagnostics, not termination. The heartbeat, arrival, TPS and dwell checks are
independent and unchanged. Look under `tick-stalls/` for metrics and repeated JVM thread dumps.
To investigate one prior failed dimension hop and a single fresh relocation, use
`GC_PT_REPRO_HOP=1 ./test.main.kts tele-soak --diagnose-from FAILED_RUN_JSON --client CLIENT_ZIP --server SERVER_ZIP`
against retained evidence in that checkout. A diagnostic can never qualify. It does not replay
a world, pre-generate terrain, lower TPS thresholds or automate single-player.

### Publication safeguards

Local GitHub prereleases require a validated policy, enabled publication and intact qualification.
The publisher refuses absent exact-asset rights records, nonpublic repositories, missing source,
secret or world content (also inside nested JARs and ZIPs), conflicting tags and mismatched uploads. It does not change repository
visibility, replace published files, or grant redistribution rights. The production server ZIP
contains third-party libraries; do not approve that ZIP merely because local testing passed.
The publisher never uploads that server ZIP. Before Smoke, the `server-kit` suite constructs a
kit and requires byte-exact local reconstruction of the candidate server. Publication takes the
kit directly from that suite's authenticated passing evidence, checks both manifest bindings and
checks kit and client digests against the rights review. It never regenerates the installer at
upload time. Treat changes to the embedded `scripts/pt_installer.py` as shipping changes. The kit contains the standalone installer, a digest manifest and selected text configs,
not Forge libraries or third-party mod binaries. It makes no network requests. Extract `install.py`
from the verified kit and run:

```sh
python3 install.py --kit server-kit.zip --client client.zip --forge /path/to/forge-server \
  --downloads /path/to/authorized-packwiz-downloads --output good-content-server.zip
```

The Forge root must contain the exact `libraries/` tree. Downloads are organized by Packwiz folder.
Use Python 3.13 and the same zlib for byte reproducibility. The installer does not accept the EULA,
launch Minecraft or overwrite an existing ZIP. A kit is not a substitute for checking the rights to
its text and the full client. The current policy intentionally blocks publication. Exact rights
reviews are local signed `rights/<repository>/pt-X.Y.Z.json` records binding `source_commit`,
`source_reviewed`, `license`, `notices`, `changelog_digest` and `approved_assets` (file name to
SHA-256). Breaking changes also require nonempty `migration` notes. `review` reports these
inputs for the latest packaged serial, including changes since the last authenticated publication.
A null kit digest means no intact tested kit is available. The report does **not** sign approvals.
Rights must come from the licensing review, never from a successful test. The first public
release requires every mod.

Run the planner tests with `python3 -B -m unittest discover -s scripts -p 'test_pt*.py'` and the release unit checks with
`./gradlew test --tests 'com.goodcontent.tests.release.*'`. See [testing.md](testing.md) for the
separate current runtime gates. A successful planning command never implies that those gates passed.
