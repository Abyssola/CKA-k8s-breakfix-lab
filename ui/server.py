#!/usr/bin/env python3
import argparse
import asyncio
import fcntl
import json
import os
import pty
import signal
import struct
import subprocess
import termios
from pathlib import Path

from aiohttp import web

LAB_DIR = Path(__file__).resolve().parent.parent
DRILLS_DIR = LAB_DIR / "drills"
TWISTS_DIR = LAB_DIR / "twists"
STD17_DIR = LAB_DIR / "reference" / "scenarios"
STD17_GRADERS_DIR = LAB_DIR / "std17-graders"
STATIC_DIR = Path(__file__).resolve().parent / "static"

STD17_CONTEXTS = {
    1: ("k8s-prod", "none"),
    2: ("k8s-ops", "none"),
    3: ("k8s-ops", "none"),
    4: ("k8s-prod", "none"),
    5: ("k8s-ops", "none"),
    6: ("k8s-edge", "none"),
    7: ("k8s-ops", "none"),
    8: ("k8s-nocni", "none"),
    9: ("k8s-ops", "ssh cka-cp"),
    10: ("k8s-prod", "none"),
    11: ("k8s-edge", "none"),
    12: ("k8s-edge", "none"),
    13: ("k8s-net", "none"),
    14: ("k8s-prod", "none"),
    15: ("k8s-prod", "ssh cka-cp"),
    16: ("k8s-net", "none"),
    17: ("k8s-sec", "none"),
}
EXAM_SHELL = Path(__file__).resolve().parent / "exam-shell.sh"
CLI_SH = LAB_DIR / "cka-lab.sh"
KUBECONFIG = str(Path.home() / ".kube" / "cka-lab.yaml")


def get_env():
    env = os.environ.copy()
    env["KUBECONFIG"] = KUBECONFIG
    return env


def read_text(path: Path, default: str = "") -> str:
    return path.read_text().strip() if path.exists() else default


async def run_cmd(args, timeout=180):
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=get_env(),
    )
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return 124, "Command timed out."
    return proc.returncode, stdout.decode("utf-8", errors="replace")


async def api_drills(_request):
    drills = []
    for d in sorted(DRILLS_DIR.glob("drill-*")):
        if not d.is_dir():
            continue
        did = d.name.replace("drill-", "")
        drills.append({
            "id": did,
            "meta": read_text(d / "meta.txt", "CKA Drill"),
            "context": read_text(d / "context.txt", "k8s-prod"),
            "ssh": read_text(d / "ssh.txt", "none"),
            "prompt": read_text(d / "prompt.txt", ""),
        })
    return web.json_response({"drills": drills})


async def api_status(_request):
    code, out = await run_cmd(["multipass", "list", "--format", "json"], timeout=15)
    vms = {}
    if code == 0:
        try:
            data = json.loads(out)
            for item in data.get("list", []):
                if item["name"] in ("cka-cp", "cka-w1", "cka-w2"):
                    vms[item["name"]] = item["state"]
        except Exception:
            pass

    _, ctx_out = await run_cmd(
        ["kubectl", "--kubeconfig", KUBECONFIG, "config", "current-context"],
        timeout=5,
    )
    current_ctx = ctx_out.strip() if ctx_out.strip() else "none"
    running = all(vms.get(n) == "Running" for n in ("cka-cp", "cka-w1", "cka-w2"))
    return web.json_response({
        "running": running,
        "vms": vms,
        "current_context": current_ctx,
    })


async def api_break(request):
    did = request.match_info["id"]
    ddir = DRILLS_DIR / f"drill-{did}"
    if not ddir.is_dir():
        return web.json_response({"ok": False, "output": f"Unknown drill {did}"}, status=404)
    code, out = await run_cmd(["bash", str(ddir / "break.sh")], timeout=90)
    return web.json_response({
        "ok": code == 0,
        "id": did,
        "output": out if code != 0 else f"Drill #{did} injected. Active context switched to decoy 'k8s-sandbox' — remember to run kubectl config use-context!",
    })


