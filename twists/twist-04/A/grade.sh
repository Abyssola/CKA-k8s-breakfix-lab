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
check "Active kubectl context switched to k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
check "Deployment cms-app has 3/3 Ready replicas" "test \"$(kubectl --context=k8s-prod -n res-a get deploy cms-app -o jsonpath='{.status.readyReplicas}')\" = '3'"
check "initContainer requests/limits set to 100m / 128Mi" "kubectl --context=k8s-prod -n res-a get deploy cms-app -o json | jq -e '.spec.template.spec.initContainers[0].resources | .requests.cpu==\"100m\" and .requests.memory==\"128Mi\" and .limits.cpu==\"100m\" and .limits.memory==\"128Mi\"'"
check "Main container requests/limits set to 100m / 128Mi" "kubectl --context=k8s-prod -n res-a get deploy cms-app -o json | jq -e '.spec.template.spec.containers[0].resources | .requests.cpu==\"100m\" and .requests.memory==\"128Mi\" and .limits.cpu==\"100m\" and .limits.memory==\"128Mi\"'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
