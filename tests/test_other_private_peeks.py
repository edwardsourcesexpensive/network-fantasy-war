"""Private card observations never reveal hidden cards to the opponent."""

import json
from dataclasses import replace

import pytest

from prototype.card import ALL_CARDS, Ability, AbilityType, CardInstance
from prototype.game import GameState
from prototype.serialize import serialize_state


def definition(name):
    return next(card for card in ALL_CARDS if card.name == name)


def instance(name, owner, card_id):
    return CardInstance(card_id=card_id, definition=definition(name), owner=owner)


def game_for(player=0):
    game = GameState([], [])
    game.active_player = player
    game.start_turn()
    game.entry_phase()
    return game


def set_reserve(game, player):
    # The top of the reserve is the end of the list.
    names = ["Abadesa del Voto Eterno", "Campeón del Filo Carmesí", "Estratega de los Cien Hilos", "Agente del Silencio", "Sargento de la Escala de Hierro"]
    game.decks[player] = [instance(name, player, 1000 + i) for i, name in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[player]})
    return names


def play(game, player, name, card_id, meridian=0):
    card = instance(name, player, card_id)
    game.all_cards[card_id] = card
    game.hands[player].append(card)
    assert game.play_card(player, len(game.hands[player]) - 1, 1, meridian) is None
    return card


def assert_private_notice(game, player, source, expected):
    owner = serialize_state(game, player_id=player)
    opponent = serialize_state(game, player_id=1 - player)
    notices = owner["pending_private_peeks"]
    assert len(notices) == 1
    assert notices[0]["source"] == source
    assert notices[0]["cards"] == expected
    assert opponent["pending_private_peeks"] == []
    opponent_payload = json.dumps(opponent, ensure_ascii=False)
    for secret in expected:
        assert secret not in opponent_payload
        assert all(secret not in line for line in game.log)


@pytest.mark.parametrize("player", [0, 1])
def test_active_investigador_sees_three_privately(player):
    game = game_for(player)
    reserve = set_reserve(game, player)
    card = play(game, player, "Investigador", 100)
    assert game.use_ability(player, card, 0) is None
    assert_private_notice(game, player, "Investigador", list(reversed(reserve[-3:])))
    assert [c.definition.name for c in game.decks[player]] == reserve


def test_five_card_active_peek_is_private_and_in_deck_order():
    game = game_for()
    game.interactive_choice_players = {0}
    reserve = set_reserve(game, 0)
    card = play(game, 0, "Burócrata Imperial", 107)
    assert game.use_ability(0, card, 0) is None
    owner = serialize_state(game, player_id=0)
    opponent = serialize_state(game, player_id=1)
    assert [c['name'] for c in owner['pending_card_choice']['cards']] == list(reversed(reserve))
    assert opponent['pending_card_choice'] is None
    assert all(name not in json.dumps(opponent, ensure_ascii=False) for name in reserve)


def test_on_enter_aprendiz_laboratorio_reveals_only_top_card_privately():
    game = game_for()
    reserve = set_reserve(game, 0)
    play(game, 0, "Aprendiz de Laboratorio", 101)
    assert_private_notice(game, 0, "Aprendiz de Laboratorio", [reserve[-1]])


def test_start_of_turn_bibliotecaria_choice_is_private_before_draw():
    game = game_for()
    game.interactive_choice_players = {0}
    card = play(game, 0, "Bibliotecaria de los Ecos", 102, 0)
    teammate = play(game, 0, "Investigador", 103, 2)
    assert game.link_cards(0, card, teammate) is None
    reserve = set_reserve(game, 0)
    game.start_turn()
    game.entry_phase()
    owner = serialize_state(game, player_id=0)
    opponent = serialize_state(game, player_id=1)
    assert [c['name'] for c in owner['pending_card_choice']['cards']] == list(reversed(reserve[-2:]))
    assert opponent['pending_card_choice'] is None
    assert all(name not in json.dumps(opponent, ensure_ascii=False) for name in reserve[-2:])


