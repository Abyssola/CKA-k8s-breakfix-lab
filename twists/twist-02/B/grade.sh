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
check "Active kubectl context switched to k8s-prod" "kubectl config current-context | grep -qx k8s-prod"
check "Namespace gitops-b exists" "kubectl --context=k8s-prod get ns gitops-b"
check "File /tmp/argo-b.yaml exists without CRDs" "test -s /tmp/argo-b.yaml && ! grep -q '^kind: CustomResourceDefinition' /tmp/argo-b.yaml"
check "Server replicas overridden to 2 in /tmp/argo-b.yaml" "grep -A 15 'name: .*argocd-server' /tmp/argo-b.yaml | grep -q 'replicas: 2'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
