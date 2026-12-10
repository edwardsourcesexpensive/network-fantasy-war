"""
Network Fantasy War — Multiplayer Server
Flask-SocketIO real-time online play for 2 players.
"""
import os, random, string, secrets
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from prototype.game import GameState
from prototype.enums import Phase
from prototype.decks import DECKS, DECK_NAMES
from prototype.ai import BotPlayer
from prototype import turn_manager as tm

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(24).hex()
socketio = SocketIO(app, cors_allowed_origins="*")

# ─── Room management ───────────────────────────────────────
rooms = {}  # code -> {players: {sid: {player_id, deck}}, game: GameState, active_sid: str, state: dict}

def gen_code():
    """4-char room code."""
    return ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(4))


def filtered_state(game, player_id, pending_attack=None):
    """Build complete game state. Delegates to unified serializer."""
    from prototype.serialize import serialize_state
    return serialize_state(game, player_id=player_id, pending_attack=pending_attack)


# ─── Routes ────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('lobby.html')

@app.route('/mp-game')
def mp_game():
    return render_template('mp-game.html')

@app.route('/game-assets/reserve-choices.js')
def reserve_choices_script():
    from flask import send_from_directory
    return send_from_directory(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static'),
                               'reserve-choices.js', max_age=0)

@app.route('/api/decks')
def api_decks():
    from collections import Counter
    result = {}
    for k, v in DECKS.items():
        colors = Counter(c.color.value for c in v)
        avg_v = round(sum(c.link_capacity for c in v) / len(v), 1)
        avg_d = round(sum(c.damage_bonus for c in v) / len(v), 1)
        spies = sum(1 for c in v if c.is_spy)
        logis = sum(1 for c in v if c.is_logistron)
        result[k] = {
            "name": DECK_NAMES[k],
            "count": len(v),
            "avg_v": avg_v,
            "avg_d": avg_d,
            "spies": spies,
            "logistrones": logis,
            "colors": dict(colors),
        }
    return jsonify(result)


@app.route('/api/decks/<deck_key>')
def api_deck_detail(deck_key):
    """Return detailed card list for a specific deck."""
    if deck_key not in DECKS:
        return jsonify({"error": "Deck no encontrado"}), 404
    deck = DECKS[deck_key]
    import sys, os as _os
    _here = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    if _here not in sys.path:
        sys.path.insert(0, _here)
    from prototype.game import ability_implementation_status
    
    cards = []
    for c in deck:
        abilities = [a.description for a in c.abilities] if c.abilities else []
        abilities_data = []
        impl_count = 0
        for a in (c.abilities or []):
            status = ability_implementation_status(a)
            if status == "implemented":
                impl_count += 1
            abilities_data.append({
                "desc": a.description,
                "type": a.ability_type.name,
                "cost": a.action_cost,
                "status": status,
            })
        cards.append({
            "name": c.name,
            "color": c.color.value,
            "hp": c.hp,
            "v": c.link_capacity,
            "d": c.damage_bonus,
            "layers": c.allowed_layers,
            "formations": c.allowed_formations if c.allowed_formations else [],
            "is_spy": c.is_spy,
            "is_logistron": c.is_logistron,
            "abilities": abilities,
            "abilities_detail": abilities_data,
            "impl_count": impl_count,
            "total_abilities": len(c.abilities) if c.abilities else 0,
        })
    return jsonify({
        "key": deck_key,
        "name": DECK_NAMES[deck_key],
        "count": len(cards),
        "cards": sorted(cards, key=lambda x: (x["color"], x["name"]))
    })


@app.route('/api/cartas')
def api_cartas():
    """Return ALL cards in the game, alphabetically sorted."""
    from prototype.card import ALL_CARDS
    from prototype.game import ability_implementation_status
    
    cards = []
    for c in ALL_CARDS:
        abilities_data = []
        impl_count = 0
        for a in (c.abilities or []):
            status = ability_implementation_status(a)
            if status == "implemented":
                impl_count += 1
            abilities_data.append({
                "desc": a.description,
                "type": a.ability_type.name,
                "cost": a.action_cost,
                "status": status,
            })
        cards.append({
            "name": c.name,
            "color": c.color.value,
            "hp": c.hp,
            "v": c.link_capacity,
            "d": c.damage_bonus,
            "layers": c.allowed_layers,
            "formations": c.allowed_formations if c.allowed_formations else [],
            "is_spy": c.is_spy,
            "is_logistron": c.is_logistron,
            "abilities_detail": abilities_data,
            "impl_count": impl_count,
            "total_abilities": len(c.abilities) if c.abilities else 0,
        })
    
    # Sort alphabetically by name
    cards.sort(key=lambda x: x["name"])
    return jsonify(cards)


