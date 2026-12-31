#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
kubectl create ns ops-sched --dry-run=client -o yaml | kubectl apply -f -
# Break kube-scheduler static pod manifest on cka-cp
multipass exec cka-cp -- sudo bash -c '
cp -f /etc/kubernetes/manifests/kube-scheduler.yaml /root/kube-scheduler.yaml.bak.drill02
sed -i "s/--authentication-kubeconfig/--authentication-kubeconfg/g" /etc/kubernetes/manifests/kube-scheduler.yaml
'
sleep 5
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-worker
  namespace: ops-sched
spec:
  replicas: 2
  selector:
    matchLabels:
      app: batch-worker
  template:
    metadata:
      labels:
        app: batch-worker
    spec:
      containers:
      - name: worker
        image: nginx:alpine
        ports:
        - containerPort: 80
EOF

# Switch active context to decoy so candidate must run 'kubectl config use-context'
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