async def api_grade(request):
    did = request.match_info["id"]
    ddir = DRILLS_DIR / f"drill-{did}"
    if not ddir.is_dir():
        return web.json_response({"ok": False, "output": f"Unknown drill {did}"}, status=404)
    code, out = await run_cmd(["bash", str(ddir / "grade.sh")], timeout=60)
    return web.json_response({"passed": code == 0, "id": did, "output": out})


async def api_hint(request):
    did = request.match_info["id"]
    ddir = DRILLS_DIR / f"drill-{did}"
    return web.json_response({"hint": read_text(ddir / "hint.txt", "No hint available.")})


async def api_solution(request):
    did = request.match_info["id"]
    ddir = DRILLS_DIR / f"drill-{did}"
    return web.json_response({"solution": read_text(ddir / "solution.txt", "No solution available.")})


async def api_twists(_request):
    twists = []
    for tdir in sorted(TWISTS_DIR.glob("twist-*")):
        if not tdir.is_dir():
            continue
        tid = tdir.name.replace("twist-", "")
        meta_lines = read_text(tdir / "meta.txt", "CKA Twist\nCKA 2025").splitlines()
        title = meta_lines[0] if meta_lines else f"Twist #{tid}"
        domain = meta_lines[1] if len(meta_lines) > 1 else "CKA 2025"
        variants = {}
        for v in ("A", "B"):
            vdir = tdir / v
            if vdir.is_dir():
                variants[v] = {
                    "context": read_text(vdir / "context.txt", "k8s-prod"),
                    "ssh": read_text(vdir / "ssh.txt", "none"),
                    "prompt": read_text(vdir / "prompt.txt", ""),
                }
        twists.append({"id": tid, "title": title, "domain": domain, "variants": variants})
    return web.json_response({"twists": twists})


async def api_twist_break(request):
    tid = request.match_info["id"]
    var = request.match_info["var"].upper()
    vdir = TWISTS_DIR / f"twist-{tid}" / var
    if not vdir.is_dir():
        return web.json_response({"ok": False, "output": f"Unknown twist {tid}-{var}"}, status=404)
    script = vdir / "break.sh"
    if "multipass" in read_text(script):
        code, out = await run_cmd(["bash", str(script)], timeout=90)
    else:
        cmd = (
            f"multipass transfer '{script}' cka-cp:/tmp/twist-break.sh && "
            "multipass exec cka-cp -- sudo bash -c '"
            "kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true; "
            "bash /tmp/twist-break.sh; rc=$?; "
            "kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true; "
            "rm -f /tmp/twist-break.sh; exit $rc'"
        )
        code, out = await run_cmd(["bash", "-c", cmd], timeout=90)
    return web.json_response({
        "ok": code == 0,
        "id": f"{tid}-{var}",
        "output": out if code != 0 else f"Twist #{tid} (Variant {var}) loaded inside root@cka-cp! Active context switched to decoy k8s-sandbox — run kubectl config use-context first!",
    })


async def api_twist_grade(request):
    tid = request.match_info["id"]
    var = request.match_info["var"].upper()
    vdir = TWISTS_DIR / f"twist-{tid}" / var
    if not vdir.is_dir():
        return web.json_response({"ok": False, "output": f"Unknown twist {tid}-{var}"}, status=404)
    script = vdir / "grade.sh"
    if "multipass" in read_text(script):
        code, out = await run_cmd(["bash", str(script)], timeout=60)
    else:
        cmd = (
            f"multipass transfer '{script}' cka-cp:/tmp/twist-grade.sh && "
            "multipass exec cka-cp -- sudo bash -c '"
            "PREV=$(kubectl config current-context 2>/dev/null || true); "
            "kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true; "
            "bash /tmp/twist-grade.sh; rc=$?; "
            "[ -n \"$PREV\" ] && kubectl config use-context \"$PREV\" >/dev/null 2>&1 || true; "
            "rm -f /tmp/twist-grade.sh; exit $rc'"
        )
        code, out = await run_cmd(["bash", "-c", cmd], timeout=60)
    return web.json_response({"passed": code == 0, "id": f"{tid}-{var}", "output": out})


