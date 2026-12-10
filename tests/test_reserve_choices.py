"""Card-text choices are resolved by the owning player, privately."""

import json

from prototype.serialize import serialize_state
from test_other_private_peeks import game_for, instance, play


def test_laboratory_chooses_opponent_reserve_privately():
    game = game_for()
    game.interactive_choice_players = {0, 1}
    own = instance('Campeón del Filo Carmesí', 0, 301)
    enemy = instance('Abadesa del Voto Eterno', 1, 1301)
    for card in (own, enemy):
        game.decks[card.owner].append(card)
        game.all_cards[card.card_id] = card
    play(game, 0, 'Aprendiz de Laboratorio', 302)
    owner = serialize_state(game, player_id=0)
    opponent = serialize_state(game, player_id=1)
    choice = owner['pending_card_choice']
    assert choice['stage'] == 'choose_reserve'
    assert choice['source'] == 'Aprendiz de Laboratorio'
    assert opponent['pending_card_choice'] is None
    assert game.resolve_card_choice(1, {'id': choice['id'], 'reserve_player': 1}) is not None
    assert game.resolve_card_choice(0, {'id': choice['id'], 'reserve_player': 7}) is not None
    assert game.resolve_card_choice(0, {'id': choice['id'], 'reserve_player': 1}) is None
    owner = serialize_state(game, player_id=0)
    opponent = serialize_state(game, player_id=1)
    assert owner['pending_card_choice'] is None
    assert owner['pending_private_peeks'][0]['cards'] == [enemy.definition.name]
    assert owner['pending_private_peeks'][0]['reserve_player'] == 1
    assert opponent['pending_private_peeks'] == []
    assert enemy.definition.name not in '\n'.join(opponent['log'])
    assert [c.card_id for c in game.decks[0]] == [own.card_id]
    assert [c.card_id for c in game.decks[1]] == [enemy.card_id]


def test_calculadora_chooses_reserve_and_puts_selected_card_at_bottom():
    game = game_for()
    game.interactive_choice_players = {0, 1}
    names = ['Abadesa del Voto Eterno', 'Campeón del Filo Carmesí', 'Estratega de los Cien Hilos', 'Agente del Silencio']
    game.decks[1] = [instance(name, 1, 1400+i) for i, name in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[1]})
    card = play(game, 0, 'Calculadora de Probabilidades', 303)
    actions = game.actions_remaining
    assert game.use_ability(0, card, 0) is None
    assert game.actions_remaining == actions - 1
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert choice['stage'] == 'choose_reserve'
    assert game.resolve_card_choice(0, {'id': choice['id'], 'reserve_player': 1}) is None
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert choice['stage'] == 'choose_bottom'
    assert [c['name'] for c in choice['cards']] == list(reversed(names[-3:]))
    assert serialize_state(game, player_id=1)['pending_card_choice'] is None
    assert game.resolve_card_choice(1, {'id': choice['id'], 'card_index': 1}) is not None
    assert game.resolve_card_choice(0, {'id': choice['id'], 'card_index': 3}) is not None
    assert game.resolve_card_choice(0, {'id': choice['id'], 'card_index': 1}) is None
    assert [c.definition.name for c in game.decks[1]] == [names[-2], names[0], names[1], names[3]]
    assert serialize_state(game, player_id=0)['pending_card_choice'] is None
    assert all(names[-2] not in line for line in game.log)


def test_bibliotecaria_bottoms_before_entry_draw_and_then_resumes_turn():
    game = game_for()
    game.interactive_choice_players = {0, 1}
    librarian = play(game, 0, 'Bibliotecaria de los Ecos', 304, 0)
    partner = play(game, 0, 'Investigador', 305, 2)
    assert game.link_cards(0, librarian, partner) is None
    names = ['Abadesa del Voto Eterno', 'Campeón del Filo Carmesí', 'Estratega de los Cien Hilos', 'Agente del Silencio', 'Sargento de la Escala de Hierro']
    game.decks[0] = [instance(name, 0, 1500+i) for i, name in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[0]})
    game.start_turn()
    game.entry_phase(auto_resolve=False)
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert choice['stage'] == 'choose_bottom'
    assert [c['name'] for c in choice['cards']] == list(reversed(names[-2:]))
    assert game.phase.value == 'entry'
    assert game.hands[0] == []
    assert game.resolve_card_choice(0, {'id': choice['id'], 'card_index': 1}) is None
    assert game.phase.value == 'actions'
    assert [c.definition.name for c in game.hands[0]] == [names[4], names[2], names[1]]
    assert [c.definition.name for c in game.decks[0]] == [names[3], names[0]]
    assert serialize_state(game, player_id=1)['pending_card_choice'] is None


