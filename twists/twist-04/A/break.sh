#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns res-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns res-a
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cms-app
  namespace: res-a
spec:
  replicas: 1
  selector:
    matchLabels: {app: cms-app}
  template:
    metadata:
      labels: {app: cms-app}
    spec:
      initContainers:
      - name: init-setup
        image: busybox:1.36
        command: ["sh","-c","echo init-done"]
      containers:
      - name: cms
        image: nginx:alpine
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