async def api_twist_hint(request):
    tid = request.match_info["id"]
    var = request.match_info["var"].upper()
    vdir = TWISTS_DIR / f"twist-{tid}" / var
    return web.json_response({"hint": read_text(vdir / "hint.txt", "No hint available.")})


async def api_twist_solution(request):
    tid = request.match_info["id"]
    var = request.match_info["var"].upper()
    vdir = TWISTS_DIR / f"twist-{tid}" / var
    return web.json_response({"solution": read_text(vdir / "solution.txt", "No solution available.")})


def list_std17_folders():
    import re
    items = []
    if not STD17_DIR.is_dir():
        return items
    for d in STD17_DIR.iterdir():
        if d.is_dir() and d.name.startswith("Question-"):
            m = re.match(r"Question-(\d+)\s*(.*)", d.name)
            if m:
                items.append((int(m.group(1)), m.group(2).strip(), d))
    items.sort(key=lambda x: x[0])
    return items


def clean_bash_comments(text: str) -> str:
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            out.append(s.lstrip("#").strip())
        else:
            out.append(line)
    return "\n".join(out).strip()


async def api_std17(_request):
    questions = []
    for num, title, qdir in list_std17_folders():
        ctx, ssh = STD17_CONTEXTS.get(num, ("k8s-prod", "none"))
        raw_q = read_text(qdir / "Questions.bash", "")
        questions.append({
            "id": f"{num:02d}",
            "num": num,
            "title": title,
            "folder": qdir.name,
            "context": ctx,
            "ssh": ssh,
            "prompt": clean_bash_comments(raw_q),
        })
    return web.json_response({"questions": questions})


