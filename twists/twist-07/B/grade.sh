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
check "Active kubectl context switched to k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
check "PriorityClass critical-nonpreempt has value 79999 and preemptionPolicy=Never" "kubectl --context=k8s-prod get pc critical-nonpreempt -o json | jq -e '.value==79999 and .preemptionPolicy==\"Never\"'"
check "Deployment logger-b uses critical-nonpreempt and is Ready" "kubectl --context=k8s-prod -n prio-b get deploy logger-b -o jsonpath='{.spec.template.spec.priorityClassName}' | grep -qx critical-nonpreempt && test \"$(kubectl --context=k8s-prod -n prio-b get deploy logger-b -o jsonpath='{.status.readyReplicas}')\" = '1'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
