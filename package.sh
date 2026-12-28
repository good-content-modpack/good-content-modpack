#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MC_VERSION=1.20.1
FORGE_VERSION=47.4.29
FORGE_COORD="$MC_VERSION-$FORGE_VERSION"
# Official Forge Maven checksum for the exact installer coordinate above.
FORGE_INSTALLER_SHA256='a60f4e219abc6ae5ab5c9c0458741fbb8aba15deaf444810ff61bf3e94e907f4'
fail() { printf 'package failed: %s\n' "$*" >&2; exit 1; }

artifact_inputs() { python3 -B "$ROOT/scripts/package_artifact_inputs.py" "$@"; }

reject_test_support() { artifact_inputs check-no-test-support "${1:-$ROOT/mods}"; }

resolve_artifacts() {
  [[ "$2" == client || "$2" == server ]] || fail 'artifact side must be client or server'
  local cache_root="${BC_PACKAGE_ARTIFACT_CACHE:-$HOME/.cache/bc/packwiz-downloads}"
  artifact_inputs resolve "${3:-$ROOT}" "$1" "$2" "$cache_root"
}

stage_side() {
  local side="$1" target="$2"
  [[ "$side" == server ]] || fail 'only the server archive uses tree staging'
  artifact_inputs copy-server "$ROOT" "$target"
  resolve_artifacts "$target" "$side"
}

# Native ParCool and stock VS must resolve on BOTH sides, without Epic ParCool.
# Cross-Mod Fixes & Tweaks owns the VS Mixin cancellation, never a third-party JAR edit.
verify_upstream_interfaces() {
  local provider='cross-mod-fixes-and-tweaks-0.1.9.jar'
  artifact_inputs check-compatibility-provider "$ROOT/mods/$provider" "$1" "$2/mods/$provider" || return 1
  python3 -B - "$ROOT" "$1" "$2" <<'PY'
import hashlib, json, pathlib, sys, tomllib, zipfile
root, client, server = map(pathlib.Path, sys.argv[1:])
def require(condition, reason):
    if not condition:
        raise SystemExit('original interface mods contract: ' + reason)
rows = (
    ('parcool.pw.toml', 'ParCool-1.20.1-4.0.2.0.jar',
     '41c6c1942042076368661fdae8aa6a64641563f5',
     'b7bea183d472a36d8a99a55574240a0179f168fb01eb0cf4cb75b28078ecb5cd', 482378, 9415747),
    ('valkyrien-skies.pw.toml', 'valkyrienskies-120-2.4.11.jar',
     'bd3478fcd43d4168950dfa7e77188d7bb12fd43e',
     'f99f24de62015451a047f90484cf9d25970cac350105b581c22b2d5247ebfd53', 258371, 7906689),
)
require(not list((root / 'mods').glob('*-bc-interface.*.jar')), 'derived upstream JAR remains in source mods')
require(not list((server / 'mods').glob('*-bc-interface.*.jar')), 'derived upstream JAR remains on server')
require(not (root / 'mods/epic-parcool.pw.toml').exists(), 'obsolete Epic ParCool descriptor')
for folder in (root / 'mods', server / 'mods'):
    for jar in folder.glob('*.jar'):
        with zipfile.ZipFile(jar) as binary:
            require('mixins.epicparcool.json' not in binary.namelist(), f'Epic ParCool in {folder}: {jar.name}')
provider = root / 'mods/cross-mod-fixes-and-tweaks-0.1.9.jar'
require(provider.is_file(), 'source-owned compatibility provider missing')
with zipfile.ZipFile(provider) as archive:
    service = 'META-INF/services/com.bawnorton.mixinsquared.api.MixinCanceller'
    require(service in archive.namelist(), 'provider lacks upstream Mixin canceller service')
    require(b'UpstreamMixinCanceller' in archive.read(service), 'provider lacks registered canceller')
    require(any('mixinsquared-forge' in name and name.endswith('.jar') for name in archive.namelist()),
            'provider lacks the MixinSquared Forge JarJar dependency')
with zipfile.ZipFile(client) as archive:
    manifest = json.loads(archive.read('manifest.json'))
    lock = json.loads(archive.read('good-content-artifacts.json'))
    require(not any(entry.get('projectID') == 1259252 for entry in manifest['files']), 'Epic ParCool in manifest')
    require(not any(entry.get('project_id') == 1259252 for entry in lock['artifacts']), 'Epic ParCool in lock')
    for descriptor, name, sha1, sha256, project, file in rows:
        original = tomllib.loads((root / 'mods' / descriptor).read_text())
        require(original['side'] == 'both' and original['filename'] == name, f'not both sides: {name}')
        require(original['download']['hash-format'] == 'sha1' and original['download']['hash'] == sha1,
                f'changed upstream pin: {name}')
        require(original['update']['curseforge'] == {'file-id': file, 'project-id': project},
                f'changed upstream file: {name}')
        upstream = server / 'mods' / name
        require(upstream.is_file() and hashlib.sha256(upstream.read_bytes()).hexdigest() == sha256,
                f'server does not contain the original upstream JAR: {name}')
        require(sum((entry.get('projectID'), entry.get('fileID')) == (project, file)
                    for entry in manifest['files']) == 1, f'client manifest lost upstream file: {name}')
        require(sum(entry.get('path') == 'mods/' + name and entry.get('hash') == sha1
                    for entry in lock['artifacts']) == 1, f'client lock lost upstream digest: {name}')
        require(not any(pathlib.PurePosixPath(item.filename).name == name or
                        (item.filename.endswith('.jar') and '-bc-interface.' in item.filename)
                        for item in archive.infolist()), 'client must resolve original JARs without bundled derivatives')
PY
}

