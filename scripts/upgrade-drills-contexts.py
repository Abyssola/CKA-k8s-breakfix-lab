#!/usr/bin/env python3
import stat
from pathlib import Path

DRILLS_ROOT = Path("/Users/user/Documents/cka-lab/drills")

# Map each drill to its required CKA-style context and optional SSH target
DRILL_META = {
    "01": ("k8s-ops",  "ssh cka-w2"),
    "02": ("k8s-ops",  "ssh cka-cp"),
    "03": ("k8s-prod", "ssh cka-cp"),
    "04": ("k8s-net",  "none"),
    "05": ("k8s-sec",  "none"),
    "06": ("k8s-prod", "none"),
    "07": ("k8s-prod", "none"),
    "08": ("k8s-ops",  "none"),
    "09": ("k8s-net",  "none"),
    "10": ("k8s-edge", "none"),
}

def main():
    for num, (ctx, ssh_cmd) in DRILL_META.items():
        ddir = DRILLS_ROOT / f"drill-{num}"
        if not ddir.is_dir():
            continue

        # Write context.txt & ssh.txt
        (ddir / "context.txt").write_text(ctx + "\n")
        (ddir / "ssh.txt").write_text(ssh_cmd + "\n")

        # Prepend CKA-style context banner to prompt.txt if not already present
        prompt_p = ddir / "prompt.txt"
        prompt_text = prompt_p.read_text()
        if "kubectl config use-context" not in prompt_text:
            ssh_line = f"Target node (if SSH needed): {ssh_cmd}\n" if ssh_cmd != "none" else ""
            banner = (
                f"Set configuration context:\n"
                f"  kubectl config use-context {ctx}\n"
                f"{ssh_line}\n"
            )
            prompt_p.write_text(banner + prompt_text)

        # Ensure break.sh uses admin context to inject fault, then switches user to decoy 'k8s-sandbox'
        break_p = ddir / "break.sh"
        break_text = break_p.read_text()
        if "k8s-sandbox" not in break_text:
            lines = break_text.splitlines()
            # Insert context switch to real admin context right after set -euo pipefail
            new_lines = []
            inserted = False
            for line in lines:
                new_lines.append(line)
                if not inserted and line.startswith("set -"):
                    new_lines.append("kubectl config use-context kubernetes-admin@kubernetes >/dev/null 2>&1 || true")
                    inserted = True
            new_lines.append("")
            new_lines.append("# Switch active context to decoy so candidate must run 'kubectl config use-context'")
            new_lines.append("kubectl config use-context k8s-sandbox >/dev/null 2>&1 || true")
            break_p.write_text("\n".join(new_lines) + "\n")
            break_p.chmod(break_p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        # Ensure grade.sh checks that the candidate switched to the required context
        grade_p = ddir / "grade.sh"
        grade_text = grade_p.read_text()
        if "Active kubectl context is" not in grade_text:
            # Increment TOTAL by 1 and add context check right before Score:
            import re
            m = re.search(r"TOTAL=(\d+)", grade_text)
            if m:
                old_total = int(m.group(1))
                grade_text = grade_text.replace(f"TOTAL={old_total}", f"TOTAL={old_total + 1}", 1)
            ctx_check = (
                f'check "Active kubectl context is {ctx}" '
                f'"kubectl config current-context | grep -qx {ctx}"\n'
            )
            # Insert right after check() function definition
            grade_text = grade_text.replace(
                'echo ""\necho "Score:',
                ctx_check + 'echo ""\necho "Score:',
                1,
            )
            grade_p.write_text(grade_text)
            grade_p.chmod(grade_p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    print(f"Updated {len(DRILL_META)} drills with multi-context switching & SSH metadata.")

if __name__ == "__main__":
    main()
