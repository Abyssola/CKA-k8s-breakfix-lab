#!/usr/bin/env python3
"""
Generates 12 high-yield CKA-2025/2026 Twist Drills x 3 Variants (A, B, C) = 36 drills
in ~/Documents/cka-lab/twists/twist-01..12/{A,B,C}/
Every single variant forces `kubectl config use-context <ctx>` (auto-switches to decoy
`k8s-sandbox` on inject and verifies active context in grade.sh).
"""
import stat
from pathlib import Path

TWISTS_ROOT = Path("/Users/user/Documents/cka-lab/twists")

ADMIN_HEADER = """#!/usr/bin/env bash
set -euo pipefail
kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true
"""

DECOY_FOOTER = """
# Force candidate to practice context-switching on every question
kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true
"""

def make_grade(ctx: str, checks: list[tuple[str, str]]) -> str:
    lines = [
        "#!/usr/bin/env bash",
        "set -u",
        f"PASS=0; TOTAL={len(checks) + 1}",
        'check() {',
        '  if eval "$2" >/dev/null 2>&1; then',
        '    echo "  [PASS] $1"; PASS=$((PASS+1))',
        '  else',
        '    echo "  [FAIL] $1"',
        '  fi',
        '}',
        f'check "Active kubectl context switched to {ctx}" "kubectl config current-context | grep -qx {ctx}"',
    ]
    for desc, cmd in checks:
        esc_cmd = cmd.replace('"', '\\"')
        lines.append(f'check "{desc}" "{esc_cmd}"')
    lines += [
        'echo ""',
        'echo "Score: ${PASS}/${TOTAL}"',
        '[[ $PASS -eq $TOTAL ]] && echo "RESULT: PASS" || { echo "RESULT: FAIL"; exit 1; }',
    ]
    return "\n".join(lines) + "\n"


