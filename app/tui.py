from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from textual import events
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Footer, Header, Input, Label, ListItem, ListView, Static

from .config import Inventory, Node, flatten_path
from .ssh import ExecCommand, build_ssh_command, build_local_shell_command, run_exec, wrap_with_chromaterm


SPLASH_BANNER = r"""
                            $$\                      $$\      $$$$$$\   $$$$$$\  $$\   $$\ 
                            $$ |                     $$ |    $$  __$$\ $$  __$$\ $$ |  $$ |
 $$\    $$\  $$$$$$\   $$$$$$$ | $$$$$$\  $$$$$$$\ $$$$$$\   $$ /  \__|$$ /  \__|$$ |  $$ |
 \$$\  $$  |$$  __$$\ $$  __$$ | \____$$\ $$  __$$\\_$$  _|  \$$$$$$\  \$$$$$$\  $$$$$$$$ |
  \$$\$$  / $$$$$$$$ |$$ /  $$ | $$$$$$$ |$$ |  $$ | $$ |     \____$$\  \____$$\ $$  __$$ |
   \$$$  /  $$   ____|$$ |  $$ |$$  __$$ |$$ |  $$ | $$ |$$\ $$\   $$ |$$\   $$ |$$ |  $$ |
    \$  /   \$$$$$$$\ \$$$$$$$ |\$$$$$$$ |$$ |  $$ | \$$$$  |\$$$$$$  |\$$$$$$  |$$ |  $$ |
     \_/     \_______| \_______| \_______|\__|  \__|  \____/  \______/  \______/ \__|  \__|
"""

BANNER = r"""
                      $$╲               
                      $$ │              
$$╲    $$╲  $$$$$$╲ $$$$$$╲    $$$$$$╲  
╲$$╲  $$  │$$  __$$╲╲_$$  _│   ╲____$$╲ 
 ╲$$╲$$  ╱ $$$$$$$$ │ $$ │     $$$$$$$ │
  ╲$$$  ╱  $$   ____│ $$ │$$╲ $$  __$$ │
   ╲$  ╱   ╲$$$$$$$╲  ╲$$$$  │╲$$$$$$$ │
    ╲_╱     ╲_______│  ╲____╱  ╲_______│
                                        
"""


@dataclass
class CursorState:
    indices: List[int]


class Breadcrumbs(Static):
    def set_path(self, nodes: List[Node], indices: List[int]) -> None:
        parts: List[str] = []
        current = nodes
        for depth, idx in enumerate(indices):
            if 0 <= idx < len(current):
                parts.append(current[idx].name)
                current = current[idx].children
            else:
                break
        self.update(" / ".join(["root"] + parts))