@app.route('/card-art/<path:relpath>')
def serve_card_art(relpath):
    """Sirve las ilustraciones pintadas desde webui/static/card-art."""
    import os as _os
    from flask import send_from_directory
    base = _os.path.join(
        _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))),
        'webui', 'static', 'card-art',
    )
    return send_from_directory(base, relpath, max_age=86400)


@app.route('/api/card-svg/<card_name>')
def serve_card_svg(card_name):
    """Generates and serves a high-fidelity epic card SVG."""
    from prototype.card import ALL_CARDS
    from prototype.visuals import card_to_svg, slugify

    target = None
    q = card_name.lower().strip()
    qs = slugify(card_name)
    for c in ALL_CARDS:
        if (c.name.lower().strip() == q or slugify(c.name) == q or slugify(c.name) == qs):
            target = c
            break

    if not target:
        return "Card not found", 404

    svg_data = card_to_svg(target, compact=request.args.get('variant') == 'compact')
    from flask import Response
    return Response(svg_data, mimetype='image/svg+xml')


@app.route('/galeria')
def galeria():
    """Vista de galería: las 367 cartas renderizadas en SVG."""
    from prototype.card import ALL_CARDS
    from prototype.visuals import slugify
    from flask import Response
    import html as _html

    FACTION_ORDER = ["MILITAR", "GUERRERO", "SELLADOR", "POLITICO", "SABOTEADOR",
                     "ALQUIMISTA", "FESTIVO", "MONSTRUO", "SABIO", "NATURALEZA",
                     "LOGISTRON", "ESPIA", "INCOLORO"]
    groups = {f: [] for f in FACTION_ORDER}
    for c in ALL_CARDS:
        fname = c.color.name if hasattr(c.color, "name") else str(c.color)
        groups.setdefault(fname.upper(), []).append(c)

    parts = ["""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NFW — Galería de cartas</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#0b0a12;color:#e8e2f5;font-family:Georgia,serif;padding:28px 18px 60px}
h1{font-size:26px;letter-spacing:1px;text-align:center;margin-bottom:6px}
.sub{text-align:center;color:#8a83a0;font-size:13px;margin-bottom:26px;font-family:monospace}
h2{font-size:15px;letter-spacing:2px;text-transform:uppercase;color:#a99cd8;
   margin:34px 0 12px;padding-bottom:6px;border-bottom:1px solid #241f36}
.grid{display:flex;flex-wrap:wrap;gap:10px}
.card{width:160px;height:240px}
.card img{width:100%;height:100%;display:block;border-radius:7px}
a{color:inherit;text-decoration:none}
</style></head><body>
<h1>Network Fantasy War — Galería</h1>
<div class="sub">"""]
    parts.append(f"{len(ALL_CARDS)} cartas · SVG generado desde CardDef · localhost:5001")
    parts.append("</div>")
    for f in FACTION_ORDER:
        cs = groups.get(f) or []
        if not cs:
            continue
        parts.append(f'<h2>{f} · {len(cs)}</h2><div class="grid">')
        for c in sorted(cs, key=lambda x: x.name):
            q = _html.escape(slugify(c.name))
            nm = _html.escape(c.name)
            parts.append(
                f'<a class="card" href="/api/card-svg/{q}" target="_blank" title="{nm}">'
                f'<img loading="lazy" src="/api/card-svg/{q}" alt="{nm}"></a>'
            )
        parts.append("</div>")
    parts.append("</body></html>")
    return Response("\n".join(parts), mimetype="text/html")


@app.route('/rules')
def serve_rules():
    """Serve the rules reference PDF."""
    import os as _os
    from flask import send_file as _send_file
    rules_path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))), 
                                'NFW-Reglas-Jugador.pdf')
    return _send_file(rules_path, mimetype='application/pdf')


@app.route('/tutorial')
def serve_tutorial():
    """Serve the guided tutorial HTML from the project root."""
    import os as _os
    from flask import send_file as _send_file
    tutorial_path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))),
                                  'tutorial-network-fantasy-war.html')
    return _send_file(tutorial_path, mimetype='text/html')


