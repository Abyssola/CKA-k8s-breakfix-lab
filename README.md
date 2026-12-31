# Kubernetes Break-Fix & CKA Exam Simulator

A self-hosted **3-node `kubeadm` Kubernetes v1.32 lab** and **30/70 split-pane web simulator** I built while preparing for the **Certified Kubernetes Administrator (CKA)** exam (**Passed — 93%**).

![30/70 Kubernetes Break-Fix Simulator UI](docs/screenshots/ui-simulator.png)

---

## Why I Built This

While prepping for the CKA, I kept hearing the same story from people who failed: **forgetting to switch Kubernetes contexts** under time pressure and applying manifests to the wrong cluster.

So I built that habit directly into my practice environment:
- Every time you inject a question, the lab **automatically switches your active context to a decoy (`k8s-sandbox`)** — forcing you to copy and run `kubectl config use-context ...` on every single task until it becomes muscle memory.
- I intentionally set the default timer to **1 hour 30 minutes** (30 minutes shorter than the real 2-hour CKA) because the PSI exam UI is notoriously laggy and buggy — if you can comfortably finish under 1h 30m locally, you'll have plenty of buffer to absorb exam-day lag.
- The **30/70 web UI** (question pane + live `xterm.js` terminal inside `root@cka-cp`) mirrors the real exam layout with **24 Twist scenarios (12 topics × Variants A & B)**, **10 Blind Break-Fix troubleshooting drills**, and **Exam Mode**.

---

## How to Use It

1. **Provision the 3-node cluster** (`cka-cp`, `cka-w1`, `cka-w2` on Ubuntu 24.04 with `containerd`, Calico CNI, Gateway API CRDs, and `metrics-server`):
   ```bash
   chmod +x scripts/provision-cluster.sh cka-lab.sh
   ./scripts/provision-cluster.sh
   ```
2. **Start the 30/70 web simulator:**
   ```bash
   python3 -m venv ui/.venv
   ui/.venv/bin/pip install aiohttp pyyaml
   ./cka-lab.sh ui
   # Open http://127.0.0.1:8787
   ```
3. **Practice like the real exam:**
   - Pick a drill and click **Inject / Break Drill**.
   - Copy and paste the question's `kubectl config use-context ...` command into the terminal to switch off the decoy context.
   - Solve the scenario live in the terminal.
4. **Verify & learn from your mistakes:**
   - Click **Grade My Fix** to run the automated bash validator against your live cluster, **or** point your AI agent of choice at the cluster's end state to audit your manifests, catch subtle edge cases, and review where you lost time.

---

## Useful CLI Commands

```bash
./cka-lab.sh up       # Start all 3 VMs & refresh kubeconfig contexts
./cka-lab.sh reset    # Restore all VMs to the clean-cluster snapshot
./cka-lab.sh down     # Stop all VMs (0% CPU / 0 RAM)
```
