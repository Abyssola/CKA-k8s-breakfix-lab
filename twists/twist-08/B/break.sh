#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns sched-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sched-b
kubectl taint node cka-w1 tier=gpu:NoExecute --overwrite
kubectl label node cka-w1 hw=gpu --overwrite
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ml-worker
  namespace: sched-b
spec:
  replicas: 2
  selector:
    matchLabels: {app: ml-worker}
  template:
    metadata:
      labels: {app: ml-worker}
    spec:
      nodeSelector:
        hw: gpu
      containers:
      - name: worker
        image: nginx:alpine
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