@app.route('/tutorial-ataque')
def serve_tutorial_ataque():
    """Serve the attack-phase tutorial HTML from the project root."""
    import os as _os
    from flask import send_file as _send_file
    tutorial_path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))),
                                  'tutorial-fase-ataque-network-fantasy-war.html')
    return _send_file(tutorial_path, mimetype='text/html')


# ─── Socket Events ─────────────────────────────────────────
@socketio.on('create_room')
def on_create(data):
    code = gen_code()
    while code in rooms:
        code = gen_code()
    deck_key = data.get('deck', 'filo')
    if deck_key not in DECKS:
        emit('error', {"message": f"Mazo desconocido: {deck_key}"})
        return
    p0_token = secrets.token_hex(16)
    rooms[code] = {
        "players": {request.sid: {"player_id": 0, "deck": deck_key}},
        "game": None,
        "host_sid": request.sid,
        "player_tokens": {"0": p0_token},
    }
    join_room(code)
    emit('room_created', {"code": code, "player_id": 0, "token": p0_token})
    print(f"[Room {code}] Created by {request.sid} (host, P0)")


@socketio.on('create_solo_room')
def on_create_solo(data):
    """Create a room with human + AI bot."""
    code = gen_code()
    while code in rooms:
        code = gen_code()
    deck_key = data.get('deck', 'filo')
    
    # Pick AI deck (different from human's)
    ai_keys = [k for k in DECKS if k != deck_key]
    import random
    ai_deck_key = random.choice(ai_keys)
    
    # Validate the human's deck key before touching game state.
    if deck_key not in DECKS:
        emit('error', {"message": f"Mazo desconocido: {deck_key}"})
        return

    rooms[code] = {
        "players": {request.sid: {"player_id": 0, "deck": deck_key}},
        "game": None,
        "host_sid": request.sid,
        "solo": True,
        "bot_deck": ai_deck_key,
        "player_tokens": {"0": secrets.token_hex(16)},
    }
    join_room(code)
    p0_token = rooms[code]["player_tokens"]["0"]
    
    # Start game immediately
    room = rooms[code]
    deck1 = DECKS[deck_key][:]
    deck2 = DECKS[ai_deck_key][:]
    game = GameState(deck1, deck2)
    game.interactive_choice_players = {0}
    game.start_turn()
    game.entry_phase(auto_resolve=False)  # P0 human — Político picker
    room["game"] = game
    
    s = filtered_state(game, 0)
    s["room_code"] = code
    s["solo"] = True
    s["token"] = p0_token  # solo seat needs its token to rejoin after navigation
    emit('solo_started', s)
    print(f"[Room {code}] Solo game vs AI ({ai_deck_key}) started")



@socketio.on('join_room')
def on_join(data):
    code = data.get('code', '').upper()
    if code not in rooms:
        emit('error', {"message": "Sala no encontrada."})
        return
    room = rooms[code]
    if len(room["players"]) >= 2:
        emit('error', {"message": "Sala llena."})
        return
    if request.sid in room["players"]:
        emit('error', {"message": "Ya estas en esta sala."})
        return

    deck_key = data.get('deck', 'jardin')
    if deck_key not in DECKS:
        emit('error', {"message": f"Mazo desconocido: {deck_key}"}, to=request.sid)
        return
    p1_token = secrets.token_hex(16)
    room.setdefault("player_tokens", {})["1"] = p1_token
    room["players"][request.sid] = {"player_id": 1, "deck": deck_key}
    join_room(code)

    emit('room_joined', {"code": code, "player_id": 1, "token": p1_token}, to=request.sid)
    emit('opponent_joined', {"message": "Oponente conectado."}, to=room["host_sid"])

    # Start game: both players ready
    host = room["players"][room["host_sid"]]
    joiner = room["players"][request.sid]
    deck1 = DECKS[host["deck"]][:]
    deck2 = DECKS[joiner["deck"]][:]

    game = GameState(deck1, deck2)
    game.interactive_choice_players = {0, 1}
    game.start_turn()
    game.entry_phase(auto_resolve=False)  # P0 human — Político picker
    room["game"] = game

    # Send filtered state to each player
    for sid, pinfo in room["players"].items():
        s = filtered_state(game, pinfo["player_id"])
        s["room_code"] = code
        emit('state_update', s, to=sid)

    print(f"[Room {code}] {request.sid} joined. Game started.")


