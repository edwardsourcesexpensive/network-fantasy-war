"""Real-browser checks for readable, non-blocking card inspection."""
import json
import base64
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

import pytest
from simple_websocket import Client

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def wait_url(url, timeout=15):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        try:
            with urllib.request.urlopen(url, timeout=.5) as response:
                return response.read()
        except OSError:
            time.sleep(.1)
    raise AssertionError('Service did not start: ' + url)


class BrowserTab:
    def __init__(self, cdp_url):
        req = urllib.request.Request(cdp_url + '/json/new?about:blank', method='PUT')
        with urllib.request.urlopen(req) as response:
            target = json.load(response)
        self.ws = Client.connect(target['webSocketDebuggerUrl'])
        self.seq = 0
        self.cmd('Page.enable')
        self.cmd('Runtime.enable')
        self.cmd('Emulation.setDeviceMetricsOverride', width=1200, height=900, deviceScaleFactor=1, mobile=False)

    def cmd(self, method, **params):
        self.seq += 1
        self.ws.send(json.dumps({'id': self.seq, 'method': method, 'params': params}))
        while True:
            message = self.ws.receive(timeout=20)
            if message is None:
                raise RuntimeError('CDP connection closed')
            result = json.loads(message)
            if result.get('id') == self.seq:
                if 'error' in result:
                    raise RuntimeError(result['error'])
                return result.get('result', {})

    def js(self, expression):
        result = self.cmd('Runtime.evaluate', expression=expression, returnByValue=True, awaitPromise=True)
        if 'exceptionDetails' in result:
            raise RuntimeError(result['exceptionDetails'])
        return result['result'].get('value')

    def wait(self, expression, timeout=15):
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            try:
                if self.js(expression):
                    return
            except RuntimeError:
                pass
            time.sleep(.05)
        raise AssertionError('Browser condition not met: ' + expression)

    def move_over(self, selector):
        pos = self.js("(()=>{let e=document.querySelector(" + json.dumps(selector) + ");"
                      "if(!e)throw Error('Missing target');e.scrollIntoView({block:'nearest',inline:'nearest'});"
                      "let r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()")
        self.cmd('Input.dispatchMouseEvent', type='mouseMoved', x=pos['x'], y=pos['y'])
        return pos


