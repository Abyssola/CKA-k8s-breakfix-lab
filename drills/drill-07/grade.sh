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
check "Taint env=dedicated:NoSchedule is still present on cka-w1" "kubectl get node cka-w1 -o jsonpath='{.spec.taints}' | grep -q 'dedicated'"
check "Deployment checkout-api has 2/2 Ready replicas" "test \"\$(kubectl -n prod-sched get deploy checkout-api -o jsonpath='{.status.readyReplicas}')\" = '2'"
check "At least 1 replica of checkout-api is running on cka-w1" "kubectl -n prod-sched get pods -l app=checkout-api -o wide --no-headers | awk '\$3==\"Running\" && \$7==\"cka-w1\"' | grep -q ."
check "Active kubectl context is k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
