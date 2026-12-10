#!/usr/bin/env python3
"""Inicia Network Fantasy War localmente y abre el navegador predeterminado.

El servidor se limita a localhost y se reutiliza entre aperturas del acceso,
sin interferir con otros servidores NFW ni usar Railway.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(__file__).resolve()
DEFAULT_STATE = Path(os.environ.get('XDG_CACHE_HOME', str(Path.home() / '.cache'))) / 'network-fantasy-war'


def start_tick(pid: int) -> str:
    # /proc/<pid>/stat field 22; el nombre entre paréntesis puede contener espacios.
    data = Path(f'/proc/{pid}/stat').read_text()
    return data.rsplit(') ', 1)[1].split()[19]


def owns_port(pid: int, port: int) -> bool:
    """Confirmar que este proceso escucha en 127.0.0.1, no otro servicio."""
    try:
        inodes = set()
        for descriptor in Path(f'/proc/{pid}/fd').iterdir():
            try:
                target = os.readlink(descriptor)
            except OSError:
                continue
            if target.startswith('socket:[') and target.endswith(']'):
                inodes.add(target[8:-1])
        for row in Path('/proc/net/tcp').read_text().splitlines()[1:]:
            fields = row.split()
            if fields[1] == f'0100007F:{port:04X}' and fields[3] == '0A' and fields[9] in inodes:
                return True
    except (OSError, ValueError, IndexError):
        return False
    return False


def owned_process(record: dict) -> bool:
    try:
        pid, port = int(record['pid']), int(record['port'])
        cmd = Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
        return (str(SCRIPT).encode() in cmd and b'--serve' in cmd and b'--port' in cmd
                and str(port).encode() in cmd and start_tick(pid) == str(record['start_tick'])
                and Path(f'/proc/{pid}/cwd').resolve() == ROOT and owns_port(pid, port))
    except (OSError, ValueError, KeyError, IndexError):
        return False


def ready(port: int) -> bool:
    try:
        url = f'http://127.0.0.1:{port}'
        with urllib.request.urlopen(url + '/', timeout=1) as response:
            html = response.read(200_000).decode('utf-8')
        with urllib.request.urlopen(url + '/api/decks', timeout=1) as response:
            decks = json.load(response)
        return ('<html' in html.lower() and isinstance(decks, dict) and bool(decks))
    except (OSError, ValueError, urllib.error.URLError):
        return False


def is_free(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(('127.0.0.1', port))
        return True
    except OSError:
        return False


def serve(port: int) -> None:
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from webui.multiplayer.app import app, socketio
    socketio.run(app, host='127.0.0.1', port=port, debug=False, allow_unsafe_werkzeug=True)


def code_generation() -> str:
    """Cambios de código requieren otro servidor, sin cortar partidas existentes."""
    digest = hashlib.sha256()
    files = [SCRIPT, ROOT / 'webui/multiplayer/app.py', ROOT / 'webui/multiplayer/__init__.py']
    files += list((ROOT / 'prototype').rglob('*.py'))
    files += list((ROOT / 'webui/multiplayer/templates').rglob('*.html'))
    for path in sorted(files):
        digest.update(str(path.relative_to(ROOT)).encode('utf-8'))
        digest.update(b'\0')
        digest.update(path.read_bytes())
        digest.update(b'\0')
    return digest.hexdigest()


def start_or_reuse(state_dir: Path, preferred: int) -> dict:
    state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_file = state_dir / 'server.json'
    log_file = state_dir / 'server.log'
    with (state_dir / 'launcher.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        generation = code_generation()
        try:
            record = json.loads(state_file.read_text(encoding='utf-8'))
            if record.get('generation') == generation and owned_process(record) and ready(int(record['port'])):
                return {**record, 'url': f"http://127.0.0.1:{record['port']}/", 'reused': True}
        except (OSError, ValueError, TypeError, KeyError):
            pass

        # No detener ni reutilizar procesos ajenos: elegir un puerto local libre.
        ports = list(range(preferred, min(preferred + 32, 65536)))
        if len(ports) < 32:
            ports += list(range(1024, 1024 + 32 - len(ports)))
        for port in ports:
            if not is_free(port):
                continue
            with log_file.open('ab') as log:
                process = subprocess.Popen(
                    [sys.executable, str(SCRIPT), '--serve', '--port', str(port)],
                    cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, close_fds=True,
                )
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                if owns_port(process.pid, port) and ready(port):
                    record = {'pid': process.pid, 'port': port, 'start_tick': start_tick(process.pid), 'generation': generation}
                    temp = state_dir / 'server.json.new'
                    temp.write_text(json.dumps(record), encoding='utf-8')
                    os.replace(temp, state_file)
                    return {**record, 'url': f'http://127.0.0.1:{port}/', 'reused': False}
                time.sleep(.15)
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            # Un proceso ajeno pudo ocupar el puerto entre bind y arranque.
            if not is_free(port):
                continue
            raise RuntimeError(f'No se pudo iniciar el juego. Revisa {log_file}')
        raise RuntimeError('No se encontró un puerto local libre para el juego.')


def open_browser(url: str) -> None:
    process = subprocess.Popen(['xdg-open', url], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True, close_fds=True)
    try:
        code = process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        # Algunos navegadores mantienen xdg-open vivo mientras la ventana está abierta.
        return
    if code:
        raise RuntimeError('No se pudo abrir el navegador predeterminado.')


def notify_error(message: str) -> None:
    try:
        subprocess.run(['notify-send', 'Network Fantasy War', message], timeout=3,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serve', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--no-browser', action='store_true', help='Iniciar sin abrir una ventana')
    parser.add_argument('--state-dir', type=Path, default=DEFAULT_STATE, help=argparse.SUPPRESS)
    parser.add_argument('--port', type=int, default=5199, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('El puerto debe estar entre 1024 y 65535')
    if args.serve:
        serve(args.port)
        return 0
    try:
        result = start_or_reuse(args.state_dir, args.port)
        if not args.no_browser:
            open_browser(result['url'])
        print(json.dumps(result))
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f'Network Fantasy War: {exc}', file=sys.stderr)
        if not args.no_browser:
            notify_error(str(exc))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
