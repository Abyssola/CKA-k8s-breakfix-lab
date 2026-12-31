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
check "Active kubectl context switched to k8s-ops" "kubectl config current-context | grep -qx k8s-ops"
check "PVC orders-pvc is Bound to pv-beta" "kubectl --context=k8s-ops -n db-b get pvc orders-pvc -o jsonpath='{.spec.volumeName}' | grep -qx pv-beta"
check "Deployment orders-db is 1/1 Ready" "test \"$(kubectl --context=k8s-ops -n db-b get deploy orders-db -o jsonpath='{.status.readyReplicas}')\" = '1'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