class SSHNavigatorApp(App):
    TITLE = "vedantSSH"
    CSS = """
    Screen { layout: vertical; }
    Static#splash { height: 1fr; content-align: center middle; color: cyan; }

    Horizontal#layout { height: 1fr; }
    Vertical#main { width: 4fr; }
    Static#banner { width: 1.3fr; content-align: right top; padding: 0 1; color: cyan; }

    Breadcrumbs { height: 1; padding: 0 1; }
    Input { height: 1; border: none; padding: 0 1; }
    ListView { height: 1fr; }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("/", "focus_filter", "Filter"),
        ("g", "go_root", "Root"),
        ("left", "go_up", "Up"),
        ("backspace", "go_up", "Up"),
        ("right", "enter_item", "Enter"),
        ("enter", "enter_item", "Enter"),
        ("j", "cursor_down", "Down"),
        ("k", "cursor_up", "Up"),
        ("b", "toggle_banner", "Banner"),
    ]

    filter_text: str = reactive("")

    def __init__(self, inventory: Inventory) -> None:
        super().__init__()
        self.inventory = inventory
        self.cursor_state: CursorState = CursorState(indices=[])

    def compose(self) -> ComposeResult:
        # Startup splash banner (hidden after mount)
        self.splash = Static(SPLASH_BANNER, id="splash")
        yield self.splash

        yield Header(show_clock=False)
        with Horizontal(id="layout"):
            with Vertical(id="main"):
                self.breadcrumbs = Breadcrumbs()
                yield self.breadcrumbs
                yield Input(placeholder="Filter... (/)", id="filter")
                self.list_view = ListView()
                yield self.list_view
            # Right-side banner (visible by default)
            self.banner = Static(BANNER, id="banner")
            yield self.banner
        yield Footer()

    def on_mount(self) -> None:
        self.set_timer(1.0, self._hide_splash)
        self.refresh_list()
        self.query_one(Input).blur()

    def _hide_splash(self) -> None:
        self.splash.display = False
        self.refresh(layout=True)

    def action_toggle_banner(self) -> None:
        self.banner.display = not self.banner.display
        self.refresh(layout=True)

    def action_focus_filter(self) -> None:
        self.query_one(Input).focus()

    def action_go_root(self) -> None:
        self.cursor_state.indices = []
        self.refresh_list()

    def action_go_up(self) -> None:
        if self.cursor_state.indices:
            self.cursor_state.indices.pop()
            self.refresh_list()

    def action_cursor_down(self) -> None:
        self.list_view.action_cursor_down()

    def action_cursor_up(self) -> None:
        self.list_view.action_cursor_up()

    def on_input_changed(self, event: Input.Changed) -> None:
        self.filter_text = event.value
        self.refresh_list(keep_cursor=True)

    def get_current_nodes(self) -> List[Node]:
        nodes = self.inventory.root_items
        for idx in self.cursor_state.indices:
            if 0 <= idx < len(nodes):
                nodes = nodes[idx].children
            else:
                break
        return nodes

    def refresh_list(self, keep_cursor: bool = False) -> None:
        nodes = self.get_current_nodes()
        self.breadcrumbs.set_path(self.inventory.root_items, self.cursor_state.indices)

        filter_lower = self.filter_text.lower().strip()
        filtered = [n for n in nodes if not filter_lower or filter_lower in n.name.lower()]

        current_index = self.list_view.index if (keep_cursor and self.list_view.index is not None) else 0

        self.list_view.clear()
        for n in filtered:
            label_suffix = ""
            if not n.host and n.children:
                label_suffix = "/"
            elif n.name.lower() == "local" and not n.host and not n.children:
                label_suffix = " (local)"
            label = f"{n.name}{label_suffix}"
            self.list_view.append(ListItem(Label(label)))

        if filtered:
            try:
                self.list_view.index = max(0, min(current_index, len(filtered) - 1))
            except Exception:
                self.list_view.index = 0

        self._visible_nodes_cache = filtered

    def action_enter_item(self) -> None:
        if self.list_view.index is None:
            return
        idx = self.list_view.index
        if idx < 0 or idx >= len(self._visible_nodes_cache):
            return
        node = self._visible_nodes_cache[idx]

        level_nodes = self.get_current_nodes()
        actual_indices = [i for i, n in enumerate(level_nodes) if n in self._visible_nodes_cache]
        if idx >= len(actual_indices):
            return
        actual_index = actual_indices[idx]

        if node.children and node.host is None and node.name.lower() != "local":
            self.cursor_state.indices.append(actual_index)
            self.refresh_list()
            return

        if node.name.lower() == "local" and node.host is None:
            exec_cmd = build_local_shell_command()
            exec_cmd = wrap_with_chromaterm(exec_cmd, self.inventory.use_chromaterm, self.inventory.chromaterm_config)
            self.app.bell()
            with self.app.suspend():
                run_exec(exec_cmd)
            return

        if node.host:
            path_nodes = flatten_path(self.inventory.root_items, self.cursor_state.indices)
            inherited_template: Optional[str] = None
            for ancestor in path_nodes:
                if ancestor.ssh_command_template:
                    inherited_template = ancestor.ssh_command_template
            exec_cmd = build_ssh_command(node, inherited_template or self.inventory.default_template)
            exec_cmd = wrap_with_chromaterm(exec_cmd, self.inventory.use_chromaterm, self.inventory.chromaterm_config)
            self.app.bell()
            with self.app.suspend():
                run_exec(exec_cmd)

    async def on_key(self, event: events.Key) -> None:
        if event.key == "escape":
            self.query_one(Input).blur()


def run_app(inventory: Inventory) -> None:
    SSHNavigatorApp(inventory).run()
