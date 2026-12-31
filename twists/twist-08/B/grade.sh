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
check "Taint tier=gpu:NoExecute still present on cka-w1" "kubectl --context=k8s-ops get node cka-w1 -o json | jq -e '.spec.taints[] | select(.key==\"tier\" and .value==\"gpu\" and .effect==\"NoExecute\")'"
check "Deployment ml-worker has 2/2 Ready pods on cka-w1" "test \"$(kubectl --context=k8s-ops -n sched-b get pods -l app=ml-worker -o wide --no-headers | awk '$3==\"Running\" && $7==\"cka-w1\"' | wc -l | tr -d ' ')\" = '2'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
