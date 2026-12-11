"""Check tracked and publishable files for personal paths, credentials and private binary assets."""
from pathlib import Path
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {'.git', '.venv', 'venv', '__pycache__', 'build', 'dist', 'workspaces', 'private', 'out', 'revisions'}
PATTERNS = [re.compile(r'/Users/[A-Za-z0-9_\u4e00-\u9fff.-]+/'),
            re.compile(r'\bwxid_[A-Za-z0-9_]+'),
            re.compile(r'\bgh[pousr]_[A-Za-z0-9]{24,}'),
            re.compile(r'\bsk-[A-Za-z0-9_-]{24,}'),
            re.compile(r'(?i)(?:authorization|api[_-]?key|password|cookie)\s*[:=]\s*["\'](?:Bearer )?[A-Za-z0-9+/=_-]{16,}')]
BINARY_FORBIDDEN = {'.psd', '.ai', '.doc', '.docx', '.pdf', '.db', '.sqlite', '.ttf', '.otf', '.ttc', '.zip', '.gz'}


def main():
    candidates = set()
    for folder, dirs, files in os.walk(str(ROOT), followlinks=False):
        dirs[:] = [n for n in dirs if n not in EXCLUDED and not n.endswith('.egg-info')]
        for name in files:
            if name == '.git':
                continue  # Administrative pointer in a Git submodule checkout.
            candidates.add((Path(folder) / name).relative_to(ROOT).as_posix())
    result = subprocess.run(['git', 'ls-files', '-z'], cwd=str(ROOT), capture_output=True)
    if result.returncode == 0:
        candidates.update(x for x in result.stdout.decode().split('\x00') if x)
    errors = []
    for rel in sorted(candidates):
        p = ROOT / rel
        if not p.exists() and not p.is_symlink():
            errors.append(rel + ': tracked file missing from working tree')
            continue
        if p.is_symlink() or p.suffix.lower() in BINARY_FORBIDDEN or p.name.startswith('.env'):
            errors.append(rel + ': unexpected link/private asset type')
            continue
        if p.stat().st_size > 2 * 1024 * 1024:
            errors.append(rel + ': file larger than public source limit')
            continue
        if p.suffix.lower() in {'.png', '.jpg'}:
            if not (rel.startswith('examples/demo/assets/') or rel in {
                    'docs/workbench.png', 'templates/photoshop/xiumi-cover-upper-preview.png',
                    'templates/photoshop/xiumi-cover-lower-preview.png'}):
                errors.append(rel + ': image outside synthetic demo/screenshot allowlist')
            continue
        try:
            text = p.read_text(encoding='utf-8')
        except UnicodeError:
            errors.append(rel + ': unexpected binary content')
            continue
        for pattern in PATTERNS:
            if pattern.search(text):
                errors.append(rel + ': personal path or credential-shaped value')
                break
    if errors:
        print('\n'.join(errors))
        return 1
    print('Public source check passed: %d files; only synthetic demo images allowed.' % len(candidates))
    return 0


if __name__ == '__main__':
    sys.exit(main())