def test_active_peek_empty_reserve_does_not_expose_or_crash():
    game = game_for()
    card = play(game, 0, "Investigador", 104)
    assert game.use_ability(0, card, 0) is None
    assert_private_notice(game, 0, "Investigador", [])


def test_player_cannot_activate_opponents_card():
    game = game_for(1)
    enemy = play(game, 1, "Investigador", 108)
    game.active_player = 0
    before = game.actions_remaining
    assert game.use_ability(0, enemy, 0) is not None
    assert game.actions_remaining == before
    assert game.pending_private_peeks == {0: [], 1: []}


@pytest.mark.parametrize("zone", ["opponent_reserve", "opponent_hand", "own_reserve", "infiltrated"])
def test_ability_target_cannot_reveal_hidden_card(zone):
    game = game_for()
    card = play(game, 0, "Corista del Muro", 109)
    player = 0 if zone == "own_reserve" else 1
    reserve = set_reserve(game, player)
    target = game.decks[player][-1]
    if zone == "opponent_hand":
        game.hands[player].append(game.decks[player].pop())
    elif zone == "infiltrated":
        game.decks[player].pop()
        target.position = (-1, 1, 0)
    before = game.actions_remaining
    assert game.use_ability(0, card, 0, {"target_id": target.card_id}) == "Carta objetivo no disponible."
    assert game.use_ability(0, card, 0, {"target_id": 999999}) == "Carta objetivo no disponible."
    assert game.actions_remaining == before
    assert reserve[-1] not in json.dumps(serialize_state(game, player_id=0), ensure_ascii=False)


def test_ability_can_still_target_public_board_cards():
    game = game_for()
    card = play(game, 0, "Corista del Muro", 109, 0)
    ally = play(game, 0, "Investigador", 110, 2)
    ally.current_hp -= 1
    assert game.use_ability(0, card, 0, {"target_id": ally.card_id}) is None
    assert ally.current_hp == ally.definition.hp


def attack_ready_game():
    game = game_for(1)
    public_enemy = play(game, 1, "Recluta de la Escala", 201, 0)
    game.active_player = 0
    game.actions_remaining = 4
    a = play(game, 0, "Investigador", 202, 0)
    b = play(game, 0, "Bibliotecaria de los Ecos", 203, 2)
    assert game.link_cards(0, a, b) is None
    reserve = set_reserve(game, 1)
    game.start_attack_phase()
    return game, game.get_player_squads(0)[0], public_enemy, reserve


def test_attack_cannot_reveal_or_damage_hidden_card():
    game, squad, _, reserve = attack_ready_game()
    hidden = game.decks[1][-1]
    hp = hidden.current_hp
    assert game.attack(squad, "card", target_card_id=hidden.card_id) == "Carta objetivo no disponible."
    assert hidden.current_hp == hp
    assert not game._attacked_squads
    assert reserve[-1] not in json.dumps(serialize_state(game, player_id=0), ensure_ascii=False)


def test_attack_can_still_target_public_enemy_card():
    game, squad, enemy, _ = attack_ready_game()
    assert game.attack(squad, "card", target_card_id=enemy.card_id) is None
    assert game._attacked_squads


def test_pvp_rejects_attack_on_hidden_card_before_pending_defense():
    from webui.multiplayer.app import app, socketio, rooms
    host, guest = socketio.test_client(app), socketio.test_client(app)
    code = None
    try:
        host.emit("create_room", {"deck": "filo"})
        code = next(m["args"][0]["code"] for m in host.get_received() if m["name"] == "room_created")
        guest.emit("join_room", {"code": code, "deck": "jardin"})
        host.get_received(); guest.get_received()
        game, _, _, reserve = attack_ready_game()
        rooms[code]["game"] = game
        host.emit("game_action", {"action": "attack", "args": {"squad_index": 0, "target": "card", "target_id": game.decks[1][-1].card_id}})
        messages = host.get_received()
        assert any(m["name"] == "error" for m in messages)
        assert not rooms[code].get("pending_attack")
        assert reserve[-1] not in json.dumps(messages, ensure_ascii=False)
    finally:
        for client in (host, guest):
            if client.is_connected():
                client.disconnect()
        if code is not None:
            rooms.pop(code, None)


