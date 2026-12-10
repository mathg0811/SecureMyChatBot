"""Enforces AGENTS.md §3: one dependency direction, no cross-adapter imports."""
import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2] / "src" / "smcb"
STDLIB = set(sys.stdlib_module_names)
ALLOWED_INTERNAL = {
    "domain": {"domain"},
    "ports": {"domain", "ports"},
    "application": {"domain", "ports", "application"},
    "adapters": {"domain", "ports"},
    "cli": {"domain", "ports", "application", "adapters", "cli"},
    "ui": {"domain", "ports", "application", "adapters", "cli", "ui"},
}
# Outward I/O libraries are allowed only in adapters/cli.
THIRD_PARTY_ALLOWED = {"adapters": {"yaml", "requests", "streamlit"}, "cli": {"yaml"}, "ui": {"streamlit", "yaml"}}


def _imports(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module


def _layer(path: pathlib.Path) -> tuple[str, str | None]:
    parts = path.relative_to(ROOT).parts
    if len(parts) == 1:
        return "root", None
    return parts[0], (parts[1] if parts[0] == "adapters" and len(parts) > 2 else None)


def test_layers_only_depend_inward():
    violations = []
    for path in ROOT.rglob("*.py"):
        layer, adapter_pkg = _layer(path)
        if layer == "root":
            continue
        for mod in _imports(path):
            top = mod.split(".")[0]
            if top == "smcb":
                parts = mod.split(".")
                target = parts[1] if len(parts) > 1 else "root"
                if target not in ALLOWED_INTERNAL[layer]:
                    violations.append(f"{path.relative_to(ROOT)} imports {mod}")
                if layer == "adapters" and target == "adapters":
                    pass
            elif top == "__future__" or top in STDLIB:
                continue
            elif top not in THIRD_PARTY_ALLOWED.get(layer, set()):
                violations.append(f"{path.relative_to(ROOT)} imports third-party {mod}")
    assert not violations, "\n".join(violations)


def test_adapters_do_not_import_each_other():
    violations = []
    for path in (ROOT / "adapters").rglob("*.py"):
        _, pkg = _layer(path)
        for mod in _imports(path):
            parts = mod.split(".")
            if parts[:2] == ["smcb", "adapters"] and len(parts) > 2 and parts[2] != pkg:
                violations.append(f"{path.relative_to(ROOT)} imports {mod}")
    assert not violations, "\n".join(violations)