@socketio.on('rejoin_game')
def on_rejoin(data):
    """Rejoin a room after page navigation (new socket connection)."""
    code = data.get('code', '').upper()
    player_id = data.get('player_id')
    token = data.get('token', '')

    if code not in rooms:
        emit('error', {"message": "Sala no encontrada."})
        return

    room = rooms[code]
    if not room["game"]:
        emit('error', {"message": "Juego no iniciado."})
        return

    # Authenticate: the reconnecting client must prove it owns this seat.
    # player_tokens[code][player_id] was minted server-side when the seat
    # was created and is only ever sent to that seat's socket.
    expected = room.get("player_tokens", {}).get(str(player_id))
    if not expected or token != expected:
        emit('error', {"message": "No autorizado para reconectar a ese asiento."})
        print(f"[Room {code}] REJECTED rejoin for player {player_id} (bad token) from {request.sid}")
        return

    # Update the player's socket to the new connection
    old_sid = None
    for sid, pinfo in room["players"].items():
        if pinfo["player_id"] == player_id:
            old_sid = sid
            break

    if old_sid:
        del room["players"][old_sid]

    room["players"][request.sid] = {"player_id": player_id, "deck": None}
    join_room(code)

    # Send current state to the reconnected player
    s = filtered_state(room["game"], player_id)
    s["room_code"] = code
    emit('state_update', s, to=request.sid)
    print(f"[Room {code}] Player {player_id} rejoined (new SID: {request.sid})")


@socketio.on('ack_private_peek')
def on_ack_private_peek(data):
    """A player may dismiss only their own queued reserve notification."""
    if not isinstance(data, dict) or type(data.get('id')) is not int:
        return
    for room in rooms.values():
        player = room['players'].get(request.sid)
        game = room.get('game')
        if not player or game is None:
            continue
        player_id = player['player_id']
        if game.acknowledge_private_peek(player_id, data['id']):
            state = filtered_state(game, player_id, room.get('pending_attack'))
            emit('state_update', state, to=request.sid)
        return


