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
check "NetworkPolicy allow-fe-to-db exists in be-a" "kubectl --context=k8s-net -n be-a get netpol allow-fe-to-db"
check "fe-a/web reaches db-svc.be-a on port 80 (HTTP 200)" "kubectl --context=k8s-net -n fe-a exec web -- curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://db-svc.be-a.svc.cluster.local:80 | grep -qx 200"
check "other-a/rogue is BLOCKED from db-svc.be-a" "! kubectl --context=k8s-net -n other-a exec rogue -- curl -s --max-time 3 http://db-svc.be-a.svc.cluster.local:80"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
