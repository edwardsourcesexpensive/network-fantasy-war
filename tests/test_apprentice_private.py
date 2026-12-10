"""Aprendiz de Alquimia's on-entry look is accurate and private."""
import json

from prototype.card import ALL_CARDS, CardInstance
from prototype.game import GameState
from prototype.serialize import serialize_state

CARDS = {c.name: c for c in ALL_CARDS}


def controlled_game(deck_names, opponent_hand=()):
    game = GameState([], [])
    game.start_turn()
    game.entry_phase()
    apprentice = CardInstance(21, CARDS['Aprendiz de Alquimia'], 0)
    game.hands[0].append(apprentice)
    game.all_cards[apprentice.card_id] = apprentice
    for cid, name in enumerate(deck_names, 100):
        card = CardInstance(cid, CARDS[name], 0)
        game.decks[0].append(card)
        game.all_cards[cid] = card
    for cid, name in enumerate(opponent_hand, 200):
        card = CardInstance(cid, CARDS[name], 1)
        game.hands[1].append(card)
        game.all_cards[cid] = card
    return game


def test_apprentice_privately_views_exact_top_card_without_moving_it():
    game = controlled_game(['Recluta de la Escala', 'Campeón del Filo Carmesí', 'Abadesa del Voto Eterno'])
    before = [c.card_id for c in game.decks[0]]
    actions = game.actions_remaining
    assert game.play_card(0, 0, 1, 0) is None
    assert [c.card_id for c in game.decks[0]] == before
    assert game.actions_remaining == actions - 1
    owner = serialize_state(game, player_id=0)
    opponent = serialize_state(game, player_id=1)
    notices = owner['pending_private_peeks']
    assert len(notices) == 1
    assert notices[0]['source'] == 'Aprendiz de Alquimia'
    assert notices[0]['cards'] == ['Abadesa del Voto Eterno']
    assert opponent['pending_private_peeks'] == []
    opponent_json = json.dumps(opponent, ensure_ascii=False)
    assert 'Abadesa del Voto Eterno' not in opponent_json
    assert 'Campeón del Filo Carmesí' not in opponent_json


def test_player_two_only_receives_their_own_notice():
    game = GameState([], [])
    game.start_turn(); game.entry_phase()
    game.active_player = 1
    apprentice = CardInstance(1021, CARDS['Aprendiz de Alquimia'], 1)
    secret = CardInstance(1022, CARDS['Abadesa del Voto Eterno'], 1)
    game.hands[1].append(apprentice); game.all_cards[1021] = apprentice
    game.decks[1].append(secret); game.all_cards[1022] = secret
    assert game.play_card(1, 0, 1, 0) is None
    owner = serialize_state(game, player_id=1)
    opponent = serialize_state(game, player_id=0)
    assert owner['pending_private_peeks'][0]['cards'] == ['Abadesa del Voto Eterno']
    assert opponent['pending_private_peeks'] == []
    assert 'Abadesa del Voto Eterno' not in json.dumps(opponent, ensure_ascii=False)


def test_empty_reserve_still_gives_private_empty_notice():
    game = controlled_game([])
    assert game.play_card(0, 0, 1, 0) is None
    owner = serialize_state(game, player_id=0)
    opponent = serialize_state(game, player_id=1)
    assert owner['pending_private_peeks'][0]['cards'] == []
    assert opponent['pending_private_peeks'] == []
    assert game.decks[0] == []


def test_each_apprentice_creates_one_independent_private_notice():
    game = controlled_game(['Abadesa del Voto Eterno'])
    other = CardInstance(22, CARDS['Aprendiz de Alquimia'], 0)
    game.hands[0].append(other)
    game.all_cards[22] = other
    assert game.play_card(0, 0, 1, 0) is None
    assert game.play_card(0, 0, 1, 2) is None
    notices = game.pending_private_peeks[0]
    assert len(notices) == 2
    assert notices[0]['id'] != notices[1]['id']
    assert all(n['cards'] == ['Abadesa del Voto Eterno'] for n in notices)


