#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
multipass exec cka-cp -- sudo bash -c '
cp -f /etc/kubernetes/manifests/kube-apiserver.yaml /root/kube-apiserver.yaml.bak.drill03
sed -i "s|apiserver-etcd-client.crt|apiserver-etcd-client-old.crt|g" /etc/kubernetes/manifests/kube-apiserver.yaml
'
sleep 4

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
