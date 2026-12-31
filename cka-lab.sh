#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# cka-lab.sh — Lifecycle & Blind Break-Fix Exam Runner for Local CKA Lab
# ==============================================================================

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DRILLS_DIR="${LAB_DIR}/drills"
KUBECONFIG_PATH="${HOME}/.kube/cka-lab.yaml"
SNAPSHOT_NAME="clean-cluster"
NODES=("cka-cp" "cka-w1" "cka-w2")

export KUBECONFIG="${KUBECONFIG_PATH}"

log()  { echo -e "\033[1;36m[cka-lab]\033[0m $*"; }
ok()   { echo -e "\033[1;32m[PASS]\033[0m $*"; }
fail() { echo -e "\033[1;31m[FAIL]\033[0m $*"; }
warn() { echo -e "\033[1;33m[WARN]\033[0m $*"; }
err()  { echo -e "\033[1;31m[ERROR]\033[0m $*" >&2; exit 1; }

require_multipass() {
  command -v multipass >/dev/null 2>&1 || err "multipass not found. Install it with: brew install --cask multipass"
}

resolve_drill_dir() {
  local id="$1"
  if [[ "$id" == "random" ]]; then
    local all=("${DRILLS_DIR}"/drill-*)
    local pick="${all[$((RANDOM % ${#all[@]}))]}"
    echo "$pick"
    return
  fi
  # Pad single digit (e.g. 1 -> 01)
  if [[ "$id" =~ ^[0-9]$ ]]; then
    id="0${id}"
  fi
  local dir="${DRILLS_DIR}/drill-${id}"
  [[ -d "$dir" ]] || err "Drill '${id}' not found. Run './cka-lab.sh list' to see available drills."
  echo "$dir"
}

setup_contexts() {
  [[ -f "${KUBECONFIG_PATH}" ]] || return 0
  # Create realistic exam contexts pointing to our cluster + a decoy context (k8s-sandbox)
  for ctx in k8s-prod k8s-ops k8s-net k8s-sec k8s-edge; do
    kubectl --kubeconfig="${KUBECONFIG_PATH}" config set-context "${ctx}" \
      --cluster=kubernetes --user=kubernetes-admin >/dev/null
  done
  kubectl --kubeconfig="${KUBECONFIG_PATH}" config set-cluster sandbox-decoy \
    --server=https://127.0.0.1:6449 --insecure-skip-tls-verify=true >/dev/null
  kubectl --kubeconfig="${KUBECONFIG_PATH}" config set-context k8s-sandbox \
    --cluster=sandbox-decoy --user=kubernetes-admin >/dev/null
}

cmd_up() {
  require_multipass
  log "Starting CKA cluster VMs (${NODES[*]})..."
  multipass start "${NODES[@]}"
  log "Refreshing kubeconfig & exam contexts..."
  multipass exec cka-cp -- cat /home/ubuntu/.kube/config > "${KUBECONFIG_PATH}"
  chmod 600 "${KUBECONFIG_PATH}"
  setup_contexts
  kubectl --kubeconfig="${KUBECONFIG_PATH}" config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
  for _ in $(seq 1 30); do
    READY=$(kubectl get nodes --no-headers 2>/dev/null | awk '$2=="Ready"' | wc -l | tr -d ' ' || true)
    if [[ "${READY}" == "3" ]]; then
      break
    fi
    sleep 3
  done
  kubectl get nodes -o wide || warn "API server not ready yet (normal if a control-plane drill is active)."
  echo ""
  log "To use kubectl in your current shell, run:"
  echo "  export KUBECONFIG=${KUBECONFIG_PATH}"
}

cmd_ui() {
  local host="127.0.0.1"
  local port="8787"
  for arg in "$@"; do
    if [[ "$arg" == "--lan" ]]; then
      host="0.0.0.0"
    elif [[ "$arg" =~ ^[0-9]+$ ]]; then
      port="$arg"
    fi
  done
  if [[ "$host" == "0.0.0.0" ]]; then
    local lan_ip
    lan_ip="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo "<mac-ip>")"
    log "Starting CKA 30/70 Exam Simulator UI (LAN mode for Windows/other devices):"
    log "  Open on Windows: http://${lan_ip}:${port}"
    log "  Open on Mac:     http://127.0.0.1:${port}"
  else
    log "Starting CKA 30/70 Exam Simulator UI at http://127.0.0.1:${port}"
  fi
  log "Press Ctrl+C to stop the UI server."
  exec "${LAB_DIR}/ui/.venv/bin/python" "${LAB_DIR}/ui/server.py" --host "${host}" --port "${port}"
}

