#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns edge-gw --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns edge-gw
cat <<'EOF' | kubectl apply -f -
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: cka-gw-class
spec:
  controllerName: example.io/cka-gateway-controller
---
apiVersion: v1
kind: Service
metadata:
  name: v1-svc
  namespace: edge-gw
spec:
  selector:
    app: v1
  ports:
  - port: 80
    targetPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: v2-svc
  namespace: edge-gw
spec:
  selector:
    app: v2
  ports:
  - port: 80
    targetPort: 80
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge-gateway
  namespace: edge-gw
spec:
  gatewayClassName: wrong-gw-class
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    hostname: "wrong.cka.local"
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: app-route
  namespace: edge-gw
spec:
  parentRefs:
  - name: missing-gateway
  hostnames:
  - "wrong.cka.local"
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /v1
    backendRefs:
    - name: v1-svc
      port: 8080
  - matches:
    - path:
        type: PathPrefix
        value: /v2
    backendRefs:
    - name: v2-service
      port: 80
EOF

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
