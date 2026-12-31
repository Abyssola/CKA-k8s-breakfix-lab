#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns tls-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns tls-b
openssl req -x509 -nodes -days 30 -newkey rsa:2048 -keyout /tmp/tls-b.key -out /tmp/tls-b.crt -subj "/CN=nginx-tls-svc.tls-b.svc.cluster.local" >/dev/null 2>&1
kubectl -n tls-b create secret tls tls-cert --cert=/tmp/tls-b.crt --key=/tmp/tls-b.key
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: nginx-tls-cm
  namespace: tls-b
data:
  default.conf: |
    server {
      listen 443 ssl;
      ssl_certificate /etc/nginx/ssl/tls.crt;
      ssl_certificate_key /etc/nginx/ssl/tls.key;
      ssl_protocols TLSv1.2;
      location / { return 200 "tls-ok\n"; }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-tls
  namespace: tls-b
spec:
  replicas: 1
  selector: {matchLabels: {app: nginx-tls}}
  template:
    metadata: {labels: {app: nginx-tls}}
    spec:
      containers:
      - name: nginx
        image: nginx:alpine
        ports: [{containerPort: 443}]
        volumeMounts:
        - {name: cfg, mountPath: /etc/nginx/conf.d}
        - {name: cert, mountPath: /etc/nginx/ssl}
      volumes:
      - {name: cfg, configMap: {name: nginx-tls-cm}}
      - {name: cert, secret: {secretName: tls-cert}}
---
apiVersion: v1
kind: Service
metadata:
  name: nginx-tls-svc
  namespace: tls-b
spec:
  selector: {app: nginx-tls}
  ports: [{port: 443, targetPort: 443}]
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
