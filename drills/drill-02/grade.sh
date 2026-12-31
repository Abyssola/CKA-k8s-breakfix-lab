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
check "kube-scheduler pod in kube-system is Running & Ready" "kubectl -n kube-system get pod kube-scheduler-cka-cp -o jsonpath='{.status.conditions[?(@.type==\"Ready\")].status}' | grep -qx True"
check "Deployment batch-worker in ops-sched has 2/2 Ready replicas" "test \"\$(kubectl -n ops-sched get deploy batch-worker -o jsonpath='{.status.readyReplicas}')\" = '2'"
check "Active kubectl context is k8s-ops" "kubectl config current-context | grep -qx k8s-ops"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
