"""Server-authoritative choices for abilities that inspect reserves."""

import random


def enqueue_reserve_choice(game, player, source, kind):
    game._card_choice_sequence += 1
    choice = {
        'id': game._card_choice_sequence,
        'player': player,
        'source': source,
        'kind': kind,
        'stage': 'choose_reserve',
    }
    game.pending_card_choices.append(choice)


def enqueue_bottom_choice(game, player, source, count):
    game._card_choice_sequence += 1
    game.pending_card_choices.append({
        'id': game._card_choice_sequence, 'player': player, 'source': source,
        'kind': 'bottom', 'stage': 'choose_bottom', 'reserve_player': player,
        'card_ids': [c.card_id for c in reversed(game.decks[player][-count:])],
    })


def legal_positions(game, player, card):
    if card.definition.is_spy:
        return [{'layer': 0, 'meridian': 0}]
    return [{'layer': layer, 'meridian': meridian}
            for layer in (1, 2, 3) for meridian in range(15)
            if game.can_place_card_at(player, card, layer, meridian) is None]


def enqueue_free_play_choice(game, player, source, count):
    cards = list(reversed(game.decks[player][-count:]))
    if not any(legal_positions(game, player, c) for c in cards):
        return False
    game._card_choice_sequence += 1
    game.pending_card_choices.append({
        'id': game._card_choice_sequence, 'player': player, 'source': source,
        'kind': 'free_play', 'stage': 'choose_free_play', 'reserve_player': player,
        'card_ids': [c.card_id for c in cards],
    })
    return True


def finish_choice_chain(game):
    if game.pending_card_choices:
        return
    while game._deferred_reserve_shuffles:
        pending = game._deferred_reserve_shuffles.pop(0)
        deck = game.decks[pending['player']]
        ids = set(pending['card_ids'])
        viewed = [c for c in deck if c.card_id in ids]
        remaining = [c for c in deck if c.card_id not in ids]
        random.shuffle(viewed)
        deck[:] = remaining + viewed
        game._log(f"  {pending['source']}: baraja las demás cartas observadas.")
    if game._entry_resume:
        from . import turn_manager
        turn_manager.entry_phase(game, auto_resolve=game._entry_resume['auto_resolve'])


def serialize_card_choice(game, viewer):
    if not game.pending_card_choices:
        return None
    choice = game.pending_card_choices[0]
    if choice['player'] != viewer:
        return None
    result = {key: choice[key] for key in ('id', 'source', 'stage')}
    if choice['stage'] in ('choose_bottom', 'choose_free_play'):
        result['reserve_player'] = choice['reserve_player']
        result['cards'] = []
        for cid in choice['card_ids']:
            card = game.all_cards[cid]
            details = {'name': card.definition.name,
                       'abilities': [a.description for a in card.definition.abilities]}
            if choice['stage'] == 'choose_free_play':
                details['positions'] = legal_positions(game, viewer, card)
            result['cards'].append(details)
    return result


def resolve_card_choice(game, player, answer):
    if not isinstance(answer, dict) or not game.pending_card_choices:
        return 'No hay una elección pendiente.'
    choice = game.pending_card_choices[0]
    if choice['player'] != player or type(answer.get('id')) is not int or answer.get('id') != choice['id']:
        return 'Elección no disponible.'
    if choice['stage'] == 'choose_reserve':
        reserve_player = answer.get('reserve_player')
        if type(reserve_player) is not int or reserve_player not in (0, 1):
            return 'Selecciona una reserva válida.'
        deck = game.decks[reserve_player]
        if choice['kind'] == 'bottom' and deck:
            choice.update(stage='choose_bottom', reserve_player=reserve_player,
                          card_ids=[c.card_id for c in reversed(deck[-3:])])
        else:
            names = [deck[-1].definition.name] if deck and choice['kind'] == 'look' else []
            game.record_private_peek(player, choice['source'], names, reserve_player=reserve_player)
            game.pending_card_choices.pop(0)
            game._log(f"  {choice['source']}: observa una reserva (privado).")
            finish_choice_chain(game)
        return None
    if choice['stage'] == 'choose_bottom':
        index = answer.get('card_index')
        if type(index) is not int or not 0 <= index < len(choice['card_ids']):
            return 'Selecciona una carta válida.'
        card_id = choice['card_ids'][index]
        deck = game.decks[choice['reserve_player']]
        selected = next((i for i, card in enumerate(deck) if card.card_id == card_id), None)
        if selected is None:
            return 'La carta ya no está disponible.'
        deck.insert(0, deck.pop(selected))
        game.pending_card_choices.pop(0)
        game._log(f"  {choice['source']}: pone una carta al fondo de una reserva (privado).")
        finish_choice_chain(game)
        return None
    if choice['stage'] == 'choose_free_play':
        index = answer.get('card_index')
        layer, meridian = answer.get('layer'), answer.get('meridian')
        if type(index) is not int or not 0 <= index < len(choice['card_ids']):
            return 'Selecciona una carta válida.'
        if type(layer) is not int or type(meridian) is not int:
            return 'Posición inválida para esa carta.'
        card_id = choice['card_ids'][index]
        deck = game.decks[player]
        selected = next((i for i, c in enumerate(deck) if c.card_id == card_id), None)
        if selected is None:
            return 'La carta ya no está disponible.'
        card = deck[selected]
        if {'layer': layer, 'meridian': meridian} not in legal_positions(game, player, card):
            return 'Posición inválida para esa carta.'
        game.pending_card_choices.pop(0)
        err = game._place_card_from(player, card, layer, meridian, deck, selected,
                                    False, free=True, source_label='reserva')
        if err:
            game.pending_card_choices.insert(0, choice)
            return err
        game._deferred_reserve_shuffles.append({
            'player': player, 'source': choice['source'],
            'card_ids': [cid for cid in choice['card_ids'] if cid != card_id],
        })
        finish_choice_chain(game)
        return None
    return 'Elección no disponible.'


def resolve_automatic_choices(game):
    while game.pending_card_choices:
        choice = game.pending_card_choices[0]
        if choice['player'] in game.interactive_choice_players:
            return
        answer = {'id': choice['id']}
        if choice['stage'] == 'choose_reserve':
            answer['reserve_player'] = choice['player']
        elif choice['stage'] == 'choose_bottom':
            answer['card_index'] = 0
        elif choice['stage'] == 'choose_free_play':
            for index, cid in enumerate(choice['card_ids']):
                positions = legal_positions(game, choice['player'], game.all_cards[cid])
                if positions:
                    answer.update(card_index=index, **positions[0])
                    break
        error = resolve_card_choice(game, choice['player'], answer)
        if error:
            raise RuntimeError(error)