TWISTS = {
    "01": {
        "title": "Storage: PV/PVC Reuse & Dynamic StorageClass",
        "domain": "Storage (10%) — Q1 & Q14 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: A database deployment in namespace `db-a` was deleted, leaving behind a retained PersistentVolume `pv-alpha`.

Task:
1. Create a PVC named `db-claim` in namespace `db-a` with `ReadWriteOnce`, `250Mi` storage, and `storageClassName: manual-a` so it binds to `pv-alpha`.
2. Update the Deployment manifest at `/tmp/db-a-deploy.yaml` to mount PVC `db-claim` at `/var/lib/data` and apply it.
3. Ensure Deployment `db-app` in `db-a` is `1/1 Ready` and `db-claim` is `Bound`.""",
                "break": """kubectl delete ns db-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pv pv-alpha --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns db-a
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-alpha
spec:
  capacity:
    storage: 250Mi
  accessModes: [ReadWriteOnce]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: manual-a
  hostPath:
    path: /tmp/pv-alpha-data
EOF
cat <<'EOF' > /tmp/db-a-deploy.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: db-app
  namespace: db-a
spec:
  replicas: 1
  selector:
    matchLabels: {app: db-app}
  template:
    metadata:
      labels: {app: db-app}
    spec:
      containers:
      - name: db
        image: nginx:alpine
        volumeMounts:
        - name: storage
          mountPath: /var/lib/data
      volumes:
      - name: storage
        emptyDir: {}
EOF""",
                "checks": [
                    ("PVC db-claim in db-a is Bound", "kubectl --context=k8s-prod -n db-a get pvc db-claim -o jsonpath='{.status.phase}' | grep -qx Bound"),
                    ("PVC db-claim is bound to pv-alpha", "kubectl --context=k8s-prod -n db-a get pvc db-claim -o jsonpath='{.spec.volumeName}' | grep -qx pv-alpha"),
                    ("Deployment db-app mounts db-claim", "kubectl --context=k8s-prod -n db-a get deploy db-app -o jsonpath='{.spec.template.spec.volumes[*].persistentVolumeClaim.claimName}' | grep -qw db-claim"),
                    ("Deployment db-app is 1/1 Ready", "test \"$(kubectl --context=k8s-prod -n db-a get deploy db-app -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                ],
                "hint": "Create PVC `db-claim` with `storageClassName: manual-a`, `ReadWriteOnce`, `250Mi`, then replace `emptyDir: {}` in `/tmp/db-a-deploy.yaml` with `persistentVolumeClaim: {claimName: db-claim}` and `k apply -f /tmp/db-a-deploy.yaml`.",
                "solution": "1. Create PVC `db-claim` in `db-a` matching `pv-alpha` (`manual-a`, `ReadWriteOnce`, `250Mi`).\n2. Edit `/tmp/db-a-deploy.yaml` replacing `emptyDir: {}` with `persistentVolumeClaim:\n          claimName: db-claim`.\n3. `k apply -f /tmp/db-a-deploy.yaml`.",
            },
            "B": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: PVC `orders-pvc` in namespace `db-b` is stuck in `Pending` and Deployment `orders-db` cannot start.

Task:
1. Investigate why `orders-pvc` is not binding to existing PersistentVolume `pv-beta`.
2. Fix `pv-beta` so `orders-pvc` binds to it cleanly (do NOT delete `orders-pvc` or `orders-db`).
3. Verify `orders-pvc` is `Bound` to `pv-beta` and `orders-db` is `1/1 Ready`.""",
                "break": """kubectl delete ns db-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pv pv-beta --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns db-b
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-beta
spec:
  capacity:
    storage: 300Mi
  accessModes: [ReadWriteOnce]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: old-class
  hostPath:
    path: /tmp/pv-beta-data
  claimRef:
    namespace: deleted-ns
    name: old-claim
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-pvc
  namespace: db-b
spec:
  accessModes: [ReadWriteOnce]
  storageClassName: standard-b
  resources:
    requests:
      storage: 300Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-db
  namespace: db-b
spec:
  replicas: 1
  selector:
    matchLabels: {app: orders-db}
  template:
    metadata:
      labels: {app: orders-db}
    spec:
      containers:
      - name: db
        image: nginx:alpine
        volumeMounts:
        - name: data
          mountPath: /data
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: orders-pvc
EOF""",
                "checks": [
                    ("PVC orders-pvc is Bound to pv-beta", "kubectl --context=k8s-ops -n db-b get pvc orders-pvc -o jsonpath='{.spec.volumeName}' | grep -qx pv-beta"),
                    ("Deployment orders-db is 1/1 Ready", "test \"$(kubectl --context=k8s-ops -n db-b get deploy orders-db -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                ],
                "hint": "Inspect `k get pv pv-beta -o yaml`: remove stale `spec.claimRef` AND change `storageClassName` from `old-class` to `standard-b`.",
                "solution": "kubectl patch pv pv-beta --type=json -p='[{\"op\":\"remove\",\"path\":\"/spec/claimRef\"},{\"op\":\"replace\",\"path\":\"/spec/storageClassName\",\"value\":\"standard-b\"}]'",
            },
            "C": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: You are migrating dynamic storage provisioning to a new StorageClass.

Task:
1. Create a new StorageClass named `fast-local` with provisioner `rancher.io/local-path` and `volumeBindingMode: WaitForFirstConsumer`.
2. Make `fast-local` the **default** StorageClass (`storageclass.kubernetes.io/is-default-class: "true"`).
3. Ensure `fast-local` is the **ONLY** default StorageClass in the cluster (remove the default annotation from any other StorageClass such as `legacy-default`).""",
                "break": """kubectl delete sc fast-local legacy-default --ignore-not-found >/dev/null 2>&1 || true
cat <<'EOF' | kubectl apply -f -
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: legacy-default
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: Immediate
EOF""",
                "checks": [
                    ("StorageClass fast-local exists with provisioner rancher.io/local-path", "kubectl --context=k8s-prod get sc fast-local -o jsonpath='{.provisioner}' | grep -qx rancher.io/local-path"),
                    ("fast-local has WaitForFirstConsumer", "kubectl --context=k8s-prod get sc fast-local -o jsonpath='{.volumeBindingMode}' | grep -qx WaitForFirstConsumer"),
                    ("fast-local is marked default", "kubectl --context=k8s-prod get sc fast-local -o jsonpath='{.metadata.annotations.storageclass\\.kubernetes\\.io/is-default-class}' | grep -qx true"),
                    ("Exactly 1 default StorageClass exists", "test \"$(kubectl --context=k8s-prod get sc -o json | jq '[.items[] | select(.metadata.annotations[\"storageclass.kubernetes.io/is-default-class\"]==\"true\")] | length')\" = '1'"),
                ],
                "hint": "Check `k get sc` to see `legacy-default (default)`, create `fast-local` with the default annotation, and patch `legacy-default` to set `is-default-class: \"false\"`.",
                "solution": "Create `fast-local` StorageClass with `provisioner: rancher.io/local-path`, `volumeBindingMode: WaitForFirstConsumer`, annotation `storageclass.kubernetes.io/is-default-class: \"true\"`, then:\nk patch sc legacy-default -p '{\"metadata\":{\"annotations\":{\"storageclass.kubernetes.io/is-default-class\":\"false\"}}}'",
            },
        },
    },

    "02": {
        "title": "Helm: Template Without CRDs, Overrides & Upgrades",
        "domain": "Cluster Architecture (25%) — Q2 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: You need to generate a Helm manifest for Argo CD without installing CRDs.

Task:
1. Add the official Argo Helm repo named `argo-a` (`https://argoproj.github.io/argo-helm`).
2. Create namespace `gitops-a`.
3. Use `helm template` for chart `argo-a/argo-cd` in namespace `gitops-a` with CRDs **disabled** (`crds.install=false`), and save the rendered YAML to `/tmp/argo-a.yaml`.""",
                "break": """kubectl delete ns gitops-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
rm -f /tmp/argo-a.yaml""",
                "checks": [
                    ("Namespace gitops-a exists", "kubectl --context=k8s-ops get ns gitops-a"),
                    ("File /tmp/argo-a.yaml exists and is non-empty", "test -s /tmp/argo-a.yaml"),
                    ("Rendered YAML has no CustomResourceDefinition objects", "! grep -q '^kind: CustomResourceDefinition' /tmp/argo-a.yaml"),
                    ("Rendered YAML targets namespace gitops-a", "grep -q 'namespace: gitops-a' /tmp/argo-a.yaml"),
                ],
                "hint": "Use `helm repo add argo-a https://argoproj.github.io/argo-helm && helm repo update`, then `helm template argocd argo-a/argo-cd -n gitops-a --set crds.install=false > /tmp/argo-a.yaml`.",
                "solution": "helm repo add argo-a https://argoproj.github.io/argo-helm\nhelm repo update\nk create ns gitops-a\nhelm template argocd argo-a/argo-cd -n gitops-a --set crds.install=false > /tmp/argo-a.yaml",
            },
            "B": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: You need a customized Argo CD Helm template for production.

Task:
1. Create namespace `gitops-b`.
2. Render the `argo-cd` chart from `https://argoproj.github.io/argo-helm` into `/tmp/argo-b.yaml` for namespace `gitops-b` with:
   - CRDs disabled (`crds.install=false`)
   - Server replicas set to `2` (`server.replicas=2`).""",
                "break": """kubectl delete ns gitops-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
rm -f /tmp/argo-b.yaml""",
                "checks": [
                    ("Namespace gitops-b exists", "kubectl --context=k8s-prod get ns gitops-b"),
                    ("File /tmp/argo-b.yaml exists without CRDs", "test -s /tmp/argo-b.yaml && ! grep -q '^kind: CustomResourceDefinition' /tmp/argo-b.yaml"),
                    ("Server replicas overridden to 2 in /tmp/argo-b.yaml", "grep -A 15 'name: .*argocd-server' /tmp/argo-b.yaml | grep -q 'replicas: 2'"),
                ],
                "hint": "Pass both `--set crds.install=false --set server.replicas=2` to `helm template`.",
                "solution": "helm repo add argo https://argoproj.github.io/argo-helm && helm repo update\nk create ns gitops-b\nhelm template argocd argo/argo-cd -n gitops-b --set crds.install=false --set server.replicas=2 > /tmp/argo-b.yaml",
            },
            "C": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: A local Helm chart has been staged at `/tmp/cka-local-chart`.

Task:
1. Create namespace `helm-c`.
2. Install the chart from `/tmp/cka-local-chart` as release `web-rel` in namespace `helm-c` with `replicaCount=2`.
3. Upgrade release `web-rel` in namespace `helm-c` so `replicaCount=3` (revision 2) and verify 3/3 pods are `Ready`.""",
                "break": """kubectl delete ns helm-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
rm -rf /tmp/cka-local-chart
mkdir -p /tmp/cka-local-chart/templates
cat <<'EOF' > /tmp/cka-local-chart/Chart.yaml
apiVersion: v2
name: web-local
version: 0.1.0
EOF
cat <<'EOF' > /tmp/cka-local-chart/values.yaml
replicaCount: 1
image: nginx:alpine
EOF
cat <<'EOF' > /tmp/cka-local-chart/templates/deploy.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}-deploy
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
      - name: web
        image: {{ .Values.image }}
EOF""",
                "checks": [
                    ("Helm release web-rel is at revision >= 2 in helm-c", "test $(helm --kube-context=k8s-ops -n helm-c list -o json | jq -r '.[] | select(.name==\"web-rel\") | .revision | tonumber') -ge 2"),
                    ("Deployment web-rel-deploy has 3/3 Ready replicas", "test \"$(kubectl --context=k8s-ops -n helm-c get deploy web-rel-deploy -o jsonpath='{.status.readyReplicas}')\" = '3'"),
                ],
                "hint": "Use `helm install web-rel /tmp/cka-local-chart -n helm-c --create-namespace --set replicaCount=2`, then `helm upgrade web-rel /tmp/cka-local-chart -n helm-c --set replicaCount=3`.",
                "solution": "helm install web-rel /tmp/cka-local-chart -n helm-c --create-namespace --set replicaCount=2\nhelm upgrade web-rel /tmp/cka-local-chart -n helm-c --set replicaCount=3",
            },
        },
    },

    "03": {
        "title": "Sidecar Container & Shared Log Volume",
        "domain": "Workloads (15%) — Q3 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: Deployment `shop-web` in namespace `sidecar-a` writes logs to `/var/log/app.log`.

Task:
1. Update Deployment `shop-web` in `sidecar-a` to add a sidecar container named `log-shipper` using image `busybox:1.36`.
2. Run command `/bin/sh -c "tail -n+1 -f /var/log/app.log"` in `log-shipper`.
3. Share `/var/log` between both containers using an `emptyDir` volume and verify `log-shipper` outputs log lines.""",
                "break": """kubectl delete ns sidecar-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sidecar-a
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-web
  namespace: sidecar-a
spec:
  replicas: 1
  selector:
    matchLabels: {app: shop-web}
  template:
    metadata:
      labels: {app: shop-web}
    spec:
      containers:
      - name: app
        image: busybox:1.36
        command: ["/bin/sh","-c","mkdir -p /var/log; while true; do echo $(date) shop-ok >> /var/log/app.log; sleep 3; done"]
EOF""",
                "checks": [
                    ("Deployment shop-web has 2 containers including log-shipper", "kubectl --context=k8s-ops -n sidecar-a get deploy shop-web -o jsonpath='{.spec.template.spec.containers[*].name}' | grep -qw log-shipper"),
                    ("Deployment shop-web is 1/1 Ready", "test \"$(kubectl --context=k8s-ops -n sidecar-a get deploy shop-web -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                    ("Sidecar log-shipper streams shop-ok logs", "kubectl --context=k8s-ops -n sidecar-a logs deploy/shop-web -c log-shipper --tail=5 | grep -q shop-ok"),
                ],
                "hint": "Add a shared `emptyDir` volume mounted at `/var/log` on **both** `app` and `log-shipper` containers.",
                "solution": "Edit `deploy/shop-web`: add `volumes: [{name: logs, emptyDir: {}}]` and mount `logs` at `/var/log` in both `app` and new container `log-shipper` (`busybox:1.36`, `command: [\"/bin/sh\",\"-c\",\"tail -n+1 -f /var/log/app.log\"]`).",
            },
            "B": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: Deployment `billing-api` in namespace `sidecar-b` writes audit logs to `/opt/logs/audit.log`.

Task:
1. Add a sidecar container named `audit-tail` (`busybox:1.36`) to Deployment `billing-api` running `/bin/sh -c "tail -n+1 -f /opt/logs/audit.log"`.
2. Mount a shared `emptyDir` volume at `/opt/logs` on both containers.
3. Verify `audit-tail` logs show `audit-entry`.""",
                "break": """kubectl delete ns sidecar-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sidecar-b
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: sidecar-b
spec:
  replicas: 1
  selector:
    matchLabels: {app: billing-api}
  template:
    metadata:
      labels: {app: billing-api}
    spec:
      containers:
      - name: api
        image: busybox:1.36
        command: ["/bin/sh","-c","mkdir -p /opt/logs; while true; do echo $(date) audit-entry >> /opt/logs/audit.log; sleep 3; done"]
EOF""",
                "checks": [
                    ("Container audit-tail exists in billing-api", "kubectl --context=k8s-prod -n sidecar-b get deploy billing-api -o jsonpath='{.spec.template.spec.containers[*].name}' | grep -qw audit-tail"),
                    ("Deployment billing-api is 1/1 Ready", "test \"$(kubectl --context=k8s-prod -n sidecar-b get deploy billing-api -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                    ("Sidecar audit-tail streams audit-entry", "kubectl --context=k8s-prod -n sidecar-b logs deploy/billing-api -c audit-tail --tail=5 | grep -q audit-entry"),
                ],
                "hint": "Mount the same `emptyDir` volume at `/opt/logs` in both `api` and `audit-tail`.",
                "solution": "Edit `deploy/billing-api` to add `emptyDir` mounted at `/opt/logs` in both `api` and `audit-tail`.",
            },
            "C": {
                "ctx": "k8s-sec", "ssh": "none",
                "prompt": """Context: Deployment `auth-svc` in namespace `sidecar-c` already has a sidecar `tailer`, but `tailer` is crashing because it cannot find `/var/log/auth/events.log`.

Task:
1. Diagnose why `tailer` cannot see the log file written by `auth`.
2. Fix Deployment `auth-svc` so both containers share `/var/log/auth` cleanly and `tailer` streams `auth-ok`.""",
                "break": """kubectl delete ns sidecar-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sidecar-c
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: auth-svc
  namespace: sidecar-c
spec:
  replicas: 1
  selector:
    matchLabels: {app: auth-svc}
  template:
    metadata:
      labels: {app: auth-svc}
    spec:
      containers:
      - name: auth
        image: busybox:1.36
        command: ["/bin/sh","-c","mkdir -p /var/log/auth; while true; do echo auth-ok >> /var/log/auth/events.log; sleep 3; done"]
        volumeMounts:
        - name: logvol
          mountPath: /var/log/auth
      - name: tailer
        image: busybox:1.36
        command: ["/bin/sh","-c","tail -n+1 -f /var/log/auth/events.log"]
        volumeMounts:
        - name: logvol
          mountPath: /wrong/path
      volumes:
      - name: logvol
        emptyDir: {}
EOF""",
                "checks": [
                    ("Deployment auth-svc is 1/1 Ready", "test \"$(kubectl --context=k8s-sec -n sidecar-c get deploy auth-svc -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                    ("Sidecar tailer outputs auth-ok", "kubectl --context=k8s-sec -n sidecar-c logs deploy/auth-svc -c tailer --tail=5 | grep -q auth-ok"),
                ],
                "hint": "Inspect `volumeMounts` on the `tailer` container in `deploy/auth-svc`.",
                "solution": "Change `tailer`'s `mountPath` from `/wrong/path` to `/var/log/auth` in `deploy/auth-svc`.",
            },
        },
    },

    "04": {
        "title": "Resource Allocation, Init Containers & Quotas",
        "domain": "Workloads (15%) — Q4 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: Deployment `cms-app` in namespace `res-a` has an initContainer and a main container.

Task:
1. Scale `cms-app` to `0`, then configure BOTH the init container (`init-setup`) and main container (`cms`) with identical resource requests & limits:
   - `requests`: `cpu: 100m`, `memory: 128Mi`
   - `limits`: `cpu: 100m`, `memory: 128Mi`
2. Scale `cms-app` back to `3` replicas and ensure all 3 are `Ready`.""",
                "break": """kubectl delete ns res-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns res-a
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cms-app
  namespace: res-a
spec:
  replicas: 1
  selector:
    matchLabels: {app: cms-app}
  template:
    metadata:
      labels: {app: cms-app}
    spec:
      initContainers:
      - name: init-setup
        image: busybox:1.36
        command: ["sh","-c","echo init-done"]
      containers:
      - name: cms
        image: nginx:alpine
EOF""",
                "checks": [
                    ("Deployment cms-app has 3/3 Ready replicas", "test \"$(kubectl --context=k8s-prod -n res-a get deploy cms-app -o jsonpath='{.status.readyReplicas}')\" = '3'"),
                    ("initContainer requests/limits set to 100m / 128Mi", "kubectl --context=k8s-prod -n res-a get deploy cms-app -o json | jq -e '.spec.template.spec.initContainers[0].resources | .requests.cpu==\"100m\" and .requests.memory==\"128Mi\" and .limits.cpu==\"100m\" and .limits.memory==\"128Mi\"'"),
                    ("Main container requests/limits set to 100m / 128Mi", "kubectl --context=k8s-prod -n res-a get deploy cms-app -o json | jq -e '.spec.template.spec.containers[0].resources | .requests.cpu==\"100m\" and .requests.memory==\"128Mi\" and .limits.cpu==\"100m\" and .limits.memory==\"128Mi\"'"),
                ],
                "hint": "Edit `deploy/cms-app` and add identical `resources: {requests: {cpu: 100m, memory: 128Mi}, limits: {cpu: 100m, memory: 128Mi}}` to both `initContainers[0]` and `containers[0]`, then scale to 3.",
                "solution": "k -n res-a scale deploy cms-app --replicas=0\nk -n res-a edit deploy cms-app  # add matching requests & limits to initContainers and containers\nk -n res-a scale deploy cms-app --replicas=3",
            },
            "B": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: Deployment `report-app` in namespace `res-b` is stuck in `Pending` due to over-allocated resources.

Task:
1. Fix `report-app` so both its initContainer and main container use:
   - `requests`: `cpu: 100m`, `memory: 64Mi`
   - `limits`: `cpu: 200m`, `memory: 128Mi`
2. Ensure `report-app` runs with `2/2 Ready` replicas.""",
                "break": """kubectl delete ns res-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns res-b
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-app
  namespace: res-b
spec:
  replicas: 2
  selector:
    matchLabels: {app: report-app}
  template:
    metadata:
      labels: {app: report-app}
    spec:
      initContainers:
      - name: prep
        image: busybox:1.36
        command: ["sh","-c","echo ok"]
        resources:
          requests: {cpu: "12", memory: "64Mi"}
          limits: {cpu: "12", memory: "128Mi"}
      containers:
      - name: app
        image: nginx:alpine
        resources:
          requests: {cpu: "12", memory: "64Mi"}
          limits: {cpu: "12", memory: "128Mi"}
EOF""",
                "checks": [
                    ("Deployment report-app is 2/2 Ready", "test \"$(kubectl --context=k8s-ops -n res-b get deploy report-app -o jsonpath='{.status.readyReplicas}')\" = '2'"),
                    ("Both init and main containers use 100m/64Mi req and 200m/128Mi lim", "kubectl --context=k8s-ops -n res-b get deploy report-app -o json | jq -e '.spec.template.spec.initContainers[0].resources.requests.cpu==\"100m\" and .spec.template.spec.containers[0].resources.limits.cpu==\"200m\"'"),
                ],
                "hint": "Edit `deploy/report-app` and reduce the `12` CPU requests/limits on both containers.",
                "solution": "Edit `deploy/report-app` in `res-b` to set `requests: {cpu: 100m, memory: 64Mi}` and `limits: {cpu: 200m, memory: 128Mi}` on both `prep` and `app`.",
            },
            "C": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: Namespace `res-c` enforces a strict `ResourceQuota`, and Deployment `worker-app` (2 replicas) currently has `0` pods created.

