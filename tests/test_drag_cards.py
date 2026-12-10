from webui.multiplayer.app import app


def test_multiplayer_board_exposes_drag_targets_and_hand_cards():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'data-drop-player=' in html
    assert 'data-drop-layer=' in html
    assert 'data-drop-meridian=' in html
    assert 'data-hand-index=' in html
    assert 'data-drop-frontier' in html


def test_drag_uses_pointer_events_and_preserves_click_play():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert "addEventListener('pointerdown'" in html
    assert "addEventListener('pointermove'" in html
    assert "addEventListener('pointerup'" in html
    assert "addEventListener('pointercancel'" in html
    assert "socket.emit('game_action', { action: 'play'" in html
    assert "onclick=\"doAction('play')\"" in html


def test_frontier_spies_remain_visible_after_they_are_played():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'function renderFrontierSpies(' in html
    assert 'renderFrontierSpies(s)' in html
    assert "s.frontier" in html
