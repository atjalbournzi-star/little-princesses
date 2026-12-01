# erp_core/shared/dag_guard.py
# AST & SQL Static Verifier for Strict Acyclic DAG and Zero Cross-Module SQL
# Architectural Standards: Strictly <= 220 lines per file

import ast
import os
import re

OPERATIONAL_DOMAINS = {'sales_crm', 'atelier', 'supply_chain', 'hr_payroll'}
FOUNDATION_DOMAINS = {'identity', 'accounting'}

# Tables strictly owned by accounting; operational modules MUST use AccountingPostingContract
ACCOUNTING_OWNED_TABLES = {
    'journal_entries',
    'journal_entry_lines',
    'chart_of_accounts',
    'financial_vouchers',
    'expenses',
    'accounting_periods',
}

_DIRECT_SQL_WRITE_RE = re.compile(
    r'\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+(?:public\.)?([a-zA-Z_][a-zA-Z0-9_]*)\b',
    re.IGNORECASE,
)


def _iter_py_files(root_dir: str):
    for base, _, files in os.walk(root_dir):
        if '__pycache__' in base:
            continue
        for fname in files:
            if fname.endswith('.py'):
                yield os.path.join(base, fname)


def _extract_imports(file_path: str) -> list:
    with open(file_path, 'r', encoding='utf-8') as f:
        tree = ast.parse(f.read(), filename=file_path)
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def check_dag_violations(erp_core_root: str) -> list:
    """Verifies identity and accounting never import from operational domains."""
    violations = []
    for domain in FOUNDATION_DOMAINS:
        domain_dir = os.path.join(erp_core_root, domain)
        if not os.path.isdir(domain_dir):
            continue
        for fpath in _iter_py_files(domain_dir):
            rel = os.path.relpath(fpath, erp_core_root).replace('\\', '/')
            for imp in _extract_imports(fpath):
                for op in OPERATIONAL_DOMAINS:
                    if imp == f'erp_core.{op}' or imp.startswith(f'erp_core.{op}.'):
                        violations.append(f'DAG violation in {rel}: foundation domain imports {imp}')
    return violations


def check_cross_module_sql(erp_core_root: str) -> list:
    """Verifies operational modules in erp_core execute ZERO direct SQL writes on accounting tables."""
    violations = []
    for domain in OPERATIONAL_DOMAINS:
        domain_dir = os.path.join(erp_core_root, domain)
        if not os.path.isdir(domain_dir):
            continue
        for fpath in _iter_py_files(domain_dir):
            rel = os.path.relpath(fpath, erp_core_root).replace('\\', '/')
            with open(fpath, 'r', encoding='utf-8') as f:
                content = f.read()
            for match in _DIRECT_SQL_WRITE_RE.finditer(content):
                tbl = match.group(2).lower()
                if tbl in ACCOUNTING_OWNED_TABLES:
                    violations.append(f'Cross-module SQL violation in {rel}: direct {match.group(1)} on {tbl}')
    return violations


def audit_erp_core_architecture(erp_core_root: str) -> dict:
    dag_errors = check_dag_violations(erp_core_root)
    sql_errors = check_cross_module_sql(erp_core_root)
    return {
        'ok': not dag_errors and not sql_errors,
        'dag_violations': dag_errors,
        'cross_module_sql_violations': sql_errors,
    }
