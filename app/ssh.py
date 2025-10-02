from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

from .config import Node, compute_effective_template_chain


@dataclass
class ExecCommand:
    command_str: str


def build_ssh_command(node: Node, inherited_template: Optional[str]) -> ExecCommand:
    if not node.host:
        raise ValueError("Cannot build SSH command for non-SSH node")

    template = compute_effective_template_chain(node, inherited_template)

    port = node.port or 22
    user = node.user or os.getenv("USER", "")

    identity_part = ""
    if node.identity_file:
        identity_part = f"-i {shlex.quote(node.identity_file)} "

    cmd = template.format(
        host=node.host,
        user=user,
        port=port,
        identity_part=identity_part,
    )

    return ExecCommand(command_str=cmd)


def build_local_shell_command() -> ExecCommand:
    shell_path = os.environ.get("SHELL") or "/bin/bash"
    shell_name = os.path.basename(shell_path)

    if shell_name in ("bash",):
        cmd = f"{shlex.quote(shell_path)} --login -i"
    elif shell_name in ("zsh",):
        cmd = f"{shlex.quote(shell_path)} -l -i"
    elif shell_name in ("fish",):
        cmd = f"{shlex.quote(shell_path)} -l -i"
    else:
        # Fallback to interactive only
        cmd = f"{shlex.quote(shell_path)} -i"

    return ExecCommand(command_str=cmd)


def wrap_with_chromaterm(command: ExecCommand, enabled: bool, config_path: Optional[str]) -> ExecCommand:
    if not enabled:
        return command
    if shutil.which("chroma") is None:
        # chroma not installed; fall back silently
        return command
    cfg = f" --config {shlex.quote(config_path)}" if config_path else ""
    wrapped = f"chroma{cfg} -- {command.command_str}"
    return ExecCommand(command_str=wrapped)


def run_exec(command: ExecCommand) -> int:
    try:
        return subprocess.call(command.command_str, shell=True)
    except KeyboardInterrupt:
        return 130
