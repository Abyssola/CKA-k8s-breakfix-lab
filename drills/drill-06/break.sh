#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns fin-storage --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pv pv-ledger --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns fin-storage
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-ledger
spec:
  capacity:
    storage: 300Mi
  accessModes:
  - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: fast-local
  hostPath:
    path: /tmp/fin-ledger-data
  claimRef:
    namespace: old-fin-ns
    name: old-ledger-pvc
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: ledger-data
  namespace: fin-storage
spec:
  accessModes:
  - ReadWriteOnce
  storageClassName: manual-local
  resources:
    requests:
      storage: 200Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ledger-app
  namespace: fin-storage
spec:
  replicas: 1
  selector:
    matchLabels:
      app: ledger-app
  template:
    metadata:
      labels:
        app: ledger-app
    spec:
      containers:
      - name: app
        image: nginx:alpine
        volumeMounts:
        - name: data
          mountPath: /data
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: ledger-data
EOF

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