cmd_down() {
  require_multipass
  log "Shutting down CKA cluster VMs (0% CPU, 0 RAM used once stopped)..."
  multipass stop "${NODES[@]}" || true
  multipass stop cka-nocni >/dev/null 2>&1 || true
  multipass list
}

cmd_suspend() {
  require_multipass
  log "Hibernating (suspending) CKA cluster VMs to disk..."
  multipass suspend "${NODES[@]}"
  multipass list
}

cmd_status() {
  require_multipass
  log "VM status:"
  multipass list
  echo ""
  if multipass info cka-cp 2>/dev/null | grep -q "State:.*Running"; then
    log "Kubernetes nodes:"
    kubectl get nodes -o wide 2>/dev/null || warn "API server unreachable (a control-plane break-fix drill may be active)."
  else
    log "Cluster is currently stopped/suspended. Run './cka-lab.sh up' when ready."
  fi
}

cmd_snapshot() {
  require_multipass
  local snap="${1:-$SNAPSHOT_NAME}"
  log "Stopping VMs to take clean snapshot '${snap}'..."
  multipass stop "${NODES[@]}"
  for n in "${NODES[@]}"; do
    if multipass list --snapshots 2>/dev/null | grep -q "^${n}[[:space:]]\+${snap}"; then
      log "Removing existing snapshot '${snap}' on ${n}..."
      multipass delete "${n}.${snap}" --purge
    fi
    log "Snapshotting ${n} -> ${snap}..."
    multipass snapshot "$n" --name "$snap"
  done
  log "Snapshot '${snap}' saved on all 3 nodes!"
}

cmd_reset() {
  require_multipass
  local snap="${1:-$SNAPSHOT_NAME}"
  log "Stopping VMs and restoring all 3 nodes to snapshot '${snap}'..."
  multipass stop "${NODES[@]}" || true
  for n in "${NODES[@]}"; do
    log "Restoring ${n}.${snap}..."
    multipass restore "${n}.${snap}" --destructive
  done
  log "Cluster restored to pristine state! Run './cka-lab.sh up' to start it."
}

cmd_ssh() {
  require_multipass
  local target="${1:-cp}"
  case "$target" in
    cp|cka-cp) multipass shell cka-cp ;;
    w1|cka-w1) multipass shell cka-w1 ;;
    w2|cka-w2) multipass shell cka-w2 ;;
    *) err "Unknown node '${target}'. Use: cp, w1, or w2." ;;
  esac
}

cmd_kubeconfig() {
  echo "export KUBECONFIG=${KUBECONFIG_PATH}"
}

cmd_list() {
  echo "Available Blind Break-Fix Drills (root causes hidden!):"
  echo "-------------------------------------------------------------------"
  for d in "${DRILLS_DIR}"/drill-*; do
    [[ -d "$d" ]] || continue
    local id domain
    id="$(basename "$d" | sed 's/drill-//')"
    domain="$(head -n 1 "${d}/meta.txt" 2>/dev/null || echo "CKA Troubleshooting")"
    printf "  %s  |  %s\n" "$id" "$domain"
  done
  echo "-------------------------------------------------------------------"
  echo "Usage:"
  echo "  ./cka-lab.sh break <id|random>   # Silently break cluster & show exam prompt"
  echo "  ./cka-lab.sh grade <id>          # Grade your live fix (PASS/FAIL)"
  echo "  ./cka-lab.sh hint <id>           # Optional gentle nudge"
  echo "  ./cka-lab.sh solution <id>       # Reveal root cause & solution"
}

cmd_break() {
  local id="${1:-}"
  [[ -n "$id" ]] || err "Specify a drill ID (01..10) or 'random'."
  local dir
  dir="$(resolve_drill_dir "$id")"
  local actual_id
  actual_id="$(basename "$dir" | sed 's/drill-//')"

  log "Injecting scenario ${actual_id} silently into cluster..."
  bash "${dir}/break.sh" >/dev/null 2>&1 || err "Failed while injecting scenario ${actual_id}. Is the cluster running? Try './cka-lab.sh up'."

  echo ""
  echo "==================================================================="
  echo "  CKA BLIND TROUBLESHOOTING DRILL #${actual_id}"
  echo "==================================================================="
  cat "${dir}/prompt.txt"
  echo "==================================================================="
  echo "When you believe it is fixed, run:  ./cka-lab.sh grade ${actual_id}"
  echo "Need a gentle nudge?                ./cka-lab.sh hint ${actual_id}"
  echo ""
}

