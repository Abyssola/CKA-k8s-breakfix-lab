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
check "Active kubectl context switched to k8s-edge" "kubectl config current-context | grep -qx k8s-edge"
check "Gateway shop-gw uses nginx-class, HTTPS 443, TLS secret shop-tls" "kubectl --context=k8s-edge -n gw-a get gw shop-gw -o json | jq -e '.spec.gatewayClassName==\"nginx-class\" and .spec.listeners[0].protocol==\"HTTPS\" and .spec.listeners[0].port==443 and .spec.listeners[0].tls.certificateRefs[0].name==\"shop-tls\"'"
check "HTTPRoute shop-route attaches to shop-gw for shop.cka.local" "kubectl --context=k8s-edge -n gw-a get httproute shop-route -o json | jq -e '.spec.parentRefs[0].name==\"shop-gw\" and .spec.hostnames[0]==\"shop.cka.local\"'"
check "HTTPRoute shop-route maps /api -> shop-svc:80" "kubectl --context=k8s-edge -n gw-a get httproute shop-route -o json | jq -e '.spec.rules[0].matches[0].path.value==\"/api\" and .spec.rules[0].backendRefs[0].name==\"shop-svc\" and .spec.rules[0].backendRefs[0].port==80'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
