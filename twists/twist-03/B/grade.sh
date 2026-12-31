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
check "Container audit-tail exists in billing-api" "kubectl --context=k8s-prod -n sidecar-b get deploy billing-api -o jsonpath='{.spec.template.spec.containers[*].name}' | grep -qw audit-tail"
check "Deployment billing-api is 1/1 Ready" "test \"$(kubectl --context=k8s-prod -n sidecar-b get deploy billing-api -o jsonpath='{.status.readyReplicas}')\" = '1'"
check "Sidecar audit-tail streams audit-entry" "kubectl --context=k8s-prod -n sidecar-b logs deploy/billing-api -c audit-tail --tail=5 | grep -q audit-entry"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
