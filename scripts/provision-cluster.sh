#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# CKA 3-Node kubeadm Cluster Provisioner (Multipass / Apple Silicon ARM64)
# Nodes:
#   cka-cp : 2 vCPU, 4G RAM, 20G disk (Control Plane)
#   cka-w1 : 2 vCPU, 2G RAM, 15G disk (Worker 1)
#   cka-w2 : 2 vCPU, 2G RAM, 15G disk (Worker 2)
# ==============================================================================

K8S_MINOR="v1.32"
POD_CIDR="10.244.0.0/16"
UBUNTU_RELEASE="24.04"
KUBECONFIG_OUT="${HOME}/.kube/cka-lab.yaml"
NODES=("cka-cp" "cka-w1" "cka-w2")

log() { echo -e "\n\033[1;36m[cka-lab]\033[0m $*"; }
err() { echo -e "\n\033[1;31m[error]\033[0m $*" >&2; exit 1; }

command -v multipass >/dev/null 2>&1 || err "multipass is not installed. Run: brew install --cask multipass"

launch_if_missing() {
  local name=$1 cpus=$2 mem=$3 disk=$4
  if multipass info "$name" >/dev/null 2>&1; then
    log "VM '$name' already exists. Ensuring it is running..."
    multipass start "$name" >/dev/null 2>&1 || true
  else
    log "Launching VM '$name' (${cpus} vCPU, ${mem} RAM, ${disk} disk)..."
    multipass launch "$UBUNTU_RELEASE" --name "$name" --cpus "$cpus" --memory "$mem" --disk "$disk"
  fi
}

log "Step 1/6: Launching Ubuntu ${UBUNTU_RELEASE} VMs..."
launch_if_missing "cka-cp" 2 4G 20G
launch_if_missing "cka-w1" 2 2G 15G
launch_if_missing "cka-w2" 2 2G 15G

get_ip() {
  multipass info "$1" --format json | python3 -c "import sys,json; d=json.load(sys.stdin)['info']['$1']['ipv4']; print(d[0])"
}

CP_IP=$(get_ip cka-cp)
W1_IP=$(get_ip cka-w1)
W2_IP=$(get_ip cka-w2)

log "VM IPs -> cka-cp: ${CP_IP}, cka-w1: ${W1_IP}, cka-w2: ${W2_IP}"

log "Step 2/6: Configuring /etc/hosts, kernel modules, containerd, and kubeadm on all nodes..."
COMMON_SETUP=$(cat <<EOF
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

# Update /etc/hosts for reliable node resolution
sudo sed -i '/cka-cp\|cka-w1\|cka-w2/d' /etc/hosts
printf "%s cka-cp\n%s cka-w1\n%s cka-w2\n" "${CP_IP}" "${W1_IP}" "${W2_IP}" | sudo tee -a /etc/hosts >/dev/null

# Disable swap
sudo swapoff -a
sudo sed -i '/ swap / s/^\(.*\)$/#\1/g' /etc/fstab

# Kernel modules & sysctl
cat <<MOD | sudo tee /etc/modules-load.d/k8s.conf >/dev/null
overlay
br_netfilter
MOD
sudo modprobe overlay
sudo modprobe br_netfilter

cat <<SYS | sudo tee /etc/sysctl.d/k8s.conf >/dev/null
net.bridge.bridge-nf-call-iptables  = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward                 = 1
SYS
sudo sysctl --system >/dev/null

# Base packages & containerd
sudo apt-get update -qq
sudo apt-get install -y -qq apt-transport-https ca-certificates curl gpg jq containerd bash-completion

sudo mkdir -p /etc/containerd
containerd config default | sudo tee /etc/containerd/config.toml >/dev/null
sudo sed -i 's/SystemdCgroup = false/SystemdCgroup = true/' /etc/containerd/config.toml
sudo systemctl restart containerd
sudo systemctl enable containerd >/dev/null 2>&1

# Configure crictl
cat <<CRI | sudo tee /etc/crictl.yaml >/dev/null
runtime-endpoint: unix:///run/containerd/containerd.sock
image-endpoint: unix:///run/containerd/containerd.sock
timeout: 10
CRI

# Kubernetes apt repo (${K8S_MINOR})
sudo mkdir -p -m 755 /etc/apt/keyrings
curl -fsSL "https://pkgs.k8s.io/core:/stable:/${K8S_MINOR}/deb/Release.key" | sudo gpg --dearmor --yes -o /etc/apt/keyrings/kubernetes-apt-keyring.gpg
echo "deb [signed-by=/etc/apt/keyrings/kubernetes-apt-keyring.gpg] https://pkgs.k8s.io/core:/stable:/${K8S_MINOR}/deb/ /" | sudo tee /etc/apt/sources.list.d/kubernetes.list >/dev/null

sudo apt-get update -qq
sudo apt-get install -y -qq kubelet kubeadm kubectl
sudo apt-mark hold kubelet kubeadm kubectl >/dev/null
sudo systemctl enable --now kubelet >/dev/null 2>&1
EOF
)

