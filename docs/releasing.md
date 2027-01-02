# PT build and qualification

## Start here

Check the user's current request, workspace instructions and active owners first. For current
build state, use the live reports and signed records, not a historical handoff.
**A pause overrides earlier permission.** During a pause, inspect and report only. An idle runner,
a suggested next command or an old handoff is not permission to run, stop, clean, push or publish.

Work from the `good-content-modpack/` checkout beside `../mod_source/`, not a retained candidate.
Use the checkout's [launcher](../release.main.kts) directly; check that `GC_PT_RELEASE_ROOT` is
unset or points here. **Bare `./release.main.kts` prints help and does no work.** Named PT commands use
[the planner](../scripts/pt_plan.py) or [the PT runner](../scripts/pt_release.py). The
[flag-only route](testing.md#fresh-distributions-explicit-optional-runtime-tiers), including
`--runtime-tiers` and `--fresh-source-plan`, and standalone `test.main.kts` runs are not PT qualification.

Run these reports separately before estimating or starting work. They do not launch suites,
freeze sources, package or consume versions. The fourth needs a sealed pair and a prior RC plan.

```sh
./release.main.kts status --brief          # activity, latest attempt, outcome, unrun checks
./release.main.kts failures --brief        # failed checks, logs, source plans and retry references
./release.main.kts plan --brief            # blockers or version, scope and repair gate
./release.main.kts verify-changes --brief  # affected diagnostics and providers; never add --run to preview
```

- **Busy or unclear?** Check `status --diagnostics --brief` for the separate diagnostic lane.
  Coordinate before replacing a run. See [running and stopping](#running-and-stopping).
- **Blocked?** A dirty pack or any dirty active mod can hide both proposals and confirmation
  counts. Missing counts do **not** clear a repair. Report blockers, not stale estimates. See
  [source planning](#pt-source-planning) or [package recovery](#package-recovery). `no PT state`
  is not a green history: distinguish first use from a missing ledger before proceeding.
- **Failed or interrupted?** Read the [repair gate](#repair-gate) before choosing a command.
  `failures` is a history of checks to investigate, not the admission decision. A repaired RC
  failure can still appear there. On clean sources use the repair lines in `plan --brief`:
  pending suites show `0/2` or `1/2`; cleared suites drop off rather than printing `2/2`.
- **Looking for a build?** [Find the sealed ZIPs](#find-the-sealed-zips) without repackaging.
  [Verify the outcome](#evidence-and-safety) separately; the newest package and newest attempt
  can refer to different serials.
- **First build on this host?** Check [dependencies](#dependencies), [source pins](#pt-source-planning)
  and the [storage ceiling](#storage-and-retention). Without a prior package, even `build` must
  compile each mod without a verified checkpoint. Without an RC plan there is no change comparison to run.

## Local workflow (shadow validation, publication disabled)

The ordinary controls are `plan`, `build`, `test`, `retry`, `status` and `stop`. After the
read-only checks above, choose **one** authorized action. For unattended work use `build --detach`,
`test --force-test --detach` or `retry --suite NAME --attempt ID --detach`. Omit `--detach` for
synchronous automation that needs a final exit code. Detachment reserves the operation before
returning, then runs in a separate session with a private log. Acknowledgement means **started**,
not admitted or passed. Check `status --brief` for either lane. Use the named stop command it
shows, never a shell timeout. Never count an orphan native log as a pass.

### Candidate cutoff

Agree on the shipping commits before packaging. Batch unrelated edits for the next candidate;
coordinate separate development checkouts rather than leaving uncommitted changes in the operator
checkout. During repairs integrate necessary fixes only. Replace a sealed pair only for required
shipping changes under the repair rules below. Never bypass clean-source checks or carry a
confirmation across an invalidation. A new pack commit can reset confirmations even without
changing the ZIPs. Recheck `plan --brief` after any change.

### Advanced commands and selection

Choose build scope and test scope separately. Report expected provider rebuilds, checks to run
or potentially inherit, and version consumption **before** launch. `plan --explain` gives the
ordered checks and dependencies. `verify-changes --json` estimates diagnostics, not a fresh RC.
Use `./release.main.kts --help` for PT options and `./release.main.kts plan --help` for planning.

| Authorized goal | Arguments to `./release.main.kts` | What actually happens |
| --- | --- | --- |
| Confirm a repair | `retry --suite NAME --attempt ID` | One diagnostic on committed sources. Inspect the result before a separate second confirmation. No RC credit or version. |
| Investigate broader changes, no open repairs | `verify-changes --run` | Recomputes the preview on frozen sources. Excludes exact-artifact checks. No package or RC credit. |
| Package changed shipping inputs only | `build` | Reuses eligible outputs from the latest sealed package, even before promotion. New packages consume versions even if checks later fail. Identical inputs return the existing serial. |
| Retest the latest unchanged pair **fresh** | `test --force-test` | All applicable checks requested fresh, no distribution rebuild or inherited passes. `test` alone follows policy. |
| Continue on unchanged bytes, inheritance acceptable | `resume SERIAL` | Latest serial only; starts a new attempt and may inherit matching verified passes. Not fresh. Check publication policy first. |
| Compare against a promoted baseline | `diff` | Builds incrementally against sealed providers. Promotion controls test comparison only. Without a promotion every check runs fresh; `full` is still the explicit rebuild-all command. |
| Explicitly rebuild all mods **and** run all checks fresh | `full` | Forces both, not just fresh tests. For rebuild only use `build --force-build`. Same-version reproduction requires original packaged mod commits. |

For new shipping bytes and fresh tests without a blanket rebuild, use `build`, verify the new
serial and pair, then `test --force-test`. Do not run the table as a sequence. Every execution is
subject to admission and fail-fast stops. `release` expresses **publication intent**, not a shortcut
for local qualification; see [publication safeguards](#publication-safeguards).

## Find the sealed ZIPs

`status --brief` is not an archive locator. PT packages live under the signed record's `work`
directory, normally `~/.local/state/good-content/pt/candidates/pt-sources-*/good-content-modpack/`
then `dist/pt-VERSION-build-N/{client,server}/good-content.zip`. Do not sort directories, choose
an arbitrary reproduction, search the live checkout's `dist/` or mix sides from different builds.

From the pack root on the original host, use this read-only lookup while idle. It authenticates
[the ledger and consumption seals](../scripts/pt_records.py), then rehashes the selected package's
[proof files](../scripts/pt_candidate.py), including both ZIPs. Leave `serial = None` for the
latest package, or set an integer **ledger serial** to inspect a specific retained rollback.
An error is a stop, not permission to silently substitute an older pair.

```sh
PYTHONPATH=scripts python3 -B - <<'PY'
from pathlib import Path
from pt_candidate import validate_files
from pt_plan import PACK
from pt_records import Records

serial = None
root = Path.home() / '.local/state/good-content/pt'
if not (root / '.receipt-key').is_file() or (root / 'pending.json').exists():
    raise SystemExit('Check missing PT state or pending packaging first')
records = Records(root)
history = list(records.history())
if not history or (serial is not None and not 1 <= serial <= len(history)):
    raise SystemExit('No such packaged serial')
item = history[-1 if serial is None else serial - 1]
if (root / 'disposals' / f"{item['serial']:08}").exists():
    raise SystemExit('Archive retirement started; do not use this pair')
validate_files(item)  # also refuses rejected candidates
pair = item['pair']
for side in ('client', 'server'):
    if item['proofs'][pair[side]] != pair[side + '_sha256']:
        raise SystemExit('ZIP proof does not match package')
print('Packaged PT', item['components'][PACK]['version'], 'Build', item['build'], 'serial', item['serial'])
for side in ('client', 'server'):
    print(side, pair[side], pair[side + '_sha256'])
PY
```

Report both paths and SHA-256 values together with **packaged**, **promoted** or **published**
evidence as applicable. A local package is not approval to upgrade a world. Protect player saves,
installations and in-use archives. An older retained pair is not a selectable PT test target.

## PT source planning

`./release.main.kts plan` is a read-only development preview, not a release request.
It inventories the pack and every repository in [the active manifest](../gradle/active-custom-mods.json),
checks Git roots and origins, and reports dirty trees and
classification failures together (exit 2). A missing top-level license notice needs review;
the filename inventory is not a redistribution grant. No versions, tags or releases are created.

For each blocker, check `git status --short`, `git remote get-url origin` and the commits since
that repository's packaged revision. [`inspect` and `changes_since`](../scripts/pt_plan.py) require
matching roots and origins, ancestry and valid trailers. Coordinate dirty or untracked work with
its owner; never silently stash, discard, commit or switch to older inputs. This applies even to
one-suite PT retries. Re-run the reports on clean commits. A clean plan does not verify local
JARs or [dependency caches](#dependencies).

`plan --freeze` **writes** a [detached snapshot](../scripts/pt_snapshot.py) under `~/.tmp/pt-sources-*`.
Even forced PT builds need all local baseline JARs pinned by the frozen Packwiz index. SHA-256 is
verified before and after copying. `sources.json` is written last; never use a partial snapshot.
Builds and checks freeze their own inputs. A preview or snapshot is not an offline cache, an input
for a later command, qualification evidence or permission to distribute.

## Version proposals

[playtest.json](../gradle/playtest.json) sets the shared iteration by explicit user direction. Planning uses the last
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
`PT-Change: marginal` or `PT-Change: none`. With packaged history and before the first successful
promotion, the [ledger planner](../scripts/pt_plan.py) proposes `x.0.z` for the pack and mods:
record breaking impacts and migrations, but the proposal advances `z` once per changed component.
This preparation rule in `ledger_version` does not change the trailer. Do not reclassify a break
as marginal to match the number or infer the ledger proposal from `proposal` alone.
Never relabel an existing package. If an unpromoted minor was consumed, resume after
the highest consumed `x.0.z` for that component. After promotion, a break takes precedence and
uses the next unused minor with `z` reset to zero. Otherwise marginal changes increment `z` once per candidate. Use `none` only after checking
that shipping inputs are unaffected. Test code inside `src/main` can ship. Pack changes are
classified separately; review the pack-level effect of dependency updates before packaging.
Versions are proposals until successful packaging. Development display suffixes describe the
checkout, not Forge dependency ranges or a change to upstream identity.

## Running and stopping

[`launch` and `dispatch`](../scripts/pt_release.py) check source and repair blockers before
expensive execution and recheck after taking lane ownership. A single nonblocking PT operation
lock covers launch through cleanup across both lanes. Competing requests fail without queueing,
stopping the owner or creating an attempt. This does not serialize independent mod workers.
Full and Diff are RC requests, not publication requests. A checkout edit does not change a
run's detached commits, policy, harness or pins.

When asked to stop, use the live owner from `status --brief`: `stop --attempt ID` (add
`--diagnostics` for that lane). The [control code](../scripts/pt_control.py) requires the live
`active.id` or `active.attempt` once assigned. A missing or stale ID cannot stop another job.
Wait for the current workload to drain and recheck status. Finalization cannot be interrupted this way.

[`pt_workers.py`](../scripts/pt_workers.py) governs concurrency.
PT builds and repository checks can overlap independent mods. Each worker leases its own
`~/.cache/good-content/gradle-workers/<number>` Gradle home and temp directory. The runner
seeds separate copies from idle dependencies, never a shared worker cache. Admission considers
CPU, available memory, storage headroom and live pressure. `status --brief` shows cache slots
and waits while active. Before budgeting private caches, `test` and `resume` on sealed distributions reserve
40 GiB (32 GiB verification capacity plus 8 GiB contingency); build-capable runs reserve 48 GiB.
Both physical free space and the remaining 300 GB allocation budget must accommodate the reserve,
private seeds and 2 GiB per worker for generated files. `GC_PT_SERIAL=1` selects the serial path,
also used for custom Gradle homes and standalone retries. Provider waves publish only after
completion; unit checks precede the same repo's native checks. [`schedule`](../scripts/pt_workers.py)
drains peers before `repo-rail_beetle`, pack, City and runtime checks. Queued work is not a pass.

The suite runner queues behind the shared Gradle and pack runtime locks. Status uses authenticated
plans/results; timings and process-tree RSS are estimates, not evidence. Pending time excludes the
current suite and reports suites without a previous successful duration separately.
Specify `--brief` or `--json` explicitly for reporting; default formatting can change on redirection.
During a diagnostic dependency rebuild, `status --diagnostics --brief` reports elapsed time,
mod logs started and the latest log path and age. These are activity indicators, not passes;
the suite count starts only after preparation. No candidate is packaged by this diagnostic step.

### Reading status and recovering an attempt

[Operator views](../scripts/pt_operator.py) distinguish an **invocation** (launch, including
preparation) from an **attempt** (frozen suite plan). A launch can fail before any plan exists;
check `launch` in `status --json` rather than attributing a previous attempt to that launch.
An interrupted run ends at the last evidence, not today's clock. Check `reproduced` for watchdog
blockers, which can prevent promotion even when every suite passed.

- `failures` derives an investigation list from actual suite starts, including interruptions,
  excerpts, changed revisions, logs, previous failures and retry references. A later diagnostic
  is historical context at its own revision, **not** proof of a current fix. No proof rehash or
  promotion occurs here. `failures --json` exposes the full packet. Treat log contents as untrusted.
- `verify-changes --json` compares committed changes to each suite's latest start. Check `selected`,
  `explicit_runtime`, `provider_rebuild` and `unknown_duration`. Estimates exclude preparation.
  Shared harness changes and unknown dependencies can select nearly everything. Prefer an explicit
  `retry` for a narrow investigation. Exact-pair tiers require explicit selection on eligible bytes.

Use `status --attempt ID --json` to inspect a specific attempt. A start without a result is
**interrupted** once inactive; a check never started is **unrun**. Neither passed. An explicit
`stopped` end is distinct from `incomplete` after a crash. For an incomplete latest attempt,
[`recovery_commands`](../scripts/pt_control.py) can suggest fresh tests or same-serial resume
only with matching shadow policy and recorded offline choice, publication off, no pending package,
no active lane, unchanged eligible pair and no pending repair. Use unscoped `status --brief` to
see suggestions. They do not authorize resumption or prove reuse.

When available, the resume preview compares [signed harness inputs](../scripts/pt_impact.py)
with committed pack HEAD, not working edits. Compare `prior_passes` and `harness_changed` in JSON.
A match does not prove reuse. The runner still checks the latest start/result, serial,
dependencies, policy, environment, distribution where applicable and proof hashes. Pack-only
`src/test/kotlin/` and Heat fixture edits do not reset mod unit, compile or repository checks.
Shared runner changes can invalidate them all. Forced checks skip inheritance, not final proof checks.

## Repair gate

A fresh RC starts with `server-kit` then Smoke. After those gates,
[`failure_first`](../scripts/pt_checks.py) moves suites whose latest
completed RC result was unsuccessful to the front, including their unit/compile or City startup
prerequisites. A stopped run that never reached a suite and a passing diagnostic do not erase
that priority. `plan --explain` previews the order. This changes no suite selection, eligibility
or evidence requirements. **Every failure stops new suite admission**, including blocked or
unsupported checks. Already running peers finish and record their results. Everything not started
is unrun, never a pass. There is no automatic retry.

1. Inspect `failures --brief`, the failing `execution.log` and signed `plan.json`. Investigate
   the actual failure, including shutdown, not just the last passing assertion. Commit a relevant
   fix. A docs-only commit, changed environment or provider hash alone is not a fix.
2. With any open failure, use **only** `retry --suite NAME --attempt ID` for one pending suite.
   Follow the current retry reference, not an old log. An ID here is an attempt, not a serial or
   invocation. Unchanged shipping inputs use sealed providers. [`providers`](../scripts/pt_retry.py)
   use the same runtime selection as packaging. A second confirmation can reuse matching compiler outputs, never the first pass.
3. Inspect `status --diagnostics --brief`, then `plan --brief` again. At `1/2`, use the new
   reference for a **separate** confirmation on the same commits and inputs, including offline
   mode. Both compare with the original failure. At `0/2`, investigate; do not loop. A later
   failure resets the count. Confirm **every** pending suite before packaging or qualifying.
4. [`pending_repairs`, `_confirmation` and `admit`](../scripts/pt_retry.py) scan actual starts
   in both lanes. The two latest passes per repair must be consecutive single-suite diagnostics
   with matching fingerprints, current pack/dependency commits, signed starts and results, finalized
   `diagnostic-passed` summaries with no failures or unrun checks, and intact original proof hashes.
   Exact-artifact confirmations also require the current serial. Filtered, grouped, standalone,
   `--incident` and `--flake` runs do not qualify. A cleared gate gives **no RC credit**.
   Recheck after any further commits; even a pack commit with no shipping impact can invalidate
   confirmations.

**Only exception:** if all open failures are `server-kit` or members of
[`RUNTIME`](../scripts/pt_checks.py) **and** shipping changes require new bytes, incremental
`build` alone may precede their isolated retries on the new pair. Clear non-exact failures first.
No forced rebuild, combined qualification, `verify-changes --run` or stop/restart bypass.

### Other diagnostics (no open repair gate)

Retry selects `--suite NAME` (repeatable), `--mod ID`, `--closure ID` (affected repository lanes),
or `--failed` (recorded nonpassing results, not missing results). `--tests` selects a JVM test
within a single unit lane.
Use `--attempt ID` for the reference attempt, otherwise the most recent plan is used. Commit the
relevant fix first. Only use `--incident 'evidence ...'` for demonstrated infrastructure trouble
or `--flake 'investigation ...'` for intentional flakiness diagnosis. Unpackaged shipping changes
use a provider-only build; exact-pair diagnostics require a packaged fix. `diagnostics/` consumes
no serial and confers no credit. The diagnostic lane retains separate records and its own stop
target. It cannot run concurrently with PT qualification.

## Packaging and reproduction

`--force-build` applies to build and release; `--force-test` forces fresh checks on test, resume,
Diff or release. `release --force-all` forces both and still requests publication.
`--offline` requests offline Gradle resolution for mod builds, repository tests and the Industrial Heat fixture. It is **not** a
network sandbox. Do not claim offline qualification without testing all external tools and caches.

[`decisions`](../scripts/pt_providers.py) selects each runtime independently. Start with the latest signed
package, compare its **compiled** revision with committed production inputs, then look for a verified
provider cache entry or an intact matching successful diagnostic on that serial. Test-only changes
preserve the original compiled stamp, including when other mods ship. Unknown paths count as
production. Runtime resources, licenses, build pins and the nuclear data generator's GameTest input
are production even when a name suggests otherwise. A `none` trailer cannot authorize a shipping edit.

`dependsOn` orders builds and affects verification, not version bumps or recompilation. Direct
incompatible JVM references from a reused consumer block staging for a source repair; this guard
cannot replace native, reflective or gameplay tests. A label-only change restamps a private copy
and verifies every non-stamp member, never editing a sealed file. Forced builds of an unchanged
version compile from source and must reproduce the original stamp **and** entire JAR hash. New
packages still consume versions.

The private `provider-cache/` stores signed build identities, runtime hashes and any required typed
class trees. A missing or invalid disposable entry rebuilds only its owner. A missing typed tree
must reproduce the signed digest for the same seal. Damaged ledger records or sealed distribution
proofs remain blockers. Neither a cache hit nor a diagnostic provides qualification credit.
`plan --explain` distinguishes `build`, `sealed` and `cached`; provider counts do not include
verification compilation, temporary test JARs or fixture construction. Each successful incremental
provider [checkpoints its private output](../scripts/pt_provider_io.py) immediately, without waiting
for its siblings. The wave still has to finish before outputs become inputs to the next wave.
Failed or interrupted checks never give credit; intact compiler products may survive independently.
Standalone packaging consults the same signed inventory before the indexed checkout. Local outputs
are stored separately and never become PT inputs. Dirty production edits block ordinary staging.

The pack owns build selection and injects compiler and archive reuse at invocation time. It never
installs scripts, settings hooks or CI actions in a provider checkout. Mod build scripts and settings
are production inputs. Independent mod CI (including Threads' pinned API preparation), IDE builds
and standalone scripts follow the mod's own build rules, not PT policy. They cannot issue PT receipts.

A test-only retry still uses the existing distribution. For a forced reproduction use the original
packaged mod commits, then a separate clean verification checkout for test-only revisions. Both
ZIP digests must match; success records a reproduction, not a second serial or a replacement.

[pt-mod-inputs.json](../src/main/resources/pt-mod-inputs.json) supplies the shared mod test-tree and verification-only
exclusions, typed providers and Lineage fixture list to the planner and Kotlin build. Keep
Forge ranges intact: `pt_version` and `pt_display` in `META-INF/better-content-source.properties`
are additional version fields. Keep version numbers out of mod names. Packaging copies the
entire Forge descriptor unchanged, including display names, versions and dependencies.
Removing old suffixes requires one rebuild of every owned JAR, never an edit to sealed archives.
Packaged records retain the resolved Forge version, declared
license, bundled notice paths and, for maintained forks, the upstream repository and revision.
These fields are inventory evidence, not permission to redistribute.

## Package recovery

An interrupted **package** is not an interrupted **test**. Check `pending.json` before another
build or test. With authorization, `recover` reconciles the signed pending request, not a failed
suite. [`recover` and `packaged`](../scripts/pt_candidate.py) require one matching marker and
verify paths, inventory, stamps and exact hashes, or finish sealing an already recorded package.
If an older launcher produced only a commit-stamp collision under an immutable mod version,
recovery can consume a **rejected** serial and report an error. Preserve both proofs and the prior
canonical bytes. Never test, publish or reuse the rejected pair. The next serial requires
`build --force-build`, subject to admission. Other conflicts require investigation.

The PT local state is `~/.local/state/good-content/pt/`. Preserve the entire directory, including
its private receipt key, absolute paths, candidate trees and attempt history. Never commit it or
copy the key into a distribution. Each package also has a signed digest in `consumed/` so losing even
just the last package record cannot silently reopen a version. Only the matching pending request
can finish an interrupted digest write. Restore a missing ledger or digest from backup; these local
checks cannot detect rolling the entire state directory back together. Keep an independent backup.
If no marker exists, investigate the failed attempt and preserve the
request; do not fabricate a package or a passing result. Each verification attempt creates new
fixtures under `~/.tmp/`. Removing evidence there invalidates reuse. A development snapshot, a
shadow run and an ordinary `package-ready.json` confer **no** PT publication rights.

## Storage and retention

Start with `storage --brief` (preview only). [`maintenance`](../scripts/pt_retention.py) takes the
retention lock and both PT lane locks, including for previews. If busy, defer. Never infer permission
to delete from a report. Review `storage --json` before any authorized `storage --apply`, then
repeat the preview. Compare `storage --measure` before and after for net allocation, not the sum
of logical payload sizes or `status` free GiB. Do not replay one-off historical cleanup scripts.

The [workspace ceiling](../scripts/pt_lifecycle.py) is **300 GB** (300,000,000,000 allocated bytes). `storage --measure` runs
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
[session cleanup](../scripts/pt_storage.py) removes allowlisted payloads and generated worlds
only from successful owned PT sessions. Shared verification caches and build intermediates normally
require overall success or verified retirement. The idle sweep also removes duplicate private
Packwiz mod, Maven and library JARs in signed terminal failures and retired providers. It requires
an independent SHA-256 match, original workspace identity, pre-terminal file timestamps and no
proof reference. Failed packaging additionally requires the original signed request and failed
packaging invocation. This exception never touches a runtime installation, world or incident
record; an interrupted run without a summary is not a terminal failure. Automatic sweeps and per-run disposal defer when a peer is
active. Keep bulk inventories and external cleanup under both idle lane locks.
At startup and exit, PT sweeps registered temporary clones and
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

[`keep_pairs`](../scripts/pt_lifecycle.py) protects the latest development pair, the last two distinct promoted serials, and any serial with a
`pins/SERIAL` entry under PT state (decimal, no padding; pin before retirement). Before the first
promotion retain Builds 212/213 and the two newest nonrejected pairs. Unresolved consumers and
rejected pairs stay protected. An explicit operator retirement of a historical consumer's ZIP
hold requires an absent workspace, its signed `workspace-disposals/` record, and a separate
signed `retired-consumers/` decision binding the exact package, execution, disposal and incident. This
neither resolves the incident nor overrides another consumer, pin or rollback hold.

Once superseded by a newer nonrejected package, unpinned retained pairs (including rejected
pairs) can [shed detached checkouts](../scripts/pt_disposal.py) under `package-checkouts/` with signed intent and
completion. The latest candidate retains its source for review and publication. No sealed ZIP,
proof or typed provider is removed by checkout retirement. When no holds remain, sealed pairs
and disposable build outputs retire under `disposals/` with signed intent and completion.
Archived versions, hashes, source manifests, staged providers, canonical inventories and
qualification records remain; an expired ZIP is not available for execution. Do not interpret an
absent archive without a matching intent as retirement. In-flight or unbound fixtures, legacy
directories without identity, and unexpected Git edits are retained. The sweep checks detached commits against the original repositories,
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

## Evidence and safety

Use [`Records.get` and `history`](../scripts/pt_records.py) for authenticated local records,
not raw JSON fields or log matches. Distinguish the pack PT version, internal build number,
ledger serial, invocation and attempt. Under `~/.local/state/good-content/pt/`:

| Question | Evidence |
| --- | --- |
| Which bytes were packaged? | `packages/NNNNNNNN.json` and matching `consumed/` seal; rehash the [recorded pair and proofs](#find-the-sealed-zips). A package marker alone is not qualification. |
| What ran? | `invocations/{attempts,diagnostics}/ID/` tracks launch. `attempts/ID/plan.json` binds serial, order, sources, policy and inputs. `diagnostics/ID/` is separate. Inspect `SUITE/{start.json,execution.log,result.json}`; runtime `execution.session` points to the disposable evidence folder. |
| Was it fresh and complete? | Compare the full signed order to `summary.json` and `status --attempt ID --json`. Require every result `passed` in that attempt, zero inherited, failed, interrupted or unrun, no `reproduced` blockers, matching fingerprints and intact proof hashes. An `end.json` stop or a missing summary is not success. Never combine attempts. |
| Was it promoted? | Require `promoted: true` for that attempt. [`promote` and `latest`](../scripts/pt_baseline.py) bind `promotions/ID.json` to `canonical/ID/manifest.json`, the package, summary and both inventory hashes. A summary without the promotion is not a baseline. |
| Was it published? | Separate authenticated `published/<repository>/pt-X.Y.Z.json` records and matching remote assets. Neither promotion nor a source push implies publication. |

[`suites` and `Checks.execute`](../scripts/pt_checks.py) define the actual checklist, not a fixed
count in a handoff: server kit, Smoke, pack unit and recipe checks, applicable early unit/compile
and repository checks, five City phases, Dimension Fonts, EMI Pages, Industrial Heat and both
[Tele Soaks](testing.md#existing-runtime-tiers-and-releases). The 10-minute Overworld dwell and
30-minute full dimension sweep are not wall-clock caps. Keep all landings, relocations, TPS
recovery, save and shutdown checks. See
[`OVERWORLD_DWELL` and `DIMENSION_SWEEP`](../src/main/kotlin/com/goodcontent/tests/SessionLifecycle.kt) and
[the itinerary](../src/main/kotlin/com/goodcontent/tests/TeleSoakLifecycle.kt).

Smoke captures connected client and server registries, tags and loaded mods. The server also records
resolved recipes as Base64 vanilla recipe packet entries using the live serializers (not inferred
static output graphs), effective loot, dimensions and world-generation codec data. The separate
analytical `runtimedata dump` completeness contract is unchanged. Only after all gates and proof
checks pass does a signed `promotions/` record atomically select a `canonical/` inventory with
source commits, artifact identity and ZIP configuration hashes. Never delete the last good dump.
A complete shadow baseline **does not** enable validated reuse or publication.

## Dependencies

Use Java 17, Kotlin, Python 3.11+, Git, Node, the repository Gradle wrappers and the
[headless client prerequisites](testing.md#run-existing-artifacts). Check [the active manifest](../gradle/active-custom-mods.json),
[policy](../gradle/pt-policy.json) and [input pins](../gradle/pt-inputs.json) in the selected checkout.
[`preflight` and `materialize`](../scripts/pt_inputs.py) verify pinned files and isolate cache copies.
Local pinned inputs in `~/.cache/good-content/pt` are `installer` (Forge 47.4.29), `libraries/`
(the exact verified server library subtree), `fixtures/` (two compile-only API JARs), `maven/`
(reviewed compile artifacts, materialized files not symlinks) and `diet_bootstrap/` (the reviewed
nonshipping typed class tree for breaking the initial compile cycle). Their hashes are pinned in
`gradle/pt-inputs.json`. Trees use the SHA-256 of compact sorted JSON mapping relative names to
SHA-256. Never substitute a stale bootstrap or change a pin just to clear a gate. Check Packwiz
download hashes in `~/.cache/bc/packwiz-downloads` or `BC_PACKAGE_ARTIFACT_CACHE` independently.
Ore Deposits' `verifyBodyArt` needs Pillow. Set `GC_PT_ART_PYTHON` to the absolute path of its
Python interpreter, or install Pillow in `~/.venv/gc-pt-art` (otherwise `python3` is used).
Powered Chunk Loaders and Fission Reactors native checks need `~/.cache/good-content/pt/powergrid/libpowergridNative7.so`
(or the same file in the directory specified by `GC_PT_POWERGRID`). Only the pinned solver is
copied to the attempt-local native library path. A missing solver blocks the affected check;
normal fail-fast admission still applies. The local Maven script is applied per mod command, never installed globally or leaked
into the pack's subprocess contract tests. Pack checks pair candidate JARs with the authenticated
post-packaging `index.toml` and `pack.toml` rather than the pre-build source index.

## Verification details

[`execute_all` and `qualify`](../scripts/pt_release.py) apply `gradle/pt-policy.json`. In `shadow`,
calculate reuse but run every suite for a new candidate. Successful local promotion records
`shadow`, not the `qualified` status required by the publisher.
An explicit `resume` can inherit completed, matching passes **only on the same serial** in shadow
mode. `test` repeats the full shadow run. Neither grants publication rights. Do not switch to
`validated` until full qualification and controlled invalidation checks pass.

A `reviewed` entry keyed by `repo-<modId>` binds the repository and any early unit/compile lane
to a source `head` and additional `providers` (mod IDs). [Verification graph construction](../scripts/pt_graph.py)
reads Git versions of Gradle declarations, launch scripts and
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
Goety has no JVM tests at the reviewed revision. Its early lane runs `ptVerifyCompiledMain` fresh,
checking a signed, nonempty Java class tree and class headers after a real compile or authenticated
restore. A bare skipped task, Gradle cache status or `:test NO-SOURCE` cannot pass. Both native
cases remain mandatory. For other
owners an executed `:test` and non-skipped JUnit evidence are required. Only when the same
workspace has just passed that root test does the aggregate suppress its duplicate execution;
the earlier log and copied XML are rehashed and retained as proofs. Failed or inherited unit
results never authorize this. Gradle still resolves test dependencies, `check`, JaCoCo and
all manifest verification tasks.

[Production class reuse](../scripts/pt-main.gradle) verifies signed class trees and Mixin processor
outputs by owner, subproject, source set, committed production inputs and actual source files. A
consumer classpath change alone does not select a production compiler. `PT_MAIN_VERIFIED` identifies
a restore; a missing or damaged product is logged and repaired for that owner. A sealed runtime JAR
alone cannot supply development-mapped classes or annotation-processor outputs. Explicit fresh PT
provider builds bypass restoration but retain new classes for verification.

[PT Gradle initialization](../gradle/pt-inputs.gradle) and standalone source-aware packaging load
[the pack's compiler guard](../scripts/pt-main.gradle) and [archive guard](../scripts/gc-outputs.gradle).
The pack passes the init script to nested owner builds too. For manual use from a sibling mod root,
add `-I ../../good-content-modpack/scripts/pt-main.gradle` to the usual locked Gradle invocation.
No global init script is required. Local builds can read verified PT compiler outputs, never the
reverse. `--rerun-tasks` alone does not force production recompilation under the guard.

`PT_ARCHIVE_VERIFIED` identifies restored JAR and Forge remapping outputs. Reuse checks the
manifest, actual inputs and mapping bytes as applicable, including both files from in-place
remapping. The task graph, surrounding actions, staging and artifact checks still execute. A
changed Gradle or Forge producer action must be reviewed rather than silently bypassed.

For pack-managed Underwater City builds, the init script shares the planner subproject's class
tree with the mod. The standalone Java checker, tests and proof drivers compile separately. Threads' Physiology source
compatibility probe, the in-memory treasure urn predicate check and the typed/pseudo coconut
annotation-processor controls deliberately compile disposable verification inputs. These check
compiler behavior, never populate shipping output directories and cannot supply production receipts.

[Compiler reuse](../scripts/pt_compile.py) also primes private Gradle caches from signed entries for
the same environment. Gradle still matches inputs and classpaths for test compilation. Tests,
native launches, temporary JAR staging and verification guards still run. No test reports are restored;
an unexpected `FROM-CACHE` verification task fails the suite.

For Machine Parts, nested Gradle commands can reuse verified compiler products from the four sibling
projects even when the parent is selected for an incremental build. Explicit full builds do not seed these caches. The unit phase also fingerprints the four
commands, inputs and outputs under the sibling lease. Only the paired native phase with intact
unit proofs and matching fingerprints may omit those launches. Missing or changed state runs
all four commands again. This does not replace their own unit or native checks.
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

[Native timing](../scripts/pt_native_timing.py) monitors the Overworld save and the first City physics pass between columns 800 and
900. If still active after 15 or 60 seconds (also 100 seconds for City), look beside the suite
execution log for `overworld-save-*.txt` or `city-physics-*.txt`. These are diagnostic snapshots
of I/O pressure and counters plus a bounded thread dump when one owned GameTest JVM can be
identified. They are not pass criteria or deadlines. Save completion, shutdown and physics
coverage requirements remain unchanged.
Malum and Timed Expeditions share an isolated flat directory containing the pinned Celestial
compile API plus candidate providers. Their optional Celestial runtime flags are explicitly off;
the fixture must never enter the active runtime stage. PT stops new suite admission on failure;
the strict route still requires its own qualified raw bytes.

Runtime receipts bind both ZIP digests, launcher and harness inputs and environment. The opt-in
`reviewed_language_only` projection is for the two soaks only and is off by default. It ignores
only validated language data and per-build provenance, never changes to the Forge descriptor.
Smoke always
requires the exact pair. Inherited evidence retains its original attempt and paths. No stale,
failed, missing, interrupted or modified result is a pass. The two soaks normally run last,
subject to failure-first ordering. [`blockers`](../scripts/pt_incidents.py) checks for the same
watchdog signature in multiple distinct RC sessions. Resolution requires a reviewed `resolutions`
entry keyed by that exact incident set with a `reason`, a **later package serial** and fresh
`passed` results for every affected suite. A later attempt on the same serial is insufficient.

The stock production watchdog is unchanged. Both Tele Soak fixtures use the stock 60-second
single-tick limit for fresh terrain generation. All other pack sessions retain the 30-second limit.
The external observer follows the same limit via an opt-in binary tick pulse. A Tele Soak stall at
30 seconds triggers diagnostics, not termination. The heartbeat, arrival, TPS and dwell checks are
independent and unchanged. Look under `tick-stalls/` for metrics and repeated JVM thread dumps.
To investigate one prior failed dimension hop and a single fresh relocation, use
`GC_PT_REPRO_HOP=1 ./test.main.kts tele-soak --diagnose-from FAILED_RUN_JSON --client CLIENT_ZIP --server SERVER_ZIP`
against retained evidence in that checkout. A diagnostic can never qualify. It does not replay
a world, pre-generate terrain, lower TPS thresholds or automate single-player.

## Publication safeguards

[`gate` and `publish`](../scripts/pt_publish.py) require validated policy, enabled publication and
intact qualification. `release` can run packaging and tests before refusing publication. `resume`
can publish when enabled. Do not use either to probe permission or change policy to get a pass.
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
