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
check "HPA api-hpa targets api-deploy" "kubectl --context=k8s-prod -n hpa-b get hpa api-hpa -o jsonpath='{.spec.scaleTargetRef.name}' | grep -qx api-deploy"
check "minReplicas=2, maxReplicas=6, CPU=70%" "kubectl --context=k8s-prod -n hpa-b get hpa api-hpa -o json | jq -e '.spec.minReplicas==2 and .spec.maxReplicas==6 and .spec.metrics[0].resource.target.averageUtilization==70'"
check "scaleDown stabilizationWindowSeconds=60" "kubectl --context=k8s-prod -n hpa-b get hpa api-hpa -o json | jq -e '.spec.behavior.scaleDown.stabilizationWindowSeconds==60'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