@pytest.fixture
def game_browser(tmp_path):
    chrome = shutil.which('google-chrome') or shutil.which('chromium') or shutil.which('chromium-browser')
    if not chrome:
        pytest.skip('Chromium is not installed')
    port, cdp_port = free_port(), free_port()
    server = subprocess.Popen([sys.executable, str(ROOT / 'scripts/desktop_launcher.py'), '--serve', '--port', str(port)],
                              cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    browser = None
    tab = None
    try:
        base = f'http://127.0.0.1:{port}'
        cdp = f'http://127.0.0.1:{cdp_port}'
        wait_url(base + '/')
        browser = subprocess.Popen([chrome, '--headless=new', '--no-sandbox', '--disable-gpu',
                                    '--remote-allow-origins=*', f'--remote-debugging-port={cdp_port}',
                                    '--user-data-dir=' + str(tmp_path / 'chrome'), '--no-first-run', 'about:blank'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_url(cdp + '/json/version')
        tab = BrowserTab(cdp)
        tab.cmd('Page.navigate', url=base + '/')
        tab.wait("location.pathname==='/' && typeof decksData!=='undefined' && !!decksData && socket.connected")
        tab.js("showSolo();document.querySelectorAll('#deck-options-solo .deck-option')[3].click();document.querySelector('#btn-solo').click()")
        tab.wait("location.pathname==='/mp-game' && typeof state!=='undefined' && !!state && !!state.hand && socket.connected")
        yield tab
    finally:
        if tab:
            tab.ws.close()
        for process in (browser, server):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def test_hover_shows_readable_full_card_without_selecting_it(game_browser):
    t = game_browser
    t.move_over('#hand-cards .mtg-card')
    t.wait("!!document.querySelector('#card-hover-preview:not([hidden]) img') && document.querySelector('#card-hover-preview img').naturalWidth>0")
    data = t.js("(()=>{let p=document.querySelector('#card-hover-preview'), im=p.querySelector('img'), c=document.querySelector('#hand-cards .mtg-card'),r=p.getBoundingClientRect();return {width:im.getBoundingClientRect().width,original:c.getBoundingClientRect().width,src:im.getAttribute('src'),text:p.textContent,expected:state.hand[0].name,selected:selectedHand,events:getComputedStyle(p).pointerEvents,bounds:[r.left,r.top,r.right,r.bottom],vw:innerWidth,vh:innerHeight}})()")
    if os.environ.get('NFW_HOVER_SCREENSHOT'):
        Path(os.environ['NFW_HOVER_SCREENSHOT']).write_bytes(base64.b64decode(t.cmd('Page.captureScreenshot', format='png')['data']))
    assert data['width'] >= data['original'] * 2
    assert data['expected'] in data['text']
    assert 'variant=compact' not in data['src']
    assert data['selected'] is None
    assert data['events'] == 'none'
    left, top, right, bottom = data['bounds']
    assert 0 <= left < right <= data['vw'] and 0 <= top < bottom <= data['vh']
    t.cmd('Input.dispatchMouseEvent', type='mouseMoved', x=0, y=0)
    t.wait("document.querySelector('#card-hover-preview').hidden")


def test_hovering_board_card_shows_full_face_and_live_values(game_browser):
    t = game_browser
    candidate = t.js("state.hand.find(c=>!c.is_spy&&!c.is_logistron&&c.allowed_layers.includes(1)).index")
    t.js('selectHand(' + str(candidate) + ")")
    t.js("document.querySelector('[data-drop-player=\"0\"][data-drop-layer=\"1\"][data-drop-meridian=\"0\"]').click()")
    t.js("document.querySelector(\"button[onclick=\\\"doAction('play')\\\"]\").click()")
    t.wait("!!state.board.p0[0][0]")
    t.move_over('[data-cid="0,0,0"]')
    t.wait("!document.querySelector('#card-hover-preview').hidden && document.querySelector('#card-hover-preview img').naturalWidth>0")
    values = t.js("(()=>{let p=document.querySelector('#card-hover-preview'),c=state.board.p0[0][0];return {name:p.querySelector('.preview-name').textContent,expected:c.name,stats:p.querySelector('.preview-stats').textContent,hp:c.hp,max:c.max_hp,src:p.querySelector('img').getAttribute('src'),abilities:[...p.querySelectorAll('.preview-abilities li')].map(e=>e.textContent),expectedAbilities:c.abilities}})()")
    assert values['name'] == values['expected']
    assert f"HP {values['hp']}/{values['max']}" in values['stats']
    assert 'variant=compact' not in values['src']
    assert all(ability in values['abilities'] for ability in values['expectedAbilities'])


def test_preview_stays_in_narrow_viewport_with_long_rules(game_browser):
    t = game_browser
    t.cmd('Emulation.setDeviceMetricsOverride', width=320, height=568, deviceScaleFactor=1, mobile=False)
    # Exercise the longest actual printed ability set without altering server state.
    from prototype.card import ALL_CARDS
    longest = max(ALL_CARDS, key=lambda c: sum(len(a.description) for a in c.abilities))
    descriptions = [a.description for a in longest.abilities]
    t.js('state.hand[0].abilities = ' + json.dumps(descriptions))
    t.js("document.querySelector('#hand-cards .mtg-card').scrollIntoView({block:'center',inline:'nearest'})")
    time.sleep(.2)
    t.move_over('#hand-cards .mtg-card')
    t.wait("!document.querySelector('#card-hover-preview').hidden")
    data = t.js("(()=>{let p=document.querySelector('#card-hover-preview'),r=p.getBoundingClientRect(),text=p.querySelector('.preview-reading');return {bounds:[r.left,r.top,r.right,r.bottom],vw:innerWidth,vh:innerHeight,scroll:text.scrollHeight,height:text.clientHeight,texts:[...p.querySelectorAll('li')].map(x=>x.textContent)}})()")
    left, top, right, bottom = data['bounds']
    assert 0 <= left < right <= data['vw'] and 0 <= top < bottom <= data['vh']
    assert data['scroll'] <= data['height']
    assert data['texts'] == descriptions


def test_dragging_hides_preview_and_still_plays_card(game_browser):
    t = game_browser
    index = t.js("state.hand.find(c=>!c.is_spy&&!c.is_logistron&&c.allowed_layers.includes(1)).index")
    pos = t.move_over(f'#hand-cards [data-hand-index="{index}"]')
    t.wait("!document.querySelector('#card-hover-preview').hidden")
    t.cmd('Input.dispatchMouseEvent', type='mousePressed', button='left', buttons=1, clickCount=1, **pos)
    t.wait("document.querySelector('#card-hover-preview').hidden")
    target = t.js("(()=>{let r=document.querySelector('[data-drop-player=\"0\"][data-drop-layer=\"1\"][data-drop-meridian=\"0\"]').getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()")
    t.cmd('Input.dispatchMouseEvent', type='mouseMoved', button='left', buttons=1, **target)
    t.wait("!!document.querySelector('.drag-ghost')")
    assert t.js("document.querySelector('#card-hover-preview').hidden")
    t.cmd('Input.dispatchMouseEvent', type='mouseReleased', button='left', buttons=0, clickCount=1, **target)
    t.wait('!!state.board.p0[0][0]')


def test_keyboard_preview_survives_focus_scroll(game_browser):
    t = game_browser
    t.cmd('Page.bringToFront')
    t.cmd('Emulation.setDeviceMetricsOverride', width=600, height=568, deviceScaleFactor=1, mobile=False)
    t.js("[...document.querySelectorAll('#hand-cards .mtg-card')].at(-1).focus()")
    time.sleep(.5)
    assert t.js("document.activeElement.matches('#hand-cards .mtg-card')")
    assert not t.js("document.querySelector('#card-hover-preview').hidden")


def test_keyboard_and_touch_still_select_cards(game_browser):
    t = game_browser
    t.cmd('Page.bringToFront')
    t.js("document.querySelector('#hand-cards .mtg-card').focus({preventScroll:true})")
    t.wait("!document.querySelector('#card-hover-preview').hidden")
    t.cmd('Input.dispatchKeyEvent', type='keyDown', key='Escape', code='Escape', windowsVirtualKeyCode=27)
    t.wait("document.querySelector('#card-hover-preview').hidden")
    t.cmd('Input.dispatchKeyEvent', type='keyDown', key='Enter', code='Enter', windowsVirtualKeyCode=13)
    t.cmd('Input.dispatchKeyEvent', type='keyUp', key='Enter', code='Enter', windowsVirtualKeyCode=13)
    assert t.js('selectedHand') == 0
    assert t.js("getComputedStyle(document.querySelector('#card-detail')).display") != 'none'
    t.cmd('Emulation.setDeviceMetricsOverride', width=390, height=844, deviceScaleFactor=1, mobile=True)
    t.cmd('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=1)
    t.js("document.querySelector('#card-detail').style.display='none'")
    pos = t.js("(()=>{let e=document.querySelectorAll('#hand-cards .mtg-card')[1];e.scrollIntoView({block:'center',inline:'nearest'});let r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()")
    t.cmd('Input.dispatchTouchEvent', type='touchStart', touchPoints=[{'x':pos['x'],'y':pos['y'],'id':1}])
    t.cmd('Input.dispatchTouchEvent', type='touchEnd', touchPoints=[])
    t.wait('selectedHand===1')
    assert t.js("document.querySelector('#card-hover-preview').hidden")
    assert t.js("getComputedStyle(document.querySelector('#card-detail')).display") != 'none'
