#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns gw-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns gw-b
cat <<'EOF' | kubectl apply -f -
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: nginx-class
spec:
  controllerName: example.io/nginx-gateway
---
apiVersion: v1
kind: Service
metadata:
  name: svc-v1
  namespace: gw-b
spec:
  selector: {app: v1}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: v1
kind: Service
metadata:
  name: svc-v2
  namespace: gw-b
spec:
  selector: {app: v2}
  ports: [{port: 8080, targetPort: 80}]
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
