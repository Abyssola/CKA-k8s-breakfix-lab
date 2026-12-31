#!/usr/bin/env bash
set -u
PASS=0; TOTAL=3
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Active kubectl context switched to k8s-edge" "kubectl config current-context | grep -qx k8s-edge"
check "/tmp/gw-crds.txt contains gateway.networking.k8s.io CRDs" "grep -q 'httproutes.gateway.networking.k8s.io' /tmp/gw-crds.txt && grep -q 'gateways.gateway.networking.k8s.io' /tmp/gw-crds.txt"
check "/tmp/httproute-rules.txt contains explain output for rules" "grep -qi 'backendRefs' /tmp/httproute-rules.txt"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
