#!/usr/bin/env bash
set -u
PASS=0; TOTAL=6
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Gateway edge-gateway uses gatewayClassName cka-gw-class" "kubectl -n edge-gw get gateway edge-gateway -o jsonpath='{.spec.gatewayClassName}' | grep -qx cka-gw-class"
check "Gateway listener hostname allows app.cka.local" "kubectl -n edge-gw get gateway edge-gateway -o jsonpath='{.spec.listeners[0].hostname}' | grep -Eq '^(app\.cka\.local|\*\.cka\.local|)$'"
check "HTTPRoute app-route parentRefs points to edge-gateway" "kubectl -n edge-gw get httproute app-route -o jsonpath='{.spec.parentRefs[0].name}' | grep -qx edge-gateway"
check "HTTPRoute app-route hostname is app.cka.local" "kubectl -n edge-gw get httproute app-route -o jsonpath='{.spec.hostnames[0]}' | grep -qx app.cka.local"
check "HTTPRoute routes /v1 -> v1-svc:80 and /v2 -> v2-svc:80" "kubectl -n edge-gw get httproute app-route -o json | jq -e '(.spec.rules[] | select(.matches[0].path.value==\"/v1\") | .backendRefs[0] | .name==\"v1-svc\" and .port==80) and (.spec.rules[] | select(.matches[0].path.value==\"/v2\") | .backendRefs[0] | .name==\"v2-svc\" and .port==80)'"
check "Active kubectl context is k8s-edge" "kubectl config current-context | grep -qx k8s-edge"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