def test_burocrata_plays_chosen_viewed_card_free_and_shuffles_other_viewed_cards(monkeypatch):
    import random
    game = game_for()
    game.interactive_choice_players = {0, 1}
    buro = play(game, 0, 'Burócrata Imperial', 310)
    names = ['Guardián del Bosque de Raíces', 'Abadesa del Voto Eterno', 'Campeón del Filo Carmesí', 'Estratega de los Cien Hilos', 'Agente del Silencio', 'Sargento de la Escala de Hierro', 'Transmutadora del Espectro']
    game.decks[0] = [instance(name, 0, 1600+i) for i, name in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[0]})
    actions = game.actions_remaining
    assert game.use_ability(0, buro, 0) is None
    assert game.actions_remaining == actions - 2
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert choice['stage'] == 'choose_free_play'
    assert [c['name'] for c in choice['cards']] == list(reversed(names[-5:]))
    assert serialize_state(game, player_id=1)['pending_card_choice'] is None
    # Selecting a valid L1 card but an occupied cell must be rejected unchanged.
    assert game.resolve_card_choice(0, {'id': choice['id'], 'card_index': 3, 'layer': 1, 'meridian': 0}) is not None
    assert [c.definition.name for c in game.decks[0]] == names
    monkeypatch.setattr(random, 'shuffle', lambda cards: cards.reverse())
    assert game.resolve_card_choice(0, {'id': choice['id'], 'card_index': 3, 'layer': 1, 'meridian': 2}) is None
    assert game.actions_remaining == actions - 2
    assert game.all_cards[game.board.cells[0][0][2]].definition.name == names[3]
    assert [c.definition.name for c in game.decks[0]] == names[:2] + list(reversed([names[2], *names[4:]]))
    assert serialize_state(game, player_id=0)['pending_card_choice'] is None


def test_unlinked_bibliotecaria_triggers_at_start_of_turn():
    game = game_for()
    game.interactive_choice_players = {0}
    play(game, 0, 'Bibliotecaria de los Ecos', 311)
    game.decks[0] = [instance('Agente del Silencio', 0, 1700), instance('Campeón del Filo Carmesí', 0, 1701)]
    game.all_cards.update({c.card_id: c for c in game.decks[0]})
    game.start_turn()
    game.entry_phase(auto_resolve=False)
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert choice['source'] == 'Bibliotecaria de los Ecos'
    assert game.hands[0] == []


def test_socket_private_choice_blocks_actions_survives_reconnect_and_rejects_opponent():
    from webui.multiplayer.app import app, socketio, rooms
    host, guest = socketio.test_client(app), socketio.test_client(app)
    reconnect = None
    code = None
    try:
        host.emit('create_room', {'deck': 'filo'})
        created = next(m['args'][0] for m in host.get_received() if m['name'] == 'room_created')
        code = created['code']
        guest.emit('join_room', {'code': code, 'deck': 'jardin'})
        guest.get_received(); host.get_received()
        game = game_for()
        game.interactive_choice_players = {0, 1}
        card = instance('Aprendiz de Laboratorio', 0, 320)
        hidden = instance('Abadesa del Voto Eterno', 1, 1320)
        game.hands[0].append(card); game.decks[1].append(hidden)
        game.all_cards.update({card.card_id: card, hidden.card_id: hidden})
        rooms[code]['game'] = game
        host.emit('game_action', {'action': 'play', 'args': {'hand_index': 0, 'layer': 1, 'meridian': 0}})
        owner = next(m['args'][0] for m in host.get_received() if m['name'] == 'state_update')
        opponent = next(m['args'][0] for m in guest.get_received() if m['name'] == 'state_update')
        choice = owner['pending_card_choice']
        assert choice['stage'] == 'choose_reserve'
        assert opponent['pending_card_choice'] is None
        assert opponent['waiting_for_card_choice'] is True
        host.emit('game_action', {'action': 'end_turn', 'args': {}})
        assert any(m['name'] == 'error' for m in host.get_received())
        assert game.active_player == 0
        guest.emit('game_action', {'action': 'resolve_card_choice', 'args': {'id': choice['id'], 'reserve_player': 1}})
        assert any(m['name'] == 'error' for m in guest.get_received())
        host.disconnect()
        reconnect = socketio.test_client(app)
        reconnect.emit('rejoin_game', {'code': code, 'player_id': 0, 'token': created['token']})
        restored = next(m['args'][0] for m in reconnect.get_received() if m['name'] == 'state_update')
        assert restored['pending_card_choice']['id'] == choice['id']
        guest.get_received()
        reconnect.emit('game_action', {'action': 'resolve_card_choice', 'args': {'id': choice['id'], 'reserve_player': 1}})
        result = next(m['args'][0] for m in reconnect.get_received() if m['name'] == 'state_update')
        assert result['pending_card_choice'] is None
        assert result['pending_private_peeks'][0]['cards'] == [hidden.definition.name]
        opponent_messages = guest.get_received()
        assert hidden.definition.name not in json.dumps(opponent_messages, ensure_ascii=False)
    finally:
        for client in (host, guest, reconnect):
            if client and client.is_connected():
                client.disconnect()
        if code is not None:
            rooms.pop(code, None)


