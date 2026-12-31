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
check "PVC ledger-data is Bound" "kubectl -n fin-storage get pvc ledger-data -o jsonpath='{.status.phase}' | grep -qx Bound"
check "PVC ledger-data is bound to pv-ledger" "kubectl -n fin-storage get pvc ledger-data -o jsonpath='{.spec.volumeName}' | grep -qx pv-ledger"
check "Deployment ledger-app is 1/1 Ready" "test \"\$(kubectl -n fin-storage get deploy ledger-app -o jsonpath='{.status.readyReplicas}')\" = '1'"
check "Active kubectl context is k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
