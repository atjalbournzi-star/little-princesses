# tests/audit/audit_runner_utils.py
# Extracted runner utilities for tests/audit/audit_registry.py (<= 220 lines)

import contextlib
import importlib
import io
import sys


def invalidate_ref_caches():
    try:
        from services.pg import ref_cache
        for key in ("currencies", "accounts", "warehouses", "settings"):
            if hasattr(ref_cache, "invalidate_ref"):
                ref_cache.invalidate_ref(key)
    except Exception:
        pass


def make_isolated_runner(module_path: str, cli_args=None):
    """Runs an existing standalone zero-pollution audit script in-process without altering its CLI contract."""
    def _runner():
        invalidate_ref_caches()
        mod = importlib.import_module(module_path)
        buf = io.StringIO()
        old_argv = sys.argv
        exit_code = 0
        sys.argv = [module_path, *(cli_args or [])]
        try:
            with contextlib.redirect_stdout(buf):
                mod.main()
        except SystemExit as exc:
            exit_code = int(exc.code) if isinstance(exc.code, int) else (0 if not exc.code else 1)
        finally:
            sys.argv = old_argv
            invalidate_ref_caches()
        lines = [ln.strip() for ln in buf.getvalue().splitlines() if ln.strip()]
        verdict = next((ln for ln in reversed(lines) if "FINAL VERDICT" in ln), lines[-1] if lines else "OK")
        if exit_code != 0:
            fails = [ln for ln in lines if "[FAIL]" in ln or "[FATAL" in ln][-4:]
            raise AssertionError(" | ".join(fails or [verdict]))
        return verdict.replace("=== ", "").replace(" ===", "")
    return _runner