def test_bot_activates_supported_reserve_choice_and_finishes_it():
    from prototype.ai import BotPlayer
    game = game_for(1)
    game.interactive_choice_players = {0}
    card = instance('Calculadora de Probabilidades', 1, 1800)
    game.hands[1].append(card)
    game.all_cards[card.card_id] = card
    names = ['Abadesa del Voto Eterno', 'Campeón del Filo Carmesí', 'Estratega de los Cien Hilos']
    game.decks[1] = [instance(name, 1, 1900+i) for i, name in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[1]})
    result = BotPlayer().take_turn(game, 1)
    assert any('IA activa Calculadora de Probabilidades' in line for line in result.logs)
    assert not game.pending_card_choices
    assert [c.definition.name for c in game.decks[1]] == [names[-1], *names[:-1]]


def test_multiple_bibliotecarias_resolve_sequentially_before_draw():
    game = game_for()
    game.interactive_choice_players = {0}
    play(game, 0, 'Bibliotecaria de los Ecos', 401, 0)
    play(game, 0, 'Bibliotecaria de los Ecos', 402, 2)
    names = ['Abadesa del Voto Eterno', 'Campeón del Filo Carmesí', 'Estratega de los Cien Hilos', 'Agente del Silencio', 'Sargento de la Escala de Hierro']
    game.decks[0] = [instance(n, 0, 2000+i) for i, n in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[0]})
    game.start_turn(); game.entry_phase(auto_resolve=False)
    first = serialize_state(game, player_id=0)['pending_card_choice']
    assert [c['name'] for c in first['cards']] == [names[-1], names[-2]]
    assert game.resolve_card_choice(0, {'id': first['id'], 'card_index': 0}) is None
    second = serialize_state(game, player_id=0)['pending_card_choice']
    assert second['id'] != first['id']
    assert [c['name'] for c in second['cards']] == [names[-2], names[-3]]
    assert game.hands[0] == []
    assert game.resolve_card_choice(0, {'id': second['id'], 'card_index': 1}) is None
    assert game.phase.value == 'actions'


def test_calculadora_empty_reserve_completes_with_private_empty_notice():
    game = game_for()
    game.interactive_choice_players = {0}
    card = play(game, 0, 'Calculadora de Probabilidades', 403)
    assert game.use_ability(0, card, 0) is None
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert game.resolve_card_choice(0, {'id': choice['id'], 'reserve_player': 1}) is None
    owner = serialize_state(game, player_id=0)
    assert owner['pending_card_choice'] is None
    assert owner['pending_private_peeks'][0]['cards'] == []
    assert owner['pending_private_peeks'][0]['reserve_player'] == 1


def test_burocrata_no_legal_card_does_not_charge_or_create_choice():
    game = game_for()
    game.interactive_choice_players = {0}
    buro = play(game, 0, 'Burócrata Imperial', 404)
    actions = game.actions_remaining
    assert game.use_ability(0, buro, 0) is not None
    assert game.actions_remaining == actions
    assert not game.pending_card_choices


def test_bot_laboratory_and_bibliotecaria_choose_without_blocking():
    game = game_for(1)
    game.interactive_choice_players = {0}
    lab = instance('Aprendiz de Laboratorio', 1, 2200)
    game.hands[1].append(lab); game.all_cards[lab.card_id] = lab
    top = instance('Agente del Silencio', 1, 2201)
    game.decks[1].append(top); game.all_cards[top.card_id] = top
    assert game.play_card(1, 0, 1, 0) is None
    assert not game.pending_card_choices
    assert game.pending_private_peeks[1][0]['cards'] == [top.definition.name]
    librarian = play(game, 1, 'Bibliotecaria de los Ecos', 2202, 2)
    second = instance('Campeón del Filo Carmesí', 1, 2203)
    game.decks[1].append(second); game.all_cards[second.card_id] = second
    game.start_turn(); game.entry_phase()
    assert not game.pending_card_choices
    assert game.phase.value == 'actions'
    assert [c.definition.name for c in game.hands[1]] == [top.definition.name, second.definition.name]


