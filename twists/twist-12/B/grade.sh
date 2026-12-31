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
check "Active kubectl context switched to k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
check "API server responds and all 3 nodes are Ready" "test \"$(kubectl --context=k8s-prod get nodes --no-headers | awk '$2==\"Ready\"' | wc -l | tr -d ' ')\" = '3'"
check "kube-apiserver points to etcd client port 2379" "multipass exec cka-cp -- sudo grep -q ':2379' /etc/kubernetes/manifests/kube-apiserver.yaml"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
