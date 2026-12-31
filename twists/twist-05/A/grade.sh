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
check "Active kubectl context switched to k8s-ops" "kubectl config current-context | grep -qx k8s-ops"
check "HPA web-hpa targets web-deploy" "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o jsonpath='{.spec.scaleTargetRef.name}' | grep -qx web-deploy"
check "minReplicas=1 and maxReplicas=4" "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o json | jq -e '.spec.minReplicas==1 and .spec.maxReplicas==4'"
check "CPU averageUtilization=50" "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o json | jq -e '.spec.metrics[0].resource.target.averageUtilization==50'"
check "scaleDown stabilizationWindowSeconds=30" "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o json | jq -e '.spec.behavior.scaleDown.stabilizationWindowSeconds==30'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