@socketio.on('game_action')
def on_action(data):
    """Process a game action from the active player's client."""
    # Find the room this socket belongs to
    code = None
    for c, room in rooms.items():
        if request.sid in room["players"]:
            code = c
            break
    if code is None:
        emit('error', {"message": "No estas en ninguna sala."})
        return

    room = rooms[code]
    game = room["game"]
    if not game:
        emit('error', {"message": "El juego no ha empezado."})
        return

    player_info = room["players"][request.sid]
    player_id = player_info["player_id"]

    action = data.get('action')
    args = data.get('args', {})

    if game.pending_card_choices and action not in ('resolve_card_choice', 'surrender'):
        emit('error', {"message": "Resuelve la elección de carta pendiente primero."})
        return

    # Pending faction/politico choices must be resolved first (audit #7)
    if action != 'surrender' and (
            getattr(game, "pending_faction_choices", None)
            or getattr(game, "pending_politico_swap", None)):
        emit('error', {"message": "Resuelve los efectos de escuadrón pendientes primero."})
        return

    # Allow defend and surrender regardless of whose turn it is
    if action not in ('defend', 'surrender') and game.active_player != player_id:
        emit('error', {'message': 'No es tu turno.'})
        return

    result = {}
    err = None
    pending_at_entry = room.get('pending_attack')  # for the solo defense hand-off

    if action == 'resolve_card_choice':
        err = game.resolve_card_choice(player_id, args)

    elif action == 'play':
        hi = args.get('hand_index', 0)
        layer = args.get('layer', 1)
        meridian = args.get('meridian', 0)
        err = game.play_card(player_id, hi, layer, meridian)

    elif action == 'link':
        ca = args.get('card_a')
        cb = args.get('card_b')
        if not ca or not cb:
            err = "Selecciona dos cartas para vincular."
        else:
            def _parse_cell(s):
                try:
                    p = tuple(int(x) for x in str(s).split(','))
                    if len(p) != 3:
                        return None
                    if not (0 <= p[0] < 2 and 0 <= p[1] < 3 and 0 <= p[2] < 15):
                        return None
                    return p
                except (ValueError, TypeError):
                    return None
            pa = _parse_cell(ca)
            pb = _parse_cell(cb)
            cid_a = game.board.cells[pa[0]][pa[1]][pa[2]] if pa else None
            cid_b = game.board.cells[pb[0]][pb[1]][pb[2]] if pb else None
            card_a = game.all_cards.get(cid_a) if cid_a is not None else None
            card_b = game.all_cards.get(cid_b) if cid_b is not None else None
            if card_a and card_b:
                err = game.link_cards(player_id, card_a, card_b)
            else:
                err = "Cartas no encontradas en el tablero."

    elif action == 'ascend':
        cid = args.get('card_id', '')
        card = None
        parts = str(cid).split(',')
        if len(parts) == 3:
            try:
                li, m = int(parts[1]), int(parts[2])
                if 0 <= li < 3 and 0 <= m < 15:
                    cell_cid = game.board.cells[player_id][li][m]
                    card = game.all_cards.get(cell_cid) if cell_cid is not None else None
            except (ValueError, TypeError, IndexError):
                card = None
        else:
            # A spy waiting in the frontier has no board cell: it is ascended
            # (infiltrated) straight from the frontier list.
            try:
                frontier_cid = int(cid)
            except (TypeError, ValueError):
                frontier_cid = None
            if frontier_cid is not None and frontier_cid in game.board.frontier_cards:
                frontier_card = game.all_cards.get(frontier_cid)
                if frontier_card is not None and frontier_card.owner == player_id:
                    card = frontier_card
                else:
                    err = "Ese espía no es tuyo."
        if card:
            err = game.ascend(player_id, card)
        elif not err:
            err = "Carta no encontrada."

    elif action == 'move':
        cid = args.get('card_id', '')
        card = None
        try:
            parts = str(cid).split(',')
            li, m = int(parts[1]), int(parts[2])
            if 0 <= li < 3 and 0 <= m < 15:
                cell_cid = game.board.cells[player_id][li][m]
                card = game.all_cards.get(cell_cid) if cell_cid is not None else None
        except (ValueError, TypeError, IndexError):
            card = None
        direction = args.get('direction', 0)
        if card:
            err = game.move_card(player_id, card, direction)
        else:
            err = "Carta no encontrada."

    elif action == 'use_ability':
        card_id = args.get('card_id')
        ability_index = args.get('ability_index', 0)
        targets = args.get('targets', {})
        card = game.all_cards.get(card_id)
        if card:
            err = game.use_ability(player_id, card, ability_index, targets)
        else:
            err = "Carta no encontrada."

    elif action == 'attack':
        si = args.get('squad_index', 0)
        squads = game.get_player_squads(player_id)
        target = args.get('target', 'grimoire')
        target_id = args.get('target_id')
        target_err = game.validate_attack_target(player_id, target, target_id)
        if target_err:
            err = target_err
        elif not squads:
            err = "No tienes escuadrones. Forma triangulos, cuadrados o pentagonos."
        elif 0 <= si < len(squads):
            squad = squads[si]
            if room.get("solo"):
                # Solo mode: resolve immediately (defense vs bot not used here)
                if game.phase != Phase.ATTACK:
                    game.start_attack_phase()
                print(f"[Room {code}] Attack (solo): player={player_id}, squad={si}/{len(squads)}, target={target}")
                err = game.attack(squad, target, None, target_id)
                print(f"[Room {code}] Attack result: err={err}, seals={game.seals}")
            else:
                # PvP mode: store pending attack for opponent's defense.
                # Ensure we are in ATTACK phase so defend can resolve it.
                if game.phase != Phase.ATTACK:
                    game.start_attack_phase()
                print(f"[Room {code}] Attack pending: player={player_id}, squad={si}/{len(squads)}")
                room['pending_attack'] = {
                    'attacker': player_id,
                    'squad_idx': si,
                    'members_ids': list(squad.members),  # stable identity across recomputation
                    'target': target,
                    'target_id': target_id,
                    'squad_type': squad.squad_type,
                    'squad_damage': squad.base_damage,
                    'squad_color': squad.dominant_color.value if squad.dominant_color else 'incoloro',
                    'members': [game.all_cards[cid].definition.name for cid in squad.members],
                }
        else:
            err = "Escuadron no encontrado."

    elif action == 'defend':
        di = args.get('defender_squad_index', -1)
        pa = room.get('pending_attack')
        if not pa:
            err = "No hay ataque pendiente."
        elif player_id == pa['attacker']:
            # The attacker may NOT resolve their own attack (defense bypass).
            err = "Solo el defensor puede resolver este ataque."
        else:
            room.pop('pending_attack', None)  # only consume once the defender acts
            game.active_player = pa['attacker']  # restore attacker
            # Re-locate the attacking squad by its stable member ids, not a stale index
            attacker_squads = game.get_player_squads(pa['attacker'])
            member_ids = set(pa.get('members_ids') or [])
            attacking_squad = None
            for sq in attacker_squads:
                if set(sq.members) == member_ids:
                    attacking_squad = sq
                    break
            # Fallback: index (legacy) if member ids not stored
            if attacking_squad is None and pa['squad_idx'] < len(attacker_squads):
                attacking_squad = attacker_squads[pa['squad_idx']]
            # Get defending squad (may be None = no defense)
            defending_squad = None
            if di is not None and di >= 0:
                def_squads = game.get_player_squads(1 - pa['attacker'])
                if di < len(def_squads):
                    defending_squad = def_squads[di]
            if attacking_squad is not None:
                target, target_id = pa['target'], pa.get('target_id')
                # The attack was queued at the start of the bot's turn: an
                # earlier attack may already have destroyed the chosen card,
                # and the bot's queue does not know about Sigilo/immunities.
                # Retarget instead of failing the whole bot turn.
                if room.get("solo") and target == 'card':
                    from prototype.combat import CombatEngine
                    engine = CombatEngine()
                    retarget_reason = (
                        game.validate_attack_target(pa['attacker'], target, target_id)
                        or engine.apply_before_attack_hooks(game, attacking_squad, target, target_id)
                    )
                    if retarget_reason:
                        game._log(f"  Objetivo original no disponible ({retarget_reason}): la IA ataca el grimorio.")
                        target, target_id = 'grimoire', None
                err = game.attack(attacking_squad, target, defending_squad, target_id)
            else:
                err = "Escuadrón atacante ya no existe."

    elif action == 'next_phase':
        if game.phase == Phase.ACTIONS:
            game.start_attack_phase()
        elif game.phase == Phase.ATTACK:
            # Return to actions phase (same player keeps remaining actions)
            game.phase = Phase.ACTIONS

    elif action == 'end_turn':
        if game.active_player != player_id:
            err = "No es tu turno."
        else:
            print(f"[Room {code}] end_turn by player {player_id}")
            game.phase = Phase.ATTACK
            game.exit_phase(auto_resolve=False)  # human's exit — faction pickers
            print(f"[Room {code}] after exit_phase: active_player={game.active_player}")
            if not game.game_over and not game.pending_faction_choices:
                game.start_turn()
                game.entry_phase(auto_resolve=(room.get("solo") and game.active_player == 1))

    elif action == 'surrender':
        game._end_game(1 - player_id)
        print(f"[Room {code}] Player {player_id} surrendered. Winner: {game.winner}")

    else:
        emit('error', {"message": f"Accion desconocida: {action}"})
        return

    if err:
        emit('error', {"message": str(err)})
        # SOLO: the human already answered the defense. Whatever went wrong,
        # the bot's turn must move on — advance the queue or hand the turn
        # back — so the match never stalls with the human unable to act.
        if room.get("solo") and action == 'defend' and pending_at_entry and player_id != pending_at_entry.get('attacker'):
            print(f"[Room {code}] Bot defense could not resolve ({err}); advancing bot turn")
            _solo_after_defense(room, code)
        return

    # Broadcast updated state to both players
    for sid, pinfo in room["players"].items():
        s = filtered_state(game, pinfo["player_id"], room.get('pending_attack'))
        emit('state_update', s, to=sid)

    # Check game over
    if game.game_over:
        emit('game_over', {
            "winner": game.winner,
            "seals": [game.seals[0], game.seals[1]],
        }, to=code)
        return

    # Solo mode: continue the bot's attack queue, or end its turn.
    if room.get("solo") and action == 'defend':
        _solo_after_defense(room, code)
        return
    # Solo mode: auto-play bot turn
    _solo_bot_turn(room, code)


