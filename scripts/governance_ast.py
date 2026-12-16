# scripts/governance_ast.py
# AST Analysis Helpers for Governance Checker (Cycles, Security Layer & Route RBAC Lock)

import ast
from collections import defaultdict
from pathlib import Path

PUBLIC_EXEMPT_PATHS = frozenset({
    "/api/health",
    "/health",
    "/ready",
    "/api/ready",
    "/api/v1/ready",
    "/api/auth/login", "/api/auth/mfa/verify",
    "/api/login",
    "/api/auth/me",
    "/api/v1/auth/.well-known/jwks.json",
    "/api/auth/.well-known/jwks.json",
    "/api/gas",
    "/save",
})
PUBLIC_EXEMPT_PREFIXES = ("/api/v1/internal/", "/static/uploads/", "/api/public/track/", "/api/webhooks/shipping/")


def iter_py(root: Path, dirs):
    for d in dirs:
        p = root / d
        if p.exists():
            for f in sorted(p.rglob("*.py")):
                if "__pycache__" not in f.parts:
                    yield f


def iter_top_imports(stmts):
    for node in stmts:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif isinstance(node, (ast.If, ast.Try, ast.With)):
            for attr in ("body", "orelse", "finalbody"):
                yield from iter_top_imports(getattr(node, attr, []) or [])
            for h in getattr(node, "handlers", []) or []:
                yield from iter_top_imports(h.body)


def find_cycles(root: Path, py_dirs, top_level_only=True):
    mod_map = {}
    for f in iter_py(root, py_dirs):
        mod = f.relative_to(root).as_posix()[:-3].replace("/", ".")
        mod_map[mod[:-9] if mod.endswith(".__init__") else mod] = f

    graph = defaultdict(set)
    for mod, f in mod_map.items():
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        pkg = mod.split(".") if f.name == "__init__.py" else mod.split(".")[:-1]
        for node in (iter_top_imports(tree.body) if top_level_only else ast.walk(tree)):
            if isinstance(node, ast.Import):
                graph[mod].update(a.name for a in node.names if a.name in mod_map and a.name != mod)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                tgt = ".".join(p for p in (*pkg[: len(pkg) - node.level + 1], base) if p) if node.level > 0 else base
                if tgt in mod_map and tgt != mod:
                    graph[mod].add(tgt)
                for a in node.names:
                    sub = f"{tgt}.{a.name}" if tgt else a.name
                    if sub in mod_map and sub != mod:
                        graph[mod].add(sub)

    idx_c, stack, on_s, idx, low, cycles = [0], [], set(), {}, {}, []

    def dfs(v):
        idx[v] = low[v] = idx_c[0]; idx_c[0] += 1
        stack.append(v); on_s.add(v)
        for w in graph.get(v, ()):
            if w not in idx:
                dfs(w); low[v] = min(low[v], low[w])
            elif w in on_s:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            scc = []
            while True:
                w = stack.pop(); on_s.remove(w); scc.append(w)
                if w == v:
                    break
            if len(scc) > 1:
                cycles.append(sorted(scc))

    for m in sorted(mod_map):
        if m not in idx:
            dfs(m)
    return cycles


def _is_exempt_path(path_str: str) -> bool:
    return path_str in PUBLIC_EXEMPT_PATHS or path_str.startswith(PUBLIC_EXEMPT_PREFIXES)


def _has_require_roles(decorator_list) -> bool:
    return any("require_roles" in ast.unparse(d) for d in decorator_list)


def _extract_route_paths(decorator_list):
    paths = []
    for d in decorator_list:
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "route":
            if d.args and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str):
                paths.append(d.args[0].value)
            else:
                paths.append("<dynamic>")
    return paths


def find_unprotected_routes(root: Path):
    """Returns non-exempt route handlers in routes/*.py missing @require_roles."""
    violations = []
    for f in sorted((root / "routes").glob("*.py")):
        rel = f.relative_to(root).as_posix()
        tree = ast.parse(f.read_text(encoding="utf-8"), filename=rel)
        funcs = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for node in funcs.values():
            paths = _extract_route_paths(node.decorator_list)
            if not paths or _has_require_roles(node.decorator_list):
                continue
            if not all(_is_exempt_path(p) for p in paths):
                violations.append(f"{rel}:L{node.lineno} {node.name}")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_url_rule":
                if len(node.args) >= 3 and isinstance(node.args[2], ast.Call) and isinstance(node.args[2].func, ast.Name):
                    factory = funcs.get(node.args[2].func.id)
                    if factory and not any(
                        isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and _has_require_roles(sub.decorator_list)
                        for sub in ast.walk(factory)
                    ):
                        violations.append(f"{rel}:L{node.lineno} add_url_rule({factory.name})")
    return sorted(violations)
