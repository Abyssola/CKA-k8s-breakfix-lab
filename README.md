# Kubernetes Multi-Node Break-Fix & CKA Lab Simulator

An automated, self-hosted **3-node `kubeadm` Kubernetes v1.32 cluster** and **30/70 Web Exam Simulator** built on Ubuntu 24.04 (Multipass) to practice real-world cluster administration, networking, GitOps, and live control-plane troubleshooting under timed exam conditions.

> Built and used to prepare for the **Certified Kubernetes Administrator (CKA)** exam (**Passed — 93%**).

![30/70 Kubernetes Break-Fix Simulator UI](docs/screenshots/ui-simulator.png)

---

## Architecture

```mermaid
flowchart LR
    Browser["Browser (30/70 Split UI)<br/>Question Pane + xterm.js Terminal"] -->|HTTP / WebSocket PTY| Server["Python aiohttp Server<br/>(ui/server.py)"]
    Server -->|multipass exec| CP["cka-cp (Control Plane)<br/>kubeadm v1.32 · containerd · etcd"]
    CP --- W1["cka-w1 (Worker 1)<br/>Calico CNI · 10.244.0.0/16"]
    CP --- W2["cka-w2 (Worker 2)<br/>Calico CNI · 10.244.0.0/16"]
    Server -->|Break / Grade Scripts| Drills["24 Twist Scenarios (12×2)<br/>+ 10 Blind Break-Fix Drills"]
```

---

## Key Features

- **Automated 3-Node `kubeadm` Provisioning (`scripts/provision-cluster.sh`):**
  - Provisions `cka-cp`, `cka-w1`, and `cka-w2` on Ubuntu 24.04 LTS (ARM64 & x86_64) with `containerd`, Kubernetes `v1.32`, **Calico CNI**, **Gateway API CRDs**, and **metrics-server**.
  - Captures clean VM snapshots (`clean-cluster`) for instant reset between timed runs.
- **30/70 Split-Pane Web Simulator (`ui/server.py` + `ui/static/index.html`):**
  - Left 30% pane: countdown timer, context-switch enforcement (with decoy context `k8s-sandbox`), scenario injector, live auto-grader output, hints, and solutions.
  - Right 70% pane: full interactive `xterm.js` WebSocket PTY shell directly inside `root@cka-cp`.
- **34 Hands-On Scenarios with Automated Grading:**
  - **24 Twist Scenarios (`twists/` — 12 core topics × Variants A & B):** PV/PVC static binding, Helm/Argo CD without CRDs, Sidecar logging, Pod resource requests/limits, HPA `autoscaling/v2` with `scaleDown` stabilization, CRDs & `kubectl explain`, PriorityClasses, Taints/Tolerations (`NoSchedule` & `NoExecute`), Gateway API (HTTPS TLS & multi-path routing), NetworkPolicies, TLS ConfigMaps (TLSv1.3 / TLSv1.2), and NodePort/Control-Plane recovery.
  - **10 Blind Break-Fix Drills (`drills/`):** Unseen cluster and workload failure scenarios (`kube-apiserver`, `etcd`, `kubelet`, scheduling, networking, storage) with automated pass/fail graders.

---

## Quick Start

### Prerequisites
- [Multipass](https://multipass.run/) (macOS / Linux)
- `kubectl` and Python 3.10+ (`aiohttp`, `pyyaml`)

### 1. Provision the 3-Node Cluster
```bash
chmod +x scripts/provision-cluster.sh cka-lab.sh
./scripts/provision-cluster.sh
```

### 2. Launch the 30/70 Web Simulator
```bash
python3 -m venv ui/.venv
ui/.venv/bin/pip install aiohttp pyyaml
./cka-lab.sh ui
# Open http://127.0.0.1:8787
```

### 3. CLI Lifecycle Commands (`./cka-lab.sh`)
```bash
./cka-lab.sh up         # Start all 3 cluster VMs & refresh kubeconfig contexts
./cka-lab.sh status     # Check VM and node readiness
./cka-lab.sh break 01   # Inject Blind Break-Fix drill #01
./cka-lab.sh grade 01   # Run automated grader for drill #01
./cka-lab.sh reset      # Restore all VMs to clean-cluster snapshot
./cka-lab.sh down       # Stop all VMs (0% CPU / 0 RAM)
```

---

## Repository Structure

```text
k8s-breakfix-lab/
├── cka-lab.sh                  # CLI lifecycle & break-fix runner
├── scripts/
│   └── provision-cluster.sh    # Automated 3-node kubeadm + Calico + Gateway API setup
├── ui/
│   ├── server.py               # aiohttp HTTP + WebSocket PTY backend
│   ├── exam-shell.sh           # Interactive cluster shell wrapper
│   └── static/index.html       # 30/70 split-pane web simulator UI
├── twists/                     # 12 Kubernetes topics × 2 variants (A & B) + graders
├── drills/                     # 10 blind break-fix troubleshooting drills + graders
└── docs/screenshots/           # Simulator interface preview
```

---

## License
MIT
