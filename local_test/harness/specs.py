"""Komut satırındaki controller tanımını bir klasöre ve sürüm etiketine çevirir.

Tanım biçimleri:
  alice, bob, charlie, david, eve, fatima  -> local_test/opponents/<ad> (örnek rakipler)
  working                                 -> bu checkout'taki controllers/participant
  ref:<git-ref>                           -> o commit/tag'deki controllers/participant
  <klasör yolu>                           -> participant.py içeren herhangi bir klasör
"""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

DEMOS = ('alice', 'bob', 'charlie', 'david', 'eve', 'fatima')
PARTICIPANT_DIR = 'controllers/participant'


@dataclass(frozen=True)
class ControllerSource:
    name: str  # CSV'ye yazılan etiket
    path: Path  # participant.py dosyasının bulunduğu klasör
    version: str  # commit kısaltması; working için değişiklik varsa '-dirty' eki


def _git(repo_root, *args):
    return subprocess.run(['git', '-C', str(repo_root), *args], capture_output=True, check=True).stdout


def working_tree_version(repo_root):
    """HEAD'in kısa commit'i; controllers/ altında commit'lenmemiş değişiklik varsa '-dirty' ekli."""
    head = _git(repo_root, 'rev-parse', '--short=7', 'HEAD').decode().strip()
    dirty = _git(repo_root, 'status', '--porcelain', '--', 'controllers').strip()
    return head + '-dirty' if dirty else head


def _extract_ref(ref, repo_root, cache_dir):
    try:
        sha = _git(repo_root, 'rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}').decode().strip()
    except subprocess.CalledProcessError:
        raise ValueError(f'git ref bulunamadı: {ref}') from None
    dest = Path(cache_dir) / sha[:12] / 'participant'
    if not dest.is_dir():
        files = _git(repo_root, 'ls-tree', '-r', '--name-only', sha, '--', PARTICIPANT_DIR).decode().splitlines()
        if not files:
            raise ValueError(f'{ref} içinde {PARTICIPANT_DIR} yok')
        staging = dest.with_name('participant.partial')
        for name in files:
            target = staging / Path(name).relative_to(PARTICIPANT_DIR)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(_git(repo_root, 'show', f'{sha}:{name}'))
        staging.rename(dest)
    return sha, dest


def resolve_spec(spec, repo_root, cache_dir):
    """Tanımı ControllerSource'a çevirir; tanınmazsa ValueError."""
    repo_root = Path(repo_root)
    if spec in DEMOS:
        sources = json.loads((repo_root / 'local_test' / 'opponents' / 'sources.json').read_text(encoding='utf-8'))
        return ControllerSource(spec, repo_root / 'local_test' / 'opponents' / spec, sources[spec]['commit'][:7])
    if spec == 'working':
        return ControllerSource('working', repo_root / PARTICIPANT_DIR, working_tree_version(repo_root))
    if spec.startswith('ref:'):
        sha, path = _extract_ref(spec[len('ref:'):], repo_root, cache_dir)
        return ControllerSource(spec, path, sha[:7])
    folder = Path(spec)
    if (folder / 'participant.py').is_file():
        return ControllerSource(folder.name, folder, 'path')
    raise ValueError(f'Tanınmayan controller: {spec!r}. Geçerli biçimler: {", ".join(DEMOS)}, working, '
                     'ref:<git-ref> ya da participant.py içeren bir klasör yolu.')
