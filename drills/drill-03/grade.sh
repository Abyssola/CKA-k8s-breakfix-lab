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
check "API server responds to kubectl get nodes" "kubectl get nodes"
check "kube-apiserver-cka-cp is Ready" "kubectl -n kube-system get pod kube-apiserver-cka-cp -o jsonpath='{.status.conditions[?(@.type==\"Ready\")].status}' | grep -qx True"
check "All 3 nodes report Ready" "test \"\$(kubectl get nodes --no-headers | awk '\$2==\"Ready\"' | wc -l | tr -d ' ')\" = '3'"
check "Active kubectl context is k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
