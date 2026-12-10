from webui.multiplayer.app import app
from prototype.card import ALL_CARDS
from prototype.visuals import card_to_svg


def test_compact_card_route_renders_compact_illustrated_face():
    card = ALL_CARDS[0]
    client = app.test_client()
    response = client.get('/api/card-svg/' + card.name, query_string={'variant': 'compact'})
    assert response.status_code == 200
    assert response.get_data(as_text=True) == card_to_svg(card, compact=True)
    assert response.get_data(as_text=True) != client.get('/api/card-svg/' + card.name).get_data(as_text=True)


def test_board_uses_compact_faces_and_preserves_selection_contract():
    html = app.test_client().get('/mp-game').get_data(as_text=True)
    board = html.split('function territoryHtml(', 1)[1].split('const factionArt', 1)[0]
    assert '?variant=compact' in board
    assert 'data-cid=' in board
    assert 'selectBoard(' in board
    assert 'mini-card-art icon' not in board