async def api_std17_break(request):
    num = int(request.match_info["num"])
    if num == 8:
        # Boot dedicated no-CNI cluster (cka-nocni) from clean snapshot & wire context `k8s-nocni`
        cmd = r"""
set -euo pipefail
multipass stop cka-nocni >/dev/null 2>&1 || true
multipass restore cka-nocni.no-cni-clean --destructive
multipass start cka-nocni
NOCNI_IP=$(multipass info cka-nocni --format json | python3 -c "import sys,json; print(json.load(sys.stdin)['info']['cka-nocni']['ipv4'][0])")
multipass exec cka-nocni -- sudo cat /etc/kubernetes/admin.conf > /tmp/nocni.conf
"$HOME/Documents/cka-lab/ui/.venv/bin/python" - <<'PY'
import yaml, pathlib
kc_path = pathlib.Path.home() / ".kube" / "cka-lab.yaml"
main = yaml.safe_load(kc_path.read_text())
nocni = yaml.safe_load(pathlib.Path("/tmp/nocni.conf").read_text())
c_obj = nocni["clusters"][0]["cluster"]
u_obj = nocni["users"][0]["user"]
main["clusters"] = [c for c in main.get("clusters", []) if c["name"] != "nocni-cluster"] + [{"name": "nocni-cluster", "cluster": c_obj}]
main["users"] = [u for u in main.get("users", []) if u["name"] != "nocni-admin"] + [{"name": "nocni-admin", "user": u_obj}]
main["contexts"] = [x for x in main.get("contexts", []) if x["name"] != "k8s-nocni"] + [{"name": "k8s-nocni", "context": {"cluster": "nocni-cluster", "user": "nocni-admin"}}]
main["current-context"] = "k8s-sandbox"
kc_path.write_text(yaml.safe_dump(main, sort_keys=False))
PY
multipass transfer ~/.kube/cka-lab.yaml cka-cp:/tmp/cka-lab.yaml
multipass exec cka-cp -- sudo bash -c 'cp -f /tmp/cka-lab.yaml /root/.kube/config && chmod 600 /root/.kube/config && rm -f /tmp/cka-lab.yaml'
rm -f /tmp/nocni.conf
"""
        code, out = await run_cmd(["bash", "-c", cmd], timeout=120)
        return web.json_response({
            "ok": code == 0,
            "output": (out + "\n") if code != 0 else "Standard Q08 ready! Dedicated NO-CNI cluster `cka-nocni` booted clean. Run `kubectl config use-context k8s-nocni` to install Calico from scratch!",
        })
    match = [qdir for n, _, qdir in list_std17_folders() if n == num]
    if not match:
        return web.json_response({"ok": False, "output": f"Standard Q{num} not found"}, status=404)
    qdir = match[0]
    setup_sh = qdir / "LabSetUp.bash"
    if not setup_sh.exists():
        return web.json_response({"ok": True, "output": f"Standard Q{num:02d} has no setup script; ready to solve."})
    # Transfer & run setup inside cka-cp as root (100% native Ubuntu /root, zero Mac files!)
    cmd = (
        f"multipass transfer '{setup_sh}' cka-cp:/tmp/std17-setup.sh && "
        "multipass exec cka-cp -- sudo bash -c '"
        "kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true; "
        "bash /tmp/std17-setup.sh; rc=$?; "
        "kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true; "
        "rm -f /tmp/std17-setup.sh; exit $rc'"
    )
    code, out = await run_cmd(["bash", "-c", cmd], timeout=120)
    return web.json_response({
        "ok": code == 0,
        "output": (out + "\n") if code != 0 else f"Standard Q{num:02d} loaded inside root@cka-cp! Active context switched to decoy 'k8s-sandbox' — run 'kubectl config use-context' first!",
    })


async def api_std17_solution(request):
    num = int(request.match_info["num"])
    match = [qdir for n, _, qdir in list_std17_folders() if n == num]
    if not match:
        return web.json_response({"solution": "Not found"}, status=404)
    raw = read_text(match[0] / "SolutionNotes.bash", "No solution notes found.")
    return web.json_response({"solution": raw})


async def api_std17_grade(request):
    num = int(request.match_info["num"])
    grader = STD17_GRADERS_DIR / f"q{num:02d}.sh"
    if not grader.exists():
        return web.json_response({"passed": False, "output": f"Grader missing for Q{num:02d}"}, status=404)
    ctx = STD17_CONTEXTS.get(num, ("k8s-prod", "none"))[0]
    cmd = f"kubectl config use-context '{ctx}' >/dev/null 2>&1 || true; bash '{grader}'"
    code, out = await run_cmd(["bash", "-c", cmd], timeout=45)
    return web.json_response({"passed": code == 0, "id": f"{num:02d}", "output": out})


async def api_std17_grade_all(_request):
    results = []
    passed_count = 0
    folders = list_std17_folders()
    for num, title, _ in folders:
        grader = STD17_GRADERS_DIR / f"q{num:02d}.sh"
        ctx = STD17_CONTEXTS.get(num, ("k8s-prod", "none"))[0]
        if not grader.exists():
            results.append({"id": f"{num:02d}", "title": title, "passed": False, "output": "Grader missing"})
            continue
        cmd = f"kubectl config use-context '{ctx}' >/dev/null 2>&1 || true; bash '{grader}'"
        code, out = await run_cmd(["bash", "-c", cmd], timeout=45)
        ok = code == 0
        if ok:
            passed_count += 1
        results.append({"id": f"{num:02d}", "title": title, "passed": ok, "output": out.strip()})
    total = len(folders) or 1
    pct = round((passed_count / total) * 100)
    return web.json_response({
        "passed": passed_count,
        "total": len(folders),
        "percent": pct,
        "results": results,
    })


