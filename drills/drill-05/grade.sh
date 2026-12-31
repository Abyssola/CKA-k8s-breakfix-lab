#!/usr/bin/env bash
set -u
PASS=0; TOTAL=5
SA="system:serviceaccount:sec-audit:audit-sa"
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "audit-sa can list pods in sec-audit" "kubectl auth can-i list pods -n sec-audit --as=${SA} | grep -qx yes"
check "audit-sa can list configmaps in sec-audit" "kubectl auth can-i list configmaps -n sec-audit --as=${SA} | grep -qx yes"
check "audit-sa does NOT have cluster-wide delete secrets (least privilege)" "kubectl auth can-i delete secrets -A --as=${SA} | grep -qx no"
check "Pod auditor logs show OK" "kubectl -n sec-audit logs auditor --tail=3 | grep -q 'OK pods=200 configmaps=200'"
check "Active kubectl context is k8s-sec" "kubectl config current-context | grep -qx k8s-sec"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
