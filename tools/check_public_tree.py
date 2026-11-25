"""Fail closed if the public Git tree contains non-website files.

Inspect staged/tracked content, not ignored local server backups. Report paths
and reasons only; never print matching credential values or file contents.
"""
from pathlib import PurePosixPath
import re
import subprocess
import sys


ROOT_FILES = {
    '.gitignore', '.nojekyll', 'CNAME', 'index.html', 'style.css', 'lang.js',
    'contact.html', 'contact.css', 'contact.js', 'home-contact.css',
    'knowledge-base.html', 'knowledge-base.css', 'multimodal-gallery.css',
    'multimodal-gallery.js', 'robots.txt', 'sitemap.xml',
}
SOURCE_FILES = {
    'tools/AIRPORTS.md', 'tools/build_airports.py', 'tools/check_public_tree.py',
    'tests/airports.test.cjs', 'tests/test_public_tree.py',
    '.github/workflows/site-safety.yml',
}
EXTENSIONS = {
    'assets': {'.webp', '.png', '.jpg', '.jpeg', '.svg', '.css', '.js', '.json', '.txt'},
    'knowledge': {'.html', '.css', '.js', '.json', '.gz', '.webp', '.png', '.jpg',
                  '.jpeg', '.svg', '.txt', '.md', '.pdf', '.mjs'},
    'services': {'.html', '.css', '.js', '.webp', '.png', '.jpg', '.jpeg', '.svg'},
}
PRIVATE_NAME = re.compile(
    r'(^|/)(?:backups?|__pycache__|\.ssh|\.env[^/]*|client_secret[^/]*|'
    r'credentials[^/]*|sama-track-hetzner|sama_backups|public_html|www_logs)(?:/|$)', re.I)
SECRET_MARKERS = (
    re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    re.compile(rb'"(?:client_secret|private_key|refresh_token)"\s*:\s*"[^"\s]{8,}"'),
    re.compile(rb'\bgh[pousr]_[A-Za-z0-9]{30,}\b'),
    re.compile(rb'\bgithub_pat_[A-Za-z0-9_]{40,}\b'),
)


def path_error(name):
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name:
        return 'unsafe path'
    if PRIVATE_NAME.search(name):
        return 'private/runtime path'
    if name in ROOT_FILES or name in SOURCE_FILES:
        return None
    if len(path.parts) < 2 or path.parts[0] not in EXTENSIONS:
        return 'outside static website allowlist'
    if any(part.startswith('.') for part in path.parts):
        return 'hidden file in public content'
    if path.suffix.lower() not in EXTENSIONS[path.parts[0]]:
        return 'non-static file extension'
    if path.suffix.lower() == '.gz' and not name.endswith('.json.gz'):
        return 'only public JSON datasets may be compressed'
    return None


def content_error(content):
    if content.startswith(b'SQLite format 3\x00'):
        return 'database content'
    if any(pattern.search(content) for pattern in SECRET_MARKERS):
        return 'credential marker'
    return None


def check():
    tracked = subprocess.check_output(['git', 'ls-files', '-s', '-z']).split(b'\x00')
    entries = []
    for entry in tracked:
        if not entry:
            continue
        info, raw_name = entry.split(b'\t', 1)
        mode, oid, stage = info.split()
        name = raw_name.decode('utf-8')
        reason = path_error(name)
        if mode not in (b'100644', b'100755') or stage != b'0':
            reason = 'symlink, submodule or unresolved index entry'
        entries.append((name, oid, reason))
    failed = False
    with subprocess.Popen(['git', 'cat-file', '--batch'], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as reader:
        for name, oid, reason in entries:
            if reason is None:
                reader.stdin.write(oid + b'\n')
                reader.stdin.flush()
                header = reader.stdout.readline().split()
                if len(header) != 3 or header[1] != b'blob':
                    raise RuntimeError('Unable to inspect tracked blob')
                content = reader.stdout.read(int(header[2]))
                reader.stdout.read(1)
                reason = content_error(content)
            if reason:
                print(f'BLOCKED {name}: {reason}')
                failed = True
        reader.stdin.close()
        reader.wait()
    if failed:
        return 1
    print(f'Public tree safe: {len(entries)} tracked website/source files; no runtime/data paths.')
    return 0


if __name__ == '__main__':
    sys.exit(check())
