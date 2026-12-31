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
check "Service payments-svc exists on port 8080" "kubectl -n shop-net get svc payments-svc -o jsonpath='{.spec.ports[0].port}' | grep -qx 8080"
check "Service payments-svc has active endpoints" "kubectl -n shop-net get endpoints payments-svc -o jsonpath='{.subsets[0].addresses[0].ip}' | grep -q ."
check "At least one NetworkPolicy remains active in shop-net" "test \$(kubectl -n shop-net get netpol --no-headers | wc -l) -ge 1"
check "Pod frontend gets HTTP 200 from http://payments-svc:8080" "kubectl -n shop-net exec frontend -- curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://payments-svc:8080 | grep -qx 200"
check "Active kubectl context is k8s-net" "kubectl config current-context | grep -qx k8s-net"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
