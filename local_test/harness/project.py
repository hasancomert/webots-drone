"""Tek bir maç için geçici Webots projesi kurar (resmi dosyalara dokunmadan, kopyalayarak).

Kurulan yapı:
  <dest>/protos, <dest>/plugins            depodan aynen
  <dest>/worlds/<world>                    yerel ya da resmi world (istenirse senkron yapılmış)
  <dest>/controllers/utils, motions        depodan aynen (iki taraf da bunları kullanır)
  <dest>/controllers/participant           kırmızı robot: seçilen controller
  <dest>/controllers/opponent              mavi robot: seçilen controller, participant.py -> opponent.py
  <dest>/controllers/referee_local         yerel hakem (ya da resmi hakem: controllers/referee)
"""

import shutil
from pathlib import Path

ASYNC_LINE = 'synchronization FALSE'
SYNC_LINE = 'synchronization TRUE'
_IGNORE = shutil.ignore_patterns('__pycache__', '*.pyc')


def patch_world(text, *, sync):
    """sync=True ise iki robotu da senkron yapar. World'de tam iki asenkron robot yoksa ValueError."""
    count = text.count(ASYNC_LINE)
    if count != 2:
        raise ValueError(f"World'de 2 adet '{ASYNC_LINE}' bekleniyordu, {count} bulundu")
    return text.replace(ASYNC_LINE, SYNC_LINE) if sync else text


def assemble_project(dest, repo_root, participant, opponent, *, sync, referee='local'):
    """Projeyi dest altına kurar ve world dosyasının yolunu döndürür. referee: 'local' ya da 'official'."""
    dest, repo_root = Path(dest), Path(repo_root)
    if referee == 'local':
        world_source = repo_root / 'local_test' / 'worlds' / 'wrestling_local.wbt'
        referee_source = repo_root / 'local_test' / 'referee_local'
        referee_name = 'referee_local'
    elif referee == 'official':
        world_source = repo_root / 'worlds' / 'wrestling.wbt'
        referee_source = repo_root / 'controllers' / 'referee'
        referee_name = 'referee'
    else:
        raise ValueError(f'Bilinmeyen hakem: {referee!r}')

    controllers = dest / 'controllers'
    for folder in ('protos', 'plugins'):
        shutil.copytree(repo_root / folder, dest / folder, ignore=_IGNORE)
    for folder in ('utils', 'motions'):
        shutil.copytree(repo_root / 'controllers' / folder, controllers / folder, ignore=_IGNORE)
    shutil.copytree(participant.path, controllers / 'participant', ignore=_IGNORE)
    shutil.copytree(opponent.path, controllers / 'opponent', ignore=_IGNORE)
    (controllers / 'opponent' / 'participant.py').rename(controllers / 'opponent' / 'opponent.py')
    shutil.copytree(referee_source, controllers / referee_name, ignore=_IGNORE)

    world = dest / 'worlds' / world_source.name
    world.parent.mkdir(parents=True)
    # Bayt düzeyinde yaz: satır sonları (Windows'ta CRLF olabilir) aynen korunsun.
    world.write_bytes(patch_world(world_source.read_bytes().decode('utf-8'), sync=sync).encode('utf-8'))
    return world
