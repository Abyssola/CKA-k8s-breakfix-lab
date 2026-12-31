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
check "Deployment portal-web has 2/2 Ready replicas" "test \"\$(kubectl -n web-ops get deploy portal-web -o jsonpath='{.status.readyReplicas}')\" = '2'"
check "Service portal-svc has 2 ready endpoints" "test \"\$(kubectl -n web-ops get endpoints portal-svc -o jsonpath='{.subsets[0].addresses[*].ip}' | wc -w | tr -d ' ')\" = '2'"
check "HTTP 200 returned from portal-svc" "kubectl -n web-ops run tmp-check-08 --rm -i --restart=Never --image=curlimages/curl:8.11.1 -- curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://portal-svc/ | grep -qx 200"
check "Active kubectl context is k8s-ops" "kubectl config current-context | grep -qx k8s-ops"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
