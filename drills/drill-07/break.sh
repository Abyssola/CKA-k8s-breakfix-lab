#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns prod-sched --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns prod-sched
kubectl taint node cka-w1 env=dedicated:NoSchedule --overwrite
kubectl label node cka-w1 pool=dedicated --overwrite
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: prod-sched
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      nodeSelector:
        pool: dedicated
      containers:
      - name: api
        image: nginx:alpine
        resources:
          requests:
            cpu: "16"
            memory: "64Mi"
EOF

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
