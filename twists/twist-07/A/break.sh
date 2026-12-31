#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns prio-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pc user-low user-top high-priority-a --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns prio-a
kubectl create priorityclass user-low --value=1000
kubectl create priorityclass user-top --value=50000
kubectl -n prio-a create deploy logger-a --image=nginx:alpine

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