verify_forge_installer() {
  local installer="$1" actual
  [[ -f "$installer" && ! -L "$installer" ]] || fail 'Forge installer must be a regular file'
  actual="$(sha256sum < "$installer")" || fail 'could not read Forge installer'
  [[ "${actual%% *}" == "$FORGE_INSTALLER_SHA256" ]] || fail 'Forge installer SHA-256 mismatch'
}

resolve_forge_installer() (
  local installer="$1" parent temporary
  if [[ ! -e "$installer" && ! -L "$installer" ]]; then
    parent="$(dirname -- "$installer")"
    mkdir -p -- "$parent"
    temporary="$(mktemp -- "$parent/.forge-installer.XXXXXXXX")"
    trap 'rm -f -- "$temporary"' EXIT
    curl -q --fail --location --retry 3 --proto '=https' --proto-redir '=https' --output "$temporary" \
      "https://maven.minecraftforge.net/net/minecraftforge/forge/$FORGE_COORD/forge-$FORGE_COORD-installer.jar"
    verify_forge_installer "$temporary"
    mv -T --no-clobber -- "$temporary" "$installer"
  fi
  verify_forge_installer "$installer"
)

copy_cached_libraries() {
  # Reflinks are private copy-on-write files. GNU cp falls back to ordinary
  # copying when the cache and staging tree cannot share reflinks/device.
  cp -a --reflink=auto -- "$1/libraries" "$2/"
}

