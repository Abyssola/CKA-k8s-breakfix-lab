#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns db-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pv pv-beta --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns db-b
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-beta
spec:
  capacity:
    storage: 300Mi
  accessModes: [ReadWriteOnce]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: old-class
  hostPath:
    path: /tmp/pv-beta-data
  claimRef:
    namespace: deleted-ns
    name: old-claim
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-pvc
  namespace: db-b
spec:
  accessModes: [ReadWriteOnce]
  storageClassName: standard-b
  resources:
    requests:
      storage: 300Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-db
  namespace: db-b
spec:
  replicas: 1
  selector:
    matchLabels: {app: orders-db}
  template:
    metadata:
      labels: {app: orders-db}
    spec:
      containers:
      - name: db
        image: nginx:alpine
        volumeMounts:
        - name: data
          mountPath: /data
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: orders-pvc
EOF

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
