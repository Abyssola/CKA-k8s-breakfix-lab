#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns db-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pv pv-alpha --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns db-a
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-alpha
spec:
  capacity:
    storage: 250Mi
  accessModes: [ReadWriteOnce]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: manual-a
  hostPath:
    path: /tmp/pv-alpha-data
EOF
cat <<'EOF' > /tmp/db-a-deploy.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: db-app
  namespace: db-a
spec:
  replicas: 1
  selector:
    matchLabels: {app: db-app}
  template:
    metadata:
      labels: {app: db-app}
    spec:
      containers:
      - name: db
        image: nginx:alpine
        volumeMounts:
        - name: storage
          mountPath: /var/lib/data
      volumes:
      - name: storage
        emptyDir: {}
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
