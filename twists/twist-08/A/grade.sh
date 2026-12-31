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
check "Node cka-w2 has taint team=alpha:NoSchedule" "kubectl --context=k8s-prod get node cka-w2 -o json | jq -e '.spec.taints[] | select(.key==\"team\" and .value==\"alpha\" and .effect==\"NoSchedule\")'"
check "Pod alpha-pod is Running on cka-w2" "kubectl --context=k8s-prod -n sched-a get pod alpha-pod -o json | jq -e '.status.phase==\"Running\" and .spec.nodeName==\"cka-w2\"'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
