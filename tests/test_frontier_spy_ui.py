"""Real-browser checks for selecting and ascending a spy in the frontier.

The chip must be a selectable control, not a link to the raw card SVG: before
the fix, clicking it opened /api/card-svg/<name> in a new tab and the spy
could never be ascended.
"""
import json

from test_card_hover import game_browser  # noqa: F401  (pytest fixture)

SPY = {
    "id": 4242, "name": "Sombra Infiltrada", "short": "Somb", "owner": 0,
    "grado": 3, "hp": 1, "max_hp": 1, "d": 0, "v": 2, "v_used": 0,
    "color": "Espía", "is_spy": True, "is_logistron": False,
    "allowed_layers": [3], "allowed_formations": [],
    "abilities": ["Parasitismo: sabotaje encubierto (1 acción)"],
    "abilities_meta": [{"desc": "Parasitismo: sabotaje encubierto (1 acción)",
                        "type": "PASSIVE", "cost": 0}],
}


def _inject_frontier(t):
    t.js("window.__emitted=null;"
         "socket.emit=function(ev,args){window.__emitted={event:ev,args:args};};"
         "state.frontier=" + json.dumps([SPY]) + ";"
         "renderBoard(state);renderLinks(state);")


def test_frontier_spy_chip_is_a_selectable_button_with_a_face(game_browser):
    t = game_browser
    _inject_frontier(t)
    t.wait("!!document.querySelector('.frontier-spy')")
    data = t.js("(()=>{const b=document.querySelector('.frontier-spy');"
                "return {tag:b.tagName,href:b.getAttribute('href'),target:b.getAttribute('target'),"
                "text:b.textContent,frontierId:b.dataset.frontierId,"
                "img:!!b.querySelector('img')};})()")
    assert data["tag"] == "BUTTON"
    assert data["href"] is None and data["target"] is None
    assert data["frontierId"] == "4242"
    assert "Sombra Infiltrada" in data["text"]
    assert data["img"] is True
    t.wait("document.querySelector('.frontier-spy img').naturalWidth>0")


def test_clicking_a_frontier_spy_selects_it_instead_of_opening_the_gallery(game_browser):
    t = game_browser
    _inject_frontier(t)
    t.wait("!!document.querySelector('.frontier-spy')")
    t.js("document.querySelector('.frontier-spy').click()")
    data = t.js("(()=>({path:location.pathname,selected:selectedFrontier,"
                "panel:getComputedStyle(document.getElementById('card-detail')).display,"
                "detail:document.getElementById('detail-name').textContent,"
                "mark:!!document.querySelector('.frontier-spy.selected')}))()")
    assert data["path"] == "/mp-game", "selection must not navigate away"
    assert data["selected"] == 4242
    assert data["panel"] != "none"
    assert "Sombra Infiltrada" in data["detail"]
    assert data["mark"] is True


def test_ascender_sends_the_selected_frontier_spy_id(game_browser):
    t = game_browser
    _inject_frontier(t)
    t.wait("!!document.querySelector('.frontier-spy')")
    t.js("document.querySelector('.frontier-spy').click()")
    t.js("document.querySelector(\"button[onclick=\\\"doAction('ascend')\\\"]\").click()")
    emitted = t.js("window.__emitted")
    assert emitted == {"event": "game_action", "args": {"action": "ascend", "args": {"card_id": 4242}}}
    # The selection is consumed by the action.
    assert t.js("selectedFrontier") is None


def test_frontier_spy_hover_shows_the_full_face(game_browser):
    t = game_browser
    _inject_frontier(t)
    t.wait("!!document.querySelector('.frontier-spy')")
    t.move_over(".frontier-spy")
    t.wait("!document.querySelector('#card-hover-preview').hidden")
    data = t.js("(()=>{const p=document.querySelector('#card-hover-preview');"
                "return {name:p.querySelector('.preview-name').textContent,"
                "src:p.querySelector('img').getAttribute('src'),"
                "stats:p.querySelector('.preview-stats').textContent}})()")
    assert data["name"] == "Sombra Infiltrada"
    assert "variant=compact" not in data["src"], "hover must show the full card face"
    assert "Espía" in data["stats"]


def test_keyboard_enter_selects_the_frontier_spy(game_browser):
    t = game_browser
    _inject_frontier(t)
    t.wait("!!document.querySelector('.frontier-spy')")
    t.js("document.querySelector('.frontier-spy').focus()")
    assert t.js("document.activeElement === document.querySelector('.frontier-spy')")
    t.cmd("Input.dispatchKeyEvent", type="keyDown", key="Enter", code="Enter",
          windowsVirtualKeyCode=13, nativeVirtualKeyCode=13)
    t.cmd("Input.dispatchKeyEvent", type="keyUp", key="Enter", code="Enter",
          windowsVirtualKeyCode=13, nativeVirtualKeyCode=13)
    t.wait("selectedFrontier === 4242")
