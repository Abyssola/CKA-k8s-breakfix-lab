#!/usr/bin/env bash
set -u
PASS=0; TOTAL=5
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Active kubectl context switched to k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
check "PVC db-claim in db-a is Bound" "kubectl --context=k8s-prod -n db-a get pvc db-claim -o jsonpath='{.status.phase}' | grep -qx Bound"
check "PVC db-claim is bound to pv-alpha" "kubectl --context=k8s-prod -n db-a get pvc db-claim -o jsonpath='{.spec.volumeName}' | grep -qx pv-alpha"
check "Deployment db-app mounts db-claim" "kubectl --context=k8s-prod -n db-a get deploy db-app -o jsonpath='{.spec.template.spec.volumes[*].persistentVolumeClaim.claimName}' | grep -qw db-claim"
check "Deployment db-app is 1/1 Ready" "test \"$(kubectl --context=k8s-prod -n db-a get deploy db-app -o jsonpath='{.status.readyReplicas}')\" = '1'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