async def api_exam_new(_request):
    """Build a fresh 17-question randomized exam:
    - 12 slots from our 12 CKA-2025 Twist Topics (randomly picking Variant A, B, or C!)
    - 5 complementary slots from our Blind Break-Fix drills (Worker Node, Scheduler, RBAC, Rollout/Probe, Layered Svc+NetPol)
    All 17 are 100% auto-gradable, ARM64-safe, and force context switching!
    """
    import random
    exam_qs = []
    # 12 randomized twist slots (1 per twist topic 01..12, random A/B/C)
    for tdir in sorted(TWISTS_DIR.glob("twist-*")):
        if not tdir.is_dir():
            continue
        tid = tdir.name.replace("twist-", "")
        var = random.choice(["A", "B", "C"])
        vdir = tdir / var
        meta_lines = read_text(tdir / "meta.txt", f"Twist #{tid}\nCKA 2025").splitlines()
        exam_qs.append({
            "kind": "twist",
            "ref_id": tid,
            "variant": var,
            "title": f"{meta_lines[0]} (Variant {var})",
            "domain": meta_lines[1] if len(meta_lines) > 1 else "CKA 2025",
            "context": read_text(vdir / "context.txt", "k8s-prod"),
            "ssh": read_text(vdir / "ssh.txt", "none"),
            "prompt": read_text(vdir / "prompt.txt", ""),
        })

    # 5 complementary auto-gradable slots (Node Outage, Scheduler, Layered Net, RBAC, Broken Rollout)
    for did in ("01", "02", "04", "05", "08"):
        ddir = DRILLS_DIR / f"drill-{did}"
        if not ddir.is_dir():
            continue
        exam_qs.append({
            "kind": "drill",
            "ref_id": did,
            "variant": None,
            "title": read_text(ddir / "meta.txt", f"Drill #{did}").splitlines()[0],
            "domain": "Troubleshooting & Core CKA",
            "context": read_text(ddir / "context.txt", "k8s-ops"),
            "ssh": read_text(ddir / "ssh.txt", "none"),
            "prompt": read_text(ddir / "prompt.txt", ""),
        })

    random.shuffle(exam_qs)
    for idx, q in enumerate(exam_qs, 1):
        q["num"] = f"{idx:02d}"
    return web.json_response({"exam": exam_qs})


async def api_exam_grade_all(request):
    body = await request.json()
    qs = body.get("exam", [])
    results = []
    passed_count = 0
    for q in qs:
        kind = q.get("kind")
        ref_id = q.get("ref_id")
        var = q.get("variant")
        ctx = q.get("context", "k8s-prod")
        if kind == "twist":
            grade_sh = TWISTS_DIR / f"twist-{ref_id}" / str(var) / "grade.sh"
        else:
            grade_sh = DRILLS_DIR / f"drill-{ref_id}" / "grade.sh"
        if not grade_sh.exists():
            results.append({"num": q.get("num"), "title": q.get("title"), "passed": False, "output": "Grader missing"})
            continue
        # Set expected context before running bulk grader so switching to later questions doesn't cause false fails
        cmd = (
            f"kubectl config use-context '{ctx}' >/dev/null 2>&1 || true; "
            f"bash '{grade_sh}'"
        )
        code, out = await run_cmd(["bash", "-c", cmd], timeout=45)
        ok = code == 0
        if ok:
            passed_count += 1
        results.append({
            "num": q.get("num"),
            "title": q.get("title"),
            "passed": ok,
            "output": out.strip(),
        })
    total = len(qs) or 1
    pct = round((passed_count / total) * 100)
    return web.json_response({
        "passed": passed_count,
        "total": len(qs),
        "percent": pct,
        "results": results,
    })


async def api_cluster_action(request):
    action = request.match_info["action"]
    if action not in ("up", "down", "suspend", "reset"):
        return web.json_response({"ok": False, "output": "Invalid action"}, status=400)
    code, out = await run_cmd(["bash", str(CLI_SH), action], timeout=240)
    return web.json_response({"ok": code == 0, "output": out})


