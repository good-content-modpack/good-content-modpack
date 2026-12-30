#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
# Forge's argument files, mods and world directory are relative to its cwd.
cd -- "$SCRIPT_DIR"
STATE_DIR="$SCRIPT_DIR/.lineage"
LEGACY_STATE_DIR="$SCRIPT_DIR/.prestige"
CONTROL_DIR="$STATE_DIR/control"
ARCHIVE_DIR="$STATE_DIR/archives"
TRANSACTION_DIR="$STATE_DIR/transactions"
LINEAGE_FILE="$STATE_DIR/lineage-v5.tsv"
RESET_FILE="$CONTROL_DIR/reset-request-v5.tsv"
STAGED_FILE="$CONTROL_DIR/staged-request-v5.tsv"
DRAFT_FILE="$CONTROL_DIR/draft-v5.tsv"
SUCCESSOR_FILE="$CONTROL_DIR/successor-request-v5.tsv"
HEALTH_FILE="$CONTROL_DIR/health-result-v5.tsv"
SHUTDOWN_FILE="$CONTROL_DIR/shutdown-request-v5.tsv"
ACTIVE_PROCESS_FILE="$CONTROL_DIR/active-successor-process-v2.tsv"
LAUNCH_INTENT_FILE="$CONTROL_DIR/successor-launch-intent-v1.tsv"
SOURCE_RUN_FILE="$CONTROL_DIR/source-forge-run-v1.tsv"
SOURCE_EXIT_FILE="$CONTROL_DIR/source-clean-reset-exit-v1.tsv"
PERK_DRAFT_FILE="$CONTROL_DIR/perk-draft-v2.tsv"
PERK_STAGED_FILE="$CONTROL_DIR/staged-perks-v2.tsv"
PERK_RESET_FILE="$CONTROL_DIR/reset-perks-v2.tsv"
PERK_HEALTH_FILE="$CONTROL_DIR/perk-health-v3.tsv"
ACTIVE_PERKS_FILE="$STATE_DIR/perks-v2.tsv"
AXIOM_TOOL="$SCRIPT_DIR/world-axioms.py"
AXIOM_DRAFT_FILE="$CONTROL_DIR/world-axiom-draft-v1.json"
AXIOM_STAGED_FILE="$CONTROL_DIR/world-axiom-staged-v1.json"
AXIOM_RESET_FILE="$CONTROL_DIR/world-axiom-reset-v1.json"
AXIOM_HEALTH_FILE="$CONTROL_DIR/world-axiom-health-v1.json"
AXIOM_SNAPSHOT_REL='data/lineage/world-axioms-v1.json'
BIOME_CONFIG="$SCRIPT_DIR/config/lineage-successor-biomes.txt"
# An existing administrator's customized successor list takes precedence on upgrade.
[[ ! -e "$SCRIPT_DIR/config/lineage-biomes.txt" ]] \
  || BIOME_CONFIG="$SCRIPT_DIR/config/lineage-biomes.txt"
MAX_ATTEMPTS=8
HEALTH_TIMEOUT_SECONDS="${PRESTIGE_HEALTH_TIMEOUT_SECONDS:-300}"
HEALTH_STABILITY_SECONDS="${PRESTIGE_HEALTH_STABILITY_SECONDS:-10}"
MIN_FREE_RESERVE_BYTES="${PRESTIGE_MIN_FREE_RESERVE_BYTES:-1073741824}"
SUPERVISOR_LOG="$SCRIPT_DIR/logs/lineage-world-succession-and-inheritance-supervisor.log"

mkdir -p -- "$SCRIPT_DIR/logs"
[[ -d "$SCRIPT_DIR/logs" && ! -L "$SCRIPT_DIR/logs" && ! -L "$SUPERVISOR_LOG" ]] || {
  printf 'prestige supervisor failed: unsafe logs path\n' >&2
  exit 1
}
: >> "$SUPERVISOR_LOG"
event() {
  local level="$1"; shift
  local line
  line="$(date -u +%Y-%m-%dT%H:%M:%SZ) [$level] $*"
  printf 'prestige supervisor: %s\n' "$line" >&2
  printf '%s\n' "$line" >> "$SUPERVISOR_LOG"
}
die() { event ERROR "$*"; exit 1; }

for command in awk basename cat chmod cmp cp cut date df du find flock mkdir mkfifo mv od python3 readlink rm sha256sum sleep stat sync tr xargs zip; do
  command -v "$command" >/dev/null 2>&1 || die "missing required command: $command"
done
[[ -x "$SCRIPT_DIR/run-forge.sh" ]] || die "missing executable Forge launcher: $SCRIPT_DIR/run-forge.sh"
[[ ! -L "$SCRIPT_DIR/run-forge.sh" && ! -L "$SCRIPT_DIR/server.properties" ]] || die "launcher and server.properties must not be symlinks"
[[ "$HEALTH_TIMEOUT_SECONDS" =~ ^[1-9][0-9]*$ ]] || die "PRESTIGE_HEALTH_TIMEOUT_SECONDS must be positive"
[[ "$HEALTH_STABILITY_SECONDS" =~ ^[0-9]+$ ]] || die "PRESTIGE_HEALTH_STABILITY_SECONDS must be non-negative"
[[ "$MIN_FREE_RESERVE_BYTES" =~ ^[1-9][0-9]*$ ]] || die "PRESTIGE_MIN_FREE_RESERVE_BYTES must be positive"
JAVA="${BC_JAVA:-}"
[[ -f "$JAVA" && -x "$JAVA" ]] || die "BC_JAVA is not an executable file; start the server with ./run.sh"
JAVA="$(readlink -f -- "$JAVA")"
java_major() {
  local banner line major='' next
  local pattern='^(openjdk|java)[[:blank:]]+version[[:blank:]]+"([0-9]+)(\.([0-9]+))?([.+_-][^\"]*)?"([[:blank:]]|$)'
  # Capture the complete output and the JVM status, not a pipeline cut off by awk.
  banner="$("$1" -version 2>&1)" || return 1
  while IFS= read -r line; do
    if [[ "$line" =~ $pattern ]]; then
      next="${BASH_REMATCH[2]}"
      if [[ "$next" == 1 ]]; then next="${BASH_REMATCH[4]}"; fi
      [[ -n "$next" && ( -z "$major" || "$major" == "$next" ) ]] || return 1
      major="$next"
    fi
  done <<< "$banner"
  [[ -n "$major" ]] && printf '%s\n' "$major"
}
JAVA_MAJOR="$(java_major "$JAVA")" || die "could not determine Java version from $JAVA"
[[ "$JAVA_MAJOR" == 17 ]] || die "World Lifecycle Manager requires Java 17, found $JAVA_MAJOR"
export BC_JAVA="$JAVA" BC_WLM_SUPERVISED=1
event INFO "startup java=$JAVA pid=$$"
shopt -s nullglob
PRESTIGE_JARS=("$SCRIPT_DIR"/mods/lineage-world-succession-and-inheritance-*.jar)
shopt -u nullglob
[[ "${#PRESTIGE_JARS[@]}" -eq 1 && -f "${PRESTIGE_JARS[0]}" && ! -L "${PRESTIGE_JARS[0]}" ]] \
  || die "expected exactly one regular mods/lineage-world-succession-and-inheritance-*.jar"
PRESTIGE_JAR="${PRESTIGE_JARS[0]}"

if [[ "${1:-}" == verify-archive ]]; then
  [[ "$#" -eq 4 ]] || die "usage: lineage-world-succession-and-inheritance-server.sh verify-archive ARCHIVE LINEAGE_ID TRANSACTION_ID"
  event INFO "verifying archive path=$2 lineage=$3 transaction=$4"
  exec "$JAVA" -cp "$PRESTIGE_JAR" com.goodcontent.lineage.PrestigeArchiveVerifier verify "$2" "$3" "$4"
fi

[[ -f "$AXIOM_TOOL" && ! -L "$AXIOM_TOOL" ]] || die "missing regular World Axiom lifecycle projector: $AXIOM_TOOL"

[[ ! -e "$LEGACY_STATE_DIR" ]] || die "legacy .prestige state is unsupported; move or remove it before starting"
[[ ! -L "$STATE_DIR" ]] || die ".lineage must not be a symlink"
mkdir -p -- "$CONTROL_DIR" "$ARCHIVE_DIR" "$TRANSACTION_DIR"
for directory in "$STATE_DIR" "$CONTROL_DIR" "$ARCHIVE_DIR" "$TRANSACTION_DIR"; do
  [[ -d "$directory" && ! -L "$directory" ]] || die "unsafe World Lifecycle Manager state directory: $directory"
done
for legacy_path in \
  "$STATE_DIR"/lineage-v{1,2,3,4}.tsv "$STATE_DIR/perks-v1.tsv" \
  "$CONTROL_DIR"/{draft,staged-request,reset-request,successor-request,health-result,shutdown-request}-v{1,2,3,4}.tsv \
  "$CONTROL_DIR"/{perk-draft,staged-perks,reset-perks}-v1.tsv \
  "$CONTROL_DIR"/perk-health-v{1,2}.tsv "$CONTROL_DIR/active-successor-process-v1.tsv"; do
  [[ ! -e "$legacy_path" ]] \
    || die "legacy World Lifecycle Manager state is unsupported; archive or move .lineage before starting v5"
done
exec 9>"$STATE_DIR/supervisor.lock"
flock -n 9 || die "another prestige supervisor owns $STATE_DIR/supervisor.lock"

missing_writer_contract() {
  die "successor writer status unknown: missing active process contract; preserving the world and launch evidence"
}

require_contract_file() {
  local path="$1"
  if [[ -f "$path" && ! -L "$path" ]]; then return 0; fi
  if [[ "$path" == "$ACTIVE_PROCESS_FILE" && ! -e "$path" && ! -L "$path" ]]; then missing_writer_contract; fi
  die "contract is not a regular file: $path"
}

declare -a CONTRACT_LINES=()
load_contract() {
  local path="$1" magic="$2" count="$3"
  require_contract_file "$path"
  # Liveness checks run in shell conditionals, where errexit cannot protect
  # us from a failed redirection leaving the previous writer's lines intact.
  CONTRACT_LINES=()
  mapfile -t CONTRACT_LINES < "$path" || { require_contract_file "$path"; die "cannot read contract: $path"; }
  if [[ "$path" == "$ACTIVE_PROCESS_FILE" ]]; then require_contract_file "$path"; fi
  [[ "${#CONTRACT_LINES[@]}" -eq "$count" ]] || die "contract has the wrong line count: $path"
  [[ "${CONTRACT_LINES[0]}" == "$magic" ]] || die "contract has an unsupported version: $path"
}

contract_value() {
  local index="$1" key="$2" line="${CONTRACT_LINES[$1]}" prefix="${2}"$'\t'
  [[ "$line" == "$prefix"* ]] || die "contract field $index is not $key"
  local value="${line#"$prefix"}"
  [[ -n "$value" && "$value" != *$'\t'* && "$value" != *$'\r'* ]] || die "contract field $key is blank or malformed"
  printf '%s' "$value"
}

validate_id() { [[ "$2" =~ ^[a-z0-9][a-z0-9_-]{0,63}$ ]] || die "$1 is outside the identifier contract: $2"; }
validate_world_name() { [[ "$1" =~ ^[A-Za-z0-9._-]{1,128}$ && "$1" != "." && "$1" != ".." ]] || die "unsupported level-name: $1"; }
validate_signed_long() { [[ "$2" =~ ^-?[0-9]+$ ]] || die "$1 is not a signed integer: $2"; }
validate_biome() { [[ "$1" =~ ^[a-z0-9_.-]+:[a-z0-9_./-]+$ ]] || die "biome is not a resource location: $1"; }