Task:
1. Inspect the `ResourceQuota` in namespace `res-c` and the ReplicaSet events for `worker-app`.
2. Update `worker-app` with valid CPU and memory requests & limits that fit cleanly inside the quota (do NOT delete the ResourceQuota).
3. Ensure `worker-app` reaches `2/2 Ready`.""",
                "break": """kubectl delete ns res-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns res-c
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-quota
  namespace: res-c
spec:
  hard:
    requests.cpu: "500m"
    limits.cpu: "1"
    requests.memory: "256Mi"
    limits.memory: "512Mi"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: worker-app
  namespace: res-c
spec:
  replicas: 2
  selector:
    matchLabels: {app: worker-app}
  template:
    metadata:
      labels: {app: worker-app}
    spec:
      containers:
      - name: worker
        image: nginx:alpine
EOF""",
                "checks": [
                    ("ResourceQuota team-quota is still present", "kubectl --context=k8s-prod -n res-c get quota team-quota"),
                    ("Deployment worker-app is 2/2 Ready", "test \"$(kubectl --context=k8s-prod -n res-c get deploy worker-app -o jsonpath='{.status.readyReplicas}')\" = '2'"),
                ],
                "hint": "When a ResourceQuota specifies CPU/memory, every container MUST declare `requests` and `limits`! Split `500m`/`256Mi` across 2 replicas (e.g., `100m`/`64Mi` req, `200m`/`128Mi` lim).",
                "solution": "Edit `deploy/worker-app` in `res-c` to add `resources: {requests: {cpu: 100m, memory: 64Mi}, limits: {cpu: 200m, memory: 128Mi}}`.",
            },
        },
    },

    "05": {
        "title": "HorizontalPodAutoscaler (HPA + Stabilization Window)",
        "domain": "Workloads (15%) — Q5 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: You need to configure autoscaling for `web-deploy` in namespace `hpa-a`.

Task:
Create a HorizontalPodAutoscaler (`autoscaling/v2`) named `web-hpa` in namespace `hpa-a` that:
1. Targets Deployment `web-deploy`.
2. Targets `50%` average CPU utilization.
3. Sets `minReplicas: 1` and `maxReplicas: 4`.
4. Configures a scaleDown `stabilizationWindowSeconds` of `30`.""",
                "break": """kubectl delete ns hpa-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns hpa-a
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-deploy
  namespace: hpa-a
spec:
  replicas: 1
  selector:
    matchLabels: {app: web}
  template:
    metadata:
      labels: {app: web}
    spec:
      containers:
      - name: web
        image: nginx:alpine
        resources:
          requests: {cpu: 50m, memory: 64Mi}
EOF""",
                "checks": [
                    ("HPA web-hpa targets web-deploy", "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o jsonpath='{.spec.scaleTargetRef.name}' | grep -qx web-deploy"),
                    ("minReplicas=1 and maxReplicas=4", "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o json | jq -e '.spec.minReplicas==1 and .spec.maxReplicas==4'"),
                    ("CPU averageUtilization=50", "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o json | jq -e '.spec.metrics[0].resource.target.averageUtilization==50'"),
                    ("scaleDown stabilizationWindowSeconds=30", "kubectl --context=k8s-ops -n hpa-a get hpa web-hpa -o json | jq -e '.spec.behavior.scaleDown.stabilizationWindowSeconds==30'"),
                ],
                "hint": "Generate base YAML with `k -n hpa-a autoscale deploy web-deploy --name=web-hpa --cpu-percent=50 --min=1 --max=4 --dry-run=client -o yaml > hpa.yaml`, then add `behavior.scaleDown.stabilizationWindowSeconds: 30`.",
                "solution": "Use `autoscaling/v2` HPA YAML with `minReplicas: 1`, `maxReplicas: 4`, CPU `averageUtilization: 50`, and `behavior.scaleDown.stabilizationWindowSeconds: 30`.",
            },
            "B": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: You need to configure autoscaling for `api-deploy` in namespace `hpa-b`.

Task:
Create an HPA named `api-hpa` in namespace `hpa-b` (`autoscaling/v2`) that:
1. Targets Deployment `api-deploy`.
2. Targets `70%` average CPU utilization.
3. Sets `minReplicas: 2` and `maxReplicas: 6`.
4. Configures a scaleDown `stabilizationWindowSeconds` of `60`.""",
                "break": """kubectl delete ns hpa-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns hpa-b
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-deploy
  namespace: hpa-b
spec:
  replicas: 2
  selector:
    matchLabels: {app: api}
  template:
    metadata:
      labels: {app: api}
    spec:
      containers:
      - name: api
        image: nginx:alpine
        resources:
          requests: {cpu: 50m, memory: 64Mi}
