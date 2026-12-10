"""Shared visual theme for the two self-contained guided matches."""
from pathlib import Path
from webui.multiplayer.app import app
from prototype.visuals import ART_BASE, slugify
import re

ROOT = Path(__file__).resolve().parents[1]


def test_guided_matches_share_the_battle_theme():
    for name in ('tutorial-network-fantasy-war.html', 'tutorial-fase-ataque-network-fantasy-war.html'):
        html = (ROOT / name).read_text(encoding='utf-8')
        assert 'NFW — tema de partida guiada' in html
        assert 'prefers-reduced-motion:reduce' in html
        assert "location.protocol === 'file:'" in html
        assert '/card-art/sellador/_m2@2x.webp' in html
        assert 'demo-card-art' in html


def test_offline_art_exists_for_every_demo_card():
    pattern = r'name\s*:\s*"([^"]+)"\s*,\s*(?:side\s*:\s*"[^"]+"\s*,\s*)?faction\s*:\s*"([^"]+)"'
    for name in ('tutorial-network-fantasy-war.html', 'tutorial-fase-ataque-network-fantasy-war.html'):
        html = (ROOT / name).read_text(encoding='utf-8')
        cards = re.findall(pattern, html)
        assert cards
        for card, faction in cards:
            assert (Path(ART_BASE) / slugify(faction) / (slugify(card) + '.webp')).is_file(), card


def test_rapid_demo_navigation_ignores_obsolete_svg_draws():
    main = (ROOT / 'tutorial-network-fantasy-war.html').read_text(encoding='utf-8')
    attack = (ROOT / 'tutorial-fase-ataque-network-fantasy-war.html').read_text(encoding='utf-8')
    assert 'if (currentStep === scheduledStep) drawLinks(state)' in main
    assert 'if (current === scheduledStep) drawLinks(state,step)' in attack


def test_guided_matches_are_served():
    client = app.test_client()
    for route in ('/tutorial', '/tutorial-ataque'):
        assert client.get(route).status_code == 200
