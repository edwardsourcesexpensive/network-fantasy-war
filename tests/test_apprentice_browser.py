"""Exercise private reveal with two real browser clients and deterministic decks."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest

from test_card_hover import BrowserTab, free_port, wait_url

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def two_players(tmp_path, request):
    chrome = shutil.which('google-chrome') or shutil.which('chromium') or shutil.which('chromium-browser')
    if not chrome:
        pytest.skip('Chromium is not installed')
    port, cdp_port = free_port(), free_port()
    while cdp_port == port:
        cdp_port = free_port()
    setup = """
import random,sys
from prototype.card import ALL_CARDS
from webui.multiplayer.app import app,socketio,DECKS
cards={c.name:c for c in ALL_CARDS}
DECKS['colegio']=[cards['Abadesa del Voto Eterno']]*8+[cards['Aprendiz de Alquimia']]*7
DECKS['filo']=[cards['Recluta de la Escala']]*15
random.shuffle=lambda deck: None
socketio.run(app,host='127.0.0.1',port=int(sys.argv[1]),debug=False,allow_unsafe_werkzeug=True)
"""
    source = getattr(request, 'param', 'Aprendiz de Alquimia')
    setup = setup.replace("cards['Aprendiz de Alquimia']]*7", f"cards[{source!r}]]*7")
    server = subprocess.Popen([sys.executable, '-c', setup, str(port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    browser = None
    tabs = []
    try:
        base, cdp = f'http://127.0.0.1:{port}', f'http://127.0.0.1:{cdp_port}'
        wait_url(base + '/')
        browser = subprocess.Popen([chrome, '--headless=new', '--no-sandbox', '--disable-gpu',
                                    '--remote-allow-origins=*', f'--remote-debugging-port={cdp_port}',
                                    '--user-data-dir=' + str(tmp_path / 'chrome'), '--no-first-run', 'about:blank'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_url(cdp + '/json/version')
        host, guest = BrowserTab(cdp), BrowserTab(cdp)
        tabs = [host, guest]
        for tab in tabs:
            tab.cmd('Page.navigate', url=base + '/')
            tab.wait("location.pathname==='/' && typeof decksData!=='undefined' && !!decksData && socket.connected")
        host.js("showCreate();document.querySelectorAll('#deck-options-host .deck-option')[Object.keys(decksData).indexOf('colegio')].click();document.querySelector('#btn-create').click()")
        host.wait("document.querySelector('#room-code-display').textContent.length===4")
        code = host.js("document.querySelector('#room-code-display').textContent")
        guest.js("showJoin();document.querySelector('#join-code').value=" + json.dumps(code) + ";document.querySelectorAll('#deck-options-joiner .deck-option')[Object.keys(decksData).indexOf('filo')].click();document.querySelector('#btn-join').click()")
        for tab in tabs:
            tab.wait("location.pathname==='/mp-game' && typeof state!=='undefined' && !!state && socket.connected")
        yield host, guest
    finally:
        for tab in tabs:
            tab.ws.close()
        for process in (browser, server):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait(timeout=5)


@pytest.mark.parametrize('two_players', ['Investigador'], indirect=True)
def test_active_peek_is_private_in_two_real_browsers(two_players):
    host, guest = two_players
    host.wait("state.hand[0].name==='Investigador' && state.active_player===0")
    host.js("selectHand(0);document.querySelector('[data-drop-player=\"0\"][data-drop-layer=\"1\"][data-drop-meridian=\"0\"]').click();document.querySelector(\"button[onclick=\\\"doAction('play')\\\"]\").click()")
    host.wait("!!state.board.p0[0][0]")
    host.js("document.querySelector('[data-cid=\"0,0,0\"]').click()")
    host.wait("!!document.querySelector('.ability-btn:not([disabled])')")
    host.js("document.querySelector('.ability-btn').click()")
    host.wait("!document.querySelector('#private-peek-overlay').hidden && state.pending_private_peeks.length===1")
    assert host.js("state.pending_private_peeks[0].cards") == ['Abadesa del Voto Eterno'] * 3
    assert host.js("document.querySelectorAll('#private-peek-cards figure').length") == 3
    guest.wait("state.log.some(x=>x.includes('observa su reserva'))")
    assert guest.js("document.querySelector('#private-peek-overlay').hidden")
    assert 'Abadesa del Voto Eterno' not in guest.js('JSON.stringify(state)')
    host.cmd('Page.reload')
    host.wait("!!state && socket.connected && state.pending_private_peeks.length===1")
    host.js("document.querySelector('#private-peek-close').click()")
    host.wait("document.querySelector('#private-peek-overlay').hidden && state.pending_private_peeks.length===0")


@pytest.mark.parametrize('width,height', [(390, 844), (320, 568)])
def test_five_card_private_popup_scrolls_to_first_and_last(two_players, width, height):
    host, guest = two_players
    host.cmd('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=True)
    names = ['Abadesa del Voto Eterno', 'Campeón del Filo Carmesí', 'Estratega de los Cien Hilos', 'Agente del Silencio', 'Sargento de la Escala de Hierro']
    notice = {'id': 999, 'source': 'Burócrata Imperial', 'cards': names}
    host.js('renderPrivatePeek(' + json.dumps({'pending_private_peeks': [notice]}, ensure_ascii=False) + ')')
    host.wait("document.querySelectorAll('#private-peek-cards figure').length===5")
    first = host.js("(()=>{const c=document.querySelector('#private-peek-cards'),f=c.firstElementChild;return {left:f.getBoundingClientRect().left,edge:c.getBoundingClientRect().left,scroll:c.scrollLeft}})()")
    assert first['scroll'] == 0
    assert first['left'] >= first['edge'] - 1
    last = host.js("(()=>{const c=document.querySelector('#private-peek-cards');c.scrollLeft=c.scrollWidth;return {right:c.lastElementChild.getBoundingClientRect().right,edge:c.getBoundingClientRect().right,scroll:c.scrollLeft}})()")
    assert last['scroll'] > 0
    assert last['right'] <= last['edge'] + 1
    assert guest.js("document.querySelector('#private-peek-overlay').hidden")


def test_empty_reserve_popup_is_clear_and_mobile_friendly(two_players):
    host, guest = two_players
    host.cmd('Page.bringToFront')
    host.cmd('Emulation.setDeviceMetricsOverride', width=390, height=844, deviceScaleFactor=1, mobile=True)
    host.cmd('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=1)
    # Exercise the empty-notice rendering separately; engine behavior is tested independently.
    host.js("renderPrivatePeek({pending_private_peeks:[{id:999,source:'Aprendiz de Alquimia',cards:[]}]})")
    assert host.js("document.querySelector('#private-peek-message').textContent") == 'Tu reserva estaba vacía.'
    assert host.js("document.querySelectorAll('#private-peek-cards img').length") == 0
    dims = host.js("(()=>{let r=document.querySelector('.private-peek-dialog').getBoundingClientRect(),b=document.querySelector('#private-peek-close').getBoundingClientRect();return {box:[r.left,r.top,r.right,r.bottom],button:b.height,w:innerWidth,h:innerHeight}})()")
    left, top, right, bottom = dims['box']
    assert 0 <= left < right <= dims['w'] and 0 <= top < bottom <= dims['h']
    assert dims['button'] >= 44
    host.cmd('Input.dispatchKeyEvent', type='keyDown', key='Escape', code='Escape', windowsVirtualKeyCode=27)
    assert host.js("document.querySelector('#private-peek-overlay').hidden")
    assert guest.js("document.querySelector('#private-peek-overlay').hidden")


@pytest.mark.parametrize('width,height', [(390, 844), (320, 568)])
def test_mobile_popup_can_be_closed_with_touch(two_players, width, height):
    host, guest = two_players
    host.cmd('Page.bringToFront')
    host.cmd('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=True)
    host.cmd('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=1)
    host.js("selectHand(0);document.querySelector('[data-drop-player=\"0\"][data-drop-layer=\"1\"][data-drop-meridian=\"0\"]').click();document.querySelector(\"button[onclick=\\\"doAction('play')\\\"]\").click()")
    host.wait("!!document.querySelector('#private-peek-overlay:not([hidden]) img') && document.querySelector('#private-peek-overlay img').naturalWidth>0")
    host.wait("document.querySelector('#private-peek-overlay').textContent.includes('Al final del turno, si está en escuadrón Sellador')")
    position = host.js("(()=>{let e=document.querySelector('#private-peek-close');e.scrollIntoView({block:'nearest'});let r=e.getBoundingClientRect(),d=document.querySelector('.private-peek-dialog').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2,height:r.height,box:[d.left,d.top,d.right,d.bottom],w:innerWidth,h:innerHeight}})()")
    left, top, right, bottom = position['box']
    assert 0 <= left < right <= position['w'] and 0 <= top < bottom <= position['h']
    assert position['height'] >= 44
    host.cmd('Input.dispatchTouchEvent', type='touchStart', touchPoints=[{'x':position['x'],'y':position['y'],'id':1}])
    host.cmd('Input.dispatchTouchEvent', type='touchEnd', touchPoints=[])
    host.wait("document.querySelector('#private-peek-overlay').hidden && state.pending_private_peeks.length===0")
    assert guest.js("document.querySelector('#private-peek-overlay').hidden")


def test_multiple_private_notices_are_shown_once_each(two_players):
    host, guest = two_players
    host.js("selectHand(0);document.querySelector('[data-drop-player=\"0\"][data-drop-layer=\"1\"][data-drop-meridian=\"0\"]').click();document.querySelector(\"button[onclick=\\\"doAction('play')\\\"]\").click()")
    host.wait("state.pending_private_peeks.length===1 && !document.querySelector('#private-peek-overlay').hidden")
    first = host.js('state.pending_private_peeks[0].id')
    # Simulate another accepted action arriving before the first notice is dismissed.
    host.js("selectHand(0);document.querySelector('[data-drop-player=\"0\"][data-drop-layer=\"1\"][data-drop-meridian=\"2\"]').click();document.querySelector(\"button[onclick=\\\"doAction('play')\\\"]\").click()")
    host.wait('state.pending_private_peeks.length===2')
    second = host.js('state.pending_private_peeks[1].id')
    assert first != second
    host.js("document.querySelector('#private-peek-close').click()")
    host.wait('displayedPrivatePeek===' + str(second) + " && !document.querySelector('#private-peek-overlay').hidden")
    host.js("document.querySelector('#private-peek-close').click()")
    host.wait("state.pending_private_peeks.length===0 && document.querySelector('#private-peek-overlay').hidden")
    assert guest.js('state.pending_private_peeks.length') == 0


def test_private_popup_appears_only_for_owner_and_dismisses(two_players):
    host, guest = two_players
    host.wait("state.hand[0].name==='Aprendiz de Alquimia' && state.active_player===0")
    host.js("document.querySelector('#hand-cards [data-hand-index=\"0\"]').click()")
    host.js("document.querySelector('[data-drop-player=\"0\"][data-drop-layer=\"1\"][data-drop-meridian=\"0\"]').click()")
    host.js("document.querySelector(\"button[onclick=\\\"doAction('play')\\\"]\").click()")
    host.wait("!!state.board.p0[0][0]")
    guest.wait("!!state.board.p0[0][0]")
    host.wait("!!document.querySelector('#private-peek-overlay:not([hidden]) img') && document.querySelector('#private-peek-overlay img').naturalWidth>0")
    assert host.js("document.querySelector('#private-peek-overlay').textContent.includes('Abadesa del Voto Eterno')")
    host.wait("document.querySelector('#private-peek-overlay').textContent.includes('Al final del turno, si está en escuadrón Sellador')")
    assert host.js("document.querySelector('#private-peek-overlay img').naturalWidth") > 0
    assert guest.js("document.querySelector('#private-peek-overlay').hidden")
    assert 'Abadesa del Voto Eterno' not in guest.js('JSON.stringify(state)')
    assert 'hands' not in guest.js('state')
    host.cmd('Page.reload')
    host.wait("!!state && socket.connected && state.pending_private_peeks.length===1")
    host.wait("!!document.querySelector('#private-peek-overlay:not([hidden]) img') && document.querySelector('#private-peek-overlay img').naturalWidth>0")
    assert host.js("document.querySelector('#private-peek-overlay').textContent.includes('Abadesa del Voto Eterno')")
    if os.environ.get('NFW_PEEK_SCREENSHOT'):
        Path(os.environ['NFW_PEEK_SCREENSHOT']).write_bytes(base64.b64decode(host.cmd('Page.captureScreenshot', format='png')['data']))
    host.js("document.querySelector('#private-peek-close').click()")
    host.wait("document.querySelector('#private-peek-overlay').hidden && state.pending_private_peeks.length===0")
    host.cmd('Page.reload')
    host.wait("!!state && socket.connected && state.pending_private_peeks.length===0")
    assert host.js("document.querySelector('#private-peek-overlay').hidden")
