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
check "Active kubectl context switched to k8s-sec" "kubectl config current-context | grep -qx k8s-sec"
check "ConfigMap contains both TLSv1.2 and TLSv1.3" "kubectl --context=k8s-sec -n tls-b get cm nginx-tls-cm -o yaml | grep -q 'TLSv1.2' && kubectl --context=k8s-sec -n tls-b get cm nginx-tls-cm -o yaml | grep -q 'TLSv1.3'"
check "Both TLSv1.2 and TLSv1.3 succeed against nginx-tls-svc" "kubectl --context=k8s-sec -n tls-b run tls-chk-b --rm -i --restart=Never --image=curlimages/curl:8.11.1 -- sh -c 'curl -sk --tls-max 1.2 --max-time 5 https://nginx-tls-svc:443 | grep -q tls-ok && curl -sk --tlsv1.3 --max-time 5 https://nginx-tls-svc:443 | grep -q tls-ok'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