declare -A ALLOWED_BIOMES=()
load_allowed_biomes() {
  [[ -f "$BIOME_CONFIG" && ! -L "$BIOME_CONFIG" ]] || die "biome preference allowlist is not a regular file: $BIOME_CONFIG"
  local line
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    [[ -n "$line" && "$line" != \#* ]] || continue
    validate_biome "$line"
    [[ -z "${ALLOWED_BIOMES[$line]+present}" ]] || die "biome preference allowlist contains a duplicate: $line"
    ALLOWED_BIOMES["$line"]=1
  done < "$BIOME_CONFIG"
  (( ${#ALLOWED_BIOMES[@]} > 0 )) || die "biome preference allowlist is empty"
}

atomic_write() {
  local target="$1"; shift
  local partial
  # Standalone launch controls publish only their own file and directory entry.
  # GNU sync FILE uses fsync; -f flushes the entire volume, including unrelated
  # chunk writes. Keep those broad barriers for phases and multi-file commits.
  local -a scope=(-f)
  case "${1:-}" in
    BC_PRESTIGE_SUCCESSOR_LAUNCH_INTENT_V1|BC_PRESTIGE_ACTIVE_SUCCESSOR_V2|BC_PRESTIGE_SHUTDOWN_V5) scope=() ;;
  esac
  # A legacy/stale .partial must not redirect this write or obstruct a clean retry.
  partial="$(mktemp -- "${target}.partial.XXXXXXXX")" || return 1
  # Callers may run in an if/while condition, where Bash ignores errexit.
  if ! printf '%s\n' "$@" > "$partial" || ! sync "${scope[@]}" -- "$partial" || ! mv -T -- "$partial" "$target"; then
    rm -f -- "$partial"
    return 1
  fi
  sync "${scope[@]}" -- "$(dirname -- "$target")"
}

ensure_lineage() {
  if [[ ! -e "$LINEAGE_FILE" ]]; then
    local entropy
    entropy="$(printf '%s:%s:%s' "$(date +%s%N)" "$$" "$SCRIPT_DIR" | sha256sum | cut -c1-32)"
    atomic_write "$LINEAGE_FILE" 'BC_PRESTIGE_LINEAGE_V5' \
      "lineage"$'\t'"lineage-$entropy" "total_prestiges"$'\t''0' "generation"$'\t''0'
  fi
  load_contract "$LINEAGE_FILE" 'BC_PRESTIGE_LINEAGE_V5' 4
  LINEAGE_ID="$(contract_value 1 lineage)"
  TOTAL_PRESTIGES="$(contract_value 2 total_prestiges)"
  GENERATION="$(contract_value 3 generation)"
  validate_id 'lineage ID' "$LINEAGE_ID"
  [[ "$TOTAL_PRESTIGES" =~ ^[0-9]+$ && "$GENERATION" =~ ^[0-9]+$ ]] \
    || die "lineage counters are invalid"
  (( GENERATION == TOTAL_PRESTIGES )) || die "lineage counters violate invariants"
}

server_property() {
  local key="$1" properties="$SCRIPT_DIR/server.properties" value
  [[ -f "$properties" && ! -L "$properties" ]] || die "missing regular server.properties"
  value="$(awk -F= -v key="$key" '$1 == key { count++; value=substr($0,index($0,"=")+1) } END { if(count==1) print value; else exit 1 }' "$properties")" \
    || die "server.properties must contain exactly one $key entry"
  printf '%s' "$value"
}

set_server_seed() {
  local seed="$1" properties="$SCRIPT_DIR/server.properties" partial="$CONTROL_DIR/server.properties.partial"
  rm -f -- "$partial" || die "could not prepare level-seed update"
  awk -v seed="$seed" 'BEGIN{found=0} /^level-seed=/{if(found++)exit 40;print "level-seed="seed;next}{print} END{if(!found)print "level-seed="seed}' \
    "$properties" > "$partial" || { rm -f -- "$partial"; die "could not update level-seed"; }
  sync -f -- "$partial" && mv -T -- "$partial" "$properties" && sync -f -- "$SCRIPT_DIR" \
    || die "could not durably publish level-seed"
}

random_seed() {
  local seed
  seed="$(od -An -N8 -t d8 /dev/urandom | tr -d '[:space:]')"
  validate_signed_long 'random seed' "$seed"
  printf '%s' "$seed"
}

parse_reset() {
  load_contract "$RESET_FILE" 'BC_PRESTIGE_RESET_V5' 11
  [[ "$(contract_value 1 state)" == committed ]] || die "reset request is not committed"
  REQUEST_LINEAGE="$(contract_value 2 lineage)"
  REQUEST_BASE_GENERATION="$(contract_value 3 base_generation)"
  REQUEST_TRANSACTION="$(contract_value 4 transaction)"
  REQUEST_WORLD="$(contract_value 5 world)"
  REQUEST_OLD_SEED="$(contract_value 6 old_seed)"
  REQUEST_BIOME_1="$(contract_value 7 biome_1)"
  REQUEST_BIOME_2="$(contract_value 8 biome_2)"
  REQUEST_BIOME_3="$(contract_value 9 biome_3)"
  [[ "$(contract_value 10 seed_mode)" == random ]] || die "seed mode is not random"
  validate_id 'request lineage ID' "$REQUEST_LINEAGE"; validate_id 'transaction ID' "$REQUEST_TRANSACTION"
  validate_world_name "$REQUEST_WORLD"; validate_signed_long 'old seed' "$REQUEST_OLD_SEED"; validate_biome "$REQUEST_BIOME_1"
  [[ "$REQUEST_BIOME_2" == - ]] || validate_biome "$REQUEST_BIOME_2"
  [[ "$REQUEST_BIOME_3" == - ]] || validate_biome "$REQUEST_BIOME_3"
  [[ "$REQUEST_BIOME_2" != - || "$REQUEST_BIOME_3" == - ]] || die "biome preferences must be contiguous"
  [[ "$REQUEST_BIOME_1" != "$REQUEST_BIOME_2" && "$REQUEST_BIOME_1" != "$REQUEST_BIOME_3" \
      && ( "$REQUEST_BIOME_2" == - || "$REQUEST_BIOME_2" != "$REQUEST_BIOME_3" ) ]] || die "biome preferences must be unique"
  [[ -n "${ALLOWED_BIOMES[$REQUEST_BIOME_1]+present}" ]] || die "primary biome is not in the configured allowlist"
  [[ "$REQUEST_BIOME_2" == - || -n "${ALLOWED_BIOMES[$REQUEST_BIOME_2]+present}" ]] || die "secondary biome is not in the configured allowlist"
  [[ "$REQUEST_BIOME_3" == - || -n "${ALLOWED_BIOMES[$REQUEST_BIOME_3]+present}" ]] || die "tertiary biome is not in the configured allowlist"
  [[ "$REQUEST_BASE_GENERATION" =~ ^[0-9]+$ ]] || die "request base generation is invalid"
  [[ "$REQUEST_LINEAGE" == "$LINEAGE_ID" ]] || die "reset request lineage does not match durable lineage"
}

parse_reset_perks() {
  load_contract "${1:-$PERK_RESET_FILE}" 'BC_PRESTIGE_RESET_PERKS_V2' 9
  PERK_LINEAGE="$(contract_value 1 lineage)"
  PERK_BASE_GENERATION="$(contract_value 2 base_generation)"
  PERK_TARGET_GENERATION="$(contract_value 3 target_generation)"
  PERK_TRANSACTION="$(contract_value 4 transaction)"
  RESET_PERKS="$(contract_value 5 perks)"
  PERK_BIOME_1="$(contract_value 6 biome_1)"
  PERK_BIOME_2="$(contract_value 7 biome_2)"
  PERK_BIOME_3="$(contract_value 8 biome_3)"
  [[ "$PERK_LINEAGE" == "$REQUEST_LINEAGE" && "$PERK_BASE_GENERATION" == "$REQUEST_BASE_GENERATION" \
      && "$PERK_TRANSACTION" == "$REQUEST_TRANSACTION" ]] || die "committed perk snapshot identity does not match reset"
  [[ "$PERK_BASE_GENERATION" =~ ^[0-9]+$ && "$PERK_TARGET_GENERATION" =~ ^[0-9]+$ \
      && "$PERK_BASE_GENERATION" -lt 9223372036854775807 \
      && "$PERK_TARGET_GENERATION" -eq $((PERK_BASE_GENERATION+1)) ]] || die "committed perk snapshot generation is invalid"
  [[ "$PERK_BIOME_1" == "$REQUEST_BIOME_1" && "$PERK_BIOME_2" == "$REQUEST_BIOME_2" \
      && "$PERK_BIOME_3" == "$REQUEST_BIOME_3" ]] || die "committed perk biome preferences do not match reset"

  declare -gA RESET_PERK_SET=()
  local id known budget class_perk advanced
  local -a perk_ids=()
  if [[ "$RESET_PERKS" != - ]]; then
    IFS=',' read -r -a perk_ids <<<"$RESET_PERKS"
    for id in "${perk_ids[@]}"; do
      known=false
      case "$id" in
        biome_selection|\
        class_wayfinder|class_field_cook|class_rail_scout|class_flood_runner|class_market_runner|class_trail_wrangler|\
        embark_budget_i|embark_budget_ii|embark_budget_iii|embark_budget_iv|schematicannon_start) known=true ;;
      esac
      [[ "$known" == true && -z "${RESET_PERK_SET[$id]+present}" ]] || die "committed perk list is unknown or duplicated: $id"
      RESET_PERK_SET["$id"]=1
    done
  fi
  budget="$PERK_TARGET_GENERATION"; (( budget <= 12 )) || budget=12
  (( ${#RESET_PERK_SET[@]} <= budget )) || die "committed perk list exceeds its prestige-point budget"
  for class_perk in class_wayfinder class_field_cook class_rail_scout class_flood_runner class_market_runner class_trail_wrangler; do
    if [[ -n "${RESET_PERK_SET[$class_perk]+present}" ]]; then
      [[ -n "${RESET_PERK_SET[biome_selection]+present}" ]] || die "$class_perk lacks Biome Selection"
    fi
  done
  for advanced in embark_budget_i embark_budget_ii embark_budget_iii embark_budget_iv schematicannon_start; do
    if [[ -n "${RESET_PERK_SET[$advanced]+present}" ]]; then
      for class_perk in class_wayfinder class_field_cook class_rail_scout class_flood_runner class_market_runner class_trail_wrangler; do
        [[ -n "${RESET_PERK_SET[$class_perk]+present}" ]] || die "$advanced lacks all six class perks"
      done
    fi
  done
  [[ -z "${RESET_PERK_SET[embark_budget_ii]+present}" || -n "${RESET_PERK_SET[embark_budget_i]+present}" ]] \
    || die "Embark Budget II lacks Embark Budget I"
  [[ -z "${RESET_PERK_SET[embark_budget_iii]+present}" || -n "${RESET_PERK_SET[embark_budget_ii]+present}" ]] \
    || die "Embark Budget III lacks Embark Budget II"
  [[ -z "${RESET_PERK_SET[embark_budget_iv]+present}" || -n "${RESET_PERK_SET[embark_budget_iii]+present}" ]] \
    || die "Embark Budget IV lacks Embark Budget III"
  [[ -z "${RESET_PERK_SET[schematicannon_start]+present}" || ( -n "${RESET_PERK_SET[embark_budget_iv]+present}" && ${#RESET_PERK_SET[@]} -eq 12 ) ]] \
    || die "Schematicannon Start lacks the complete 12-perk graph"
}

write_phase() {
  local next="$1" current="${CURRENT_PHASE:-}" target="${2:-$PHASE_FILE}"
  case "$current:$next" in
    :request-recorded|request-recorded:world-staged|world-staged:archive-verified|archive-verified:attempt-1-prepared|\
    attempt-[1-8]-prepared:attempt-[1-8]-prepared|attempt-[1-8]-prepared:attempt-[1-8]-running|\
    attempt-1-prepared:attempt-2-prepared|attempt-2-prepared:attempt-3-prepared|attempt-3-prepared:attempt-4-prepared|\
    attempt-4-prepared:attempt-5-prepared|attempt-5-prepared:attempt-6-prepared|attempt-6-prepared:attempt-7-prepared|attempt-7-prepared:attempt-8-prepared|\
    attempt-1-running:attempt-2-prepared|attempt-2-running:attempt-3-prepared|attempt-3-running:attempt-4-prepared|\
    attempt-4-running:attempt-5-prepared|attempt-5-running:attempt-6-prepared|attempt-6-running:attempt-7-prepared|attempt-7-running:attempt-8-prepared|\
    attempt-[1-8]-running:health-verified|health-verified:health-verified|health-verified:lineage-committed) ;;
    world-staged:rollback-pending|rollback-pending:rolled-back) ;;
    attempt-[1-8]-running:rollback-pending|attempt-[1-8]-prepared:rollback-pending)
      [[ "$current" == "attempt-$MAX_ATTEMPTS-running" || "$current" == "attempt-$MAX_ATTEMPTS-prepared" ]] \
        || die "rollback attempted before the final authorized successor attempt" ;;
    *) die "illegal transaction phase transition: ${current:-none} -> $next" ;;
  esac
  atomic_write "$target" 'BC_PRESTIGE_TRANSACTION_PHASE_V2' \
    "transaction"$'\t'"$REQUEST_TRANSACTION" "phase"$'\t'"$next" \
    || die "could not durably publish transaction phase: $next"
  [[ "$target" != "$PHASE_FILE" ]] || enter_phase "$next"
}

enter_phase() {
  local next="$1"
  CURRENT_PHASE="$next"
  event INFO "transaction=$REQUEST_TRANSACTION phase=$next"
  if [[ "${PRESTIGE_TEST_INTERRUPT_AT:-}" == "$next" ]]; then
    event WARN "transaction=$REQUEST_TRANSACTION test interruption at phase=$next"
    exit 86
  fi
}

read_phase() {
  load_contract "$PHASE_FILE" 'BC_PRESTIGE_TRANSACTION_PHASE_V2' 3
  [[ "$(contract_value 1 transaction)" == "$REQUEST_TRANSACTION" ]] || die "transaction phase identity mismatch"
  CURRENT_PHASE="$(contract_value 2 phase)"
  [[ "$CURRENT_PHASE" =~ ^(request-recorded|world-staged|archive-verified|health-verified|lineage-committed|rollback-pending|rolled-back|attempt-[1-8]-(prepared|running))$ ]] \
    || die "unknown transaction phase: $CURRENT_PHASE"
}

generate_archive_manifest() {
  local world="$1" output="$2"
  event INFO "transaction=$REQUEST_TRANSACTION generating archive manifest world=$world"
  "$JAVA" -cp "$PRESTIGE_JAR" com.goodcontent.lineage.PrestigeArchiveVerifier manifest \
    "$world" "$output" "$REQUEST_LINEAGE" "$REQUEST_TRANSACTION" \
    || die "archive manifest generation failed for transaction $REQUEST_TRANSACTION"
}

verify_archive_against_world() {
  local archive="$1" source_manifest="$2"
  event INFO "transaction=$REQUEST_TRANSACTION verifying archive=$archive"
  "$JAVA" -cp "$PRESTIGE_JAR" com.goodcontent.lineage.PrestigeArchiveVerifier verify-against \
    "$archive" "$source_manifest" "$REQUEST_LINEAGE" "$REQUEST_TRANSACTION" \
    || die "archive failed strict production verification"
}

create_verified_archive() {
  local input="$1" final="$2" partial="${2%.zip}.partial.zip" manifest="$1/lineage-world-succession-and-inheritance-archive-manifest-v1.tsv"
  [[ ! -L "$input" && ! -L "$ARCHIVE_DIR" ]] || die "unsafe archive path"
  [[ -f "$manifest" && ! -L "$manifest" ]] || generate_archive_manifest "$input/world" "$manifest"
  if [[ -f "$final" ]]; then
    [[ ! -L "$final" ]] || die "published archive is a symlink"
    verify_archive_against_world "$final" "$manifest"
    chmod 0444 -- "$final" && sync -f -- "$final" && ensure_archive_checksum "$final" \
      || die "could not retain verified archive and checksum: $final"
    return
  fi
  [[ ! -e "${final}.sha256" ]] || die "archive checksum evidence exists without its immutable archive"
  if [[ -e "$partial" ]]; then
    if [[ -f "$partial" && ! -L "$partial" ]] && "$JAVA" -cp "$PRESTIGE_JAR" \
        com.goodcontent.lineage.PrestigeArchiveVerifier verify-against \
        "$partial" "$manifest" "$REQUEST_LINEAGE" "$REQUEST_TRANSACTION" >/dev/null; then
      event INFO "transaction=$REQUEST_TRANSACTION resuming verified partial archive"
    else
      local rejected
      rejected="$TRANSACTION_ROOT/rejected-archive-partial-$(date +%s%N).zip"
      mv -T -- "$partial" "$rejected" && sync -f -- "$TRANSACTION_ROOT" \
        || die "could not preserve rejected partial archive"
    fi
  fi
  if [[ ! -f "$partial" ]]; then
    event INFO "transaction=$REQUEST_TRANSACTION creating archive=$partial"
    (cd -- "$input" && { printf '%s\0' lineage-world-succession-and-inheritance-archive-manifest-v1.tsv; find world -type f -print0; } | xargs -0 zip -q "$partial") \
      || die "could not build source archive: $partial"
    sync -f -- "$partial" || die "could not sync source archive: $partial"
  fi
  verify_archive_against_world "$partial" "$manifest"
  chmod 0444 -- "$partial" && sync -f -- "$partial" || die "could not prepare verified archive for publication"
  mv -T --no-clobber -- "$partial" "$final" || die "could not publish verified archive: $final"
  [[ ! -e "$partial" && -f "$final" && ! -L "$final" ]] || die "verified archive publication did not install the archive: $final"
  sync -f -- "$ARCHIVE_DIR" && ensure_archive_checksum "$final" \
    || die "could not durably publish the archive and its checksum: $final"
  event INFO "transaction=$REQUEST_TRANSACTION published archive=$final checksum=${final}.sha256"
}

ensure_archive_checksum() {
  local archive="$1" evidence="${1}.sha256" digest expected
  digest="$(sha256sum -- "$archive" | cut -d' ' -f1)" || die "could not hash archive: $archive"
  [[ "$digest" =~ ^[a-f0-9]{64}$ ]] || die "invalid archive checksum: $archive"
  if [[ ! -e "$evidence" && ! -L "$evidence" ]]; then
    atomic_write "$evidence" "$digest  $(basename -- "$archive")"
    return
  fi
  [[ -f "$evidence" && ! -L "$evidence" ]] || die "archive checksum evidence is unsafe"
  mapfile -t CONTRACT_LINES < "$evidence"
  [[ "${#CONTRACT_LINES[@]}" -eq 1 ]] || die "archive checksum evidence is malformed"
  expected="$digest  $(basename -- "$archive")"
  [[ "${CONTRACT_LINES[0]}" == "$expected" ]] || die "archive checksum evidence does not match the immutable archive"
}

successor_request_lines() {
  local attempt="$1" seed="$2"
  printf '%s\n' 'BC_PRESTIGE_SUCCESSOR_V5' \
    "lineage"$'\t'"$REQUEST_LINEAGE" "base_generation"$'\t'"$BASE_GENERATION" \
    "target_generation"$'\t'"$TARGET_GENERATION" "transaction"$'\t'"$REQUEST_TRANSACTION" \
    "successor_seed"$'\t'"$seed" "biome_1"$'\t'"$REQUEST_BIOME_1" \
    "biome_2"$'\t'"$REQUEST_BIOME_2" "biome_3"$'\t'"$REQUEST_BIOME_3" "attempt"$'\t'"$attempt"
}

write_successor_request() {
  local attempt="$1" seed="$2"; local -a lines
  rm -f -- "$SUCCESSOR_FILE.partial" || die "could not prepare successor request"
  mapfile -t lines < <(successor_request_lines "$attempt" "$seed")
  atomic_write "$SUCCESSOR_FILE" "${lines[@]}" || die "could not durably publish successor request"
}

health_is_valid() {
  local expected_attempt="$1" expected_seed="$2" actual_biome resolved_biome
  local health_file="${3:-$HEALTH_FILE}" perk_file="${4:-$PERK_HEALTH_FILE}" axiom_file="${5:-$AXIOM_HEALTH_FILE}"
  local request_file="${6:-$SUCCESSOR_FILE}"
  [[ -f "$request_file" && ! -L "$request_file" ]] && cmp -s -- "$request_file" <(successor_request_lines "$expected_attempt" "$expected_seed") || return 1
  [[ -f "$health_file" && ! -L "$health_file" ]] || return 1
  mapfile -t CONTRACT_LINES < "$health_file" || return 1
  [[ "${#CONTRACT_LINES[@]}" -eq 17 && "${CONTRACT_LINES[0]}" == BC_PRESTIGE_HEALTH_V5 ]] || return 1
  [[ "${CONTRACT_LINES[1]}" == "lineage"$'\t'"$REQUEST_LINEAGE" && "${CONTRACT_LINES[2]}" == "base_generation"$'\t'"$BASE_GENERATION" ]] || return 1
  [[ "${CONTRACT_LINES[3]}" == "target_generation"$'\t'"$TARGET_GENERATION" && "${CONTRACT_LINES[4]}" == "transaction"$'\t'"$REQUEST_TRANSACTION" ]] || return 1
  [[ "${CONTRACT_LINES[5]}" == "successor_seed"$'\t'"$expected_seed" && "${CONTRACT_LINES[6]}" == "actual_seed"$'\t'"$expected_seed" ]] || return 1
  [[ "${CONTRACT_LINES[7]}" == "requested_biome_1"$'\t'"$REQUEST_BIOME_1" \
      && "${CONTRACT_LINES[8]}" == "requested_biome_2"$'\t'"$REQUEST_BIOME_2" \
      && "${CONTRACT_LINES[9]}" == "requested_biome_3"$'\t'"$REQUEST_BIOME_3" \
      && "${CONTRACT_LINES[10]}" == resolved_biome$'\t'* \
      && "${CONTRACT_LINES[11]}" == actual_biome$'\t'* ]] || return 1
  resolved_biome="${CONTRACT_LINES[10]#resolved_biome$'\t'}"
  actual_biome="${CONTRACT_LINES[11]#actual_biome$'\t'}"
  [[ "$actual_biome" =~ ^[a-z0-9_.-]+:[a-z0-9_./-]+$ ]] || return 1
  [[ "$resolved_biome" == "$REQUEST_BIOME_1" || ( "$REQUEST_BIOME_2" != - && "$resolved_biome" == "$REQUEST_BIOME_2" ) \
      || ( "$REQUEST_BIOME_3" != - && "$resolved_biome" == "$REQUEST_BIOME_3" ) ]] || return 1
  [[ "$actual_biome" == "$resolved_biome" ]] || return 1
  [[ "${CONTRACT_LINES[12]}" == "attempt"$'\t'"$expected_attempt" && "${CONTRACT_LINES[13]}" == "world"$'\t'"$REQUEST_WORLD" ]] || return 1
  [[ "${CONTRACT_LINES[14]}" == "level_dat"$'\t''true' && "${CONTRACT_LINES[15]}" == "fresh_players"$'\t''true' && "${CONTRACT_LINES[16]}" == "status"$'\t''healthy' ]] || return 1
  [[ -d "$ACTIVE_WORLD" && ! -L "$ACTIVE_WORLD" && -s "$ACTIVE_WORLD/level.dat" && -f "$ACTIVE_WORLD/level.dat" \
     && ! -L "$ACTIVE_WORLD/level.dat" ]] || return 1

  [[ -f "$perk_file" && ! -L "$perk_file" ]] || return 1
  mapfile -t CONTRACT_LINES < "$perk_file" || return 1
  [[ "${#CONTRACT_LINES[@]}" -eq 10 && "${CONTRACT_LINES[0]}" == BC_PRESTIGE_PERK_HEALTH_V3 ]] || return 1
  [[ "${CONTRACT_LINES[1]}" == "lineage"$'\t'"$REQUEST_LINEAGE" && "${CONTRACT_LINES[2]}" == "base_generation"$'\t'"$BASE_GENERATION" ]] || return 1
  [[ "${CONTRACT_LINES[3]}" == "target_generation"$'\t'"$TARGET_GENERATION" && "${CONTRACT_LINES[4]}" == "transaction"$'\t'"$REQUEST_TRANSACTION" ]] || return 1
  [[ "${CONTRACT_LINES[5]}" == "attempt"$'\t'"$expected_attempt" \
      && "${CONTRACT_LINES[6]}" == "resolved_biome"$'\t'"$resolved_biome" ]] || return 1
  [[ "${CONTRACT_LINES[7]}" =~ ^spawn_x$'\t'-?[0-9]+$ \
      && "${CONTRACT_LINES[8]}" =~ ^spawn_y$'\t'-?[0-9]+$ \
      && "${CONTRACT_LINES[9]}" =~ ^spawn_z$'\t'-?[0-9]+$ ]] || return 1
  verify_successor_axioms "$axiom_file"
}

health_binding() {
  local path hash
  for path in "$@"; do
    [[ -f "$path" && ! -L "$path" ]] || return 1
    hash="$(sha256sum < "$path")" || return 1
    printf '%s\n' "${hash%% *}"
  done
}

retain_success_evidence() {
  local source="$1" target="$2" temp
  [[ -f "$source" && ! -L "$source" ]] || die "unsafe success evidence: $source"
  if [[ -e "$target" || -L "$target" ]]; then
    [[ -f "$target" && ! -L "$target" ]] && cmp -s -- "$source" "$target" \
      || die "retained success evidence changed: $target"
    return
  fi
  temp="$(mktemp "$TRANSACTION_ROOT/.success-evidence.XXXXXXXX")" || die "cannot reserve success evidence"
  if ! cp -- "$source" "$temp" || ! sync -f -- "$temp" || ! mv -T --no-clobber -- "$temp" "$target" \
    || [[ -e "$temp" ]]; then
    rm -f -- "$temp"
    die "could not publish success evidence: $target"
  fi
}

request_successor_shutdown() {
  local transaction="$1"
  rm -f -- "$SHUTDOWN_FILE" "$SHUTDOWN_FILE.partial" || die "could not prepare successor shutdown request"
  atomic_write "$SHUTDOWN_FILE" 'BC_PRESTIGE_SHUTDOWN_V5' "transaction"$'\t'"$transaction" \
    || die "could not durably request successor shutdown; preserving the world"
}

stop_console_relay() {
  if [[ -n "${CONSOLE_RELAY_PID:-}" ]]; then kill "$CONSOLE_RELAY_PID" 2>/dev/null || true; wait "$CONSOLE_RELAY_PID" 2>/dev/null || true; CONSOLE_RELAY_PID=''; fi
  exec 8>&- || true
}
trap stop_console_relay EXIT

process_start_ticks() {
  local pid="$1" raw rest
  [[ -r "/proc/$pid/stat" ]] || return 1
  raw="$(<"/proc/$pid/stat")"
  rest="${raw##*) }"
  awk '{print $20}' <<<"$rest"
}

load_process_contract() {
  local path="$1"
  load_contract "$path" 'BC_PRESTIGE_ACTIVE_SUCCESSOR_V2' 6
  PROCESS_PID="$(contract_value 1 pid)"
  PROCESS_START="$(contract_value 2 start_ticks)"
  PROCESS_LINEAGE="$(contract_value 3 lineage)"
  PROCESS_TRANSACTION="$(contract_value 4 transaction)"
  PROCESS_ATTEMPT="$(contract_value 5 attempt)"
  [[ "$PROCESS_PID" =~ ^[1-9][0-9]*$ && "$PROCESS_START" =~ ^[1-9][0-9]*$ && "$PROCESS_ATTEMPT" =~ ^[1-8]$ ]] \
    || die "successor process contract is malformed"
  validate_id 'successor process lineage ID' "$PROCESS_LINEAGE"
  validate_id 'successor process transaction ID' "$PROCESS_TRANSACTION"
}

process_contract_is_live() {
  local path="$1" actual raw rest state status
  if [[ ! -e "$path" && ! -L "$path" ]]; then
    [[ -z "${WRITER_PID:-}" && ! -e "$LAUNCH_INTENT_FILE" && ! -L "$LAUNCH_INTENT_FILE" \
       && ! -e "$LAUNCH_INTENT_FILE.partial" && ! -L "$LAUNCH_INTENT_FILE.partial" \
       && ! -e "$path.partial" && ! -L "$path.partial" ]] \
      || missing_writer_contract
    return 1
  fi
  load_process_contract "$path"
  if [[ -n "${WRITER_PID:-}" ]]; then
    [[ "$PROCESS_PID:$PROCESS_START:$PROCESS_LINEAGE:$PROCESS_TRANSACTION:$PROCESS_ATTEMPT" == "$WRITER_IDENTITY" ]] \
      || die "successor writer identity changed; preserving the world and launch evidence"
  else
    WRITER_PID="$PROCESS_PID"
    WRITER_IDENTITY="$PROCESS_PID:$PROCESS_START:$PROCESS_LINEAGE:$PROCESS_TRANSACTION:$PROCESS_ATTEMPT"
  fi
  if ! raw="$(cat -- "/proc/$WRITER_PID/stat" 2>/dev/null)"; then
    # kill -0 from Bash cannot distinguish a missing PID from denied access.
    # Only ESRCH proves the process is gone when /proc cannot be read.
    if python3 - "$WRITER_PID" <<'PY'
import os, sys
try:
    os.kill(int(sys.argv[1]), 0)
except ProcessLookupError:
    sys.exit(1)
except OSError:
    sys.exit(2)
PY
    then
      status=0
    else
      status=$?
    fi
    [[ "$status" == 1 ]] && return 1
    die "successor writer status unknown: cannot read /proc/$WRITER_PID/stat; preserving the world"
  fi
  rest="${raw##*) }"
  read -r state actual < <(awk 'NF >= 20 { print $1, $20 }' <<<"$rest") \
    || die "cannot parse successor process identity from /proc/$WRITER_PID/stat"
  [[ "$actual" =~ ^[1-9][0-9]*$ ]] || die "invalid successor process start time from /proc/$WRITER_PID/stat"
  [[ "$actual" == "$PROCESS_START" && "$state" != Z && "$state" != X ]]
}

stop_failed_server() {
  local path="$ACTIVE_PROCESS_FILE"
  process_contract_is_live "$path" || return 0
  request_successor_shutdown "$PROCESS_TRANSACTION"
  # Native shutdown owns the chunk I/O drain. Never move a candidate out
  # from under a live writer or kill it halfway through a region write.
  local deadline=$((SECONDS+180)) delay=0.1
  while process_contract_is_live "$path" && (( SECONDS < deadline )); do sleep "$delay"; delay=1; done
  if process_contract_is_live "$path"; then
    die "successor pid=$PROCESS_PID still draining after shutdown request; retaining process contract and world for recovery"
  fi
  wait "$PROCESS_PID" 2>/dev/null || true
}

clear_active_process() {
  rm -f -- "$ACTIVE_PROCESS_FILE" "$ACTIVE_PROCESS_FILE.partial" "$SHUTDOWN_FILE" "$SHUTDOWN_FILE.partial" \
    || die "could not retire stopped successor process evidence"
  rm -f -- "$LAUNCH_INTENT_FILE" "$LAUNCH_INTENT_FILE.partial" || die "could not retire successor launch intent"
  sync -f -- "$CONTROL_DIR" || die "could not sync retired successor launch evidence"
  WRITER_PID='' WRITER_IDENTITY=''
}

reconcile_active_process() {
  if process_contract_is_live "$ACTIVE_PROCESS_FILE"; then
    event WARN "stopping orphaned successor process pid=$PROCESS_PID transaction=$PROCESS_TRANSACTION"
    stop_failed_server
  fi
  if [[ -n "${WRITER_PID:-}" ]]; then clear_active_process; fi
}

restart_supervisor() {
  flock -u 9
  exec "$SCRIPT_DIR/lineage-world-succession-and-inheritance-server.sh" "$@"
}

test_interrupt() {
  local boundary="$1"
  if [[ "${PRESTIGE_TEST_INTERRUPT_AT:-}" == "$boundary" ]]; then
    event WARN "test interruption at boundary=$boundary"
    exit 86
  fi
}

handle_signal() {
  trap - INT TERM HUP
  stop_console_relay
  stop_failed_server
  if [[ -n "${WRITER_PID:-}" ]]; then clear_active_process; fi
  exit 130
}
trap handle_signal INT TERM HUP

commit_lineage() {
  ensure_lineage
  if (( TOTAL_PRESTIGES == TARGET_TOTAL && GENERATION == TARGET_GENERATION )); then
    return
  fi
  (( TOTAL_PRESTIGES == BASE_TOTAL && GENERATION == BASE_GENERATION )) \
    || die "durable lineage changed outside the active transaction"
  rm -f -- "$LINEAGE_FILE.partial"
  atomic_write "$LINEAGE_FILE" 'BC_PRESTIGE_LINEAGE_V5' \
    "lineage"$'\t'"$LINEAGE_ID" "total_prestiges"$'\t'"$TARGET_TOTAL" \
    "generation"$'\t'"$TARGET_GENERATION"
}

commit_active_perks() {
  local desired=(
    'BC_PRESTIGE_PERKS_V2'
    "lineage"$'\t'"$REQUEST_LINEAGE"
    "generation"$'\t'"$TARGET_GENERATION"
    "perks"$'\t'"$RESET_PERKS"
  )
  if [[ -e "$ACTIVE_PERKS_FILE" ]]; then
    [[ -f "$ACTIVE_PERKS_FILE" && ! -L "$ACTIVE_PERKS_FILE" ]] || die "active perk state is unsafe"
    mapfile -t CONTRACT_LINES < "$ACTIVE_PERKS_FILE"
    if [[ "${#CONTRACT_LINES[@]}" -eq 4 \
        && "${CONTRACT_LINES[0]}" == "${desired[0]}" \
        && "${CONTRACT_LINES[1]}" == "${desired[1]}" \
        && "${CONTRACT_LINES[2]}" == "${desired[2]}" \
        && "${CONTRACT_LINES[3]}" == "${desired[3]}" ]]; then
      return
    fi
    [[ "${#CONTRACT_LINES[@]}" -eq 4 && "${CONTRACT_LINES[0]}" == BC_PRESTIGE_PERKS_V2 \
        && "${CONTRACT_LINES[1]}" == "lineage"$'\t'"$REQUEST_LINEAGE" \
        && "${CONTRACT_LINES[2]}" == "generation"$'\t'"$BASE_GENERATION" \
        && "${CONTRACT_LINES[3]}" == perks$'\t'* ]] \
      || die "active perk state changed outside the active transaction"
  fi
  rm -f -- "$ACTIVE_PERKS_FILE.partial"
  atomic_write "$ACTIVE_PERKS_FILE" "${desired[@]}"
}

load_transaction_lineage() {
  load_contract "$TRANSACTION_ROOT/lineage-before-v5.tsv" 'BC_PRESTIGE_LINEAGE_V5' 4
  [[ "$(contract_value 1 lineage)" == "$REQUEST_LINEAGE" ]] || die "transaction lineage evidence has the wrong identity"
  BASE_TOTAL="$(contract_value 2 total_prestiges)"
  BASE_GENERATION="$(contract_value 3 generation)"
  [[ "$BASE_TOTAL" =~ ^[0-9]+$ && "$BASE_GENERATION" =~ ^[0-9]+$ ]] \
    || die "transaction lineage counters are invalid"
  (( BASE_GENERATION == BASE_TOTAL )) || die "transaction lineage evidence violates invariants"
  (( BASE_GENERATION == REQUEST_BASE_GENERATION )) || die "reset generation differs from transaction evidence"
  (( BASE_TOTAL < 9223372036854775807 )) || die "lineage counter cannot be incremented"
  TARGET_TOTAL=$((BASE_TOTAL+1)); TARGET_GENERATION=$((BASE_GENERATION+1))
}

axiom_cli() {
  local command="$1"; shift
  python3 "$AXIOM_TOOL" "$command" "$SCRIPT_DIR" "$ACTIVE_WORLD" "$@"
}

verify_remaining_reset_companion() {
  local live="$1" frozen="$2"
  [[ -f "$frozen" && ! -L "$frozen" ]] || die "transaction lacks a regular frozen reset companion: $frozen"
  if [[ -e "$live" || -L "$live" ]]; then
    [[ -f "$live" && ! -L "$live" ]] && cmp -s -- "$live" "$frozen" || die "transaction reset companion changed: $live"
  else
    [[ "$CURRENT_PHASE" == lineage-committed || "$CURRENT_PHASE" == rolled-back ]] \
      || die "reset companion missing before terminal cleanup: $live"
  fi
}

verify_frozen_axioms() {
  verify_remaining_reset_companion "$AXIOM_RESET_FILE" "$FROZEN_AXIOMS"
  axiom_cli validate "$FROZEN_AXIOMS" || die "frozen World Axiom identity/checksum rejected"
}

verify_successor_axioms() {
  [[ -f "$ACTIVE_WORLD/$AXIOM_SNAPSHOT_REL" && ! -L "$ACTIVE_WORLD/$AXIOM_SNAPSHOT_REL" ]] || return 1
  cmp -s -- "$ACTIVE_WORLD/$AXIOM_SNAPSHOT_REL" "$FROZEN_AXIOMS" || return 1
  axiom_cli health "$@"
}

retain_axiom_evidence() {
  local prefix="$1" root="${2:-$TRANSACTION_ROOT}" source target suffix
  for suffix in health runtime; do
    if [[ "$suffix" == health ]]; then source="$AXIOM_HEALTH_FILE"; else source="$SCRIPT_DIR/kubejs/config/world_axioms_runtime.json"; fi
    [[ -e "$source" || -L "$source" ]] || continue
    [[ -f "$source" && ! -L "$source" ]] || die "unsafe World Axiom attempt evidence: $source"
    target="$root/$prefix-world-axiom-$suffix-v1.json"
    if [[ -e "$target" ]]; then
      [[ -f "$target" && ! -L "$target" ]] || die "unsafe retained World Axiom evidence: $target"
      cmp -s -- "$source" "$target" && continue
      target="$root/$prefix-world-axiom-$suffix-$(date +%s%N).json"
    fi
    cp -- "$source" "$target" || die "could not retain World Axiom evidence: $target"
    sync -- "$target" || die "could not sync World Axiom evidence: $target"
  done
  # Also commit the sibling request and legacy health copies before shutdown.
  sync -f -- "$root" || die "could not sync retained attempt evidence: $root"
}

restore_normal_axioms() {
  axiom_cli normal || die "could not restore current-world World Axiom runtime projection"
}

cleanup_axiom_controls() {
  rm -f -- "$AXIOM_DRAFT_FILE" "$AXIOM_DRAFT_FILE.partial" "$AXIOM_STAGED_FILE" "$AXIOM_STAGED_FILE.partial" \
    "$AXIOM_HEALTH_FILE" "$AXIOM_HEALTH_FILE.partial"
}

require_committed_successor_save() {
  [[ -d "$ACTIVE_WORLD" && ! -L "$ACTIVE_WORLD" && -s "$ACTIVE_WORLD/level.dat" && -f "$ACTIVE_WORLD/level.dat" \
     && ! -L "$ACTIVE_WORLD/level.dat" ]] \
    || die "committed lineage lacks a regular canonical successor level.dat; retaining the staged world and control evidence"
  [[ -f "$ACTIVE_WORLD/$AXIOM_SNAPSHOT_REL" && ! -L "$ACTIVE_WORLD/$AXIOM_SNAPSHOT_REL" ]] \
    && cmp -s -- "$ACTIVE_WORLD/$AXIOM_SNAPSHOT_REL" "$FROZEN_AXIOMS" \
    || die "committed successor World Axiom snapshot is missing or changed; retaining recovery evidence"
}

cleanup_committed_transaction() {
  require_committed_successor_save
  # The promoted process can accept the next reset as soon as this one is
  # released. Give that writer a new generation-bound exit-proof identity.
  arm_source_writer
  rm -f -- "$SUCCESSOR_FILE" "$HEALTH_FILE" "$PERK_HEALTH_FILE" "$SHUTDOWN_FILE" \
    "$STAGED_FILE" "$DRAFT_FILE" "$PERK_STAGED_FILE" "$PERK_DRAFT_FILE"
  cleanup_axiom_controls
  if [[ -d "$ARCHIVE_INPUT/world" ]]; then rm -rf -- "$ARCHIVE_INPUT/world"; fi
  sync -f -- "$ARCHIVE_INPUT"
  sync -f -- "$CONTROL_DIR"
  release_terminal_reset committed
}

release_terminal_reset() {
  local terminal="$1" companion
  test_interrupt "$terminal-cleanup-before-reset-release"
  # The primary request is the startup latch until every companion unlink is durable.
  for companion in "$RESET_FILE.partial" "$PERK_RESET_FILE" "$PERK_RESET_FILE.partial" \
    "$AXIOM_RESET_FILE" "$AXIOM_RESET_FILE.partial"; do
    rm -f -- "$companion"
    sync -f -- "$CONTROL_DIR"
    test_interrupt "$terminal-cleanup-after-$(basename -- "$companion")"
  done
  rm -f -- "$RESET_FILE"
  sync -f -- "$CONTROL_DIR"
  test_interrupt "$terminal-cleanup-after-$(basename -- "$RESET_FILE")"
}

cleanup_rolled_back_transaction() {
  local expected actual
  load_contract "$ROLLBACK_FILE" 'BC_PRESTIGE_ROLLBACK_INTENT_V1' 3
  [[ "$(contract_value 1 transaction)" == "$REQUEST_TRANSACTION" ]] || die "rollback intent transaction mismatch during cleanup"
  expected="$(contract_value 2 source_dev_inode)"
  actual="$(source_world_identity "$ACTIVE_WORLD")" || die "could not validate restored rollback source for cleanup"
  [[ "$expected" == "$actual" ]] || die "canonical world no longer matches the restored rollback source"
  restore_normal_axioms
  rm -f -- "$SUCCESSOR_FILE" "$HEALTH_FILE" "$PERK_HEALTH_FILE" "$SHUTDOWN_FILE" \
    "$STAGED_FILE" "$DRAFT_FILE" "$PERK_STAGED_FILE" "$PERK_DRAFT_FILE"
  cleanup_axiom_controls
  sync -f -- "$CONTROL_DIR"
  release_terminal_reset rolled-back
}

validate_world_binding() {
  local binding="$1/data/lineage/reset-binding-v5.tsv"
  load_contract "$binding" 'BC_PRESTIGE_WORLD_BINDING_V5' 9
  [[ "$(contract_value 1 lineage)" == "$REQUEST_LINEAGE" \
      && "$(contract_value 2 base_generation)" == "$BASE_GENERATION" \
      && "$(contract_value 3 transaction)" == "$REQUEST_TRANSACTION" \
      && "$(contract_value 4 world)" == "$REQUEST_WORLD" \
      && "$(contract_value 5 old_seed)" == "$REQUEST_OLD_SEED" \
      && "$(contract_value 6 biome_1)" == "$REQUEST_BIOME_1" \
      && "$(contract_value 7 biome_2)" == "$REQUEST_BIOME_2" \
      && "$(contract_value 8 biome_3)" == "$REQUEST_BIOME_3" ]] \
    || die "source world binding does not match the committed reset: $1"
}

source_world_identity() {
  local world="$1" identity
  [[ -d "$world" && ! -L "$world" && -f "$world/level.dat" && ! -L "$world/level.dat" ]] \
    || die "rollback cannot find the regular bound source save at $world"
  validate_world_binding "$world"
  identity="$(stat -c '%d:%i' -- "$world")" || die "could not identify rollback source: $world"
  [[ "$identity" =~ ^[0-9]+:[1-9][0-9]*$ ]] || die "invalid rollback source identity: $world"
  printf '%s' "$identity"
}

resume_rollback() {
  local source="$ARCHIVE_INPUT/world" identity observed properties="$SCRIPT_DIR/server.properties"
  local partial="$CONTROL_DIR/server.properties.partial"
  load_contract "$ROLLBACK_FILE" 'BC_PRESTIGE_ROLLBACK_INTENT_V1' 3
  [[ "$(contract_value 1 transaction)" == "$REQUEST_TRANSACTION" ]] || die "rollback intent transaction mismatch"
  identity="$(contract_value 2 source_dev_inode)" || die "rollback intent is missing source identity"
  [[ "$identity" =~ ^[0-9]+:[1-9][0-9]*$ ]] || die "rollback intent source identity is malformed"
  [[ -f "$TRANSACTION_ROOT/server.properties.before" && ! -L "$TRANSACTION_ROOT/server.properties.before" ]] \
    || die "rollback cannot find the original server properties"
  if [[ -e "$source" || -L "$source" ]]; then
    [[ ! -e "$ACTIVE_WORLD" && ! -L "$ACTIVE_WORLD" ]] \
      || die "rollback refused: canonical world path is occupied: $ACTIVE_WORLD"
    observed="$(source_world_identity "$source")" || die "could not validate staged rollback source"
    [[ "$observed" == "$identity" ]] || die "staged rollback source no longer matches the journal"
    if [[ "$CURRENT_PHASE" != rollback-pending ]]; then write_phase rollback-pending; fi
    mv -T --no-clobber -- "$source" "$ACTIVE_WORLD"
    [[ ! -e "$source" && ! -L "$source" ]] || die "canonical path became occupied during rollback; preserving both worlds"
    sync -f -- "$SCRIPT_DIR"
    test_interrupt rollback-world-restored
  else
    [[ "$CURRENT_PHASE" == rollback-pending ]] || die "rollback source is absent before a restore was authorized"
  fi
  observed="$(source_world_identity "$ACTIVE_WORLD")" || die "could not validate restored rollback source"
  [[ "$observed" == "$identity" ]] || die "canonical world does not match the restored rollback source"
  rm -f -- "$partial"
  cp -- "$TRANSACTION_ROOT/server.properties.before" "$partial"
  sync -f -- "$partial"
  mv -T -- "$partial" "$properties"
  sync -f -- "$SCRIPT_DIR"
  write_phase rolled-back
  cleanup_rolled_back_transaction
  event WARN "transaction=$REQUEST_TRANSACTION restored the original source world"
  restart_supervisor "$@"
}

begin_rollback() {
  local identity
  [[ "$CURRENT_PHASE" == world-staged || "$CURRENT_PHASE" == "attempt-$MAX_ATTEMPTS-prepared" \
     || "$CURRENT_PHASE" == "attempt-$MAX_ATTEMPTS-running" ]] || die "rollback is not authorized in $CURRENT_PHASE"
  [[ ! -e "$ACTIVE_WORLD" && ! -L "$ACTIVE_WORLD" ]] \
    || die "transaction=$REQUEST_TRANSACTION rollback refused: canonical world path is occupied: $ACTIVE_WORLD"
  identity="$(source_world_identity "$ARCHIVE_INPUT/world")" || die "could not validate staged rollback source"
  atomic_write "$ROLLBACK_FILE" 'BC_PRESTIGE_ROLLBACK_INTENT_V1' "transaction"$'\t'"$REQUEST_TRANSACTION" \
    "source_dev_inode"$'\t'"$identity" || die "could not durably record rollback intent"
  resume_rollback "$@"
}

rollback_archive_failure() {
  [[ "$CURRENT_PHASE" == world-staged ]] \
    || die "transaction=$REQUEST_TRANSACTION archive verification failed in $CURRENT_PHASE; preserving both worlds for recovery"
  begin_rollback "$@"
}

require_uninhabited_candidate() {
  local world="$1" directory evidence
  [[ -e "$world" || -L "$world" ]] || return 0
  [[ -d "$world" && ! -L "$world" && -f "$world/$AXIOM_SNAPSHOT_REL" && ! -L "$world/$AXIOM_SNAPSHOT_REL" ]] \
    && cmp -s -- "$world/$AXIOM_SNAPSHOT_REL" "$FROZEN_AXIOMS" \
    || die "canonical path is not bound to the current successor transaction; preserving it"
  evidence="$world/data/lineage/successor-candidate-inhabited-v1.tsv"
  [[ ! -e "$evidence" && ! -L "$evidence" ]] \
    || die "successor candidate has a login marker ($evidence); refusing seed rotation or rollback"
  for directory in playerdata stats advancements; do
    [[ -e "$world/$directory" || -L "$world/$directory" ]] || continue
    [[ -d "$world/$directory" && ! -L "$world/$directory" ]] \
      || die "successor candidate has unexpected player state path: $world/$directory"
    evidence="$(find "$world/$directory" -mindepth 1 -maxdepth 1 -print -quit)" \
      || die "could not inspect successor player state: $world/$directory"
    [[ -z "$evidence" ]] || die "successor candidate has player evidence ($evidence); refusing seed rotation or rollback"
  done
}

run_successor_attempt() {
  local attempt="$1" seed="$2"; shift 2
  rm -f -- "$HEALTH_FILE" "$HEALTH_FILE.partial" "$PERK_HEALTH_FILE" "$PERK_HEALTH_FILE.partial" \
    "$SHUTDOWN_FILE" "$SHUTDOWN_FILE.partial" "$AXIOM_HEALTH_FILE" "$AXIOM_HEALTH_FILE.partial" \
    || die "could not clear previous successor health evidence"
  write_successor_request "$attempt" "$seed"
  set_server_seed "$seed"
  verify_frozen_axioms
  axiom_cli prepare "$FROZEN_AXIOMS" || die "World Axiom pre-world preparation rejected"
  write_phase "attempt-$attempt-prepared"
  event INFO "transaction=$REQUEST_TRANSACTION launching successor attempt=$attempt/$MAX_ATTEMPTS seed=$seed biomes=$REQUEST_BIOME_1,$REQUEST_BIOME_2,$REQUEST_BIOME_3"
  local fifo="$CONTROL_DIR/successor-console-$REQUEST_TRANSACTION-$attempt.fifo"
  rm -f -- "$fifo" && mkfifo -m 600 -- "$fifo" && exec 8<>"$fifo" && rm -f -- "$fifo" \
    || die "cannot prepare successor console"
  [[ ! -e "$ACTIVE_PROCESS_FILE" && ! -L "$ACTIVE_PROCESS_FILE" && ! -e "$LAUNCH_INTENT_FILE" \
     && ! -L "$LAUNCH_INTENT_FILE" ]] || die "previous successor launch has not been reconciled"
  atomic_write "$LAUNCH_INTENT_FILE" 'BC_PRESTIGE_SUCCESSOR_LAUNCH_INTENT_V1' \
    "lineage"$'\t'"$REQUEST_LINEAGE" "transaction"$'\t'"$REQUEST_TRANSACTION" "attempt"$'\t'"$attempt" \
    || die "could not record successor launch intent"
  (
    child_pid="$BASHPID"
    child_start="$(process_start_ticks "$child_pid")" || die "cannot determine successor launch identity"
    [[ "$child_start" =~ ^[1-9][0-9]*$ ]] || die "invalid successor launch identity"
    # Inherit the supervisor lock until the process contract is durable, even
    # if the parent supervisor dies while the child is publishing it.
    atomic_write "$ACTIVE_PROCESS_FILE" 'BC_PRESTIGE_ACTIVE_SUCCESSOR_V2' \
      "pid"$'\t'"$child_pid" "start_ticks"$'\t'"$child_start" \
      "lineage"$'\t'"$REQUEST_LINEAGE" "transaction"$'\t'"$REQUEST_TRANSACTION" "attempt"$'\t'"$attempt" \
      || die "cannot publish successor process contract; Forge was not started"
    exec "$SCRIPT_DIR/run-forge.sh" "$@" 9>&-
  ) <&8 & SUCCESSOR_PID=$!
  local handshake_deadline=$((SECONDS+10)) delay=0.1
  while [[ ! -e "$ACTIVE_PROCESS_FILE" && ! -L "$ACTIVE_PROCESS_FILE" ]] \
    && kill -0 "$SUCCESSOR_PID" 2>/dev/null && (( SECONDS < handshake_deadline )); do sleep "$delay"; delay=1; done
  if [[ ! -e "$ACTIVE_PROCESS_FILE" && ! -L "$ACTIVE_PROCESS_FILE" ]]; then
    # Only the parent can reconcile a failed publication without the contract:
    # it can wait for its own child rather than infer that a writer is gone.
    if kill -0 "$SUCCESSOR_PID" 2>/dev/null; then
      die "successor launch handshake timed out; preserving writer intent and world"
    fi
    wait "$SUCCESSOR_PID" 2>/dev/null || true
    clear_active_process
    die "successor process contract was not published; transaction retained for recovery"
  fi
  process_contract_is_live "$ACTIVE_PROCESS_FILE" || { wait "$SUCCESSOR_PID" 2>/dev/null || true; return 1; }
  [[ "$PROCESS_PID" == "$SUCCESSOR_PID" && "$PROCESS_LINEAGE" == "$REQUEST_LINEAGE" \
     && "$PROCESS_TRANSACTION" == "$REQUEST_TRANSACTION" && "$PROCESS_ATTEMPT" == "$attempt" ]] \
    || die "successor launch handshake identity mismatch"
  write_phase "attempt-$attempt-running"
  # The relay may outlive an intentionally interrupted supervisor. Never let it inherit the
  # advisory-lock descriptor or a recovery supervisor cannot acquire the lock and reconcile it.
  cat <&0 >&8 9>&- & CONSOLE_RELAY_PID=$!
  local deadline=$((SECONDS+HEALTH_TIMEOUT_SECONDS)) stable binding
  local runtime="$SCRIPT_DIR/kubejs/config/world_axioms_runtime.json"
  while process_contract_is_live "$ACTIVE_PROCESS_FILE" && (( SECONDS < deadline )); do
    if health_is_valid "$attempt" "$seed"; then
      SUCCESSOR_HEALTH_BINDING="$(health_binding "$SUCCESSOR_FILE" "$HEALTH_FILE" "$PERK_HEALTH_FILE" "$AXIOM_HEALTH_FILE" "$runtime")" || return 1
      stable=$((SECONDS+HEALTH_STABILITY_SECONDS))
      while :; do
        process_contract_is_live "$ACTIVE_PROCESS_FILE" && health_is_valid "$attempt" "$seed" || return 1
        binding="$(health_binding "$SUCCESSOR_FILE" "$HEALTH_FILE" "$PERK_HEALTH_FILE" "$AXIOM_HEALTH_FILE" "$runtime")" || return 1
        [[ "$binding" == "$SUCCESSOR_HEALTH_BINDING" ]] || return 1
        (( SECONDS < stable )) || return 0
        sleep 1
      done
    fi
    sleep 1
  done
  return 1
}

finalize_success() {
  local attempt="$1" seed="$2" binding
  local request="$TRANSACTION_ROOT/successor-request-v5.tsv" health="$TRANSACTION_ROOT/health-result-v5.tsv"
  local perks="$TRANSACTION_ROOT/perk-health-v3.tsv" axiom="$TRANSACTION_ROOT/world-axiom-health-v1.json"
  local runtime="$TRANSACTION_ROOT/successful-world-axiom-runtime-v1.json"
  local live_runtime="$SCRIPT_DIR/kubejs/config/world_axioms_runtime.json"
  verify_frozen_axioms
  require_committed_successor_save
  retain_success_evidence "$SUCCESSOR_FILE" "$request"
  retain_success_evidence "$HEALTH_FILE" "$health"
  retain_success_evidence "$PERK_HEALTH_FILE" "$perks"
  retain_success_evidence "$AXIOM_HEALTH_FILE" "$axiom"
  retain_success_evidence "$AXIOM_HEALTH_FILE" "$TRANSACTION_ROOT/successful-world-axiom-health-v1.json"
  retain_success_evidence "$live_runtime" "$runtime"
  binding="$(health_binding "$request" "$health" "$perks" "$axiom" "$runtime")" || die "cannot bind retained health evidence"
  [[ "$binding" == "$SUCCESSOR_HEALTH_BINDING" ]] || die "retained health differs from the qualified successor evidence"
  health_is_valid "$attempt" "$seed" "$health" "$perks" "$axiom" "$request" \
    && cmp -s -- "$runtime" "$live_runtime" || die "retained successor health or active projection no longer validates"
  sync -f -- "$TRANSACTION_ROOT"
  write_phase health-verified
  verify_archive_against_world "$FINAL_ARCHIVE" "$ARCHIVE_INPUT/lineage-world-succession-and-inheritance-archive-manifest-v1.tsv"
  chmod 0444 -- "$FINAL_ARCHIVE"
  sync -f -- "$FINAL_ARCHIVE"
  ensure_archive_checksum "$FINAL_ARCHIVE"
  axiom_cli promote || die "World Axiom active snapshot promotion rejected"
  sync -f -- "$STATE_DIR/world-axioms-v1.json"
  commit_lineage
  if [[ "${PRESTIGE_TEST_INTERRUPT_AT:-}" == lineage-written ]]; then
    event WARN "transaction=$REQUEST_TRANSACTION test interruption at lineage-written"
    exit 86
  fi
  commit_active_perks
  write_phase lineage-committed
  cleanup_committed_transaction
  event INFO "transaction=$REQUEST_TRANSACTION committed; successor world is active"
}

arm_source_writer() {
  local nonce
  ensure_lineage
  nonce="$(od -An -N16 -tx1 /dev/urandom | tr -d '[:space:]')" || die "could not identify the source Forge run"
  [[ "$nonce" =~ ^[a-f0-9]{32}$ ]] || die "invalid source Forge run identity"
  rm -f -- "$SOURCE_RUN_FILE.partial" "$SOURCE_EXIT_FILE" "$SOURCE_EXIT_FILE.partial" \
    || die "could not invalidate prior source exit evidence"
  atomic_write "$SOURCE_RUN_FILE" 'BC_PRESTIGE_SOURCE_FORGE_RUN_V1' "nonce"$'\t'"$nonce" \
    "lineage"$'\t'"$LINEAGE_ID" "generation"$'\t'"$GENERATION" "world"$'\t'"$ACTIVE_WORLD_NAME" \
    || die "could not durably arm source Forge exit verification"
  SOURCE_RUN_NONCE="$nonce"
}

reset_record_digest() {
  local path="$1" digest
  [[ -f "$path" && ! -L "$path" ]] || die "source exit proof requires a regular reset request: $path"
  digest="$(sha256sum -- "$path" | cut -d' ' -f1)" || die "could not digest the reset request: $path"
  [[ "$digest" =~ ^[a-f0-9]{64}$ ]] || die "invalid reset request digest: $path"
  printf '%s' "$digest"
}

verify_clean_source_exit() {
  local run="$1" exit_proof="$2" reset="$3" nonce digest
  [[ -f "$run" && ! -L "$run" && -f "$exit_proof" && ! -L "$exit_proof" ]] \
    || die "pending reset has no durable clean source Forge exit; preserving the source world"
  load_contract "$run" 'BC_PRESTIGE_SOURCE_FORGE_RUN_V1' 5
  nonce="$(contract_value 1 nonce)" || die "invalid source Forge run record"
  [[ "$nonce" =~ ^[a-f0-9]{32}$ && "$(contract_value 2 lineage)" == "$REQUEST_LINEAGE" \
     && "$(contract_value 3 generation)" == "$REQUEST_BASE_GENERATION" \
     && "$(contract_value 4 world)" == "$REQUEST_WORLD" ]] || die "source Forge run does not match pending reset"
  digest="$(reset_record_digest "$reset")" || die "could not verify the reset bound to the source exit"
  load_contract "$exit_proof" 'BC_PRESTIGE_CLEAN_SOURCE_EXIT_V1' 3
  [[ "$(contract_value 1 nonce)" == "$nonce" && "$(contract_value 2 reset_sha256)" == "$digest" ]] \
    || die "clean source Forge exit does not match the run and exact reset request"
}

# Only the supervisor that waited for its source process can attest a zero
# exit. A new supervisor must not infer it from a request left on disk.
require_clean_reset_exit() {
  [[ -e "$RESET_FILE" || -L "$RESET_FILE" ]] || return 0
  if [[ "$1" != 0 ]]; then
    printf '%s\n' "$1" > "$CONTROL_DIR/failed-reset-exit"
    sync -f -- "$CONTROL_DIR/failed-reset-exit"
    die "Forge exited $1 with a pending reset; verify the source world before clearing failed-reset-exit"
  fi
  local digest
  [[ "${SOURCE_RUN_NONCE:-}" =~ ^[a-f0-9]{32}$ ]] || die "source Forge exit was not armed"
  digest="$(reset_record_digest "$RESET_FILE")" || die "could not bind clean source Forge exit to its reset"
  atomic_write "$SOURCE_EXIT_FILE" 'BC_PRESTIGE_CLEAN_SOURCE_EXIT_V1' "nonce"$'\t'"$SOURCE_RUN_NONCE" \
    "reset_sha256"$'\t'"$digest" || die "could not durably attest clean source Forge exit"
}

load_allowed_biomes
ensure_lineage
[[ ! -e "$CONTROL_DIR/failed-reset-exit" ]] || die "unclean Forge reset exit; verify the source world before clearing failed-reset-exit"
reconcile_active_process
if [[ ! -e "$RESET_FILE" && ! -L "$RESET_FILE" ]]; then
  ACTIVE_WORLD_NAME="$(server_property level-name)"; validate_world_name "$ACTIVE_WORLD_NAME"
  ACTIVE_WORLD="$SCRIPT_DIR/$ACTIVE_WORLD_NAME"
  INITIAL_SPAWN_ACTIVE="$STATE_DIR/initial-spawn/active-v2.tsv"
  [[ ! -e "$INITIAL_SPAWN_ACTIVE" && ! -L "$INITIAL_SPAWN_ACTIVE" ]] \
    || die "interrupted initial-spawn stage; inspect protected attempts and server.properties backup before manual recovery: $INITIAL_SPAWN_ACTIVE"
  if [[ ! -e "$ACTIVE_WORLD" && ! -L "$ACTIVE_WORLD" ]]; then
    (( GENERATION == 0 )) || die "established-world save is missing; refusing new generation"
    event INFO "generation-zero world missing; letting Forge create it with normal spawn selection"
  elif [[ ! -d "$ACTIVE_WORLD" || -L "$ACTIVE_WORLD" || ! -s "$ACTIVE_WORLD/level.dat" \
      || ! -f "$ACTIVE_WORLD/level.dat" || -L "$ACTIVE_WORLD/level.dat" ]]; then
    die "world name is occupied by a non-world path; refusing generation"
  fi
  restore_normal_axioms
  arm_source_writer
  event INFO "launching current world under lifecycle supervision"
  set +e; "$SCRIPT_DIR/run-forge.sh" "$@"; INITIAL_EXIT=$?; set -e
  event INFO "current world Forge process exited code=$INITIAL_EXIT reset_pending=$([[ -e "$RESET_FILE" ]] && printf yes || printf no)"
  require_clean_reset_exit "$INITIAL_EXIT"
  [[ -e "$RESET_FILE" ]] || exit "$INITIAL_EXIT"
fi
parse_reset
ACTIVE_WORLD_NAME="$(server_property level-name)"; validate_world_name "$ACTIVE_WORLD_NAME"
[[ "$ACTIVE_WORLD_NAME" == "$REQUEST_WORLD" ]] || die "reset world does not match level-name"
ACTIVE_WORLD="$SCRIPT_DIR/$ACTIVE_WORLD_NAME"
TRANSACTION_ROOT="$TRANSACTION_DIR/$REQUEST_TRANSACTION"
ARCHIVE_INPUT="$TRANSACTION_ROOT/archive-input"
PHASE_FILE="$TRANSACTION_ROOT/phase-v2.tsv"
ROLLBACK_FILE="$TRANSACTION_ROOT/rollback-intent-v1.tsv"
FROZEN_AXIOMS="$TRANSACTION_ROOT/world-axiom-reset-v1.json"
if [[ ! -e "$TRANSACTION_ROOT" && ! -L "$TRANSACTION_ROOT" ]]; then
  parse_reset_perks
  [[ -f "$AXIOM_RESET_FILE" && ! -L "$AXIOM_RESET_FILE" ]] || die "new transaction requires committed World Axiom laws"
  axiom_cli validate "$AXIOM_RESET_FILE" || die "committed World Axiom laws rejected before world staging"
  verify_clean_source_exit "$SOURCE_RUN_FILE" "$SOURCE_EXIT_FILE" "$RESET_FILE"
  # A failed initialization leaves only an unpublished sibling, never a journal which
  # a retry could mistake for permission to stage the source save.
  INIT_ROOT="$(mktemp -d -- "$TRANSACTION_DIR/.init-${REQUEST_TRANSACTION}.XXXXXXXX")"
  mkdir -- "$INIT_ROOT/archive-input"
  cp -- "$SCRIPT_DIR/server.properties" "$INIT_ROOT/server.properties.before"
  cp -- "$RESET_FILE" "$INIT_ROOT/reset-request-v5.tsv"
  cp -- "$SOURCE_RUN_FILE" "$SOURCE_EXIT_FILE" "$INIT_ROOT/"
  verify_clean_source_exit "$INIT_ROOT/$(basename -- "$SOURCE_RUN_FILE")" \
    "$INIT_ROOT/$(basename -- "$SOURCE_EXIT_FILE")" "$RESET_FILE"
  cp -- "$PERK_RESET_FILE" "$INIT_ROOT/reset-perks-v2.tsv"
  cp -- "$AXIOM_RESET_FILE" "$INIT_ROOT/$(basename -- "$FROZEN_AXIOMS")"
  cmp -s -- "$AXIOM_RESET_FILE" "$INIT_ROOT/$(basename -- "$FROZEN_AXIOMS")" || die "World Axiom freeze copy differs"
  for axiom_contract in "$AXIOM_DRAFT_FILE" "$AXIOM_STAGED_FILE"; do
    [[ -e "$axiom_contract" || -L "$axiom_contract" ]] || continue
    [[ -f "$axiom_contract" && ! -L "$axiom_contract" ]] || die "unsafe World Axiom control evidence"
    cp -- "$axiom_contract" "$INIT_ROOT/$(basename -- "$axiom_contract")"
  done
  if [[ -e "$STATE_DIR/world-axioms-v1.json" || -L "$STATE_DIR/world-axioms-v1.json" ]]; then
    [[ -f "$STATE_DIR/world-axioms-v1.json" && ! -L "$STATE_DIR/world-axioms-v1.json" ]] || die "unsafe active World Axiom evidence"
    cp -- "$STATE_DIR/world-axioms-v1.json" "$INIT_ROOT/world-axioms-before-v1.json"
  fi
  retain_axiom_evidence before-reset "$INIT_ROOT"
  cp -- "$LINEAGE_FILE" "$INIT_ROOT/lineage-before-v5.tsv"
  write_phase request-recorded "$INIT_ROOT/$(basename -- "$PHASE_FILE")"
  sync -f -- "$INIT_ROOT" || die "could not sync initial transaction"
  mv -T --no-clobber -- "$INIT_ROOT" "$TRANSACTION_ROOT" || die "could not publish initial transaction"
  [[ ! -e "$INIT_ROOT" && ! -L "$INIT_ROOT" ]] || die "initial transaction destination already exists"
  sync -f -- "$TRANSACTION_DIR" || die "could not sync transaction publication"
  enter_phase request-recorded
else
  [[ -d "$TRANSACTION_ROOT" && ! -L "$TRANSACTION_ROOT" && -d "$ARCHIVE_INPUT" && ! -L "$ARCHIVE_INPUT" ]] \
    || die "existing transaction paths are unsafe"
  [[ -f "$TRANSACTION_ROOT/reset-request-v5.tsv" ]] || die "existing transaction lacks reset evidence"
  [[ -f "$TRANSACTION_ROOT/lineage-before-v5.tsv" ]] || die "existing transaction lacks lineage evidence"
  cmp -s -- "$RESET_FILE" "$TRANSACTION_ROOT/reset-request-v5.tsv" || die "existing transaction reset identity changed"
  read_phase
  verify_remaining_reset_companion "$PERK_RESET_FILE" "$TRANSACTION_ROOT/reset-perks-v2.tsv"
  parse_reset_perks "$TRANSACTION_ROOT/reset-perks-v2.tsv"
  verify_frozen_axioms
fi
load_transaction_lineage
FINAL_ARCHIVE="$ARCHIVE_DIR/${LINEAGE_ID}-p$(printf '%06d' "$TARGET_TOTAL")-${REQUEST_TRANSACTION}.zip"
if (( TOTAL_PRESTIGES == TARGET_TOTAL && GENERATION == TARGET_GENERATION )); then
  [[ "$CURRENT_PHASE" == health-verified || "$CURRENT_PHASE" == lineage-committed ]] \
    || die "durable lineage advanced before health verification"
elif (( TOTAL_PRESTIGES != BASE_TOTAL || GENERATION != BASE_GENERATION )); then
  die "reset request generation is stale"
fi

if [[ "$CURRENT_PHASE" == lineage-committed ]]; then
  ensure_lineage
  (( TOTAL_PRESTIGES == TARGET_TOTAL && GENERATION == TARGET_GENERATION )) || die "committed transaction lineage counters are inconsistent"
  require_committed_successor_save
  stop_failed_server
  clear_active_process
  verify_archive_against_world "$FINAL_ARCHIVE" "$ARCHIVE_INPUT/lineage-world-succession-and-inheritance-archive-manifest-v1.tsv"
  chmod 0444 -- "$FINAL_ARCHIVE"
  sync -f -- "$FINAL_ARCHIVE"
  ensure_archive_checksum "$FINAL_ARCHIVE"
  commit_active_perks
  cmp -s -- "$ACTIVE_WORLD/$AXIOM_SNAPSHOT_REL" "$FROZEN_AXIOMS" || die "committed world law snapshot changed"
  cmp -s -- "$STATE_DIR/world-axioms-v1.json" "$FROZEN_AXIOMS" || die "committed active world law promotion changed"
  restore_normal_axioms
  cleanup_committed_transaction
  restart_supervisor "$@"
fi

if [[ "$CURRENT_PHASE" != rolled-back ]]; then
  if [[ -e "$ROLLBACK_FILE" || -L "$ROLLBACK_FILE" || "$CURRENT_PHASE" == rollback-pending ]]; then
    if process_contract_is_live "$ACTIVE_PROCESS_FILE"; then die "cannot resume rollback with a live successor writer"; fi
    resume_rollback "$@"
  fi
  [[ ! -e "$ROLLBACK_FILE.partial" && ! -L "$ROLLBACK_FILE.partial" ]] \
    || die "partial rollback intent exists; retaining both world paths for recovery"
fi

if [[ "$CURRENT_PHASE" == rolled-back ]]; then
  ensure_lineage
  (( TOTAL_PRESTIGES == BASE_TOTAL && GENERATION == BASE_GENERATION )) || die "rolled-back transaction changed lineage counters"
  [[ -d "$ACTIVE_WORLD" && ! -L "$ACTIVE_WORLD" ]] || die "rolled-back transaction lacks the restored canonical world"
  clear_active_process
  cleanup_rolled_back_transaction
  restart_supervisor "$@"
fi

if [[ "$CURRENT_PHASE" == health-verified ]]; then
  cmp -s -- "$SUCCESSOR_FILE" "$TRANSACTION_ROOT/successor-request-v5.tsv" || die "persisted successor evidence changed"
  cmp -s -- "$HEALTH_FILE" "$TRANSACTION_ROOT/health-result-v5.tsv" || die "persisted health evidence changed"
  cmp -s -- "$PERK_HEALTH_FILE" "$TRANSACTION_ROOT/perk-health-v3.tsv" || die "persisted perk health evidence changed"
  cmp -s -- "$AXIOM_HEALTH_FILE" "$TRANSACTION_ROOT/world-axiom-health-v1.json" || die "persisted World Axiom health evidence changed"
  verify_successor_axioms || die "persisted World Axiom projection/health no longer validates"
  load_contract "$SUCCESSOR_FILE" 'BC_PRESTIGE_SUCCESSOR_V5' 10
  RECOVER_SEED="$(contract_value 5 successor_seed)"; RECOVER_ATTEMPT="$(contract_value 9 attempt)"
  health_is_valid "$RECOVER_ATTEMPT" "$RECOVER_SEED" || die "persisted health-verified phase no longer validates"
  SUCCESSOR_HEALTH_BINDING="$(health_binding "$TRANSACTION_ROOT/successor-request-v5.tsv" "$TRANSACTION_ROOT/health-result-v5.tsv" \
    "$TRANSACTION_ROOT/perk-health-v3.tsv" "$TRANSACTION_ROOT/world-axiom-health-v1.json" \
    "$TRANSACTION_ROOT/successful-world-axiom-runtime-v1.json")" || die "persisted health evidence is unsafe"
  finalize_success "$RECOVER_ATTEMPT" "$RECOVER_SEED"
  stop_failed_server
  clear_active_process
  restart_supervisor "$@"
fi

preflight_reset_capacity() {
  local world="$1" world_bytes reserve required available_kib available
  [[ -d "$world" && ! -L "$world" ]] || die "active world is not a regular directory"
  [[ "$(stat -c '%d' -- "$world")" == "$(stat -c '%d' -- "$ARCHIVE_INPUT")" ]] \
    || die "active world and World Lifecycle Manager transaction state must share a filesystem"
  world_bytes="$(du -sb -- "$world" | awk '{print $1}')"
  reserve=$((world_bytes / 100))
  (( reserve >= MIN_FREE_RESERVE_BYTES )) || reserve="$MIN_FREE_RESERVE_BYTES"
  required=$((world_bytes + reserve))
  available_kib="$(df -Pk -- "$ARCHIVE_DIR" | awk 'NR==2 {print $4}')"
  [[ "$available_kib" =~ ^[0-9]+$ ]] || die "could not determine archive filesystem free space"
  available=$((available_kib * 1024))
  (( available >= required )) || die "insufficient free space for verified archive: need $required bytes, have $available"
}

if [[ "$CURRENT_PHASE" == request-recorded ]]; then
  verify_clean_source_exit "$TRANSACTION_ROOT/$(basename -- "$SOURCE_RUN_FILE")" \
    "$TRANSACTION_ROOT/$(basename -- "$SOURCE_EXIT_FILE")" "$RESET_FILE"
  if [[ ! -e "$ARCHIVE_INPUT/world" && ! -L "$ARCHIVE_INPUT/world" ]]; then
    preflight_reset_capacity "$ACTIVE_WORLD"
    validate_world_binding "$ACTIVE_WORLD"
    mv -T --no-clobber -- "$ACTIVE_WORLD" "$ARCHIVE_INPUT/world"
    sync -f -- "$SCRIPT_DIR"
  fi
  [[ ! -e "$ACTIVE_WORLD" && ! -L "$ACTIVE_WORLD" ]] \
    || die "canonical path is occupied after staging; refusing to move either world"
  [[ -d "$ARCHIVE_INPUT/world" && ! -L "$ARCHIVE_INPUT/world" ]] || die "staged source is not a regular directory"
  validate_world_binding "$ARCHIVE_INPUT/world"
  write_phase world-staged
fi
[[ -d "$ARCHIVE_INPUT/world" && ! -L "$ARCHIVE_INPUT/world" ]] \
  || die "staged source is missing after $CURRENT_PHASE; refusing to move the canonical world"
validate_world_binding "$ARCHIVE_INPUT/world"

if [[ ! -f "$FINAL_ARCHIVE" ]]; then
  [[ "$CURRENT_PHASE" == world-staged ]] || die "published archive is missing after archive verification"
  if ! (create_verified_archive "$ARCHIVE_INPUT" "$FINAL_ARCHIVE"); then
    rollback_archive_failure "$@"
  fi
  write_phase archive-verified
else
  if ! (
    [[ -f "$ARCHIVE_INPUT/lineage-world-succession-and-inheritance-archive-manifest-v1.tsv" ]] || generate_archive_manifest "$ARCHIVE_INPUT/world" "$ARCHIVE_INPUT/lineage-world-succession-and-inheritance-archive-manifest-v1.tsv"
    verify_archive_against_world "$FINAL_ARCHIVE" "$ARCHIVE_INPUT/lineage-world-succession-and-inheritance-archive-manifest-v1.tsv"
    chmod 0444 -- "$FINAL_ARCHIVE" && sync -f -- "$FINAL_ARCHIVE" && ensure_archive_checksum "$FINAL_ARCHIVE" \
      || die "could not retain verified archive and checksum: $FINAL_ARCHIVE"
  ); then
    rollback_archive_failure "$@"
  fi
  if [[ "$CURRENT_PHASE" == world-staged ]]; then write_phase archive-verified; fi
fi

START_ATTEMPT=1
if [[ "$CURRENT_PHASE" =~ ^attempt-([1-8])-(prepared|running)$ ]]; then
  interrupted_attempt="${BASH_REMATCH[1]}"; interrupted_state="${BASH_REMATCH[2]}"
  retain_axiom_evidence "interrupted-attempt-$interrupted_attempt"
  stop_failed_server
  retain_axiom_evidence "interrupted-attempt-$interrupted_attempt"
  if [[ "$interrupted_state" == running ]]; then START_ATTEMPT=$((interrupted_attempt+1)); else START_ATTEMPT="$interrupted_attempt"; fi
fi
if [[ -e "$ACTIVE_WORLD" || -L "$ACTIVE_WORLD" ]]; then
  [[ "$CURRENT_PHASE" =~ ^attempt-[1-8]-(prepared|running)$ ]] \
    || die "canonical path is occupied before any successor attempt; preserving it"
  require_uninhabited_candidate "$ACTIVE_WORLD"
  quarantine="$TRANSACTION_ROOT/interrupted-successor-$(date +%s%N)"; mv -T -- "$ACTIVE_WORLD" "$quarantine"
fi

for ((attempt=START_ATTEMPT; attempt<=MAX_ATTEMPTS; attempt++)); do
  if [[ -d "$ACTIVE_WORLD" ]]; then
    require_uninhabited_candidate "$ACTIVE_WORLD"
    mv -T -- "$ACTIVE_WORLD" "$TRANSACTION_ROOT/failed-attempt-$((attempt-1))"
  fi
  ATTEMPT_SEED="$(random_seed)"
  if run_successor_attempt "$attempt" "$ATTEMPT_SEED" "$@"; then
    finalize_success "$attempt" "$ATTEMPT_SEED"
    set +e; wait "$SUCCESSOR_PID"; EXIT_CODE=$?; set -e
    require_clean_reset_exit "$EXIT_CODE"
    stop_console_relay; clear_active_process
    if [[ -e "$RESET_FILE" ]]; then restart_supervisor "$@"; fi
    exit "$EXIT_CODE"
  fi
  event INFO "transaction=$REQUEST_TRANSACTION successor attempt=$attempt did not pass health verification; retrying"
  if [[ -f "$HEALTH_FILE" ]]; then cp -- "$HEALTH_FILE" "$TRANSACTION_ROOT/failed-attempt-$attempt-health-v5.tsv"; fi
  if [[ -f "$PERK_HEALTH_FILE" ]]; then cp -- "$PERK_HEALTH_FILE" "$TRANSACTION_ROOT/failed-attempt-$attempt-perk-health-v3.tsv"; fi
  cp -- "$SUCCESSOR_FILE" "$TRANSACTION_ROOT/failed-attempt-$attempt-request-v5.tsv"
  retain_axiom_evidence "failed-attempt-$attempt"
  stop_failed_server; stop_console_relay; clear_active_process
  retain_axiom_evidence "failed-attempt-$attempt"
  require_uninhabited_candidate "$ACTIVE_WORLD"
done

if [[ -d "$ACTIVE_WORLD" ]]; then
  require_uninhabited_candidate "$ACTIVE_WORLD"
  mv -T -- "$ACTIVE_WORLD" "$TRANSACTION_ROOT/failed-attempt-$MAX_ATTEMPTS"
fi
event WARN "transaction=$REQUEST_TRANSACTION all $MAX_ATTEMPTS successor attempts failed; restoring the staged source"
begin_rollback "$@"