def test_hand_reserve_exchange_does_not_publish_hidden_card_names():
    game = game_for()
    reserve = set_reserve(game, 0)
    card = play(game, 0, "Asistente Parlamentario", 105)
    from_hand = instance("Transmutadora del Espectro", 0, 106)
    game.all_cards[from_hand.card_id] = from_hand
    game.hands[0].append(from_hand)
    assert game.use_ability(0, card, 0) is None
    assert game.hands[0][-1].definition.name == reserve[-1]
    assert game.decks[0][-1].definition.name == from_hand.definition.name
    opponent_payload = json.dumps(serialize_state(game, player_id=1), ensure_ascii=False)
    assert reserve[-1] not in opponent_payload
    assert from_hand.definition.name not in opponent_payload


def test_search_to_hand_does_not_publish_card_name_or_hidden_deck_composition():
    game = game_for()
    card = play(game, 0, "Investigador", 110)
    # Exercise the generic tutor handler independently of other compound abilities.
    card.definition = replace(card.definition, abilities=[Ability(
        "[1]: busca una carta en tu reserva y ponla en tu mano",
        AbilityType.ACTIVE, "active", action_cost=1,
    )])
    reserve = set_reserve(game, 0)
    assert game.use_ability(0, card, 0) is None
    assert game.hands[0][-1].definition.name == reserve[0]
    assert reserve[0] not in json.dumps(serialize_state(game, player_id=1), ensure_ascii=False)
    game.decks[0] = [instance("Sombra Infiltrada", 0, 120)]
    assert game.decks[0][0].definition.is_spy
    assert game.use_ability(0, card, 0) is None
    assert "solo tiene espías" not in json.dumps(serialize_state(game, player_id=1), ensure_ascii=False)


@pytest.mark.parametrize("player", [0, 1])
def test_active_peek_socket_delivers_only_to_viewer_and_survives_rejoin(player):
    from webui.multiplayer.app import app, socketio, rooms
    host = socketio.test_client(app)
    guest = socketio.test_client(app)
    reconnect = None
    code = None
    try:
        host.emit("create_room", {"deck": "filo"})
        created = next(m["args"][0] for m in host.get_received() if m["name"] == "room_created")
        code = created["code"]
        guest.emit("join_room", {"code": code, "deck": "jardin"})
        joined = next(m["args"][0] for m in guest.get_received() if m["name"] == "room_joined")
        host.get_received(); guest.get_received()
        game = game_for(player)
        reserve = set_reserve(game, player)
        card = play(game, player, "Investigador", 111)
        rooms[code]["game"] = game
        viewer, opponent = (host, guest) if player == 0 else (guest, host)
        token = created["token"] if player == 0 else joined["token"]
        viewer.emit("game_action", {"action": "use_ability", "args": {"card_id": card.card_id, "ability_index": 0}})
        owner_messages, opponent_messages = viewer.get_received(), opponent.get_received()
        owner = next(m["args"][0] for m in owner_messages if m["name"] == "state_update")
        assert owner["pending_private_peeks"][0]["cards"] == list(reversed(reserve[-3:]))
        assert all(name not in json.dumps(opponent_messages, ensure_ascii=False) for name in reserve[-3:])
        notice_id = owner["pending_private_peeks"][0]["id"]
        opponent.emit("ack_private_peek", {"id": notice_id})
        assert game.pending_private_peeks[player]
        viewer.disconnect()
        reconnect = socketio.test_client(app)
        reconnect.emit("rejoin_game", {"code": code, "player_id": player, "token": token})
        restored = next(m["args"][0] for m in reconnect.get_received() if m["name"] == "state_update")
        assert restored["pending_private_peeks"][0]["id"] == notice_id
        reconnect.emit("ack_private_peek", {"id": notice_id})
        assert game.pending_private_peeks[player] == []
    finally:
        for client in (host, guest, reconnect):
            if client and client.is_connected():
                client.disconnect()
        if code is not None:
            rooms.pop(code, None)