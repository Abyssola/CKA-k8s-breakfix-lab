#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
# Silently corrupt kubelet config on cka-w2 and stop kubelet
multipass exec cka-w2 -- sudo bash -c '
cp -f /var/lib/kubelet/config.yaml /var/lib/kubelet/config.yaml.bak.drill01
sed -i "s|/etc/kubernetes/pki/ca.crt|/etc/kubernetes/pki/ca-missing.crt|g" /var/lib/kubelet/config.yaml
systemctl stop kubelet
'
kubectl cordon cka-w2 >/dev/null 2>&1 || true

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
