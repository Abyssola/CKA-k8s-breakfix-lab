#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns gw-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns gw-a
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
  name: shop-svc
  namespace: gw-a
spec:
  selector: {app: shop}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-ing
  namespace: gw-a
spec:
  tls:
  - hosts: ["shop.cka.local"]
    secretName: shop-tls
  rules:
  - host: shop.cka.local
    http:
      paths:
      - path: /api
        pathType: Prefix
        backend:
          service:
            name: shop-svc
            port: {number: 80}
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
