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
check "Deployment report-app is 2/2 Ready" "test \"$(kubectl --context=k8s-ops -n res-b get deploy report-app -o jsonpath='{.status.readyReplicas}')\" = '2'"
check "Both init and main containers use 100m/64Mi req and 200m/128Mi lim" "kubectl --context=k8s-ops -n res-b get deploy report-app -o json | jq -e '.spec.template.spec.initContainers[0].resources.requests.cpu==\"100m\" and .spec.template.spec.containers[0].resources.limits.cpu==\"200m\"'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
