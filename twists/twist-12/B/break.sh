#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
multipass exec cka-cp -- sudo bash -c '
cp -f /etc/kubernetes/manifests/kube-apiserver.yaml /root/kube-apiserver.yaml.bak.twist12b
sed -i "s|:2379|:2380|g" /etc/kubernetes/manifests/kube-apiserver.yaml
'
sleep 4

# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
