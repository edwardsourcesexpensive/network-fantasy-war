"""Contract for the multiplayer tabletop's responsive board shell."""
from webui.multiplayer.app import app


def test_card_art_is_served_by_both_apps():
    from webui.app import app as single_player_app
    from prototype.card import ALL_CARDS
    from prototype.visuals import get_faction_art

    card = ALL_CARDS[0]
    url, _ = get_faction_art(card.color.name, card.name)
    assert url
    for game_app in (single_player_app, app):
        response = game_app.test_client().get(url)
        assert response.status_code == 200
        assert response.content_type.startswith('image/')


def test_board_and_links_share_the_scrollable_stage():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert '<div id="board-stage">' in html
    assert html.index('<div id="board-stage">') < html.index('<div id="board-inner"></div>') < html.index('<svg id="svg-links"')
    assert "getElementById('board-stage')" in html


def test_tabletop_indicates_each_layer_and_has_responsive_controls():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'class="layer-label"' in html
    assert 'class="controls-actions"' in html
    assert 'class="hand-heading"' in html


def test_board_card_selection_does_not_reference_out_of_scope_cell():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'showCardDetail(window._lastCell||cell)' not in html
    assert 'onmouseenter="window._lastCell=cell"' not in html


def test_flipping_the_board_repositions_links():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    body = html.split('function flipBoard() {', 1)[1].split('}', 1)[0]
    assert 'renderLinks(state)' in body


def test_base_layer_highlight_follows_player_not_screen_orientation():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert 'myTurn && !isAttack && player === MY_ID && gameLayer === 1' in html


def test_fullscreen_control_is_inside_scrollable_toolbar():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    assert "document.querySelector('.controls-actions').appendChild(btn)" in html
