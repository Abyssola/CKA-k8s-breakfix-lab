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
check "Gateway portal-gw listens HTTP 80 on nginx-class" "kubectl --context=k8s-edge -n gw-b get gw portal-gw -o json | jq -e '.spec.gatewayClassName==\"nginx-class\" and .spec.listeners[0].protocol==\"HTTP\" and .spec.listeners[0].port==80'"
check "HTTPRoute portal-route attaches to portal-gw for portal.cka.local" "kubectl --context=k8s-edge -n gw-b get httproute portal-route -o json | jq -e '.spec.parentRefs[0].name==\"portal-gw\" and .spec.hostnames[0]==\"portal.cka.local\"'"
check "Routes /v1 -> svc-v1:80 and /v2 -> svc-v2:8080" "kubectl --context=k8s-edge -n gw-b get httproute portal-route -o json | jq -e '(.spec.rules[] | select(.matches[0].path.value==\"/v1\") | .backendRefs[0] | .name==\"svc-v1\" and .port==80) and (.spec.rules[] | select(.matches[0].path.value==\"/v2\") | .backendRefs[0] | .name==\"svc-v2\" and .port==8080)'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
