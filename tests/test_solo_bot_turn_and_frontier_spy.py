"""Solo AI turn hand-off and frontier spy selection/ascension.

Two live defects are covered here:

1. When the AI queued two attacks and the first destroyed the human card the
   second one aimed at, the second defense failed and `active_player` stayed
   on the bot forever (the match froze with the human unable to act).
2. A spy waiting in the frontier could not be selected or ascended: the UI
   linked the chip to the raw card SVG, and the server only accepted board
   cell ids.
"""

from pathlib import Path

from prototype.game import Phase
from prototype.serialize import serialize_state
from test_other_private_peeks import game_for, instance, play

ROOT = Path(__file__).resolve().parents[1]


def _solo_room(deck='filo'):
    from webui.multiplayer.app import app, socketio, rooms
    client = socketio.test_client(app)
    client.emit('create_solo_room', {'deck': deck})
    started = next(m['args'][0] for m in client.get_received() if m['name'] == 'solo_started')
    return client, started['room_code'], rooms[started['room_code']]


def _bot_line(game, player, ids, m):
    """Place two linked normal cards at layer 1 -> one 'line' squad."""
    game.actions_remaining = 20
    a = play(game, player, 'Recluta de la Escala', ids[0], meridian=m)
    b = play(game, player, 'Recluta de la Escala', ids[1], meridian=m + 2)
    assert game.link_cards(player, a, b) is None
    return a, b


def _attack(squad, target, target_id):
    return {
        'attacker': 1,
        'squad_idx': 0,
        'members_ids': list(squad.members),
        'target': target,
        'target_id': target_id,
        'squad_type': squad.squad_type,
        'squad_damage': squad.base_damage,
        'squad_color': 'incoloro',
        'members': [],
    }


def test_second_bot_attack_on_destroyed_target_still_returns_the_turn():
    client, code, room = _solo_room()
    try:
        game = game_for(0)
        target = play(game, 0, 'Recluta de la Escala', 901, meridian=1)
        target.current_hp = 1
        game.active_player = 1
        _bot_line(game, 1, (911, 912), 4)
        _bot_line(game, 1, (921, 922), 10)
        squads = game.get_player_squads(1)
        assert len(squads) == 2
        game.start_attack_phase()

        # Both queued attacks aim at the same card: the first one destroys it.
        room['game'] = game
        room['bot_attacks'] = [_attack(squads[1], 'card', target.card_id)]
        room['pending_attack'] = _attack(squads[0], 'card', target.card_id)

        client.emit('game_action', {'action': 'defend', 'args': {'defender_squad_index': -1}})
        messages = client.get_received()

        assert not [m for m in messages if m['name'] == 'error'], messages
        assert target.current_hp <= 0
        # The first defense resolves and queues the second attack (same card).
        assert room['pending_attack'] is not None
        assert room['pending_attack']['target'] == 'card'
        assert room['pending_attack']['target_id'] == target.card_id
        # Give the human a real reserve so the entry draw cannot charge fatigue
        # seals: any seal change after this point comes from the attack.
        game.decks[0] = [instance('Recluta de la Escala', 0, 700 + i) for i in range(6)]
        game.all_cards.update({card.card_id: card for card in game.decks[0]})
        seals_before = game.seals[0]

        client.emit('game_action', {'action': 'defend', 'args': {'defender_squad_index': -1}})
        messages = client.get_received()

        assert not [m for m in messages if m['name'] == 'error'], messages
        assert game.seals[0] < seals_before, 'the retargeted second attack should hit the grimoire'
        assert room.get('pending_attack') is None
        assert not room.get('bot_attacks')
        assert game.active_player == 0, 'the bot turn must hand control back to the human'
        assert game.phase == Phase.ACTIONS
        updates = [m['args'][0] for m in messages if m['name'] == 'state_update']
        assert updates and updates[-1]['active_player'] == 0
        assert updates[-1]['pending_attack'] is None
    finally:
        if client.is_connected():
            client.disconnect()
        from webui.multiplayer.app import rooms
        rooms.pop(code, None)


def test_unresolvable_bot_attack_never_leaves_the_bot_turn_active():
    client, code, room = _solo_room()
    try:
        game = game_for(0)
        game.active_player = 1
        game.start_attack_phase()
        room['game'] = game
        room['bot_attacks'] = []
        room['pending_attack'] = {
            'attacker': 1, 'squad_idx': 9, 'members_ids': [4242],
            'target': 'grimoire', 'target_id': None, 'squad_type': 'line',
            'squad_damage': 1, 'squad_color': 'incoloro', 'members': [],
        }

        client.emit('game_action', {'action': 'defend', 'args': {'defender_squad_index': -1}})
        client.get_received()

        assert room.get('pending_attack') is None
        assert game.active_player == 0, 'a failed bot attack must not freeze the bot turn'
        assert game.phase == Phase.ACTIONS
    finally:
        if client.is_connected():
            client.disconnect()
        from webui.multiplayer.app import rooms
        rooms.pop(code, None)


