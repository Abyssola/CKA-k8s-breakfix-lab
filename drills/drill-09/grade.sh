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
check "NetworkPolicy deny-all-egress is still present" "kubectl -n mesh-dns get netpol deny-all-egress"
check "client-app gets HTTP 200 from http://api-svc.mesh-dns.svc.cluster.local:80" "kubectl -n mesh-dns exec client-app -- curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://api-svc.mesh-dns.svc.cluster.local:80 | grep -qx 200"
check "client-app cannot reach arbitrary external IP (egress remains restricted)" "! kubectl -n mesh-dns exec client-app -- curl -s --max-time 3 http://1.1.1.1"
check "Active kubectl context is k8s-net" "kubectl config current-context | grep -qx k8s-net"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