def test_private_peek_socket_delivery_reconnect_and_authorized_ack():
    from webui.multiplayer.app import app, socketio, rooms
    host = socketio.test_client(app)
    guest = socketio.test_client(app)
    reconnect = None
    code = None
    try:
        host.emit('create_room', {'deck': 'filo'})
        created = next(m['args'][0] for m in host.get_received() if m['name'] == 'room_created')
        code, token = created['code'], created['token']
        guest.emit('join_room', {'code': code, 'deck': 'jardin'})
        host.get_received(); guest.get_received()
        game = controlled_game(['Recluta de la Escala', 'Abadesa del Voto Eterno'],
                               opponent_hand=['Campeón del Filo Carmesí'])
        rooms[code]['game'] = game
        host.emit('game_action', {'action': 'play', 'args': {'hand_index': 0, 'layer': 1, 'meridian': 0}})
        owner_messages = host.get_received()
        opponent_messages = guest.get_received()
        owner = next(m['args'][0] for m in owner_messages if m['name'] == 'state_update')
        assert owner['pending_private_peeks'][0]['cards'] == ['Abadesa del Voto Eterno']
        notice_id = owner['pending_private_peeks'][0]['id']
        assert 'Abadesa del Voto Eterno' not in json.dumps(opponent_messages, ensure_ascii=False)
        assert 'Campeón del Filo Carmesí' not in json.dumps(owner_messages, ensure_ascii=False)
        guest.emit('ack_private_peek', {'id': notice_id})
        assert len(game.pending_private_peeks[0]) == 1
        host.disconnect()
        reconnect = socketio.test_client(app)
        reconnect.emit('rejoin_game', {'code': code, 'player_id': 0, 'token': token})
        state = next(m['args'][0] for m in reconnect.get_received() if m['name'] == 'state_update')
        assert state['pending_private_peeks'][0]['id'] == notice_id
        reconnect.emit('ack_private_peek', {'id': notice_id})
        assert game.pending_private_peeks[0] == []
        refreshed = next(m['args'][0] for m in reconnect.get_received() if m['name'] == 'state_update')
        assert refreshed['pending_private_peeks'] == []
    finally:
        for client in (host, guest, reconnect):
            if client and client.is_connected():
                client.disconnect()
        if code is not None:
            rooms.pop(code, None)


def test_legacy_single_player_can_acknowledge_its_pending_view():
    from webui.app import app, games
    game = controlled_game(['Abadesa del Voto Eterno'])
    game_id = 'test-private-peek-legacy'
    client = app.test_client()
    try:
        games[game_id] = game
        with client.session_transaction() as session:
            session['game_id'] = game_id
        response = client.post('/api/action', json={
            'action': 'play', 'args': {'hand_index': 0, 'layer': 1, 'meridian': 0},
        })
        state = response.get_json()['state']
        notice = state['pending_private_peeks'][0]
        assert notice['cards'] == ['Abadesa del Voto Eterno']
        response = client.post('/api/private-peek/ack', json={'id': notice['id']})
        assert response.status_code == 200
        assert response.get_json()['state']['pending_private_peeks'] == []
    finally:
        games.pop(game_id, None)


def test_multiplayer_state_hides_opponent_hand_but_single_player_keeps_both():
    game = controlled_game([], opponent_hand=['Campeón del Filo Carmesí'])
    owner = serialize_state(game, player_id=0)
    opponent = serialize_state(game, player_id=1)
    assert 'Campeón del Filo Carmesí' not in json.dumps(owner, ensure_ascii=False)
    assert [c['name'] for c in opponent['hand']] == ['Campeón del Filo Carmesí']
    local = serialize_state(game)
    assert local['hands'][1][0]['name'] == 'Campeón del Filo Carmesí'
