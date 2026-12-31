#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl delete ns prio-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pc user-low user-top user-max critical-nonpreempt --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns prio-b
kubectl create priorityclass user-max --value=80000
kubectl -n prio-b create deploy logger-b --image=nginx:alpine

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