async def ws_terminal(request):
    ws = web.WebSocketResponse(heartbeat=20)
    await ws.prepare(request)

    pid, master_fd = pty.fork()
    if pid == 0:
        os.execvpe("/bin/bash", ["/bin/bash", str(EXAM_SHELL)], get_env())

    # Set non-blocking on master_fd
    fl = fcntl.fcntl(master_fd, fcntl.F_GETFL)
    fcntl.fcntl(master_fd, fcntl.F_SETFL, fl | os.O_NONBLOCK)

    loop = asyncio.get_running_loop()

    def on_pty_read():
        try:
            data = os.read(master_fd, 8192)
            if not data:
                loop.remove_reader(master_fd)
                asyncio.create_task(ws.close())
                return
            asyncio.create_task(ws.send_str(data.decode("utf-8", errors="replace")))
        except OSError:
            loop.remove_reader(master_fd)
            asyncio.create_task(ws.close())

    loop.add_reader(master_fd, on_pty_read)

    try:
        async for msg in ws:
            if msg.type == web.WSMsgType.TEXT:
                try:
                    payload = json.loads(msg.data)
                    if payload.get("type") == "resize":
                        rows = int(payload.get("rows", 30))
                        cols = int(payload.get("cols", 120))
                        winsize = struct.pack("HHHH", rows, cols, 0, 0)
                        fcntl.ioctl(master_fd, termios.TIOCSWINSZ, winsize)
                        continue
                    if payload.get("type") == "input":
                        os.write(master_fd, payload["data"].encode("utf-8"))
                        continue
                except (json.JSONDecodeError, KeyError, TypeError):
                    pass
                os.write(master_fd, msg.data.encode("utf-8"))
    finally:
        try:
            loop.remove_reader(master_fd)
        except Exception:
            pass
        try:
            os.close(master_fd)
        except Exception:
            pass
        try:
            os.kill(pid, signal.SIGHUP)
            os.waitpid(pid, os.WNOHANG)
        except Exception:
            pass

    return ws


async def index(_request):
    return web.FileResponse(STATIC_DIR / "index.html")


def create_app():
    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_static("/static", STATIC_DIR)
    app.router.add_get("/api/drills", api_drills)
    app.router.add_get("/api/twists", api_twists)
    app.router.add_get("/api/standard17", api_std17)
    app.router.add_post("/api/standard17/{num}/break", api_std17_break)
    app.router.add_post("/api/standard17/{num}/grade", api_std17_grade)
    app.router.add_post("/api/standard17/grade-all", api_std17_grade_all)
    app.router.add_get("/api/standard17/{num}/solution", api_std17_solution)
    app.router.add_post("/api/exam/new", api_exam_new)
    app.router.add_post("/api/exam/grade-all", api_exam_grade_all)
    app.router.add_post("/api/twist/{id}/{var}/break", api_twist_break)
    app.router.add_post("/api/twist/{id}/{var}/grade", api_twist_grade)
    app.router.add_get("/api/twist/{id}/{var}/hint", api_twist_hint)
    app.router.add_get("/api/twist/{id}/{var}/solution", api_twist_solution)
    app.router.add_get("/api/status", api_status)
    app.router.add_post("/api/break/{id}", api_break)
    app.router.add_post("/api/grade/{id}", api_grade)
    app.router.add_get("/api/hint/{id}", api_hint)
    app.router.add_get("/api/solution/{id}", api_solution)
    app.router.add_post("/api/cluster/{action}", api_cluster_action)
    app.router.add_get("/ws/terminal", ws_terminal)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    print(f"CKA 30/70 Exam Simulator running at http://{args.host}:{args.port}", flush=True)
    web.run_app(create_app(), host=args.host, port=args.port, print=None)
