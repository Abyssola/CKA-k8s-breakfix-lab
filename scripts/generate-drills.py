#!/usr/bin/env python3
import os
import stat
from pathlib import Path

DRILLS_ROOT = Path("/Users/user/Documents/cka-lab/drills")

DRILLS = {
    "01": {
        "meta": "Troubleshooting (30%) — Worker Node Outage",
        "prompt": """Context: You are troubleshooting a production cluster incident.

Task:
Worker node `cka-w2` is reporting `NotReady` and can no longer run workloads.
1. Investigate `cka-w2` and restore it to `Ready` status.
2. Ensure `cka-w2` is schedulable (not cordoned).
3. Verify that a test pod can be scheduled and run on `cka-w2`.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
# Silently corrupt kubelet config on cka-w2 and stop kubelet
multipass exec cka-w2 -- sudo bash -c '
cp -f /var/lib/kubelet/config.yaml /var/lib/kubelet/config.yaml.bak.drill01
sed -i "s|/etc/kubernetes/pki/ca.crt|/etc/kubernetes/pki/ca-missing.crt|g" /var/lib/kubelet/config.yaml
systemctl stop kubelet
'
kubectl cordon cka-w2 >/dev/null 2>&1 || true
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=3
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Node cka-w2 is Ready" "kubectl get node cka-w2 -o jsonpath='{.status.conditions[?(@.type==\"Ready\")].status}' | grep -qx True"
check "Node cka-w2 is schedulable (not cordoned)" "test \"\$(kubectl get node cka-w2 -o jsonpath='{.spec.unschedulable}')\" != 'true'"
check "kubelet systemd service is active on cka-w2" "multipass exec cka-w2 -- systemctl is-active kubelet | grep -qx active"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "SSH into cka-w2 (`./cka-lab.sh ssh w2`), check `systemctl status kubelet` and `journalctl -u kubelet -n 40`, and also check `kubectl get nodes` for `SchedulingDisabled`.\n",
        "solution": """Root cause:
1. `/var/lib/kubelet/config.yaml` on `cka-w2` had a broken `clientCAFile` path (`/etc/kubernetes/pki/ca-missing.crt` instead of `/etc/kubernetes/pki/ca.crt`).
2. `kubelet` was stopped.
3. `cka-w2` was also cordoned (`SchedulingDisabled`).

Fix:
  ./cka-lab.sh ssh w2
  sudo sed -i 's/ca-missing.crt/ca.crt/g' /var/lib/kubelet/config.yaml
  sudo systemctl restart kubelet
  exit
  kubectl uncordon cka-w2
""",
    },
    "02": {
        "meta": "Troubleshooting (30%) — Cluster Scheduling Failure",
        "prompt": """Context: Application teams report that newly created pods are stuck indefinitely.

Task:
In namespace `ops-sched`, Deployment `batch-worker` (2 replicas) is stuck in `Pending` even though worker nodes have plenty of resources.
1. Diagnose why new pods are not being scheduled across the cluster.
2. Fix the underlying cluster issue.
3. Ensure both replicas of `batch-worker` in namespace `ops-sched` reach `Running` and `Ready`.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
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
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=2
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "kube-scheduler pod in kube-system is Running & Ready" "kubectl -n kube-system get pod kube-scheduler-cka-cp -o jsonpath='{.status.conditions[?(@.type==\"Ready\")].status}' | grep -qx True"
check "Deployment batch-worker in ops-sched has 2/2 Ready replicas" "test \"\$(kubectl -n ops-sched get deploy batch-worker -o jsonpath='{.status.readyReplicas}')\" = '2'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "Check `kubectl -n kube-system get pods` and inspect the static pod manifests in `/etc/kubernetes/manifests/` on `cka-cp`.\n",
        "solution": """Root cause:
`/etc/kubernetes/manifests/kube-scheduler.yaml` on `cka-cp` had a typo in a CLI flag: `--authentication-kubeconfg` instead of `--authentication-kubeconfig`.

Fix:
  ./cka-lab.sh ssh cp
  sudo sed -i 's/--authentication-kubeconfg/--authentication-kubeconfig/g' /etc/kubernetes/manifests/kube-scheduler.yaml
  # Wait ~15s for kubelet to restart kube-scheduler
""",
    },
    "03": {
        "meta": "Troubleshooting (30%) — Control Plane API Outage",
        "prompt": """Context: A configuration change was made on control-plane node `cka-cp`, and now `kubectl` cannot connect to the cluster.

Task:
1. Diagnose why the Kubernetes API server is unreachable.
2. Restore control-plane availability without recreating the cluster.
3. Verify `kubectl get nodes` succeeds and all `kube-system` control-plane pods are `Running`.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
multipass exec cka-cp -- sudo bash -c '
cp -f /etc/kubernetes/manifests/kube-apiserver.yaml /root/kube-apiserver.yaml.bak.drill03
sed -i "s|apiserver-etcd-client.crt|apiserver-etcd-client-old.crt|g" /etc/kubernetes/manifests/kube-apiserver.yaml
'
sleep 4
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=3
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "API server responds to kubectl get nodes" "kubectl get nodes"
check "kube-apiserver-cka-cp is Ready" "kubectl -n kube-system get pod kube-apiserver-cka-cp -o jsonpath='{.status.conditions[?(@.type==\"Ready\")].status}' | grep -qx True"
check "All 3 nodes report Ready" "test \"\$(kubectl get nodes --no-headers | awk '\$2==\"Ready\"' | wc -l | tr -d ' ')\" = '3'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "SSH into `cka-cp`, use `sudo crictl ps -a | grep apiserver` and `sudo crictl logs <id>` (or check `/var/log/pods/`) to see why `kube-apiserver` is crashing.\n",
        "solution": """Root cause:
`/etc/kubernetes/manifests/kube-apiserver.yaml` referenced a non-existent cert file: `/etc/kubernetes/pki/apiserver-etcd-client-old.crt` instead of `/etc/kubernetes/pki/apiserver-etcd-client.crt`.

Fix:
  ./cka-lab.sh ssh cp
  sudo sed -i 's/apiserver-etcd-client-old.crt/apiserver-etcd-client.crt/g' /etc/kubernetes/manifests/kube-apiserver.yaml
""",
    },
    "04": {
        "meta": "Services & Networking (20%) — Service & NetworkPolicy Outage",
        "prompt": """Context: Users report checkout failures in namespace `shop-net`.

Task:
In namespace `shop-net`, the pod `frontend` must be able to reach `http://payments-svc:8080` and receive HTTP 200.
1. Diagnose why requests from `frontend` to `http://payments-svc:8080` fail or time out.
2. Fix the issue(s) WITHOUT changing the Service name (`payments-svc`), Service port (`8080`), or deleting the `payments` Deployment.
3. Keep network isolation intact (do NOT simply delete all NetworkPolicies if a proper allow rule can be fixed).
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
kubectl delete ns shop-net --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns shop-net
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
  namespace: shop-net
spec:
  replicas: 1
  selector:
    matchLabels:
      app: payments
      tier: backend
  template:
    metadata:
      labels:
        app: payments
        tier: backend
    spec:
      containers:
      - name: nginx
        image: nginx:alpine
        ports:
        - containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: payments-svc
  namespace: shop-net
spec:
  selector:
    app: payment-api
  ports:
  - name: http
    port: 8080
    targetPort: 8080
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: shop-net
  labels:
    app: frontend
    role: web
spec:
  containers:
  - name: curl
    image: curlimages/curl:8.11.1
    command: ["sleep", "3600"]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-payments
  namespace: shop-net
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: storefront
    ports:
    - protocol: TCP
      port: 8080
EOF
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=4
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Service payments-svc exists on port 8080" "kubectl -n shop-net get svc payments-svc -o jsonpath='{.spec.ports[0].port}' | grep -qx 8080"
check "Service payments-svc has active endpoints" "kubectl -n shop-net get endpoints payments-svc -o jsonpath='{.subsets[0].addresses[0].ip}' | grep -q ."
check "At least one NetworkPolicy remains active in shop-net" "test \$(kubectl -n shop-net get netpol --no-headers | wc -l) -ge 1"
check "Pod frontend gets HTTP 200 from http://payments-svc:8080" "kubectl -n shop-net exec frontend -- curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://payments-svc:8080 | grep -qx 200"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "Check three layers in `shop-net`: (1) `kubectl -n shop-net get endpoints payments-svc`, (2) the Service `targetPort` vs container port, and (3) the NetworkPolicy podSelector & port.\n",
        "solution": """Root cause (3 layered bugs):
1. `payments-svc` selector was `app: payment-api` instead of `app: payments` (so Endpoints were empty).
2. `payments-svc` `targetPort` was `8080`, but the nginx container listens on port `80`.
3. NetworkPolicy `allow-frontend-to-payments` allowed `app: storefront` on port `8080`, instead of `app: frontend` on container port `80`.

Fix:
  kubectl -n shop-net patch svc payments-svc -p '{"spec":{"selector":{"app":"payments"},"ports":[{"name":"http","port":8080,"targetPort":80}]}}'
  kubectl -n shop-net edit netpol allow-frontend-to-payments
  # Change podSelector matchLabels to app: frontend and ingress port to 80
""",
    },
    "05": {
        "meta": "Cluster Architecture (25%) — RBAC Least-Privilege Failure",
        "prompt": """Context: A security audit job in namespace `sec-audit` is failing with HTTP 403 Forbidden errors.

Task:
Pod `auditor` in namespace `sec-audit` uses ServiceAccount `audit-sa` and queries the Kubernetes API to `list` Pods and `list` ConfigMaps in namespace `sec-audit`.
1. Diagnose why `auditor` is getting 403 errors.
2. Grant `audit-sa` the minimum required RBAC permissions in namespace `sec-audit` (do NOT bind `cluster-admin` or grant cluster-wide `*` privileges).
3. Verify `kubectl auth can-i list pods` and `list configmaps` succeed as `system:serviceaccount:sec-audit:audit-sa` and `auditor` logs report `OK`.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
kubectl delete ns sec-audit --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sec-audit
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-sa
  namespace: sec-audit
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: audit-reader
  namespace: sec-audit
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-binding
  namespace: sec-audit
subjects:
- kind: ServiceAccount
  name: default
  namespace: sec-audit
roleRef:
  kind: Role
  name: audit-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: Pod
metadata:
  name: auditor
  namespace: sec-audit
spec:
  serviceAccountName: audit-sa
  containers:
  - name: checker
    image: curlimages/curl:8.11.1
    command:
    - /bin/sh
    - -c
    - |
      while true; do
        TOKEN=$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)
        P=$(curl -sk -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $TOKEN" https://kubernetes.default.svc/api/v1/namespaces/sec-audit/pods)
        C=$(curl -sk -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $TOKEN" https://kubernetes.default.svc/api/v1/namespaces/sec-audit/configmaps)
        if [ "$P" = "200" ] && [ "$C" = "200" ]; then echo "OK pods=200 configmaps=200"; else echo "ERR pods=$P configmaps=$C"; fi
        sleep 5
      done
EOF
""",
        "grade.sh": """#!/usr/bin/env bash
set -u
PASS=0; TOTAL=4
SA="system:serviceaccount:sec-audit:audit-sa"
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "audit-sa can list pods in sec-audit" "kubectl auth can-i list pods -n sec-audit --as=${SA} | grep -qx yes"
check "audit-sa can list configmaps in sec-audit" "kubectl auth can-i list configmaps -n sec-audit --as=${SA} | grep -qx yes"
check "audit-sa does NOT have cluster-wide delete secrets (least privilege)" "kubectl auth can-i delete secrets -A --as=${SA} | grep -qx no"
check "Pod auditor logs show OK" "kubectl -n sec-audit logs auditor --tail=3 | grep -q 'OK pods=200 configmaps=200'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "Inspect the Role `audit-reader` and RoleBinding `audit-reader-binding` in `sec-audit`, and test with `kubectl auth can-i --as=system:serviceaccount:sec-audit:audit-sa`.\n",
        "solution": """Root cause:
1. Role `audit-reader` only had `verbs: ["get"]` on `pods` (missing `list` verb and `configmaps` resource).
2. RoleBinding `audit-reader-binding` bound the Role to ServiceAccount `default` instead of `audit-sa`.

Fix:
  kubectl -n sec-audit edit role audit-reader
  # Set resources: ["pods", "configmaps"] and verbs: ["get", "list"]
  kubectl -n sec-audit edit rolebinding audit-reader-binding
  # Change subject name from default to audit-sa
""",
    },
    "06": {
        "meta": "Storage (10%) — Stuck PVC & Released PersistentVolume",
        "prompt": """Context: After a redeploy in namespace `fin-storage`, the application won't start.

Task:
Deployment `ledger-app` in namespace `fin-storage` is stuck in `Pending` because its PVC `ledger-data` cannot bind.
There is an existing retained PersistentVolume `pv-ledger` on the cluster intended for this workload.
1. Diagnose why PVC `ledger-data` is not binding to `pv-ledger`.
2. Fix the issue so `ledger-data` is `Bound` to `pv-ledger` (at least `200Mi`, `ReadWriteOnce`).
3. Verify Deployment `ledger-app` in `fin-storage` is `1/1 Ready`.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
kubectl delete ns fin-storage --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pv pv-ledger --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns fin-storage
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-ledger
spec:
  capacity:
    storage: 300Mi
  accessModes:
  - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: fast-local
  hostPath:
    path: /tmp/fin-ledger-data
  claimRef:
    namespace: old-fin-ns
    name: old-ledger-pvc
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: ledger-data
  namespace: fin-storage
spec:
  accessModes:
  - ReadWriteOnce
  storageClassName: manual-local
  resources:
    requests:
      storage: 200Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ledger-app
  namespace: fin-storage
spec:
  replicas: 1
  selector:
    matchLabels:
      app: ledger-app
  template:
    metadata:
      labels:
        app: ledger-app
    spec:
      containers:
      - name: app
        image: nginx:alpine
        volumeMounts:
        - name: data
          mountPath: /data
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: ledger-data
EOF
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=3
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "PVC ledger-data is Bound" "kubectl -n fin-storage get pvc ledger-data -o jsonpath='{.status.phase}' | grep -qx Bound"
check "PVC ledger-data is bound to pv-ledger" "kubectl -n fin-storage get pvc ledger-data -o jsonpath='{.spec.volumeName}' | grep -qx pv-ledger"
check "Deployment ledger-app is 1/1 Ready" "test \"\$(kubectl -n fin-storage get deploy ledger-app -o jsonpath='{.status.readyReplicas}')\" = '1'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "Run `kubectl get pv pv-ledger -o yaml` and `kubectl -n fin-storage describe pvc ledger-data`. Pay close attention to `status.phase`, `claimRef`, and `storageClassName`.\n",
        "solution": """Root cause (2 issues):
1. `pv-ledger` has a stale `spec.claimRef` pointing to `old-fin-ns/old-ledger-pvc` (putting it in `Released` state so no new PVC can bind to it).
2. `pv-ledger` has `storageClassName: fast-local`, while PVC `ledger-data` requests `storageClassName: manual-local`.

Fix:
  # Clear claimRef and align storageClassName on pv-ledger
  kubectl patch pv pv-ledger --type=json -p='[{"op":"remove","path":"/spec/claimRef"},{"op":"replace","path":"/spec/storageClassName","value":"manual-local"}]'
""",
    },
    "07": {
        "meta": "Workloads & Scheduling (15%) — Taints, Resources & Placement",
        "prompt": """Context: A dedicated node pool was configured for critical workloads.

Task:
Deployment `checkout-api` (2 replicas) in namespace `prod-sched` is stuck in `Pending`.
1. Do NOT remove the `env=dedicated:NoSchedule` taint from `cka-w1`.
2. Fix `checkout-api` so both replicas are `Running` and `Ready`, with at least 1 replica scheduled on `cka-w1`.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
kubectl delete ns prod-sched --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns prod-sched
kubectl taint node cka-w1 env=dedicated:NoSchedule --overwrite
kubectl label node cka-w1 pool=dedicated --overwrite
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: prod-sched
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      nodeSelector:
        pool: dedicated
      containers:
      - name: api
        image: nginx:alpine
        resources:
          requests:
            cpu: "16"
            memory: "64Mi"
EOF
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=3
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Taint env=dedicated:NoSchedule is still present on cka-w1" "kubectl get node cka-w1 -o jsonpath='{.spec.taints}' | grep -q 'dedicated'"
check "Deployment checkout-api has 2/2 Ready replicas" "test \"\$(kubectl -n prod-sched get deploy checkout-api -o jsonpath='{.status.readyReplicas}')\" = '2'"
check "At least 1 replica of checkout-api is running on cka-w1" "kubectl -n prod-sched get pods -l app=checkout-api -o wide --no-headers | awk '\$3==\"Running\" && \$7==\"cka-w1\"' | grep -q ."
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "Run `kubectl -n prod-sched describe pods -l app=checkout-api` and inspect the Events, tolerations, and resource requests.\n",
        "solution": """Root cause (2 issues):
1. `checkout-api` targets `nodeSelector: pool=dedicated` (`cka-w1`), which has taint `env=dedicated:NoSchedule`, but the pod spec has no matching toleration.
2. Container requests `cpu: "16"`, which exceeds the VM's 2 vCPU capacity.

Fix:
  kubectl -n prod-sched edit deploy checkout-api
  # 1) Reduce cpu request (e.g. "50m")
  # 2) Add toleration:
  #    tolerations:
  #    - key: "env"
  #      operator: "Equal"
  #      value: "dedicated"
  #      effect: "NoSchedule"
""",
    },
    "08": {
        "meta": "Workloads & Troubleshooting (30%) — Broken Rollout, Probe & ConfigMap",
        "prompt": """Context: A recent release of `portal-web` in namespace `web-ops` broke the service.

Task:
Deployment `portal-web` in namespace `web-ops` currently has 0 Ready pods.
1. Investigate why the pods are failing to start or become Ready.
2. Fix the Deployment (or its ConfigMap) so that `portal-web` has `2/2 Ready` replicas.
3. Verify Service `portal-svc` in `web-ops` has 2 ready endpoints serving HTTP 200 on `/`.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
kubectl delete ns web-ops --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns web-ops
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: portal-config
  namespace: web-ops
data:
  APP_ENV: "production"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: portal-web
  namespace: web-ops
spec:
  replicas: 2
  selector:
    matchLabels:
      app: portal-web
  template:
    metadata:
      labels:
        app: portal-web
    spec:
      containers:
      - name: web
        image: nginx:alpine
        ports:
        - containerPort: 80
        env:
        - name: BANNER_TEXT
          valueFrom:
            configMapKeyRef:
              name: portal-config
              key: BANNER_MSG
        readinessProbe:
          httpGet:
            path: /nonexistent-health-check
            port: 8080
          initialDelaySeconds: 2
          periodSeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: portal-svc
  namespace: web-ops
spec:
  selector:
    app: portal-web
  ports:
  - port: 80
    targetPort: 80
EOF
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=3
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Deployment portal-web has 2/2 Ready replicas" "test \"\$(kubectl -n web-ops get deploy portal-web -o jsonpath='{.status.readyReplicas}')\" = '2'"
check "Service portal-svc has 2 ready endpoints" "test \"\$(kubectl -n web-ops get endpoints portal-svc -o jsonpath='{.subsets[0].addresses[*].ip}' | wc -w | tr -d ' ')\" = '2'"
check "HTTP 200 returned from portal-svc" "kubectl -n web-ops run tmp-check-08 --rm -i --restart=Never --image=curlimages/curl:8.11.1 -- curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://portal-svc/ | grep -qx 200"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "Run `kubectl -n web-ops describe pods -l app=portal-web`. Fix the startup error first, then watch the readiness probe.\n",
        "solution": """Root cause (2 issues):
1. `CreateContainerConfigError`: env var `BANNER_TEXT` references missing ConfigMap key `BANNER_MSG` in `portal-config`.
2. `readinessProbe` hits `/nonexistent-health-check` on port `8080`, whereas nginx serves `/` on port `80`.

Fix:
  kubectl -n web-ops patch cm portal-config -p '{"data":{"BANNER_MSG":"Welcome"}}'
  kubectl -n web-ops edit deploy portal-web
  # Fix readinessProbe httpGet path to "/" and port to 80
""",
    },
    "09": {
        "meta": "Services & Networking (20%) — Egress NetworkPolicy & DNS Trap",
        "prompt": """Context: A zero-trust egress policy was applied in namespace `mesh-dns`, breaking service communication.

Task:
In namespace `mesh-dns`:
1. Pod `client-app` must be able to resolve DNS and make HTTP requests to `http://api-svc.mesh-dns.svc.cluster.local:80` (returning HTTP 200).
2. Keep the default-deny egress restriction in place (do NOT delete `deny-all-egress` or allow egress to `0.0.0.0/0`).
3. Add or fix the NetworkPolicy so `client-app` can reach CoreDNS and `api-svc` pods only.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
kubectl delete ns mesh-dns --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns mesh-dns
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-backend
  namespace: mesh-dns
spec:
  replicas: 1
  selector:
    matchLabels:
      app: api-backend
  template:
    metadata:
      labels:
        app: api-backend
    spec:
      containers:
      - name: nginx
        image: nginx:alpine
        ports:
        - containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: api-svc
  namespace: mesh-dns
spec:
  selector:
    app: api-backend
  ports:
  - port: 80
    targetPort: 80
---
apiVersion: v1
kind: Pod
metadata:
  name: client-app
  namespace: mesh-dns
  labels:
    app: client-app
spec:
  containers:
  - name: client
    image: curlimages/curl:8.11.1
    command: ["sleep", "3600"]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: mesh-dns
spec:
  podSelector: {}
  policyTypes:
  - Egress
EOF
""",
        "grade.sh": """#!/usr/bin/env bash
set -u
PASS=0; TOTAL=3
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "NetworkPolicy deny-all-egress is still present" "kubectl -n mesh-dns get netpol deny-all-egress"
check "client-app gets HTTP 200 from http://api-svc.mesh-dns.svc.cluster.local:80" "kubectl -n mesh-dns exec client-app -- curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://api-svc.mesh-dns.svc.cluster.local:80 | grep -qx 200"
check "client-app cannot reach arbitrary external IP (egress remains restricted)" "! kubectl -n mesh-dns exec client-app -- curl -s --max-time 3 http://1.1.1.1"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "When egress is default-denied, a pod needs TWO egress allowances to reach a Service by DNS name: (1) UDP/TCP port 53 to `kube-system` (CoreDNS), and (2) TCP port 80 to the `api-backend` pods.\n",
        "solution": """Root cause:
`deny-all-egress` blocks both DNS lookups (port 53 to `kube-system`) and HTTP traffic (port 80 to `api-backend`).

Fix: Create an allow NetworkPolicy in `mesh-dns` for `podSelector: {matchLabels: {app: client-app}}`:
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
  - to:
    - podSelector:
        matchLabels:
          app: api-backend
    ports:
    - protocol: TCP
      port: 80
""",
    },
    "10": {
        "meta": "Services & Networking (20%) — Gateway API Misconfiguration",
        "prompt": """Context: Your team is migrating edge routing to the Kubernetes Gateway API in namespace `edge-gw`.

Task:
In namespace `edge-gw`, there is a `GatewayClass` (`cka-gw-class`), a `Gateway` (`edge-gateway`), an `HTTPRoute` (`app-route`), and two Services (`v1-svc` and `v2-svc`, both on port 80).
`app-route` is supposed to:
1. Attach to Gateway `edge-gateway` (in namespace `edge-gw`) for hostname `app.cka.local`.
2. Route path prefix `/v1` to Service `v1-svc` on port `80`.
3. Route path prefix `/v2` to Service `v2-svc` on port `80`.

Inspect `edge-gateway` and `app-route` and fix all specification errors so they match the requirements cleanly.
""",
        "break.sh": """#!/usr/bin/env bash
set -euo pipefail
kubectl delete ns edge-gw --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns edge-gw
cat <<'EOF' | kubectl apply -f -
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: cka-gw-class
spec:
  controllerName: example.io/cka-gateway-controller
---
apiVersion: v1
kind: Service
metadata:
  name: v1-svc
  namespace: edge-gw
spec:
  selector:
    app: v1
  ports:
  - port: 80
    targetPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: v2-svc
  namespace: edge-gw
spec:
  selector:
    app: v2
  ports:
  - port: 80
    targetPort: 80
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge-gateway
  namespace: edge-gw
spec:
  gatewayClassName: wrong-gw-class
  listeners:
  - name: http
    protocol: HTTP
    port: 80
    hostname: "wrong.cka.local"
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: app-route
  namespace: edge-gw
spec:
  parentRefs:
  - name: missing-gateway
  hostnames:
  - "wrong.cka.local"
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /v1
    backendRefs:
    - name: v1-svc
      port: 8080
  - matches:
    - path:
        type: PathPrefix
        value: /v2
    backendRefs:
    - name: v2-service
      port: 80
EOF
""",
        "grade.sh": r"""#!/usr/bin/env bash
set -u
PASS=0; TOTAL=5
check() {
  if eval "$2" >/dev/null 2>&1; then
    echo "  [PASS] $1"; PASS=$((PASS+1))
  else
    echo "  [FAIL] $1"
  fi
}
check "Gateway edge-gateway uses gatewayClassName cka-gw-class" "kubectl -n edge-gw get gateway edge-gateway -o jsonpath='{.spec.gatewayClassName}' | grep -qx cka-gw-class"
check "Gateway listener hostname allows app.cka.local" "kubectl -n edge-gw get gateway edge-gateway -o jsonpath='{.spec.listeners[0].hostname}' | grep -Eq '^(app\.cka\.local|\*\.cka\.local|)$'"
check "HTTPRoute app-route parentRefs points to edge-gateway" "kubectl -n edge-gw get httproute app-route -o jsonpath='{.spec.parentRefs[0].name}' | grep -qx edge-gateway"
check "HTTPRoute app-route hostname is app.cka.local" "kubectl -n edge-gw get httproute app-route -o jsonpath='{.spec.hostnames[0]}' | grep -qx app.cka.local"
check "HTTPRoute routes /v1 -> v1-svc:80 and /v2 -> v2-svc:80" "kubectl -n edge-gw get httproute app-route -o json | jq -e '(.spec.rules[] | select(.matches[0].path.value==\"/v1\") | .backendRefs[0] | .name==\"v1-svc\" and .port==80) and (.spec.rules[] | select(.matches[0].path.value==\"/v2\") | .backendRefs[0] | .name==\"v2-svc\" and .port==80)'"
echo ""
echo "Score: ${PASS}/${TOTAL}"
[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }
""",
        "hint": "Compare `kubectl -n edge-gw get gateway,httproute -o yaml` carefully against the GatewayClass name, hostnames, `parentRefs`, and `backendRefs` service names & ports.\n",
        "solution": """Root causes (5 spec errors):
1. `edge-gateway` used `gatewayClassName: wrong-gw-class` -> should be `cka-gw-class`.
2. `edge-gateway` listener hostname was `wrong.cka.local` -> should be `app.cka.local` (or `*.cka.local`).
3. `app-route` `parentRefs[0].name` was `missing-gateway` -> should be `edge-gateway`.
4. `app-route` `hostnames[0]` was `wrong.cka.local` -> should be `app.cka.local`.
5. `app-route` backendRefs had `v1-svc` port `8080` (should be `80`) and `v2-service` (should be `v2-svc`).
""",
    },
}

def main():
    DRILLS_ROOT.mkdir(parents=True, exist_ok=True)
    for num, data in DRILLS.items():
        ddir = DRILLS_ROOT / f"drill-{num}"
        ddir.mkdir(parents=True, exist_ok=True)
        (ddir / "meta.txt").write_text(data["meta"] + "\n")
        (ddir / "prompt.txt").write_text(data["prompt"])
        (ddir / "hint.txt").write_text(data["hint"])
        (ddir / "solution.txt").write_text(data["solution"])
        for script_name in ("break.sh", "grade.sh"):
            p = ddir / script_name
            p.write_text(data[script_name])
            p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"Generated {len(DRILLS)} blind drills in {DRILLS_ROOT}")

if __name__ == "__main__":
    main()