EOF""",
                "checks": [
                    ("HPA api-hpa targets api-deploy", "kubectl --context=k8s-prod -n hpa-b get hpa api-hpa -o jsonpath='{.spec.scaleTargetRef.name}' | grep -qx api-deploy"),
                    ("minReplicas=2, maxReplicas=6, CPU=70%", "kubectl --context=k8s-prod -n hpa-b get hpa api-hpa -o json | jq -e '.spec.minReplicas==2 and .spec.maxReplicas==6 and .spec.metrics[0].resource.target.averageUtilization==70'"),
                    ("scaleDown stabilizationWindowSeconds=60", "kubectl --context=k8s-prod -n hpa-b get hpa api-hpa -o json | jq -e '.spec.behavior.scaleDown.stabilizationWindowSeconds==60'"),
                ],
                "hint": "Generate with `k -n hpa-b autoscale deploy api-deploy --name=api-hpa --cpu-percent=70 --min=2 --max=6 --dry-run=client -o yaml > hpa.yaml` and add `behavior.scaleDown.stabilizationWindowSeconds: 60`.",
                "solution": "Create `autoscaling/v2` HPA `api-hpa` in `hpa-b` targeting `api-deploy` with min 2, max 6, CPU 70%, and downscale stabilizationWindowSeconds 60.",
            },
            "C": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: Existing HPA `broken-hpa` in namespace `hpa-c` is misconfigured and cannot read metrics.

Task:
Inspect `broken-hpa` and Deployment `calc-deploy` in namespace `hpa-c`, and fix `broken-hpa` so it:
1. Targets Deployment `calc-deploy`.
2. Uses `60%` CPU target, `minReplicas: 1`, `maxReplicas: 5`.
3. Uses scaleDown `stabilizationWindowSeconds: 45`.""",
                "break": """kubectl delete ns hpa-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns hpa-c
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: calc-deploy
  namespace: hpa-c
spec:
  replicas: 1
  selector:
    matchLabels: {app: calc}
  template:
    metadata:
      labels: {app: calc}
    spec:
      containers:
      - name: calc
        image: nginx:alpine
        resources:
          requests: {cpu: 50m, memory: 64Mi}
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: broken-hpa
  namespace: hpa-c
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: wrong-deploy-name
  minReplicas: 1
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 90
EOF""",
                "checks": [
                    ("HPA broken-hpa targets calc-deploy", "kubectl --context=k8s-ops -n hpa-c get hpa broken-hpa -o jsonpath='{.spec.scaleTargetRef.name}' | grep -qx calc-deploy"),
                    ("CPU=60%, min=1, max=5, stabilization=45", "kubectl --context=k8s-ops -n hpa-c get hpa broken-hpa -o json | jq -e '.spec.minReplicas==1 and .spec.maxReplicas==5 and .spec.metrics[0].resource.target.averageUtilization==60 and .spec.behavior.scaleDown.stabilizationWindowSeconds==45'"),
                ],
                "hint": "Edit `hpa/broken-hpa` in `hpa-c`: fix `scaleTargetRef.name`, `maxReplicas`, `averageUtilization`, and add `behavior.scaleDown.stabilizationWindowSeconds: 45`.",
                "solution": "k -n hpa-c edit hpa broken-hpa  # set target=calc-deploy, maxReplicas=5, averageUtilization=60, behavior.scaleDown.stabilizationWindowSeconds=45",
            },
        },
    },

    "06": {
        "title": "CRDs Inspection, `kubectl explain` & Custom Resources",
        "domain": "Cluster Architecture (25%) — Q6 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-edge", "ssh": "none",
                "prompt": """Context: You are auditing Gateway API Custom Resource Definitions on the cluster.

Task:
1. List all CRDs belonging to `gateway.networking.k8s.io` and save the output to `/tmp/gw-crds.txt`.
2. Using `kubectl explain`, extract the documentation for `httproute.spec.rules` and save it to `/tmp/httproute-rules.txt`.""",
                "break": "rm -f /tmp/gw-crds.txt /tmp/httproute-rules.txt",
                "checks": [
                    ("/tmp/gw-crds.txt contains gateway.networking.k8s.io CRDs", "grep -q 'httproutes.gateway.networking.k8s.io' /tmp/gw-crds.txt && grep -q 'gateways.gateway.networking.k8s.io' /tmp/gw-crds.txt"),
                    ("/tmp/httproute-rules.txt contains explain output for rules", "grep -qi 'backendRefs' /tmp/httproute-rules.txt"),
                ],
                "hint": "Run `k get crd | grep gateway.networking.k8s.io > /tmp/gw-crds.txt` and `k explain httproute.spec.rules > /tmp/httproute-rules.txt`.",
                "solution": "k get crd | grep gateway.networking.k8s.io > /tmp/gw-crds.txt\nk explain httproute.spec.rules > /tmp/httproute-rules.txt",
            },
            "B": {
                "ctx": "k8s-net", "ssh": "none",
                "prompt": """Context: You are inspecting installed CNI and Gateway CRDs.

Task:
1. Save a list of all CRDs containing `projectcalico.org` to `/tmp/calico-crds.txt`.
2. Save the `kubectl explain` documentation for `gateway.spec.listeners` to `/tmp/gw-listeners.txt`.""",
                "break": "rm -f /tmp/calico-crds.txt /tmp/gw-listeners.txt",
                "checks": [
                    ("/tmp/calico-crds.txt contains Calico CRDs", "grep -q 'crd.projectcalico.org' /tmp/calico-crds.txt"),
                    ("/tmp/gw-listeners.txt contains gateway.spec.listeners docs", "grep -qi 'hostname' /tmp/gw-listeners.txt && grep -qi 'protocol' /tmp/gw-listeners.txt"),
                ],
                "hint": "Use `k get crd | grep projectcalico.org > /tmp/calico-crds.txt` and `k explain gateway.spec.listeners > /tmp/gw-listeners.txt`.",
                "solution": "k get crd | grep projectcalico.org > /tmp/calico-crds.txt\nk explain gateway.spec.listeners > /tmp/gw-listeners.txt",
            },
            "C": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: A custom CRD `widgets.cka.io` has been installed on the cluster.

Task:
1. Inspect the `Widget` schema using `kubectl explain widget.spec`.
2. Create a `Widget` resource named `prod-widget` in namespace `crd-c` with `size: "large"` and `replicas: 3`.""",
                "break": """kubectl delete ns crd-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns crd-c
cat <<'EOF' | kubectl apply -f -
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.cka.io
spec:
  group: cka.io
  scope: Namespaced
  names:
    plural: widgets
    singular: widget
    kind: Widget
  versions:
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            required: ["size", "replicas"]
            properties:
              size:
                type: string
                enum: ["small", "medium", "large"]
              replicas:
                type: integer
