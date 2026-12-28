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
The existing packaging commands do not automatically consume this preview.

## Version proposals

`gradle/playtest.json` sets the shared iteration by explicit user direction. Without a baseline,
planning previews the first PT x.0.0 on every component; it does **not** infer a free version from
missing Git tags. For comparison, `--baseline FILE` accepts the last packaged component map,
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
`PT-Change: marginal` or `PT-Change: none`. A break takes precedence and resets the marginal
number. Otherwise marginal changes increment it once per candidate. Use `none` only after checking
that shipping inputs are unaffected. Test code inside `src/main` can ship. Pack changes are
classified separately; review the pack-level effect of dependency updates before packaging.
Versions are proposals until successful packaging. Development display suffixes describe the
checkout, not Forge dependency ranges or a change to upstream identity.

Run the planner tests with `python3 -B scripts/test_pt_plan.py` and the release unit checks with
`./gradlew test --tests 'com.goodcontent.tests.release.*'`. See [testing.md](testing.md) for the
separate current runtime gates. A successful planning command never implies that those gates passed.