for node in "${NODES[@]}"; do
  log "Provisioning base packages on ${node}..."
  multipass exec "$node" -- bash -c "$COMMON_SETUP"
done

log "Step 3/6: Initializing control plane on cka-cp..."
multipass exec cka-cp -- bash -c "
set -euo pipefail
if [ ! -f /etc/kubernetes/admin.conf ]; then
  sudo kubeadm init --apiserver-advertise-address=${CP_IP} --pod-network-cidr=${POD_CIDR} --node-name=cka-cp
fi
mkdir -p \$HOME/.kube
sudo cp -f /etc/kubernetes/admin.conf \$HOME/.kube/config
sudo chown \$(id -u):\$(id -g) \$HOME/.kube/config

# Install Helm and etcd-client on control plane
if ! command -v helm >/dev/null 2>&1; then
  curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash >/dev/null
fi
sudo apt-get install -y -qq etcd-client >/dev/null

# Add CKA exam-default shell conveniences on cka-cp
grep -q 'alias k=kubectl' \$HOME/.bashrc || cat <<'RC' >> \$HOME/.bashrc
source <(kubectl completion bash)
alias k=kubectl
complete -o default -F __start_kubectl k
RC
"

log "Step 4/6: Installing Calico CNI (CIDR ${POD_CIDR}), metrics-server, and Gateway API CRDs..."
multipass exec cka-cp -- bash -c "
set -euo pipefail
# Calico CNI (supports NetworkPolicies; CIDR set to ${POD_CIDR} to avoid overlap with Multipass 192.168.x.x)
curl -fsSL https://raw.githubusercontent.com/projectcalico/calico/v3.29.1/manifests/calico.yaml -o /tmp/calico.yaml
sed -i 's|# - name: CALICO_IPV4POOL_CIDR|- name: CALICO_IPV4POOL_CIDR|' /tmp/calico.yaml
sed -i 's|#   value: \"192.168.0.0/16\"|  value: \"${POD_CIDR}\"|' /tmp/calico.yaml
kubectl apply -f /tmp/calico.yaml >/dev/null

# Gateway API standard CRDs (for CKA 2025/2026 Gateway API tasks)
kubectl apply -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.2.1/standard-install.yaml >/dev/null

# metrics-server (with --kubelet-insecure-tls for local lab HPA drills)
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml >/dev/null
kubectl -n kube-system patch deployment metrics-server --type='json' \
  -p='[{\"op\":\"add\",\"path\":\"/spec/template/spec/containers/0/args/-\",\"value\":\"--kubelet-insecure-tls\"}]' >/dev/null || true
"

log "Step 5/6: Joining worker nodes (cka-w1, cka-w2)..."
JOIN_CMD=$(multipass exec cka-cp -- kubeadm token create --print-join-command)
for worker in cka-w1 cka-w2; do
  multipass exec "$worker" -- bash -c "
  set -euo pipefail
  if [ ! -f /etc/kubernetes/kubelet.conf ]; then
    sudo ${JOIN_CMD} --node-name=${worker}
  fi
  "
done

log "Step 6/6: Exporting kubeconfig to ${KUBECONFIG_OUT} and waiting for all nodes Ready..."
mkdir -p "${HOME}/.kube"
multipass exec cka-cp -- cat /home/ubuntu/.kube/config > "${KUBECONFIG_OUT}"
chmod 600 "${KUBECONFIG_OUT}"

export KUBECONFIG="${KUBECONFIG_OUT}"
for i in $(seq 1 36); do
  READY_COUNT=$(kubectl get nodes --no-headers 2>/dev/null | awk '$2=="Ready"' | wc -l | tr -d ' ')
  if [ "${READY_COUNT}" = "3" ]; then
    break
  fi
  echo "  Waiting for 3 Ready nodes (currently ${READY_COUNT}/3)..."
  sleep 5
done

kubectl get nodes -o wide
log "Cluster provisioned! Export KUBECONFIG=${KUBECONFIG_OUT} to use kubectl from macOS."
