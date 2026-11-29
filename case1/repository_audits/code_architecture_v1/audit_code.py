#!/usr/bin/env python3
"""Read-only, standard-library audit of a pinned Git snapshot; no model imports."""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
from collections import defaultdict


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def category(path):
    parts = PurePosixPath(path).parts
    if 'research_archive' in parts or 'legacy' in parts:
        return 'historical'
    if 'tests' in parts or parts[-1].startswith('test_'):
        return 'test'
    return 'study' if 'studies' in parts else 'other'


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = dotted(node.value)
        return prefix + '.' + node.attr if prefix else node.attr
    return ''


def body_hash(node):
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    # Exact AST after ignoring formatting and docstrings; NOT semantic equivalence.
    return hashlib.sha256(ast.dump(ast.Module(body=body, type_ignores=[]), include_attributes=False).encode()).hexdigest()


def analyze(repo, ref, scope='case1'):
    sha = git(repo, 'rev-parse', '--verify', ref + '^{commit}').decode().strip()
    tree_args = ['ls-tree', '-r', '-z', '--name-only', sha]
    if scope == 'case1':
        tree_args += ['--', 'case1']
    elif scope != 'all':
        raise ValueError('Unknown audit scope')
    paths = sorted(p.decode() for p in git(repo, *tree_args).split(b'\0') if p.endswith(b'.py'))
    if not paths:
        raise ValueError('No tracked case1 Python files at selected commit')
    by_stem = defaultdict(list)
    for path in paths:
        by_stem[PurePosixPath(path).stem].append(path)
    files, imports, funcs, calls = [], [], [], []
    groups = defaultdict(list)
    for path in paths:
        raw = git(repo, 'show', sha + ':' + path)
        row = dict(path=path, category=category(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), status='OK', error='')
        try:
            tree = ast.parse(raw, filename=path)
        except (SyntaxError, UnicodeError, ValueError) as exc:
            row.update(status='PARSE_ERROR', error=str(exc))
            files.append(row)
            continue
        files.append(row)
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                modules = [(a.name, 0) for a in n.names] if isinstance(n, ast.Import) else [(n.module or '', n.level)]
                for name, level in modules:
                    candidates = by_stem.get(name.split('.')[-1], []) if name else []
                    # Candidate paths only: runtime sys.path/dynamic imports are not resolved.
                    imports.append(dict(path=path, line=n.lineno, module=name, relative_level=level, candidates=';'.join(candidates), resolution='AMBIGUOUS' if len(candidates)>1 else 'CANDIDATE' if candidates else 'EXTERNAL_OR_UNRESOLVED'))
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                h = body_hash(n)
                info = dict(path=path, category=row['category'], line=n.lineno, end_line=n.end_lineno, function=n.name, body_sha256=h, statements=len(n.body))
                funcs.append(info)
                if len(n.body)>=3:
                    groups[h].append(info)
            elif isinstance(n, ast.Call):
                name = dotted(n.func)
                if name.endswith(('.runpp', '.create_empty_network', '.create_model', '.solve_model', '.add_constraints', '.path.insert', '.spec_from_file_location', '.import_module')) or name in ('solve_fixed','build_net','measure','validate_trajectory'):
                    calls.append(dict(path=path, line=n.lineno, call=name))
    duplicates = [dict(group=h, **r) for h, items in sorted(groups.items()) if len({r['path'] for r in items})>1 for r in items]
    return sha, files, imports, funcs, calls, duplicates


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root', type=Path, required=True)
    p.add_argument('--ref', required=True)
    p.add_argument('--outdir', type=Path, required=True)
    p.add_argument('--scope', choices=['case1','all'], default='case1')
    a = p.parse_args(argv)
    if a.outdir.exists():
        raise FileExistsError(a.outdir)
    sha, files, imports, funcs, calls, duplicates = analyze(a.repo_root, a.ref, a.scope)
    a.outdir.mkdir(parents=True, exist_ok=False)
    for filename, rows, fields in [
        ('files.csv', files, ['path','category','bytes','sha256','status','error']),
        ('imports.csv', imports, ['path','line','module','relative_level','candidates','resolution']),
        ('functions.csv', funcs, ['path','category','line','end_line','function','body_sha256','statements']),
        ('model_calls.csv', calls, ['path','line','call']),
        ('duplicate_bodies.csv', duplicates, ['group','path','category','line','end_line','function','body_sha256','statements'])]:
        write_csv(a.outdir/filename, rows, fields)
    report = dict(commit=sha, scope=a.scope, tracked_python=len(files), parsed=sum(r['status']=='OK' for r in files), parse_errors=sum(r['status']!='OK' for r in files), function_count=len(funcs), candidate_duplicate_groups=len({r['group'] for r in duplicates}), model_call_count=len(calls), categories={k:sum(r['category']==k for r in files) for k in sorted({r['category'] for r in files})}, limitations=['Static AST only; no model imports or solver execution', 'Import candidates by filename are not runtime resolution', 'Exact AST-body matches are not semantic equivalence; near duplicates require manual review', 'Archived Python inside ZIPs and notebooks excluded'])
    (a.outdir/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
