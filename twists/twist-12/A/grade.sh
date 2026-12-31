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
check "Active kubectl context switched to k8s-net" "kubectl config current-context | grep -qx k8s-net"
check "Deployment web-np declares containerPort 80 named http" "kubectl --context=k8s-net -n np-svc-a get deploy web-np -o json | jq -e '.spec.template.spec.containers[0].ports[] | select(.containerPort==80 and .name==\"http\" and .protocol==\"TCP\")'"
check "Service web-np-svc is NodePort 30080 with active endpoints" "kubectl --context=k8s-net -n np-svc-a get svc web-np-svc -o json | jq -e '.spec.type==\"NodePort\" and .spec.ports[0].port==80 and .spec.ports[0].nodePort==30080' && kubectl --context=k8s-net -n np-svc-a get ep web-np-svc -o jsonpath='{.subsets[0].addresses[0].ip}' | grep -q ."
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