def _solo_after_defense(room, code):
    """Finish the bot's attack phase after the human answers a defense.

    Pops the next queued attack and re-prompts, or ends the bot's turn. Also
    used when a queued attack cannot resolve, so a bot turn can never stall.
    """
    game = room["game"]
    queue = room.get("bot_attacks") or []
    if queue:
        next_attack = queue.pop(0)
        room['pending_attack'] = next_attack
        print(f"[Room {code}] Bot next attack: {next_attack['squad_type']}")
        for sid, pinfo in room["players"].items():
            s = filtered_state(game, pinfo["player_id"], room.get('pending_attack'))
            emit('state_update', s, to=sid)
        return

    room.pop('pending_attack', None)
    if game.active_player != 1:
        # Nothing left to advance; the human already holds the turn.
        for sid, pinfo in room["players"].items():
            s = filtered_state(game, pinfo["player_id"])
            emit('state_update', s, to=sid)
        return
    print(f"[Room {code}] Bot turn ended, human's turn")
    try:
        game_over = not BotPlayer().end_turn(game, 1, auto_resolve=False)  # next is P0 human
    except Exception as e:
        print(f"[Room {code}] Bot end_turn error: {e}")
        import traceback; traceback.print_exc()
        # Recovery: force the human's turn rather than freezing the match.
        try:
            game.active_player = 0
            game.phase = Phase.ACTIONS
            game.start_turn()
            game.entry_phase()
        except Exception:
            pass
        for sid, pinfo in room["players"].items():
            s = filtered_state(game, pinfo["player_id"])
            s["log"] = ["⚠️ Error al cerrar el turno de la IA, turno devuelto."]
            emit("state_update", s, to=sid)
        return
    for sid, pinfo in room["players"].items():
        s = filtered_state(game, pinfo["player_id"])
        emit('state_update', s, to=sid)
    if game_over:
        emit('game_over', {"winner": game.winner, "seals": [game.seals[0], game.seals[1]]}, to=code)


