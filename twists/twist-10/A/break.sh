#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns fe-a be-a other-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns fe-a && kubectl create ns be-a && kubectl create ns other-a
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: db
  namespace: be-a
spec:
  replicas: 1
  selector: {matchLabels: {app: db}}
  template:
    metadata: {labels: {app: db}}
    spec:
      containers:
      - name: db
        image: nginx:alpine
        ports: [{containerPort: 80}]
---
apiVersion: v1
kind: Service
metadata:
  name: db-svc
  namespace: be-a
spec:
  selector: {app: db}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: be-a
spec:
  podSelector: {}
  policyTypes: [Ingress]
---
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: fe-a
  labels: {app: web}
spec:
  containers:
  - name: curl
    image: curlimages/curl:8.11.1
    command: ["sleep","3600"]
---
apiVersion: v1
kind: Pod
metadata:
  name: rogue
  namespace: other-a
  labels: {app: web}
spec:
  containers:
  - name: curl
    image: curlimages/curl:8.11.1
    command: ["sleep","3600"]
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
