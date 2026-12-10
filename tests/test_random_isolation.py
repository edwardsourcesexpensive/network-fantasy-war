import subprocess
import sys


def test_importing_card_definitions_preserves_global_random_state():
    probe = (
        'import random; random.seed(91827); before = random.getstate(); '
        'import prototype.card; assert random.getstate() == before'
    )
    result = subprocess.run([sys.executable, '-c', probe], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_room_code_uses_system_randomness(monkeypatch):
    from webui.multiplayer import app as server
    alphabet_seen = []
    def secure_choice(alphabet):
        alphabet_seen.append(alphabet)
        return 'Z'
    monkeypatch.setattr(server.secrets, 'choice', secure_choice)
    assert server.gen_code() == 'ZZZZ'
    assert alphabet_seen == [server.string.ascii_uppercase + server.string.digits] * 4