cmd_prompt() {
  local id="${1:-}"
  [[ -n "$id" ]] || err "Specify a drill ID (01..10)."
  local dir
  dir="$(resolve_drill_dir "$id")"
  cat "${dir}/prompt.txt"
}

cmd_grade() {
  local id="${1:-}"
  [[ -n "$id" ]] || err "Specify a drill ID (01..10)."
  local dir
  dir="$(resolve_drill_dir "$id")"
  local actual_id
  actual_id="$(basename "$dir" | sed 's/drill-//')"
  log "Grading Drill #${actual_id} against live cluster..."
  echo ""
  bash "${dir}/grade.sh"
}

cmd_hint() {
  local id="${1:-}"
  [[ -n "$id" ]] || err "Specify a drill ID (01..10)."
  local dir
  dir="$(resolve_drill_dir "$id")"
  echo "--- HINT (Drill #$(basename "$dir" | sed 's/drill-//')) ---"
  cat "${dir}/hint.txt"
}

cmd_solution() {
  local id="${1:-}"
  [[ -n "$id" ]] || err "Specify a drill ID (01..10)."
  local dir
  dir="$(resolve_drill_dir "$id")"
  echo "--- SOLUTION (Drill #$(basename "$dir" | sed 's/drill-//')) ---"
  cat "${dir}/solution.txt"
}

usage() {
  cat <<EOF
CKA Local Lab Manager (~/Documents/cka-lab)

Cluster Lifecycle:
  ./cka-lab.sh ui [port]          Launch 30/70 split-screen CKA Exam Simulator UI (default 8787)
  ./cka-lab.sh up                 Start all 3 VMs & wait for Ready nodes
  ./cka-lab.sh down               Shut down all 3 VMs (0 CPU / 0 RAM)
  ./cka-lab.sh suspend            Hibernate VMs to disk (preserves live state)
  ./cka-lab.sh status             Show VM & Kubernetes node status
  ./cka-lab.sh reset              Restore all 3 VMs to the clean snapshot
  ./cka-lab.sh snapshot [name]    Save a new snapshot of all 3 VMs
  ./cka-lab.sh ssh [cp|w1|w2]     SSH into control-plane or worker node
  ./cka-lab.sh kubeconfig         Print export KUBECONFIG command

Blind Break-Fix Practice:
  ./cka-lab.sh list               List all blind drills (no spoilers)
  ./cka-lab.sh break <id|random>  Silently inject fault & show exam prompt
  ./cka-lab.sh prompt <id>        Re-display the exam prompt
  ./cka-lab.sh grade <id>         Auto-grade your fix against the live cluster
  ./cka-lab.sh hint <id>          Show a gentle hint
  ./cka-lab.sh solution <id>      Reveal root cause and step-by-step fix
EOF
}

case "${1:-help}" in
  ui)             shift; cmd_ui "$@" ;;
  setup-contexts) setup_contexts && log "Configured contexts: k8s-prod, k8s-ops, k8s-net, k8s-sec, k8s-edge, k8s-sandbox (decoy)" ;;
  up)             cmd_up ;;
  down)       cmd_down ;;
  suspend)    cmd_suspend ;;
  status)     cmd_status ;;
  snapshot)   cmd_snapshot "${2:-$SNAPSHOT_NAME}" ;;
  reset)      cmd_reset "${2:-$SNAPSHOT_NAME}" ;;
  ssh)        cmd_ssh "${2:-cp}" ;;
  kubeconfig) cmd_kubeconfig ;;
  list)       cmd_list ;;
  break)      cmd_break "${2:-}" ;;
  prompt)     cmd_prompt "${2:-}" ;;
  grade)      cmd_grade "${2:-}" ;;
  hint)       cmd_hint "${2:-}" ;;
  solution)   cmd_solution "${2:-}" ;;
  *)          usage ;;
esac