EOF""",
                "checks": [
                    ("Widget prod-widget exists in crd-c with size=large and replicas=3", "kubectl --context=k8s-ops -n crd-c get widget prod-widget -o json | jq -e '.spec.size==\"large\" and .spec.replicas==3'"),
                ],
                "hint": "Check `k explain widget.spec` and apply a manifest with `apiVersion: cka.io/v1`, `kind: Widget`, `metadata: {name: prod-widget, namespace: crd-c}`, `spec: {size: large, replicas: 3}`.",
                "solution": "Apply YAML with `apiVersion: cka.io/v1`, `kind: Widget`, `metadata.name: prod-widget`, `metadata.namespace: crd-c`, `spec: {size: large, replicas: 3}`.",
            },
        },
    },

    "07": {
        "title": "PriorityClass Creation & Deployment Patching",
        "domain": "Workloads & Scheduling (15%) — Q7 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: Deployment `logger-a` is running in namespace `prio-a`. Several user-defined PriorityClasses already exist on the cluster.

Task:
1. Find the highest existing **user-defined** PriorityClass value (ignore built-in `system-*` PriorityClasses).
2. Create a new PriorityClass named `high-priority-a` with a value **exactly 1 less** than that highest user-defined PriorityClass.
3. Patch Deployment `logger-a` in `prio-a` to use `priorityClassName: high-priority-a`.""",
                "break": """kubectl delete ns prio-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pc user-low user-top high-priority-a --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns prio-a
kubectl create priorityclass user-low --value=1000
kubectl create priorityclass user-top --value=50000
kubectl -n prio-a create deploy logger-a --image=nginx:alpine""",
                "checks": [
                    ("PriorityClass high-priority-a has value 49999", "test \"$(kubectl --context=k8s-ops get pc high-priority-a -o jsonpath='{.value}')\" = '49999'"),
                    ("Deployment logger-a uses high-priority-a", "kubectl --context=k8s-ops -n prio-a get deploy logger-a -o jsonpath='{.spec.template.spec.priorityClassName}' | grep -qx high-priority-a"),
                    ("Deployment logger-a is 1/1 Ready", "test \"$(kubectl --context=k8s-ops -n prio-a get deploy logger-a -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                ],
                "hint": "Run `k get pc` (ignore `system-*`), create `high-priority-a` with `--value=49999`, then patch `deploy/logger-a`.",
                "solution": "k create priorityclass high-priority-a --value=49999\nk -n prio-a patch deploy logger-a -p '{\"spec\":{\"template\":{\"spec\":{\"priorityClassName\":\"high-priority-a\"}}}}'",
            },
            "B": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: Deployment `logger-b` runs in namespace `prio-b`.

Task:
1. Create a PriorityClass named `critical-nonpreempt` with value **1 less** than the highest user-defined PriorityClass (ignore `system-*`) and `preemptionPolicy: Never`.
2. Patch Deployment `logger-b` in `prio-b` to use `critical-nonpreempt`.""",
                "break": """kubectl delete ns prio-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pc user-low user-top user-max critical-nonpreempt --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns prio-b
kubectl create priorityclass user-max --value=80000
kubectl -n prio-b create deploy logger-b --image=nginx:alpine""",
                "checks": [
                    ("PriorityClass critical-nonpreempt has value 79999 and preemptionPolicy=Never", "kubectl --context=k8s-prod get pc critical-nonpreempt -o json | jq -e '.value==79999 and .preemptionPolicy==\"Never\"'"),
                    ("Deployment logger-b uses critical-nonpreempt and is Ready", "kubectl --context=k8s-prod -n prio-b get deploy logger-b -o jsonpath='{.spec.template.spec.priorityClassName}' | grep -qx critical-nonpreempt && test \"$(kubectl --context=k8s-prod -n prio-b get deploy logger-b -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                ],
                "hint": "Check `k get pc` → `user-max` is `80000`, so create `critical-nonpreempt` with `--value=79999 --preemption-policy=Never`.",
                "solution": "k create priorityclass critical-nonpreempt --value=79999 --preemption-policy=Never\nk -n prio-b patch deploy logger-b -p '{\"spec\":{\"template\":{\"spec\":{\"priorityClassName\":\"critical-nonpreempt\"}}}}'",
            },
            "C": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: Deployment `logger-c` in namespace `prio-c` has `0/2` pods created.

Task:
1. Investigate why ReplicaSet events for `logger-c` are failing to create pods.
2. Create the missing PriorityClass with value `25000` so `logger-c` recovers cleanly to `2/2 Ready`.""",
                "break": """kubectl delete ns prio-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl delete pc tier-gold --ignore-not-found >/dev/null 2>&1 || true
kubectl create ns prio-c
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: logger-c
  namespace: prio-c
spec:
  replicas: 2
  selector:
    matchLabels: {app: logger-c}
  template:
    metadata:
      labels: {app: logger-c}
    spec:
      priorityClassName: tier-gold
      containers:
      - name: app
        image: nginx:alpine
EOF""",
                "checks": [
                    ("PriorityClass tier-gold exists with value 25000", "test \"$(kubectl --context=k8s-ops get pc tier-gold -o jsonpath='{.value}')\" = '25000'"),
                    ("Deployment logger-c is 2/2 Ready", "test \"$(kubectl --context=k8s-ops -n prio-c get deploy logger-c -o jsonpath='{.status.readyReplicas}')\" = '2'"),
                ],
                "hint": "Check `k -n prio-c describe rs`—it complains `no PriorityClass with name tier-gold was found`.",
                "solution": "k create priorityclass tier-gold --value=25000",
            },
        },
    },

    "08": {
        "title": "Taints, Tolerations & Node Affinity",
        "domain": "Workloads & Scheduling (15%) — Q10 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: You need to isolate worker node `cka-w2` for team alpha workloads.

Task:
1. Add a taint to `cka-w2`: `team=alpha:NoSchedule`.
2. Create a Pod named `alpha-pod` (`nginx:alpine`) in namespace `sched-a` with the matching toleration AND ensure it is scheduled on `cka-w2`.""",
                "break": """kubectl delete ns sched-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl taint node cka-w2 team- >/dev/null 2>&1 || true
kubectl create ns sched-a""",
                "checks": [
                    ("Node cka-w2 has taint team=alpha:NoSchedule", "kubectl --context=k8s-prod get node cka-w2 -o json | jq -e '.spec.taints[] | select(.key==\"team\" and .value==\"alpha\" and .effect==\"NoSchedule\")'"),
                    ("Pod alpha-pod is Running on cka-w2", "kubectl --context=k8s-prod -n sched-a get pod alpha-pod -o json | jq -e '.status.phase==\"Running\" and .spec.nodeName==\"cka-w2\"'"),
                ],
                "hint": "Taint with `k taint node cka-w2 team=alpha:NoSchedule`, then add matching `tolerations` and `nodeName: cka-w2` (or `nodeSelector`) to `alpha-pod`.",
                "solution": "k taint node cka-w2 team=alpha:NoSchedule\n# Create pod alpha-pod in sched-a with toleration team=alpha:NoSchedule and nodeName: cka-w2",
            },
            "B": {
                "ctx": "k8s-ops", "ssh": "none",
                "prompt": """Context: Worker node `cka-w1` has taint `tier=gpu:NoExecute` and label `hw=gpu`. Deployment `ml-worker` in namespace `sched-b` is stuck `Pending`.

Task:
1. Do NOT remove the taint on `cka-w1`.
2. Fix Deployment `ml-worker` in `sched-b` so both replicas (`2/2`) run on `cka-w1`.""",
                "break": """kubectl delete ns sched-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns sched-b
kubectl taint node cka-w1 tier=gpu:NoExecute --overwrite
kubectl label node cka-w1 hw=gpu --overwrite
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ml-worker
  namespace: sched-b
spec:
  replicas: 2
  selector:
    matchLabels: {app: ml-worker}
  template:
    metadata:
      labels: {app: ml-worker}
    spec:
      nodeSelector:
        hw: gpu
      containers:
      - name: worker
        image: nginx:alpine
EOF""",
                "checks": [
                    ("Taint tier=gpu:NoExecute still present on cka-w1", "kubectl --context=k8s-ops get node cka-w1 -o json | jq -e '.spec.taints[] | select(.key==\"tier\" and .value==\"gpu\" and .effect==\"NoExecute\")'"),
                    ("Deployment ml-worker has 2/2 Ready pods on cka-w1", "test \"$(kubectl --context=k8s-ops -n sched-b get pods -l app=ml-worker -o wide --no-headers | awk '$3==\"Running\" && $7==\"cka-w1\"' | wc -l | tr -d ' ')\" = '2'"),
                ],
                "hint": "Add a toleration for `key: tier, operator: Equal, value: gpu, effect: NoExecute` in `deploy/ml-worker`.",
                "solution": "Edit `deploy/ml-worker` in `sched-b` and add toleration `{key: tier, operator: Equal, value: gpu, effect: NoExecute}`.",
            },
            "C": {
                "ctx": "k8s-prod", "ssh": "none",
                "prompt": """Context: You want Deployment `cache-app` in namespace `sched-c` to run only on nodes with NVMe storage.

Task:
1. Label worker node `cka-w2` with `disktype=nvme`.
2. Update Deployment `cache-app` in `sched-c` to use **required** `nodeAffinity` (`requiredDuringSchedulingIgnoredDuringExecution`) matching `disktype In [nvme]`.
3. Verify both replicas (`2/2`) run on `cka-w2`.""",
                "break": """kubectl delete ns sched-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl label node cka-w2 disktype- >/dev/null 2>&1 || true
kubectl taint node cka-w2 team- >/dev/null 2>&1 || true
kubectl create ns sched-c
kubectl -n sched-c create deploy cache-app --image=nginx:alpine --replicas=2""",
                "checks": [
                    ("Node cka-w2 has label disktype=nvme", "kubectl --context=k8s-prod get node cka-w2 -o jsonpath='{.metadata.labels.disktype}' | grep -qx nvme"),
                    ("Deployment cache-app uses required nodeAffinity for disktype=nvme", "kubectl --context=k8s-prod -n sched-c get deploy cache-app -o json | jq -e '.spec.template.spec.affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution.nodeSelectorTerms[].matchExpressions[] | select(.key==\"disktype\" and .operator==\"In\" and (.values | index(\"nvme\")))'"),
                    ("Both cache-app pods are Running on cka-w2", "test \"$(kubectl --context=k8s-prod -n sched-c get pods -l app=cache-app -o wide --no-headers | awk '$3==\"Running\" && $7==\"cka-w2\"' | wc -l | tr -d ' ')\" = '2'"),
                ],
                "hint": "Label `cka-w2` with `k label node cka-w2 disktype=nvme`, then add `affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` from `kubernetes.io/docs`.",
                "solution": "k label node cka-w2 disktype=nvme\n# Edit deploy/cache-app to add requiredDuringSchedulingIgnoredDuringExecution nodeAffinity for disktype In [nvme]",
            },
        },
    },

    "09": {
        "title": "Gateway API: Ingress Migration & Multi-Path Routing",
        "domain": "Services & Networking (20%) — Q11 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-edge", "ssh": "none",
                "prompt": """Context: Namespace `gw-a` has an existing HTTPS Ingress named `shop-ing` and a GatewayClass named `nginx-class`.

Task:
Migrate `shop-ing` to the Gateway API in namespace `gw-a`:
1. Create Gateway `shop-gw` (`gatewayClassName: nginx-class`) for hostname `shop.cka.local` preserving the HTTPS port `443` and TLS Secret from `shop-ing`.
2. Create HTTPRoute `shop-route` attached to `shop-gw` for hostname `shop.cka.local` preserving the path prefix and backend Service/port from `shop-ing`.""",
                "break": """kubectl delete ns gw-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns gw-a
cat <<'EOF' | kubectl apply -f -
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: nginx-class
spec:
  controllerName: example.io/nginx-gateway
---
apiVersion: v1
kind: Service
metadata:
  name: shop-svc
  namespace: gw-a
spec:
  selector: {app: shop}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-ing
  namespace: gw-a
spec:
  tls:
  - hosts: ["shop.cka.local"]
    secretName: shop-tls
  rules:
  - host: shop.cka.local
    http:
      paths:
      - path: /api
        pathType: Prefix
        backend:
          service:
            name: shop-svc
            port: {number: 80}
EOF""",
                "checks": [
                    ("Gateway shop-gw uses nginx-class, HTTPS 443, TLS secret shop-tls", "kubectl --context=k8s-edge -n gw-a get gw shop-gw -o json | jq -e '.spec.gatewayClassName==\"nginx-class\" and .spec.listeners[0].protocol==\"HTTPS\" and .spec.listeners[0].port==443 and .spec.listeners[0].tls.certificateRefs[0].name==\"shop-tls\"'"),
                    ("HTTPRoute shop-route attaches to shop-gw for shop.cka.local", "kubectl --context=k8s-edge -n gw-a get httproute shop-route -o json | jq -e '.spec.parentRefs[0].name==\"shop-gw\" and .spec.hostnames[0]==\"shop.cka.local\"'"),
                    ("HTTPRoute shop-route maps /api -> shop-svc:80", "kubectl --context=k8s-edge -n gw-a get httproute shop-route -o json | jq -e '.spec.rules[0].matches[0].path.value==\"/api\" and .spec.rules[0].backendRefs[0].name==\"shop-svc\" and .spec.rules[0].backendRefs[0].port==80'"),
                ],
                "hint": "Inspect `k -n gw-a get ingress shop-ing -o yaml` first to see secret `shop-tls` and path `/api` -> `shop-svc:80`.",
                "solution": "Create `Gateway/shop-gw` (`nginx-class`, HTTPS 443, `tls.mode: Terminate`, `certificateRefs: [{name: shop-tls}]`) and `HTTPRoute/shop-route` (`parentRefs: [{name: shop-gw}]`, `hostnames: [shop.cka.local]`, `/api` -> `shop-svc:80`).",
            },
            "B": {
                "ctx": "k8s-edge", "ssh": "none",
                "prompt": """Context: You need multi-path HTTP routing via Gateway API in namespace `gw-b` using existing GatewayClass `nginx-class`.

Task:
1. Create Gateway `portal-gw` in `gw-b` (`gatewayClassName: nginx-class`) listening on HTTP port `80` for hostname `portal.cka.local`.
2. Create HTTPRoute `portal-route` in `gw-b` attached to `portal-gw` for `portal.cka.local` with two PathPrefix rules:
   - `/v1` → Service `svc-v1` port `80`
   - `/v2` → Service `svc-v2` port `8080`""",
                "break": """kubectl delete ns gw-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns gw-b
cat <<'EOF' | kubectl apply -f -
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: nginx-class
spec:
  controllerName: example.io/nginx-gateway
---
apiVersion: v1
kind: Service
metadata:
  name: svc-v1
  namespace: gw-b
spec:
  selector: {app: v1}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: v1
kind: Service
metadata:
  name: svc-v2
  namespace: gw-b
spec:
  selector: {app: v2}
  ports: [{port: 8080, targetPort: 80}]
EOF""",
                "checks": [
                    ("Gateway portal-gw listens HTTP 80 on nginx-class", "kubectl --context=k8s-edge -n gw-b get gw portal-gw -o json | jq -e '.spec.gatewayClassName==\"nginx-class\" and .spec.listeners[0].protocol==\"HTTP\" and .spec.listeners[0].port==80'"),
                    ("HTTPRoute portal-route attaches to portal-gw for portal.cka.local", "kubectl --context=k8s-edge -n gw-b get httproute portal-route -o json | jq -e '.spec.parentRefs[0].name==\"portal-gw\" and .spec.hostnames[0]==\"portal.cka.local\"'"),
                    ("Routes /v1 -> svc-v1:80 and /v2 -> svc-v2:8080", "kubectl --context=k8s-edge -n gw-b get httproute portal-route -o json | jq -e '(.spec.rules[] | select(.matches[0].path.value==\"/v1\") | .backendRefs[0] | .name==\"svc-v1\" and .port==80) and (.spec.rules[] | select(.matches[0].path.value==\"/v2\") | .backendRefs[0] | .name==\"svc-v2\" and .port==8080)'"),
                ],
                "hint": "Use two entries under `spec.rules:` in `HTTPRoute`, one for `/v1` (`svc-v1:80`) and one for `/v2` (`svc-v2:8080`).",
                "solution": "Create `Gateway/portal-gw` (HTTP 80, `nginx-class`) and `HTTPRoute/portal-route` with two `PathPrefix` rules (`/v1` -> `svc-v1:80`, `/v2` -> `svc-v2:8080`).",
            },
            "C": {
                "ctx": "k8s-edge", "ssh": "none",
                "prompt": """Context: A teammate attempted to migrate Ingress `legacy-web` in namespace `gw-c` to Gateway `broken-gw` and HTTPRoute `broken-route`, but left several configuration mistakes.

Task:
Compare `legacy-web` against `broken-gw` and `broken-route` in `gw-c`, and fix both Gateway API resources so they accurately match `legacy-web` and GatewayClass `nginx-class`.""",
                "break": """kubectl delete ns gw-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns gw-c
cat <<'EOF' | kubectl apply -f -
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: nginx-class
spec:
  controllerName: example.io/nginx-gateway
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: legacy-web
  namespace: gw-c
spec:
  tls:
  - hosts: ["web.cka.local"]
    secretName: web-cert-tls
  rules:
  - host: web.cka.local
    http:
      paths:
      - path: /app
        pathType: Prefix
        backend:
          service:
            name: web-backend
            port: {number: 80}
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: broken-gw
  namespace: gw-c
spec:
  gatewayClassName: wrong-class
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    hostname: web.cka.local
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: wrong-secret
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: broken-route
  namespace: gw-c
spec:
  parentRefs:
  - name: broken-gw
  hostnames: ["wrong.cka.local"]
  rules:
  - matches:
    - path: {type: PathPrefix, value: /app}
    backendRefs:
    - name: web-backend
      port: 8080
EOF""",
                "checks": [
                    ("Gateway broken-gw uses nginx-class and secret web-cert-tls", "kubectl --context=k8s-edge -n gw-c get gw broken-gw -o json | jq -e '.spec.gatewayClassName==\"nginx-class\" and .spec.listeners[0].tls.certificateRefs[0].name==\"web-cert-tls\"'"),
                    ("HTTPRoute broken-route uses web.cka.local and port 80", "kubectl --context=k8s-edge -n gw-c get httproute broken-route -o json | jq -e '.spec.hostnames[0]==\"web.cka.local\" and .spec.rules[0].backendRefs[0].port==80'"),
                ],
                "hint": "Fix 4 fields: `gatewayClassName: nginx-class`, `certificateRefs[0].name: web-cert-tls`, `hostnames: [web.cka.local]`, and `backendRefs[0].port: 80`.",
                "solution": "Edit `gw/broken-gw` (`nginx-class`, `web-cert-tls`) and `httproute/broken-route` (`web.cka.local`, port `80`).",
            },
        },
    },

    "10": {
        "title": "NetworkPolicies: Cross-NS Ingress, Egress DNS & Repair",
        "domain": "Services & Networking (20%) — Q13 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-net", "ssh": "none",
                "prompt": """Context: Namespace `be-a` has a `deny-all` ingress policy protecting Deployment `db` (`app=db`, port 80).

Task:
Create a least-privilege NetworkPolicy named `allow-fe-to-db` in namespace `be-a` that allows ONLY pods labeled `app=web` in namespace `fe-a` to reach pods labeled `app=db` in `be-a` on TCP port `80` (pods in namespace `other-a` must remain blocked).""",
                "break": """kubectl delete ns fe-a be-a other-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns fe-a && kubectl create ns be-a && kubectl create ns other-a
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: db
  namespace: be-a
spec:
  replicas: 1
  selector: {matchLabels: {app: db}}
  template:
    metadata: {labels: {app: db}}
    spec:
      containers:
      - name: db
        image: nginx:alpine
        ports: [{containerPort: 80}]
---
apiVersion: v1
kind: Service
metadata:
  name: db-svc
  namespace: be-a
spec:
  selector: {app: db}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: be-a
spec:
  podSelector: {}
  policyTypes: [Ingress]
---
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: fe-a
  labels: {app: web}
spec:
  containers:
  - name: curl
    image: curlimages/curl:8.11.1
    command: ["sleep","3600"]
---
apiVersion: v1
kind: Pod
metadata:
  name: rogue
  namespace: other-a
  labels: {app: web}
spec:
  containers:
  - name: curl
    image: curlimages/curl:8.11.1
    command: ["sleep","3600"]
EOF""",
                "checks": [
                    ("NetworkPolicy allow-fe-to-db exists in be-a", "kubectl --context=k8s-net -n be-a get netpol allow-fe-to-db"),
                    ("fe-a/web reaches db-svc.be-a on port 80 (HTTP 200)", "kubectl --context=k8s-net -n fe-a exec web -- curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://db-svc.be-a.svc.cluster.local:80 | grep -qx 200"),
                    ("other-a/rogue is BLOCKED from db-svc.be-a", "! kubectl --context=k8s-net -n other-a exec rogue -- curl -s --max-time 3 http://db-svc.be-a.svc.cluster.local:80"),
                ],
                "hint": "Use a SINGLE `from:` item combining BOTH `namespaceSelector: {matchLabels: {kubernetes.io/metadata.name: fe-a}}` AND `podSelector: {matchLabels: {app: web}}` (no extra `-` between them!).",
                "solution": "Create `allow-fe-to-db` in `be-a` with `ingress[0].from[0]` having both `namespaceSelector` (`kubernetes.io/metadata.name: fe-a`) and `podSelector` (`app: web`) on TCP port `80`.",
            },
            "B": {
                "ctx": "k8s-net", "ssh": "none",
                "prompt": """Context: Namespace `np-b` has `deny-all-egress` blocking all outbound traffic.

Task:
Create a NetworkPolicy named `allow-client-egress` in `np-b` so pod `client` (`app=client`) can resolve DNS and get HTTP 200 from `http://api-svc.np-b.svc.cluster.local:80`, while external internet egress (e.g. `1.1.1.1`) stays blocked. Do NOT delete `deny-all-egress`.""",
                "break": """kubectl delete ns np-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns np-b
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: np-b
spec:
  replicas: 1
  selector: {matchLabels: {app: api}}
  template:
    metadata: {labels: {app: api}}
    spec:
      containers:
      - name: api
        image: nginx:alpine
        ports: [{containerPort: 80}]
---
apiVersion: v1
kind: Service
metadata:
  name: api-svc
  namespace: np-b
spec:
  selector: {app: api}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: v1
kind: Pod
metadata:
  name: client
  namespace: np-b
  labels: {app: client}
spec:
  containers:
  - name: c
    image: curlimages/curl:8.11.1
    command: ["sleep","3600"]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: np-b
spec:
  podSelector: {}
  policyTypes: [Egress]
EOF""",
                "checks": [
                    ("deny-all-egress still exists", "kubectl --context=k8s-net -n np-b get netpol deny-all-egress"),
                    ("client reaches api-svc.np-b via DNS (HTTP 200)", "kubectl --context=k8s-net -n np-b exec client -- curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://api-svc.np-b.svc.cluster.local:80 | grep -qx 200"),
                    ("client is still blocked from 1.1.1.1", "! kubectl --context=k8s-net -n np-b exec client -- curl -s --max-time 3 http://1.1.1.1"),
                ],
                "hint": "Allow egress to `kube-system` on UDP/TCP 53 (CoreDNS) AND to `podSelector: {app: api}` on TCP 80.",
                "solution": "Create `allow-client-egress` in `np-b` for `app=client` allowing egress to `namespaceSelector: {kubernetes.io/metadata.name: kube-system}` UDP/TCP 53 and `podSelector: {app: api}` TCP 80.",
            },
            "C": {
                "ctx": "k8s-net", "ssh": "none",
                "prompt": """Context: In namespace `np-c`, pod `frontend` cannot reach `http://backend-svc:80` because NetworkPolicy `allow-app` is misconfigured.

Task:
Fix NetworkPolicy `allow-app` in `np-c` so `frontend` (`role=fe`) gets HTTP 200 from `backend-svc:80`, while pod `rogue` (`role=other`) remains blocked.""",
                "break": """kubectl delete ns np-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns np-c
cat <<'EOF' | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
  namespace: np-c
spec:
  replicas: 1
  selector: {matchLabels: {app: backend}}
  template:
    metadata: {labels: {app: backend}}
    spec:
      containers:
      - name: b
        image: nginx:alpine
        ports: [{containerPort: 80}]
---
apiVersion: v1
kind: Service
metadata:
  name: backend-svc
  namespace: np-c
spec:
  selector: {app: backend}
  ports: [{port: 80, targetPort: 80}]
---
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  namespace: np-c
  labels: {role: fe}
spec:
  containers:
  - name: c
    image: curlimages/curl:8.11.1
    command: ["sleep","3600"]
---
apiVersion: v1
kind: Pod
metadata:
  name: rogue
  namespace: np-c
  labels: {role: other}
spec:
  containers:
  - name: c
    image: curlimages/curl:8.11.1
    command: ["sleep","3600"]
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-app
  namespace: np-c
spec:
  podSelector: {matchLabels: {app: backend}}
  policyTypes: [Ingress]
  ingress:
  - from:
    - podSelector: {matchLabels: {role: wrong-fe}}
    ports:
    - protocol: TCP
      port: 8080
EOF""",
                "checks": [
                    ("frontend gets HTTP 200 from backend-svc:80", "kubectl --context=k8s-net -n np-c exec frontend -- curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://backend-svc:80 | grep -qx 200"),
                    ("rogue remains BLOCKED from backend-svc:80", "! kubectl --context=k8s-net -n np-c exec rogue -- curl -s --max-time 3 http://backend-svc:80"),
                ],
                "hint": "Edit `netpol/allow-app` in `np-c`: change `role: wrong-fe` -> `role: fe` and port `8080` -> `80`.",
                "solution": "k -n np-c edit netpol allow-app  # set role: fe and port: 80",
            },
        },
    },

    "11": {
        "title": "TLS Configuration (TLSv1.3 Only vs Adding TLSv1.3)",
        "domain": "Security & Networking — Q17 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-sec", "ssh": "none",
                "prompt": """Context: Deployment `nginx-tls` in namespace `tls-a` mounts nginx config from ConfigMap `nginx-tls-cm` and currently supports `TLSv1.2` and `TLSv1.3`.

Task:
1. Update ConfigMap `nginx-tls-cm` in `tls-a` so nginx supports **ONLY `TLSv1.3`** (disable `TLSv1.2`).
2. Restart Deployment `nginx-tls` so the new config takes effect.
3. Verify using a curl pod that `--tls-max 1.2` FAILS and `--tlsv1.3` SUCCEEDS against `https://nginx-tls-svc.tls-a.svc.cluster.local:443`.""",
                "break": """kubectl delete ns tls-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns tls-a
openssl req -x509 -nodes -days 30 -newkey rsa:2048 -keyout /tmp/tls-a.key -out /tmp/tls-a.crt -subj "/CN=nginx-tls-svc.tls-a.svc.cluster.local" >/dev/null 2>&1
kubectl -n tls-a create secret tls tls-cert --cert=/tmp/tls-a.crt --key=/tmp/tls-a.key
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: nginx-tls-cm
  namespace: tls-a
data:
  default.conf: |
    server {
      listen 443 ssl;
      ssl_certificate /etc/nginx/ssl/tls.crt;
      ssl_certificate_key /etc/nginx/ssl/tls.key;
      ssl_protocols TLSv1.2 TLSv1.3;
      location / { return 200 "tls-ok\n"; }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-tls
  namespace: tls-a
spec:
  replicas: 1
  selector: {matchLabels: {app: nginx-tls}}
  template:
    metadata: {labels: {app: nginx-tls}}
    spec:
      containers:
      - name: nginx
        image: nginx:alpine
        ports: [{containerPort: 443}]
        volumeMounts:
        - {name: cfg, mountPath: /etc/nginx/conf.d}
        - {name: cert, mountPath: /etc/nginx/ssl}
      volumes:
      - {name: cfg, configMap: {name: nginx-tls-cm}}
      - {name: cert, secret: {secretName: tls-cert}}
---
apiVersion: v1
kind: Service
metadata:
  name: nginx-tls-svc
  namespace: tls-a
spec:
  selector: {app: nginx-tls}
  ports: [{port: 443, targetPort: 443}]
EOF""",
                "checks": [
                    ("ConfigMap uses TLSv1.3 without TLSv1.2", "kubectl --context=k8s-sec -n tls-a get cm nginx-tls-cm -o yaml | grep -q 'TLSv1.3' && ! kubectl --context=k8s-sec -n tls-a get cm nginx-tls-cm -o yaml | grep -q 'TLSv1.2'"),
                    ("TLSv1.3 succeeds and TLSv1.2 fails against nginx-tls-svc", "kubectl --context=k8s-sec -n tls-a run tls-chk-a --rm -i --restart=Never --image=curlimages/curl:8.11.1 -- sh -c 'curl -sk --tlsv1.3 --max-time 5 https://nginx-tls-svc:443 | grep -q tls-ok && ! curl -sk --tls-max 1.2 --max-time 4 https://nginx-tls-svc:443'"),
                ],
                "hint": "Edit `cm/nginx-tls-cm` to `ssl_protocols TLSv1.3;` and run `k -n tls-a rollout restart deploy nginx-tls`!",
                "solution": "k -n tls-a edit cm nginx-tls-cm  # change ssl_protocols to TLSv1.3;\nk -n tls-a rollout restart deploy nginx-tls",
            },
            "B": {
                "ctx": "k8s-sec", "ssh": "none",
                "prompt": """Context: Deployment `nginx-tls` in namespace `tls-b` currently supports ONLY `TLSv1.2`.

Task (Classic Real-Exam Twist!):
1. Update ConfigMap `nginx-tls-cm` in `tls-b` to **ADD `TLSv1.3`** while keeping `TLSv1.2` supported (`ssl_protocols TLSv1.2 TLSv1.3;`).
2. Restart Deployment `nginx-tls` so the updated config loads.
3. Verify BOTH `--tls-max 1.2` AND `--tlsv1.3` return `tls-ok` from `https://nginx-tls-svc:443`.""",
                "break": """kubectl delete ns tls-b --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns tls-b
openssl req -x509 -nodes -days 30 -newkey rsa:2048 -keyout /tmp/tls-b.key -out /tmp/tls-b.crt -subj "/CN=nginx-tls-svc.tls-b.svc.cluster.local" >/dev/null 2>&1
kubectl -n tls-b create secret tls tls-cert --cert=/tmp/tls-b.crt --key=/tmp/tls-b.key
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: nginx-tls-cm
  namespace: tls-b
data:
  default.conf: |
    server {
      listen 443 ssl;
      ssl_certificate /etc/nginx/ssl/tls.crt;
      ssl_certificate_key /etc/nginx/ssl/tls.key;
      ssl_protocols TLSv1.2;
      location / { return 200 "tls-ok\n"; }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-tls
  namespace: tls-b
spec:
  replicas: 1
  selector: {matchLabels: {app: nginx-tls}}
  template:
    metadata: {labels: {app: nginx-tls}}
    spec:
      containers:
      - name: nginx
        image: nginx:alpine
        ports: [{containerPort: 443}]
        volumeMounts:
        - {name: cfg, mountPath: /etc/nginx/conf.d}
        - {name: cert, mountPath: /etc/nginx/ssl}
      volumes:
      - {name: cfg, configMap: {name: nginx-tls-cm}}
      - {name: cert, secret: {secretName: tls-cert}}
---
apiVersion: v1
kind: Service
metadata:
  name: nginx-tls-svc
  namespace: tls-b
spec:
  selector: {app: nginx-tls}
  ports: [{port: 443, targetPort: 443}]
EOF""",
                "checks": [
                    ("ConfigMap contains both TLSv1.2 and TLSv1.3", "kubectl --context=k8s-sec -n tls-b get cm nginx-tls-cm -o yaml | grep -q 'TLSv1.2' && kubectl --context=k8s-sec -n tls-b get cm nginx-tls-cm -o yaml | grep -q 'TLSv1.3'"),
                    ("Both TLSv1.2 and TLSv1.3 succeed against nginx-tls-svc", "kubectl --context=k8s-sec -n tls-b run tls-chk-b --rm -i --restart=Never --image=curlimages/curl:8.11.1 -- sh -c 'curl -sk --tls-max 1.2 --max-time 5 https://nginx-tls-svc:443 | grep -q tls-ok && curl -sk --tlsv1.3 --max-time 5 https://nginx-tls-svc:443 | grep -q tls-ok'"),
                ],
                "hint": "Edit `cm/nginx-tls-cm` to `ssl_protocols TLSv1.2 TLSv1.3;` and run `k -n tls-b rollout restart deploy nginx-tls`.",
                "solution": "k -n tls-b edit cm nginx-tls-cm  # set ssl_protocols TLSv1.2 TLSv1.3;\nk -n tls-b rollout restart deploy nginx-tls",
            },
            "C": {
                "ctx": "k8s-sec", "ssh": "none",
                "prompt": """Context: Deployment `nginx-tls` in namespace `tls-c` is in `CrashLoopBackOff`.

Task:
1. Diagnose why `nginx-tls` is crashing (`k -n tls-c logs`).
2. Fix ConfigMap `nginx-tls-cm` so nginx loads the mounted certs cleanly and enforces **TLSv1.3 only**.
3. Restart `nginx-tls` and verify `1/1 Ready` with `TLSv1.3` working.""",
                "break": """kubectl delete ns tls-c --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns tls-c
openssl req -x509 -nodes -days 30 -newkey rsa:2048 -keyout /tmp/tls-c.key -out /tmp/tls-c.crt -subj "/CN=nginx-tls-svc.tls-c.svc.cluster.local" >/dev/null 2>&1
kubectl -n tls-c create secret tls tls-cert --cert=/tmp/tls-c.crt --key=/tmp/tls-c.key
cat <<'EOF' | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: nginx-tls-cm
  namespace: tls-c
data:
  default.conf: |
    server {
      listen 443 ssl;
      ssl_certificate /etc/nginx/ssl/wrong.crt;
      ssl_certificate_key /etc/nginx/ssl/tls.key;
      ssl_protocols TLSv1.2 TLSv1.3;
      location / { return 200 "tls-ok\n"; }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-tls
  namespace: tls-c
spec:
  replicas: 1
  selector: {matchLabels: {app: nginx-tls}}
  template:
    metadata: {labels: {app: nginx-tls}}
    spec:
      containers:
      - name: nginx
        image: nginx:alpine
        ports: [{containerPort: 443}]
        volumeMounts:
        - {name: cfg, mountPath: /etc/nginx/conf.d}
        - {name: cert, mountPath: /etc/nginx/ssl}
      volumes:
      - {name: cfg, configMap: {name: nginx-tls-cm}}
      - {name: cert, secret: {secretName: tls-cert}}
---
apiVersion: v1
kind: Service
metadata:
  name: nginx-tls-svc
  namespace: tls-c
spec:
  selector: {app: nginx-tls}
  ports: [{port: 443, targetPort: 443}]
EOF""",
                "checks": [
                    ("Deployment nginx-tls is 1/1 Ready", "test \"$(kubectl --context=k8s-sec -n tls-c get deploy nginx-tls -o jsonpath='{.status.readyReplicas}')\" = '1'"),
                    ("TLSv1.3 succeeds and TLSv1.2 fails", "kubectl --context=k8s-sec -n tls-c run tls-chk-c --rm -i --restart=Never --image=curlimages/curl:8.11.1 -- sh -c 'curl -sk --tlsv1.3 --max-time 5 https://nginx-tls-svc:443 | grep -q tls-ok && ! curl -sk --tls-max 1.2 --max-time 4 https://nginx-tls-svc:443'"),
                ],
                "hint": "Check `k -n tls-c logs deploy/nginx-tls` — `ssl_certificate` points to `wrong.crt` instead of `tls.crt`, and remove `TLSv1.2`!",
                "solution": "k -n tls-c edit cm nginx-tls-cm  # fix wrong.crt -> tls.crt and set ssl_protocols TLSv1.3;\nk -n tls-c rollout restart deploy nginx-tls",
            },
        },
    },

    "12": {
        "title": "NodePort Exposure & Control-Plane / etcd Outage",
        "domain": "Troubleshooting (30%) & Networking — Q15 & Q16 Twists",
        "variants": {
            "A": {
                "ctx": "k8s-net", "ssh": "none",
                "prompt": """Context: Deployment `web-np` is running in namespace `np-svc-a`.

Task:
1. Configure Deployment `web-np` so its container explicitly declares port `80`, `name: http`, `protocol: TCP`.
2. Create a NodePort Service named `web-np-svc` in `np-svc-a` exposing port `80` → targetPort `80`, `protocol: TCP`, with `nodePort: 30080`.""",
                "break": """kubectl delete ns np-svc-a --ignore-not-found --wait=true >/dev/null 2>&1 || true
kubectl create ns np-svc-a
kubectl -n np-svc-a create deploy web-np --image=nginx:alpine --replicas=2""",
                "checks": [
                    ("Deployment web-np declares containerPort 80 named http", "kubectl --context=k8s-net -n np-svc-a get deploy web-np -o json | jq -e '.spec.template.spec.containers[0].ports[] | select(.containerPort==80 and .name==\"http\" and .protocol==\"TCP\")'"),
                    ("Service web-np-svc is NodePort 30080 with active endpoints", "kubectl --context=k8s-net -n np-svc-a get svc web-np-svc -o json | jq -e '.spec.type==\"NodePort\" and .spec.ports[0].port==80 and .spec.ports[0].nodePort==30080' && kubectl --context=k8s-net -n np-svc-a get ep web-np-svc -o jsonpath='{.subsets[0].addresses[0].ip}' | grep -q ."),
                ],
                "hint": "Edit `deploy/web-np` to add `ports: [{containerPort: 80, name: http, protocol: TCP}]`, then expose/create `NodePort` Service with `nodePort: 30080`.",
                "solution": "Edit `deploy/web-np` to declare port `80` (`name: http`, `protocol: TCP`), then create NodePort Service `web-np-svc` (`port: 80, targetPort: 80, nodePort: 30080, selector: {app: web-np}`).",
            },
            "B": {
                "ctx": "k8s-prod", "ssh": "ssh cka-cp",
                "prompt": """Context: After a control-plane migration on `cka-cp`, `kubectl` fails to reach the Kubernetes API server.

Task:
1. SSH into `cka-cp` (`ssh cka-cp`), investigate why `kube-apiserver` is failing to connect to `etcd`.
2. Fix `/etc/kubernetes/manifests/kube-apiserver.yaml` and verify all 3 nodes report `Ready`.""",
                "break": """multipass exec cka-cp -- sudo bash -c '
cp -f /etc/kubernetes/manifests/kube-apiserver.yaml /root/kube-apiserver.yaml.bak.twist12b
sed -i "s|:2379|:2380|g" /etc/kubernetes/manifests/kube-apiserver.yaml
'
sleep 4""",
                "checks": [
                    ("API server responds and all 3 nodes are Ready", "test \"$(kubectl --context=k8s-prod get nodes --no-headers | awk '$2==\"Ready\"' | wc -l | tr -d ' ')\" = '3'"),
                    ("kube-apiserver points to etcd client port 2379", "multipass exec cka-cp -- sudo grep -q ':2379' /etc/kubernetes/manifests/kube-apiserver.yaml"),
                ],
                "hint": "SSH into `cka-cp`, check `sudo crictl ps -a | grep apiserver` and `sudo grep etcd-servers /etc/kubernetes/manifests/kube-apiserver.yaml` (etcd client port is `2379`, not peer port `2380`!).",
                "solution": "ssh cka-cp\nsudo sed -i 's/:2380/:2379/g' /etc/kubernetes/manifests/kube-apiserver.yaml",
            },
            "C": {
                "ctx": "k8s-prod", "ssh": "ssh cka-cp",
                "prompt": """Context: A certificate update on `cka-cp` broke the Kubernetes API server—`kubectl` is completely unreachable.

Task:
1. SSH into `cka-cp` (`ssh cka-cp`), diagnose why `kube-apiserver` cannot start (`crictl ps -a` / `crictl logs`).
2. Fix the manifest in `/etc/kubernetes/manifests/` and verify all 3 nodes return to `Ready`.""",
                "break": """multipass exec cka-cp -- sudo bash -c '
cp -f /etc/kubernetes/manifests/kube-apiserver.yaml /root/kube-apiserver.yaml.bak.twist12c
sed -i "s|etcd/ca.crt|etcd/ca-wrong.crt|g" /etc/kubernetes/manifests/kube-apiserver.yaml
'
sleep 4""",
                "checks": [
                    ("API server responds and all 3 nodes are Ready", "test \"$(kubectl --context=k8s-prod get nodes --no-headers | awk '$2==\"Ready\"' | wc -l | tr -d ' ')\" = '3'"),
                    ("kube-apiserver references valid etcd/ca.crt", "multipass exec cka-cp -- sudo grep -q 'etcd/ca.crt' /etc/kubernetes/manifests/kube-apiserver.yaml"),
                ],
                "hint": "SSH into `cka-cp`, run `sudo crictl ps -a | grep apiserver` and `sudo crictl logs <id>`—check `--etcd-cafile` in `/etc/kubernetes/manifests/kube-apiserver.yaml`.",
                "solution": "ssh cka-cp\nsudo sed -i 's|etcd/ca-wrong.crt|etcd/ca.crt|g' /etc/kubernetes/manifests/kube-apiserver.yaml",
            },
        },
    },
}


def main():
    TWISTS_ROOT.mkdir(parents=True, exist_ok=True)
    count = 0
    for tid, tdata in TWISTS.items():
        tdir = TWISTS_ROOT / f"twist-{tid}"
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "meta.txt").write_text(f"{tdata['title']}\n{tdata['domain']}\n")
        for vid, vdata in tdata["variants"].items():
            vdir = tdir / vid
            vdir.mkdir(parents=True, exist_ok=True)
            (vdir / "context.txt").write_text(vdata["ctx"] + "\n")
            (vdir / "ssh.txt").write_text(vdata["ssh"] + "\n")
            ssh_line = f"Target node (if SSH needed): {vdata['ssh']}\n" if vdata["ssh"] != "none" else ""
            full_prompt = (
                f"Set configuration context:\n"
                f"  kubectl config use-context {vdata['ctx']}\n"
                f"{ssh_line}\n"
                f"{vdata['prompt']}\n"
            )
            (vdir / "prompt.txt").write_text(full_prompt)
            (vdir / "hint.txt").write_text(vdata["hint"] + "\n")
            (vdir / "solution.txt").write_text(vdata["solution"] + "\n")

            break_p = vdir / "break.sh"
            break_p.write_text(ADMIN_HEADER + vdata["break"].strip() + "\n" + DECOY_FOOTER)
            break_p.chmod(break_p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

            grade_p = vdir / "grade.sh"
            grade_p.write_text(make_grade(vdata["ctx"], vdata["checks"]))
            grade_p.chmod(grade_p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            count += 1
    print(f"Generated {len(TWISTS)} twist topics x 3 variants = {count} CKA-2025 twist drills in {TWISTS_ROOT}")


if __name__ == "__main__":
    main()
