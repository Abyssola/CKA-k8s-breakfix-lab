#!/usr/bin/env bash
set -u
PASS=0; TOTAL=4
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Node cka-w2 is Ready" "kubectl get node cka-w2 -o jsonpath='{.status.conditions[?(@.type==\"Ready\")].status}' | grep -qx True"
check "Node cka-w2 is schedulable (not cordoned)" "test \"\$(kubectl get node cka-w2 -o jsonpath='{.spec.unschedulable}')\" != 'true'"
check "kubelet systemd service is active on cka-w2" "multipass exec cka-w2 -- systemctl is-active kubelet | grep -qx active"
check "Active kubectl context is k8s-ops" "kubectl config current-context | grep -qx k8s-ops"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
