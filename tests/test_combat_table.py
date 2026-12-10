"""Gameplay layout and formation overlay contracts."""
from webui.multiplayer.app import app


def test_hand_dock_exposes_scores_and_nearby_actions():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'id="hand-dock"' in html
    assert 'id="hud-self-seals"' in html
    assert 'id="hud-enemy-seals"' in html
    assert "s.seals[MY_ID]" in html
    assert "s.seals[1 - MY_ID]" in html
    assert "s.active_player === MY_ID ? 'TUS ACC.' : 'ACC. RIVAL'" in html
    assert html.index('id="board-container"') < html.index('id="hand-dock"')
    dock = html.split('id="hand-dock"', 1)[1].split('id="squads-panel"', 1)[0]
    assert 'id="hand-cards"' in dock
    assert 'class="controls-actions"' in dock
    assert 'id="actions-counter"' in dock
    assert 'grid-template-columns:repeat(2,minmax(0,1fr))' in html


def test_real_squad_cycles_have_translucent_polygon_overlay():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'function formationCycle(' in html
    assert 'class="formation-area ' in html
    assert 'formation-node' in html
    assert 'data-formation-symbol' in html
    assert 'formation-card-mask' in html
    assert 'links_pairs' in html
    assert 'pointer-events:none' in html
    assert 'prefers-reduced-motion:reduce' in html


def test_empty_cell_selection_does_not_depend_on_implicit_event():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'function selectBoardCell(player, gameLayer, m, cell)' in html
    assert "cell.classList.add('playable')" in html
    assert 'event.target.classList.add' not in html


def test_territories_are_identified_relative_to_the_current_player():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert "player === MY_ID ? 'own' : 'enemy'" in html
    assert 'territory-own' in html
    assert 'territory-enemy' in html
