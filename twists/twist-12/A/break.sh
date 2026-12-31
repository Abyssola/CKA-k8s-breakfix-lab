#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns np-svc-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns np-svc-a
kubectl -n np-svc-a create deploy web-np --image=nginx:alpine --replicas=2

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
