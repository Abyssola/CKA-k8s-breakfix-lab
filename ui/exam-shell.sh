#!/usr/bin/env bash
# Interactive shell wrapper for the CKA Exam Simulator right-pane PTY
# Drops directly into Ubuntu Linux root@cka-cp when VMs are running (zero Mac files!)
export TERM="xterm-256color"

if multipass info cka-cp 2>/dev/null | grep -q "State:.*Running"; then
  exec multipass exec cka-cp -- sudo -i
fi

export KUBECONFIG="${HOME}/.kube/cka-lab.yaml"
echo "VMs are currently STOPPED. Click [Start VMs] then [Restart Shell]."
exec /bin/bash -i