install_server() {
  local server="$1" accept_eula="$2" profile="$3" port="${4:-25565}" properties
  local installer="${BC_PACKAGE_FORGE_INSTALLER:-$HOME/.cache/bc/forge/forge-$FORGE_COORD-installer.jar}"
  resolve_forge_installer "$installer"
  case "$profile" in
    production) properties="$ROOT/server-config/production.properties" ;;
    *) fail "unknown server profile: $profile" ;;
  esac
  local server_cache="${BC_PACKAGE_SERVER_CACHE:-$HOME/.cache/bc/smoke/server}"
  if [ -f "$server_cache/libraries/net/minecraftforge/forge/$FORGE_COORD/unix_args.txt" ]; then
    copy_cached_libraries "$server_cache" "$server"
  else
    local binary="forge-$FORGE_COORD-installer.jar"
    cp -- "$installer" "$server/$binary"
    verify_forge_installer "$server/$binary"
    (cd "$server" && java -jar "$binary" --installServer)
  fi
  printf 'eula=%s\n' "$accept_eula" > "$server/eula.txt"
  cp "$properties" "$server/server.properties"
  sed -i -E "s/^server-port=.*/server-port=$port/" "$server/server.properties"
  if [ "$profile" = production ]; then
    cp "$ROOT/user_jvm_args.txt" "$server/user_jvm_args.txt"
  else
    printf '%s\n' '-Xms2G' '-Xmx8G' '-XX:+UseG1GC' '-Dfile.encoding=UTF-8' > "$server/user_jvm_args.txt"
  fi
  [ -f "$server/mods/lineage-world-succession-and-inheritance-0.1.0.jar" ] || fail 'missing staged Lineage: World Succession & Inheritance runtime JAR'
  [ -f "$ROOT/world-axioms.py" ] && [ ! -L "$ROOT/world-axioms.py" ] || fail 'missing regular World Axiom projector'
  cp "$ROOT/run.sh" "$ROOT/run-forge.sh" "$ROOT/lineage-world-succession-and-inheritance-server.sh" "$ROOT/world-axioms.py" "$server/"
  chmod 0755 "$server/run.sh" "$server/run-forge.sh" "$server/lineage-world-succession-and-inheritance-server.sh"
  chmod 0644 "$server/world-axioms.py"
  cmp -s "$ROOT/world-axioms.py" "$server/world-axioms.py" || fail 'World Axiom server projector copy differs'
}

archive_server_tree() {
  local server_dir="$1" tree="$1/server-tree"
  artifact_inputs check-tree "$tree/good-content-server"
  (cd "$tree" && zip -q -r "$server_dir/good-content.zip" good-content-server)
  rm -rf -- "$tree"
}

publish_distribution_paths() {
  local payload="$1" release_dir="$2" observed="$3" before="$4" manifest="$5"
  local client="$payload/client/good-content.zip" server="$payload/server/good-content.zip"
  [[ -f "$client" && ! -L "$client" && -s "$client" && -f "$server" && ! -L "$server" && -s "$server" ]] \
    || fail 'both completed distribution ZIPs are required'
  [[ -f "$observed" && ! -L "$observed" && -f "$manifest" && ! -L "$manifest" ]] && cmp -s -- "$observed" "$before" \
    || fail 'pack version input changed during packaging'
  sync -f -- "$payload" && sync -f -- "$manifest" || fail 'could not sync completed distribution inputs'
  mv -T --no-clobber -- "$payload" "$release_dir" || fail 'could not publish completed distribution pair'
  [[ ! -e "$payload" && ! -L "$payload" ]] || fail "version directory already exists: $release_dir"
  sync -f -- "$(dirname -- "$release_dir")" || fail "distribution pair is visible; publication sync failed: $release_dir"
  mv -T -- "$manifest" "$observed" || fail "distribution pair is visible; pack version update failed: $release_dir"
  sync -f -- "$(dirname -- "$observed")" || fail "distribution pair is visible; version sync failed: $release_dir"
}

admit_distribution() {
  local lock="$ROOT/.gradle/package-dist.lock" lock_fd
  local command
  for command in java packwiz python3 zip curl sha256sum flock; do command -v "$command" >/dev/null || fail "$command is required"; done
  [[ ! -L "$ROOT/.gradle" && ! -L "$lock" && ( ! -e "$lock" || -f "$lock" ) ]] || fail 'unsafe distribution lock path'
  mkdir -p -- "$ROOT/.gradle" || fail 'could not create distribution lock directory'
  exec {lock_fd}>>"$lock" || fail 'could not open distribution lock'
  flock -x -n "$lock_fd" || fail 'another distribution invocation owns this checkout'
  # Apply preflight gates from every distribution entry point.
  python3 "$ROOT/scripts/loot" check || fail 'loot source/generated validation failed'
  artifact_inputs plan "$ROOT" client || fail 'client artifact preflight failed'
  artifact_inputs plan "$ROOT" server || fail 'server artifact preflight failed'
  reject_test_support || fail 'nonshipping source artifact or unreadable JAR'
}

