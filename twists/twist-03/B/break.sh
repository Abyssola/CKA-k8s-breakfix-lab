#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns sidecar-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sidecar-b
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: sidecar-b
spec:
  replicas: 1
  selector:
    matchLabels: {app: billing-api}
  template:
    metadata:
      labels: {app: billing-api}
    spec:
      containers:
      - name: api
        image: busybox:1.36
        command: ["/bin/sh","-c","mkdir -p /opt/logs; while true; do echo $(date) audit-entry >> /opt/logs/audit.log; sleep 3; done"]
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
