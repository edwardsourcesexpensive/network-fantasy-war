"""The re-themed PDF assets are delivered by both game servers."""
from pathlib import Path
from webui.multiplayer.app import app as multiplayer_app
from webui.app import app as single_player_app

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'design-mockups' / 'pdf-baselines'


def test_themed_documents_and_originals_are_present():
    paths = ('NFW-Reglas-Jugador.pdf', 'rules-reference-comprehensive.pdf',
             'ui-guide.pdf', 'deck-guide.pdf', 'webui/static/NFW-Reglas-Jugador.pdf')
    for name in paths:
        original = (BASE / name).read_bytes()
        themed = (ROOT / name).read_bytes()
        assert original.startswith(b'%PDF-') and themed.startswith(b'%PDF-')
        assert original != themed


def test_rules_routes_serve_their_themed_files():
    response = multiplayer_app.test_client().get('/rules')
    assert response.status_code == 200
    assert response.data == (ROOT / 'NFW-Reglas-Jugador.pdf').read_bytes()
    response = single_player_app.test_client().get('/reglas')
    assert response.status_code == 200
    assert response.data == (ROOT / 'webui/static/NFW-Reglas-Jugador.pdf').read_bytes()