package_dist() (
  (($# == 0)) || fail 'distribution output is fixed at the repository dist/ directory'
  admit_distribution
  local out_root="$ROOT/dist"
  local current_version current_build next_build version version_dir_name release_dir client_dir server_dir stage
  local work manifest='' payload escaped_version
  [[ -f "$ROOT/pack.toml" && ! -L "$ROOT/pack.toml" && ! -L "$out_root" ]] || fail 'unsafe pack version or distribution path'
  work="$(mktemp -d -- "$ROOT/.gradle/package.XXXXXXXX")"
  trap 'if [[ -d "$work" ]]; then printf "package work retained: %s (planned manifest: %s)\n" "$work" "${manifest:-not written}" >&2; fi' EXIT
  cp -- "$ROOT/pack.toml" "$work/pack.toml.before"
  current_version="$(awk -F ' *= *' '$1 == "version" { value=$2; gsub(/^"|"$/, "", value); print value; exit }' "$work/pack.toml.before")"
  current_build="$(printf '%s' "$current_version" | sed -nE 's/^.*[^0-9]([0-9]+)$/\1/p')"
  [ -n "$current_build" ] || fail 'pack version must end in a numeric build number'
  next_build=$((10#$current_build + 1))
  version="$(printf '%s' "$current_version" | sed -E "s/[0-9]+$/$next_build/")"
  if [[ -n ${GC_PT_VERSION:-} ]]; then
    [[ $GC_PT_VERSION =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && ${GC_PT_BUILD:-} =~ ^[1-9][0-9]*$ ]] || fail 'invalid PT identity'
    version="PT $GC_PT_VERSION Build $GC_PT_BUILD"
  fi
  version_dir_name="$(printf '%s' "$version" | tr '[:upper:] ' '[:lower:]-' | tr -cd 'a-z0-9._-')"
  # Previous accepted/failed candidates are evidence, not scratch space.
  mkdir -p "$out_root"
  [[ "$(stat -c '%d' -- "$out_root")" == "$(stat -c '%d' -- "$ROOT/.gradle")" ]] \
    || fail 'distribution scratch and final directory must share one filesystem'
  release_dir="$out_root/$version_dir_name"
  [[ ! -e "$release_dir" && ! -L "$release_dir" ]] || fail "version directory already exists: $release_dir"
  # Packwiz resolves index.toml relative to the manifest. Keep the staged manifest
  # beside pack.toml but never replace pack.toml until the verified pair is visible.
  manifest="$(mktemp --suffix=.toml -- "$ROOT/.packaging-manifest.XXXXXXXX")"
  payload="$work/pair"
  client_dir="$payload/client"
  server_dir="$payload/server"
  stage="$server_dir/server-tree/good-content-server"
  escaped_version="$(printf '%s' "$version" | sed 's/[&|\\]/\\&/g')"
  mkdir -p "$client_dir" "$stage"
  sed -E "0,/^version *=/{s|^version *=.*$|version = \"$escaped_version\"|}" "$work/pack.toml.before" > "$manifest"
  chmod --reference="$ROOT/pack.toml" "$manifest"
  # Absolute manifest paths prevent Packwiz from matching root-anchored ignore rules.
  (cd "$ROOT" && packwiz --pack-file "${manifest##*/}" curseforge export -o "$client_dir/good-content.zip" -s client -y)
  # Record exact filenames, URLs and digests while packaging. Standalone sessions
  # materialize this lock instead of importing from or resolving the live checkout.
  python3 - "$ROOT" "$client_dir/good-content.zip" <<'PY'
import importlib.util, json, pathlib, sys, tomllib, zipfile
root, output = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
validator_spec = importlib.util.spec_from_file_location('materialize_client', root / 'src/main/resources/materialize_client.py')
validator = importlib.util.module_from_spec(validator_spec)
validator_spec.loader.exec_module(validator)
artifacts = []
with zipfile.ZipFile(output) as archive:
    members = set(archive.namelist())
    forbidden = ('overrides/test-support/', 'overrides/.gradle/', 'overrides/build/',
                 'overrides/src/', 'overrides/scripts/', 'overrides/.packaging-manifest.')
    if 'overrides/pack.toml' in members or any(name.startswith(forbidden) for name in members):
        raise ValueError('nonshipping build inputs in Packwiz client export')
    manifest_doc = json.loads(archive.read('manifest.json'))
    manifest = {(row['projectID'], row['fileID']) for row in manifest_doc['files']}
for folder in ('mods', 'resourcepacks', 'shaderpacks', 'tacz'):
    for path in sorted((root / folder).glob('*.pw.toml')):
        item = tomllib.loads(path.read_text())
        download = item['download']
        cf = item.get('update', {}).get('curseforge', {})
        if not (cf.get('project-id') and cf.get('file-id') and download.get('mode') == 'metadata:curseforge' and 'url' not in download):
            sys.exit(f'{path}: expected a pinned CurseForge download')
        if item.get('side', 'both') not in ('both', 'client'):
            continue
        if (cf['project-id'], cf['file-id']) not in manifest or f"overrides/{folder}/{item['filename']}" in members:
            sys.exit(f'{path}: expected a client manifest reference, not a bundled override')
        url = f"https://www.curseforge.com/api/v1/mods/{cf['project-id']}/files/{cf['file-id']}/download"
        record = {'path': f"{folder}/{item['filename']}", 'url': url,
                  'hash_format': download['hash-format'], 'hash': download['hash']}
        if cf:
            record.update(project_id=cf['project-id'], file_id=cf['file-id'])
        artifacts.append(record)
lock = {'schema': 'bc.client_artifacts.v1', 'artifacts': artifacts}
validator.client_artifact_plan(manifest_doc, lock)
with zipfile.ZipFile(output, 'a', compression=zipfile.ZIP_DEFLATED) as archive:
    archive.writestr('good-content-artifacts.json', json.dumps(lock, indent=2))
PY
  stage_side server "$stage"
  reject_test_support "$stage/mods"
  verify_upstream_interfaces "$client_dir/good-content.zip" "$stage" || fail 'native ParCool / VS compatibility contract failed'
  install_server "$stage" false production 25565
  cat > "$stage/SERVER_README.txt" <<'TXT'
Good Content server distribution

This archive ships the production server profile: authenticated online mode, normal
terrain for new worlds, the standard port on all network interfaces, a 20-player cap,
10-chunk view and simulation distances, command blocks disabled, and 16-block spawn
protection. Edit server.properties after extraction for deployment-specific settings.
No player identity state is preloaded: the archive contains no user cache, operator,
allowlist, ban-list, world, player-data, advancement, statistics, or UUID-mapping files.
Authenticated accounts establish their own profiles when they first join.

The packaged JVM baseline reserves 4 GiB and permits up to 16 GiB. Adjust
user_jvm_args.txt for the host's available memory. Set eula=true only after accepting
Mojang's EULA. This archive is packaging output and carries no validation,
verification, compatibility, or runtime-health claim.
TXT
  archive_server_tree "$server_dir"
  if [[ -n ${GC_PT_VERSION:-} ]]; then
    python3 -B "$ROOT/scripts/pt_archive.py" "$client_dir/good-content.zip" "$server_dir/good-content.zip"
  fi
  publish_distribution_paths "$payload" "$release_dir" "$ROOT/pack.toml" "$work/pack.toml.before" "$manifest"
  rm -- "$work/pack.toml.before"
  rmdir -- "$work"
  printf 'version: %s\nclient: %s\nserver: %s\n' "$version" "$release_dir/client/good-content.zip" "$release_dir/server/good-content.zip"
)

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  case "${1:-}" in
    resolve)
      shift
      (($# == 3)) || fail 'usage: package.sh resolve MANIFEST_ROOT TARGET SIDE'
      resolve_artifacts "$2" "$3" "$1"
      ;;
    dist) shift; package_dist "$@" ;;
    *) fail 'usage: package.sh <resolve MANIFEST_ROOT TARGET SIDE|dist>' ;;
  esac
fi
