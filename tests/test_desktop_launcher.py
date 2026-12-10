"""Desktop launcher: local server startup, reuse and occupied-port safety."""
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'desktop_launcher.py'


def invoke(state_dir, port=5199):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), '--no-browser', '--state-dir', str(state_dir), '--port', str(port)],
        cwd=ROOT, text=True, capture_output=True, timeout=35, check=True,
    )
    return json.loads(result.stdout.strip())


def stop_owned_server(record):
    pid = record.get('pid')
    if not pid:
        return
    try:
        cmd = Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\x00', b' ')
        if b'desktop_launcher.py' in cmd and b'--serve' in cmd:
            os.kill(pid, signal.SIGTERM)
    except (OSError, ProcessLookupError):
        pass


def test_desktop_game_does_not_depend_on_socket_io_cdn():
    from webui.multiplayer.app import app
    client = app.test_client()
    for path in ('/', '/mp-game'):
        html = client.get(path).get_data(as_text=True)
        assert '/static/vendor/socket.io-4.7.2.min.js' in html
        assert 'cdn.socket.io' not in html
    script = client.get('/static/vendor/socket.io-4.7.2.min.js')
    assert script.status_code == 200
    assert len(script.data) > 10_000


def test_starts_local_game_and_reuses_same_server(tmp_path):
    record = {}
    try:
        record = invoke(tmp_path)
        assert record['url'].startswith('http://127.0.0.1:')
        assert record['reused'] is False
        with urllib.request.urlopen(record['url'], timeout=4) as response:
            html = response.read().decode()
        assert 'showSolo()' in html and 'showCreate()' in html and 'menu-scene' in html
        again = invoke(tmp_path)
        assert again['reused'] is True
        assert (again['pid'], again['port']) == (record['pid'], record['port'])
    finally:
        stop_owned_server(record)


def test_changed_code_starts_new_server_without_stopping_old_games(tmp_path):
    first, second = {}, {}
    try:
        first = invoke(tmp_path)
        state_file = tmp_path / 'server.json'
        old = json.loads(state_file.read_text())
        old['generation'] = 'obsolete'
        state_file.write_text(json.dumps(old))
        second = invoke(tmp_path)
        assert second['pid'] != first['pid']
        assert second['reused'] is False
        with urllib.request.urlopen(first['url'], timeout=4) as response:
            assert response.status == 200
        assert invoke(tmp_path)['pid'] == second['pid']
    finally:
        stop_owned_server(first)
        stop_owned_server(second)


def test_simultaneous_shortcuts_reuse_one_server(tmp_path):
    command = [sys.executable, str(SCRIPT), '--no-browser', '--state-dir', str(tmp_path), '--port', '5199']
    children = [subprocess.Popen(command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                for _ in range(2)]
    records = []
    try:
        for child in children:
            stdout, stderr = child.communicate(timeout=35)
            assert child.returncode == 0, stderr
            records.append(json.loads(stdout))
        assert records[0]['pid'] == records[1]['pid']
        assert sorted(record['reused'] for record in records) == [False, True]
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
                child.wait()
        for record in records:
            stop_owned_server(record)


def test_does_not_take_over_an_occupied_port(tmp_path):
    record = {}
    with socket.socket() as occupied:
        occupied.bind(('127.0.0.1', 0))
        occupied.listen(1)
        port = occupied.getsockname()[1]
        try:
            record = invoke(tmp_path, port)
            assert record['port'] != port
            assert record['reused'] is False
        finally:
            stop_owned_server(record)
