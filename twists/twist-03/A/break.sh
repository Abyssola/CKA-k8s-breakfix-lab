#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns sidecar-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sidecar-a
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-web
  namespace: sidecar-a
spec:
  replicas: 1
  selector:
    matchLabels: {app: shop-web}
  template:
    metadata:
      labels: {app: shop-web}
    spec:
      containers:
      - name: app
        image: busybox:1.36
        command: ["/bin/sh","-c","mkdir -p /var/log; while true; do echo $(date) shop-ok >> /var/log/app.log; sleep 3; done"]
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
