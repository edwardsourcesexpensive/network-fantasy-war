"""The older single-player UI must still show on-entry reserve views."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_card_hover import BrowserTab, free_port, wait_url

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('source', ['Aprendiz de Alquimia', 'Aprendiz de Laboratorio'])
def test_legacy_single_player_displays_and_dismisses_peek(tmp_path, source):
    chrome = shutil.which('google-chrome') or shutil.which('chromium') or shutil.which('chromium-browser')
    if not chrome:
        pytest.skip('Chromium is not installed')
    port, cdp_port = free_port(), free_port()
    while cdp_port == port:
        cdp_port = free_port()
    setup = """
import random,sys
from prototype.card import ALL_CARDS
from webui.app import app,DECKS
cards={c.name:c for c in ALL_CARDS}
DECKS['colegio']=[cards['Abadesa del Voto Eterno']]*8+[cards['Aprendiz de Alquimia']]*7
random.shuffle=lambda deck: None
app.run(host='127.0.0.1',port=int(sys.argv[1]),debug=False)
"""
    setup = setup.replace("cards['Aprendiz de Alquimia']]*7", f"cards[{source!r}]]*7")
    server = subprocess.Popen([sys.executable, '-c', setup, str(port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    browser = None
    tab = None
    try:
        base, cdp = f'http://127.0.0.1:{port}', f'http://127.0.0.1:{cdp_port}'
        wait_url(base + '/')
        browser = subprocess.Popen([chrome, '--headless=new', '--no-sandbox', '--disable-gpu',
                                    '--remote-allow-origins=*', f'--remote-debugging-port={cdp_port}',
                                    '--user-data-dir=' + str(tmp_path / 'chrome'), '--no-first-run', 'about:blank'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_url(cdp + '/json/version')
        tab = BrowserTab(cdp)
        tab.cmd('Page.navigate', url=base + '/')
        tab.wait("location.pathname==='/' && document.readyState==='complete'")
        tab.js("chooseMode('ai')")
        tab.wait("!!decksData && document.querySelectorAll('#deck-options .deck-option').length>0")
        tab.js("document.querySelectorAll('#deck-options .deck-option')[Object.keys(decksData).indexOf('colegio')].click()")
        tab.wait("!!state && state.hands[0][0].name===" + repr(source))
        tab.js("showHandDetail(0);selectBoardCell(0,1,0);action('play')")
        tab.wait("!!state.board.p0[0][0]")
        if source == 'Aprendiz de Laboratorio':
            tab.wait("!!document.querySelector('#card-choice-overlay [data-reserve-player=\"0\"]')")
            tab.js("document.querySelector('#card-choice-overlay [data-reserve-player=\"0\"]').click()")
        tab.wait("!!document.querySelector('#private-peek-overlay:not([hidden])')")
        assert tab.js("document.querySelector('#private-peek-overlay').textContent.includes('Abadesa del Voto Eterno')")
        tab.js("document.querySelector('#private-peek-close').click()")
        tab.wait("document.querySelector('#private-peek-overlay').hidden && state.pending_private_peeks.length===0")
    finally:
        if tab:
            tab.ws.close()
        for process in (browser, server):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait(timeout=5)
