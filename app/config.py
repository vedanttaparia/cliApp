from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


@dataclass
class Node:
    name: str
    host: Optional[str] = None
    user: Optional[str] = None
    port: Optional[int] = None
    identity_file: Optional[str] = None
    ssh_command_template: Optional[str] = None
    children: List["Node"] = field(default_factory=list)

    def is_leaf(self) -> bool:
        return self.host is not None


@dataclass
class Inventory:
    root_items: List[Node]
    default_template: str
    use_chromaterm: bool = False
    chromaterm_config: Optional[str] = None


def _expand_user(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    return os.path.expanduser(path)


def _coerce_node(data: Dict[str, Any]) -> Node:
    children = [_coerce_node(c) for c in data.get("children", [])]
    return Node(
        name=data["name"],
        host=data.get("host"),
        user=data.get("user"),
        port=data.get("port"),
        identity_file=_expand_user(data.get("identity_file")),
        ssh_command_template=data.get("ssh_command_template"),
        children=children,
    )


def load_inventory(config_path: str) -> Inventory:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {config_path}")

    content = path.read_text(encoding="utf-8")

    if path.suffix.lower() in (".yaml", ".yml"):
        raw = yaml.safe_load(content)
    else:
        raw = json.loads(content)

    default_template = raw.get(
        "ssh_command_template", "ssh -p {port} {identity_part}{user}@{host}"
    )

    items = [_coerce_node(item) for item in raw.get("items", [])]

    use_chromaterm = bool(raw.get("use_chromaterm", False))
    chromaterm_config = _expand_user(raw.get("chromaterm_config"))

    return Inventory(
        root_items=items,
        default_template=default_template,
        use_chromaterm=use_chromaterm,
        chromaterm_config=chromaterm_config,
    )


def compute_effective_template_chain(
    node: Node, inherited_template: Optional[str]
) -> str:
    if node.ssh_command_template:
        return node.ssh_command_template
    if inherited_template:
        return inherited_template
    return "ssh -p {port} {identity_part}{user}@{host}"


def flatten_path(nodes: List[Node], indices: List[int]) -> List[Node]:
    path: List[Node] = []
    current = nodes
    for idx in indices:
        if idx < 0 or idx >= len(current):
            break
        node = current[idx]
        path.append(node)
        current = node.children
    return path
