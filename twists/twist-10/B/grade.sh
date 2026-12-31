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
check "Active kubectl context switched to k8s-net" "kubectl config current-context | grep -qx k8s-net"
check "deny-all-egress still exists" "kubectl --context=k8s-net -n np-b get netpol deny-all-egress"
check "client reaches api-svc.np-b via DNS (HTTP 200)" "kubectl --context=k8s-net -n np-b exec client -- curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://api-svc.np-b.svc.cluster.local:80 | grep -qx 200"
check "client is still blocked from 1.1.1.1" "! kubectl --context=k8s-net -n np-b exec client -- curl -s --max-time 3 http://1.1.1.1"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
