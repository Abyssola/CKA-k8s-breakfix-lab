#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns sec-audit --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sec-audit
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-sa
  namespace: sec-audit
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: audit-reader
  namespace: sec-audit
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-binding
  namespace: sec-audit
subjects:
- kind: ServiceAccount
  name: default
  namespace: sec-audit
roleRef:
  kind: Role
  name: audit-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: Pod
metadata:
  name: auditor
  namespace: sec-audit
spec:
  serviceAccountName: audit-sa
  containers:
  - name: checker
    image: curlimages/curl:8.11.1
    command:
    - /bin/sh
    - -c
    - |
      while true; do
        TOKEN=$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)
        P=$(curl -sk -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $TOKEN" https://kubernetes.default.svc/api/v1/namespaces/sec-audit/pods)
        C=$(curl -sk -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $TOKEN" https://kubernetes.default.svc/api/v1/namespaces/sec-audit/configmaps)
        if [ "$P" = "200" ] && [ "$C" = "200" ]; then echo "OK pods=200 configmaps=200"; else echo "ERR pods=$P configmaps=$C"; fi
        sleep 5
      done
EOF

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
