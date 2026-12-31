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
check "Active kubectl context switched to k8s-ops" "kubectl config current-context | grep -qx k8s-ops"
check "PriorityClass high-priority-a has value 49999" "test \"$(kubectl --context=k8s-ops get pc high-priority-a -o jsonpath='{.value}')\" = '49999'"
check "Deployment logger-a uses high-priority-a" "kubectl --context=k8s-ops -n prio-a get deploy logger-a -o jsonpath='{.spec.template.spec.priorityClassName}' | grep -qx high-priority-a"
check "Deployment logger-a is 1/1 Ready" "test \"$(kubectl --context=k8s-ops -n prio-a get deploy logger-a -o jsonpath='{.status.readyReplicas}')\" = '1'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
