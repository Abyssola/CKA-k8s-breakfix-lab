#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns res-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns res-b
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-app
  namespace: res-b
spec:
  replicas: 2
  selector:
    matchLabels: {app: report-app}
  template:
    metadata:
      labels: {app: report-app}
    spec:
      initContainers:
      - name: prep
        image: busybox:1.36
        command: ["sh","-c","echo ok"]
        resources:
          requests: {cpu: "12", memory: "64Mi"}
          limits: {cpu: "12", memory: "128Mi"}
      containers:
      - name: app
        image: nginx:alpine
        resources:
          requests: {cpu: "12", memory: "64Mi"}
          limits: {cpu: "12", memory: "128Mi"}
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
