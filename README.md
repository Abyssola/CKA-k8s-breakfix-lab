# Kubernetes Break-Fix & CKA Exam Simulator

A self-hosted **3-node `kubeadm` Kubernetes v1.32 lab** and **30/70 split-pane web simulator** built for **Certified Kubernetes Administrator (CKA)** prep (**Passed — 93%**).

![30/70 Kubernetes Break-Fix Simulator UI](docs/screenshots/ui-simulator.png)

## What You Need
- **Multipass** (for the 3 Ubuntu 24.04 VMs — `brew install --cask multipass` on macOS)
- **`kubectl`** and **Python 3.10+** (`aiohttp`, `pyyaml`)
- Clone the repo and run the commands below — **or simply point your AI coding agent at this repo** to set it up for you.

## Why I Built It
- **Forced context switching:** Many CKA candidates lose points by forgetting to switch contexts under pressure. Every drill injection automatically switches your active context to a decoy (`k8s-sandbox`), forcing you to copy and run `kubectl config use-context ...` every time.
- **1h 30m default timer:** Intentionally set 30 minutes shorter than the real 2-hour CKA because the PSI exam UI is laggy and buggy — if you can finish cleanly under 1h 30m locally, you'll have real buffer on exam day.
- **Twist A & Twist B (24 drills):** Solving the exact same scenario repeatedly creates confirmation bias — you feel ready only because you memorized the names and namespaces. Two distinct variants (A & B) per topic force you to solve the same concept with different names, namespaces, and twists.
- **5 Blind Break-Fix drills (30% Troubleshooting):** Troubleshooting is the heaviest domain on the CKA, so this mode breaks core components (`kubelet`, `kube-scheduler`, `kube-apiserver`/`etcd`, Services/NetworkPolicies, and rollouts/probes) without telling you the root cause.

## Quick Start
```bash
git clone https://github.com/Abyssola/CKA-k8s-breakfix-lab.git
cd CKA-k8s-breakfix-lab

# 1. Provision the 3-node cluster (cka-cp, cka-w1, cka-w2)
chmod +x scripts/provision-cluster.sh cka-lab.sh
./scripts/provision-cluster.sh

# 2. Launch the 30/70 web simulator (http://127.0.0.1:8787)
python3 -m venv ui/.venv && ui/.venv/bin/pip install aiohttp pyyaml
./cka-lab.sh ui
```

## Practice Loop
1. **Click `Inject / Break Drill`** — sets up the broken scenario in your cluster and switches your active context to the decoy `k8s-sandbox`.
2. **Copy & paste the `kubectl config use-context ...` command** — switches you off the decoy context onto the question's target context (building the exact context-switching habit required in the real CKA).
3. **Solve the scenario** directly in the live 70% terminal pane.
4. **Click `Grade My Fix`** to run the automated bash validator — **or point your AI agent of choice at the cluster's end state** to audit your YAML, catch subtle edge cases, and learn from your mistakes.

## Useful CLI Commands
```bash
./cka-lab.sh up       # Start all 3 VMs & refresh contexts
./cka-lab.sh reset    # Restore clean-cluster snapshot
./cka-lab.sh down     # Stop all VMs (0% CPU / 0 RAM)
```