def _solo_bot_turn(room, code):
    """Run the bot's turn in solo mode (called after the human's turn ends and
    after faction choices resolve)."""
    game = room["game"]
    if not room.get("solo") or game.active_player != 1:
        return
    print(f"[Room {code}] Bot turn triggered, active_player={game.active_player}")
    try:
        bot = BotPlayer()

        def emit_bot_state(logs):
            for sid, pinfo in room["players"].items():
                s = filtered_state(game, pinfo["player_id"], room.get('pending_attack'))
                s["log"] = logs[-10:] if logs else []
                emit('state_update', s, to=sid)

        all_logs = []

        def on_log(msg):
            all_logs.append(msg)
            emit_bot_state(all_logs)
            socketio.sleep(0.3)

        result = bot.take_turn(game, 1, on_log=on_log)

        if result.attacks:
            # Build attack queue from AttackIntent objects
            bot_attacks = []
            for attack in result.attacks:
                bot_attacks.append({
                    'attacker': 1,
                    'squad_idx': 0,
                    'members_ids': attack.members_ids,
                    'target': attack.target,
                    'target_id': attack.target_id,
                    'squad_type': attack.squad_type,
                    'squad_damage': attack.squad_damage,
                    'squad_color': attack.squad_color,
                    'members': attack.members_names,
                })

            room['bot_attacks'] = bot_attacks

            # Pop first attack as pending
            first_attack = room['bot_attacks'].pop(0)
            room['pending_attack'] = first_attack
            target_str = f"a {first_attack['target']}" + (f" ({first_attack['target_id']})" if first_attack.get('target_id') else "")
            all_logs.append(f"IA prepara ataque con {first_attack['squad_type']} {target_str} — ¡defiéndete!")
            print(f"[Room {code}] Bot attacks: {first_attack['squad_type']} dmg={first_attack['squad_damage']}, queue={len(room.get('bot_attacks',[]))} more")

            # Broadcast with pending_attack
            for sid, pinfo in room["players"].items():
                s = filtered_state(game, pinfo["player_id"], room.get('pending_attack'))
                s["log"] = all_logs[-10:]
                emit('state_update', s, to=sid)
            return  # Wait for human to defend

        # No squads — end turn immediately
        print(f"[Room {code}] Bot: NO squads, ending turn silently")
        bot.end_turn(game, 1, auto_resolve=False)  # next is P0 human
        all_logs = []
        emit_bot_state(all_logs)

        if game.game_over:
            emit('game_over', {"winner": game.winner, "seals": [game.seals[0], game.seals[1]]}, to=code)

    except Exception as e:
        print(f"[Room {code}] Bot error: {e}")
        import traceback; traceback.print_exc()
        # Recovery: transition back to human player
        try:
            game.active_player = 0
            game.phase = Phase.ACTIONS
            game.start_turn()
            game.entry_phase()
            for sid, pinfo in room["players"].items():
                s = filtered_state(game, pinfo["player_id"])
                s["log"] = ["⚠️ Error en IA, turno pasado."]
                emit("state_update", s, to=sid)
        except:
            pass


