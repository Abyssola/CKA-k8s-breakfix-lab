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
check "Active kubectl context switched to k8s-ops" "kubectl config current-context | grep -qx k8s-ops"
check "Namespace gitops-a exists" "kubectl --context=k8s-ops get ns gitops-a"
check "File /tmp/argo-a.yaml exists and is non-empty" "test -s /tmp/argo-a.yaml"
check "Rendered YAML has no CustomResourceDefinition objects" "! grep -q '^kind: CustomResourceDefinition' /tmp/argo-a.yaml"
check "Rendered YAML targets namespace gitops-a" "grep -q 'namespace: gitops-a' /tmp/argo-a.yaml"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
