#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns web-ops --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns web-ops
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: portal-config
  namespace: web-ops
data:
  APP_ENV: "production"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: portal-web
  namespace: web-ops
spec:
  replicas: 2
  selector:
    matchLabels:
      app: portal-web
  template:
    metadata:
      labels:
        app: portal-web
    spec:
      containers:
      - name: web
        image: nginx:alpine
        ports:
        - containerPort: 80
        env:
        - name: BANNER_TEXT
          valueFrom:
            configMapKeyRef:
              name: portal-config
              key: BANNER_MSG
        readinessProbe:
          httpGet:
            path: /nonexistent-health-check
            port: 8080
          initialDelaySeconds: 2
          periodSeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: portal-svc
  namespace: web-ops
spec:
  selector:
    app: portal-web
  ports:
  - port: 80
    targetPort: 80
EOF

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