def test_free_play_can_create_nested_laboratory_choice_before_shuffle(monkeypatch):
    import random
    game = game_for()
    game.interactive_choice_players = {0}
    buro = play(game, 0, 'Burócrata Imperial', 405)
    names = ['Abadesa del Voto Eterno', 'Campeón del Filo Carmesí', 'Aprendiz de Laboratorio']
    game.decks[0] = [instance(n, 0, 2300+i) for i, n in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[0]})
    monkeypatch.setattr(random, 'shuffle', lambda cards: cards.reverse())
    assert game.use_ability(0, buro, 0) is None
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert game.resolve_card_choice(0, {'id': choice['id'], 'card_index': 0, 'layer': 1, 'meridian': 2}) is None
    nested = serialize_state(game, player_id=0)['pending_card_choice']
    assert nested['source'] == 'Aprendiz de Laboratorio'
    assert [c.definition.name for c in game.decks[0]] == names[:2]
    assert game.resolve_card_choice(0, {'id': nested['id'], 'reserve_player': 0}) is None
    assert serialize_state(game, player_id=0)['pending_private_peeks'][0]['cards'] == [names[1]]
    assert [c.definition.name for c in game.decks[0]] == list(reversed(names[:2]))


def test_malformed_choice_id_and_boolean_positions_are_rejected():
    game = game_for()
    game.interactive_choice_players = {0}
    buro = play(game, 0, 'Burócrata Imperial', 406)
    spy = instance('Sombra Infiltrada', 0, 2400)
    game.decks[0].append(spy); game.all_cards[spy.card_id] = spy
    assert game.use_ability(0, buro, 0) is None
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert choice['id'] == 1
    assert game.resolve_card_choice(0, {'id': True, 'card_index': 0, 'layer': 0, 'meridian': 0}) is not None
    assert game.resolve_card_choice(0, {'id': 1, 'card_index': 0, 'layer': False, 'meridian': False}) is not None
    assert game.resolve_card_choice(0, {'id': 1, 'card_index': 0, 'layer': 0, 'meridian': 0}) is None
    assert spy.card_id in game.board.frontier_cards
    assert game.actions_remaining == 1


def test_free_play_card_zero_is_visible_on_board_and_can_be_selected():
    game = game_for()
    game.interactive_choice_players = {0}
    buro = play(game, 0, 'Burócrata Imperial', 407)
    target = instance('Abadesa del Voto Eterno', 0, 0)
    game.decks[0].append(target); game.all_cards[target.card_id] = target
    assert game.use_ability(0, buro, 0) is None
    choice = serialize_state(game, player_id=0)['pending_card_choice']
    assert game.resolve_card_choice(0, {'id': choice['id'], 'card_index': 0, 'layer': 1, 'meridian': 2}) is None
    for player in (0, 1):
        assert serialize_state(game, player_id=player)['board']['p0'][0][2]['id'] == 0


def test_surrender_clears_unresolved_card_choice():
    game = game_for()
    game.interactive_choice_players = {0}
    play(game, 0, 'Aprendiz de Laboratorio', 408)
    assert game.pending_card_choices
    game._end_game(1)
    assert game.game_over
    assert not game.pending_card_choices
    assert serialize_state(game, player_id=0)['pending_card_choice'] is None


def test_second_player_calculadora_can_choose_opponents_short_reserve():
    game = game_for(1)
    game.interactive_choice_players = {0, 1}
    source = play(game, 1, 'Calculadora de Probabilidades', 410)
    names = ['Agente del Silencio', 'Campeón del Filo Carmesí']
    game.decks[0] = [instance(name, 0, 2500+i) for i, name in enumerate(names)]
    game.all_cards.update({c.card_id: c for c in game.decks[0]})
    assert game.use_ability(1, source, 0) is None
    choice = serialize_state(game, player_id=1)['pending_card_choice']
    assert game.resolve_card_choice(1, {'id': choice['id'], 'reserve_player': 0}) is None
    choice = serialize_state(game, player_id=1)['pending_card_choice']
    assert [c['name'] for c in choice['cards']] == list(reversed(names))
    assert serialize_state(game, player_id=0)['pending_card_choice'] is None
    assert game.resolve_card_choice(1, {'id': choice['id'], 'card_index': 0}) is None
    assert [c.definition.name for c in game.decks[0]] == list(reversed(names))


def test_bot_activates_burocrata_and_plays_a_legal_card():
    from prototype.ai import BotPlayer
    game = game_for(1)
    game.interactive_choice_players = {0}
    source = instance('Burócrata Imperial', 1, 2600)
    game.hands[1].append(source); game.all_cards[source.card_id] = source
    target = instance('Abadesa del Voto Eterno', 1, 2601)
    game.decks[1].append(target); game.all_cards[target.card_id] = target
    result = BotPlayer().take_turn(game, 1)
    assert any('IA activa Burócrata Imperial' in line for line in result.logs)
    assert target.position and target.position[0] == 1
    assert not game.pending_card_choices
