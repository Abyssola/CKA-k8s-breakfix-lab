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
check "Active kubectl context switched to k8s-net" "kubectl config current-context | grep -qx k8s-net"
check "/tmp/calico-crds.txt contains Calico CRDs" "grep -q 'crd.projectcalico.org' /tmp/calico-crds.txt"
check "/tmp/gw-listeners.txt contains gateway.spec.listeners docs" "grep -qi 'hostname' /tmp/gw-listeners.txt && grep -qi 'protocol' /tmp/gw-listeners.txt"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
