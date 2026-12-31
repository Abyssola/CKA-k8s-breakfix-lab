#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns sched-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl taint node cka-w2 team- >/dev/null 2>&1 || true
kubectl create ns sched-a

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