@socketio.on('faction_choice')
def on_faction_choice(data):
    """Apply the active player's Saboteador/Monstruo picks (audit #7)."""
    code = None
    for c, room in rooms.items():
        if request.sid in room["players"]:
            code = c
            break
    if code is None:
        emit('error', {"message": "No estas en ninguna sala."})
        return
    room = rooms[code]
    game = room["game"]
    if not game:
        emit('error', {"message": "El juego no ha empezado."})
        return
    player_id = room["players"][request.sid]["player_id"]
    if player_id != game.active_player:
        emit('error', {"message": "No es tu turno."})
        return
    if not game.pending_faction_choices:
        emit('error', {"message": "No hay efectos de escuadrón pendientes."})
        return
    tm.apply_faction_choices(game, player_id, data.get('links') or [], data.get('nodes') or [])
    tm._finish_exit_phase(game)
    if not game.game_over:
        game.start_turn()
        game.entry_phase(auto_resolve=(room.get("solo") and game.active_player == 1))
    for sid, pinfo in room["players"].items():
        s = filtered_state(game, pinfo["player_id"], room.get('pending_attack'))
        emit('state_update', s, to=sid)
    if game.game_over:
        emit('game_over', {"winner": game.winner, "seals": [game.seals[0], game.seals[1]]}, to=code)
        return
    _solo_bot_turn(room, code)


@socketio.on('politico_swap')
def on_politico_swap(data):
    """Apply (or skip) the active player's Político position swap (audit #7)."""
    code = None
    for c, room in rooms.items():
        if request.sid in room["players"]:
            code = c
            break
    if code is None:
        emit('error', {"message": "No estas en ninguna sala."})
        return
    room = rooms[code]
    game = room["game"]
    if not game:
        emit('error', {"message": "El juego no ha empezado."})
        return
    player_id = room["players"][request.sid]["player_id"]
    if player_id != game.active_player:
        emit('error', {"message": "No es tu turno."})
        return
    if not game.pending_politico_swap:
        emit('error', {"message": "No hay intercambio pendiente."})
        return
    a, b = data.get('a'), data.get('b')
    if a is None:
        game.pending_politico_swap = None  # skip
    elif not tm.apply_politico_swap(game, player_id, a, b):
        emit('error', {"message": "Intercambio inválido: los vínculos de las cartas no sobrevivirían."})
        return
    else:
        tm.refresh_pending_politico(game)
    for sid, pinfo in room["players"].items():
        s = filtered_state(game, pinfo["player_id"], room.get('pending_attack'))
        emit('state_update', s, to=sid)


@socketio.on('disconnect')
def on_disconnect():
    for code, room in list(rooms.items()):
        if request.sid in room["players"]:
            if room.get("solo"):
                # Solo rooms: keep alive, player will rejoin
                print(f"[Room {code}] Solo player disconnected (will rejoin)")
                continue
            emit('opponent_left', {"message": "Oponente desconectado."}, to=code, skip_sid=request.sid)
            del room["players"][request.sid]
            if not room["players"]:
                del rooms[code]
                print(f"[Room {code}] Closed (no players).")
            break


# ─── Main ──────────────────────────────────────────────────
if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5001))
    debug = os.environ.get('DEBUG', 'false').lower() == 'true'
    prod = os.environ.get('RAILWAY_ENVIRONMENT', '') == 'production' or os.environ.get('RENDER', '')
    
    print(f"\n  NFW Multiplayer Server")
    print(f"  Port: {port} | Debug: {debug} | Production: {prod}\n")
    
    if prod:
        socketio.run(app, host='0.0.0.0', port=port, debug=False)
    else:
        socketio.run(app, host='0.0.0.0', port=port, debug=debug, allow_unsafe_werkzeug=True)
