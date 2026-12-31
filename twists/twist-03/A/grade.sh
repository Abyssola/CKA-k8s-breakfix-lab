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
check "Deployment shop-web has 2 containers including log-shipper" "kubectl --context=k8s-ops -n sidecar-a get deploy shop-web -o jsonpath='{.spec.template.spec.containers[*].name}' | grep -qw log-shipper"
check "Deployment shop-web is 1/1 Ready" "test \"$(kubectl --context=k8s-ops -n sidecar-a get deploy shop-web -o jsonpath='{.status.readyReplicas}')\" = '1'"
check "Sidecar log-shipper streams shop-ok logs" "kubectl --context=k8s-ops -n sidecar-a logs deploy/shop-web -c log-shipper --tail=5 | grep -q shop-ok"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