def test_frontier_spy_is_selected_by_card_id_and_infiltrates():
    client, code, room = _solo_room()
    try:
        game = game_for(0)
        spy = play(game, 0, 'Sombra Infiltrada', 950, meridian=5)
        assert spy.card_id in game.board.frontier_cards
        action_count = game.actions_remaining
        room['game'] = game

        client.emit('game_action', {'action': 'ascend', 'args': {'card_id': spy.card_id}})
        messages = client.get_received()

        assert not [m for m in messages if m['name'] == 'error'], messages
        assert spy.card_id not in game.board.frontier_cards
        assert game.spies_infiltrated[0] == [spy.card_id]
        assert game.actions_remaining == action_count - 1
        assert spy.position[0] == 1, 'infiltrated spies sit in enemy territory'
    finally:
        if client.is_connected():
            client.disconnect()
        from webui.multiplayer.app import rooms
        rooms.pop(code, None)


def test_opponent_frontier_spy_cannot_be_ascended_by_the_other_player():
    client, code, room = _solo_room()
    try:
        game = game_for(0)
        game.active_player = 1
        enemy_spy = play(game, 1, 'Sombra Infiltrada', 951, meridian=6)
        game.active_player = 0
        room['game'] = game

        client.emit('game_action', {'action': 'ascend', 'args': {'card_id': enemy_spy.card_id}})
        messages = client.get_received()

        errors = [m['args'][0]['message'] for m in messages if m['name'] == 'error']
        assert errors and 'no es tuyo' in errors[0]
        assert enemy_spy.card_id in game.board.frontier_cards
        assert game.spies_infiltrated[0] == []
    finally:
        if client.is_connected():
            client.disconnect()
        from webui.multiplayer.app import rooms
        rooms.pop(code, None)


def test_frontier_state_carries_card_details_for_the_preview():
    game = game_for(0)
    spy = play(game, 0, 'Doble Agente', 960, meridian=3)
    frontier = serialize_state(game, player_id=0)['frontier']
    entry = next(item for item in frontier if item['id'] == spy.card_id)
    assert entry['hp'] == spy.current_hp and entry['max_hp'] == spy.definition.hp
    assert entry['v'] == spy.definition.link_capacity
    assert entry['d'] == spy.definition.damage_bonus
    assert entry['color'] == spy.definition.color.value
    assert entry['is_spy'] is True
    assert entry['grado'] == spy.definition.grado
    assert entry['abilities'] == [a.description for a in spy.definition.abilities]
    assert len(entry['abilities_meta']) == len(spy.definition.abilities)


def test_frontier_spy_chip_is_selectable_not_a_gallery_link():
    template = (ROOT / 'webui/multiplayer/templates/mp-game.html').read_text()
    assert "card.dataset.frontierId = String(spy.id)" in template
    assert "card.href = '/api/card-svg/'" not in template
    assert 'function selectFrontierSpy(cid)' in template
    # Ascender sends the selected spy id and the chip is not a link.
    assert "args = {card_id: selectedFrontier !== null ? selectedFrontier : selectedBoard};" in template
    assert "#board-inner .frontier-spy[data-frontier-id]" in template


def test_bot_attack_queue_never_targets_the_same_card_twice():
    from prototype.ai import BotPlayer
    game = game_for(0)
    first = play(game, 0, 'Recluta de la Escala', 931, meridian=1)
    second = play(game, 0, 'Recluta de la Escala', 932, meridian=11)
    game.active_player = 1
    _bot_line(game, 1, (941, 942), 3)
    _bot_line(game, 1, (951, 952), 9)
    game.start_attack_phase()
    attacks = BotPlayer()._build_attacks(game, 1, game.get_player_squads(1), lambda msg: None)
    assert len(attacks) == 2
    assert [a.target for a in attacks] == ['card', 'card']
    assert {a.target_id for a in attacks} == {first.card_id, second.card_id}

    # With a single isolated card the second attack goes to the grimoire.
    removed = game.board.cells[0][0][11]
    game.board.cells[0][0][11] = None
    game.all_cards.pop(removed, None)
    attacks = BotPlayer()._build_attacks(game, 1, game.get_player_squads(1), lambda msg: None)
    assert [a.target for a in attacks] == ['card', 'grimoire']
