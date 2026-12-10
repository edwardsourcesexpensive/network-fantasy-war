"""Phone layout: usable battlefield, hand and controls without obstruction."""

import pytest
from test_card_hover import game_browser


@pytest.mark.parametrize('width,height', [(320, 568), (360, 640), (390, 844), (667, 375), (844, 390)])
def test_phone_shows_own_board_hand_and_actions_without_overlap(game_browser, width, height):
    tab = game_browser
    tab.cmd('Page.bringToFront')
    tab.cmd('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=True)
    tab.cmd('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=1)
    data = tab.js('''(()=>{
      const rect = e => {const r=e.getBoundingClientRect(); return {l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width,h:r.height}};
      const board=document.querySelector('#board-container'), dock=document.querySelector('#hand-dock');
      const own=document.querySelector('[data-drop-player="0"][data-drop-layer="1"][data-drop-meridian="0"]');
      const hand=document.querySelector('#hand-cards .mtg-card'), play=document.querySelector("button[onclick=\\"doAction('play')\\"]");
      return {board:rect(board),dock:rect(dock),own:rect(own),hand:rect(hand),play:rect(play),
              docWidth:document.documentElement.scrollWidth,inner:innerWidth,
              hit:document.elementFromPoint(own.getBoundingClientRect().left+own.offsetWidth/2,own.getBoundingClientRect().top+own.offsetHeight/2)?.closest('.cell')===own};
    })()''')
    assert data['docWidth'] == data['inner']
    assert data['own']['t'] >= 0 and data['own']['b'] <= height
    assert data['hit'], data
    assert data['hand']['t'] >= 0 and data['hand']['b'] <= height
    assert data['play']['h'] >= 44 and data['play']['w'] >= 44
    assert data['play']['t'] >= 0 and data['play']['b'] <= height
    b, d = data['board'], data['dock']
    assert b['r'] <= d['l'] or d['r'] <= b['l'] or b['b'] <= d['t'] or d['b'] <= b['t'], data


@pytest.mark.parametrize('width,height', [(320, 568), (844, 390)])
def test_phone_touch_can_browse_hand_select_close_and_play(game_browser, width, height):
    import time
    tab = game_browser
    tab.cmd('Page.bringToFront')
    tab.cmd('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=True)
    tab.cmd('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=1)

    # The board is deliberately wider than a phone: verify a real swipe pans it.
    board_swipe = tab.js("(()=>{let r=document.querySelector('#board-container').getBoundingClientRect();return {start:r.right-12,end:r.left+45,y:r.top+60}})()")
    tab.cmd('Input.dispatchTouchEvent', type='touchStart', touchPoints=[{'x': board_swipe['start'], 'y': board_swipe['y'], 'id': 3}])
    tab.cmd('Input.dispatchTouchEvent', type='touchMove', touchPoints=[{'x': board_swipe['end'], 'y': board_swipe['y'], 'id': 3}])
    tab.cmd('Input.dispatchTouchEvent', type='touchEnd', touchPoints=[])
    tab.wait("document.querySelector('#board-container').scrollLeft>0")
    time.sleep(.5)
    tab.js("document.querySelector('#board-container').scrollLeft=0")

    def touch(selector):
        pos = tab.js("(()=>{let e=document.querySelector(" + repr(selector) + "),r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()")
        assert 0 <= pos['x'] <= width and 0 <= pos['y'] <= height
        tab.cmd('Input.dispatchTouchEvent', type='touchStart', touchPoints=[{'x': pos['x'], 'y': pos['y'], 'id': 1}])
        tab.cmd('Input.dispatchTouchEvent', type='touchEnd', touchPoints=[])

    # Real touch-swipe the hand, then reset it to select the first card.
    swipe = tab.js("(()=>{let r=document.querySelector('#hand-cards').getBoundingClientRect();return {start:r.right-12,end:r.left+12,y:r.top+Math.min(r.height/2,50)}})()")
    tab.cmd('Input.dispatchTouchEvent', type='touchStart', touchPoints=[{'x': swipe['start'], 'y': swipe['y'], 'id': 2}])
    tab.cmd('Input.dispatchTouchEvent', type='touchMove', touchPoints=[{'x': swipe['end'], 'y': swipe['y'], 'id': 2}])
    tab.cmd('Input.dispatchTouchEvent', type='touchEnd', touchPoints=[])
    tab.wait("document.querySelector('#hand-cards').scrollLeft>0")
    time.sleep(.5)
    tab.js("document.querySelector('#hand-cards').scrollLeft=0")
    before = tab.js('state.hand.length')
    hand_index = tab.js("state.hand.find(c=>!c.is_spy && c.allowed_layers.includes(1)).index")
    source_selector = f'#hand-cards [data-hand-index="{hand_index}"]'
    tab.js("document.querySelector(" + repr(source_selector) + ").scrollIntoView({block:'nearest',inline:'nearest'})")
    touch(source_selector)
    tab.wait("getComputedStyle(document.querySelector('#card-detail')).display!=='none'")
    touch('#card-detail .close')
    tab.wait("getComputedStyle(document.querySelector('#card-detail')).display==='none'")
    touch('[data-drop-player="0"][data-drop-layer="1"][data-drop-meridian="0"]')
    touch("button[onclick=\"doAction('play')\"]")
    tab.wait("!!state.board.p0[0][0]")
    assert tab.js('state.hand.length') == before - 1


def test_phone_card_detail_close_is_large_enough_to_tap(game_browser):
    tab = game_browser
    tab.cmd('Page.bringToFront')
    tab.cmd('Emulation.setDeviceMetricsOverride', width=390, height=844, deviceScaleFactor=1, mobile=True)
    tab.cmd('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=1)
    tab.js("document.querySelector('#hand-cards .mtg-card').click()")
    tab.wait("getComputedStyle(document.querySelector('#card-detail')).display!=='none'")
    size = tab.js("(()=>{let e=document.querySelector('#card-detail .close'),r=e.getBoundingClientRect();return {w:r.width,h:r.height}})()")
    assert size['w'] >= 44 and size['h'] >= 44


@pytest.mark.parametrize('width,height', [(320, 568), (844, 390)])
def test_phone_can_drag_a_card_onto_own_board(game_browser, width, height):
    tab = game_browser
    tab.cmd('Page.bringToFront')
    tab.cmd('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=True)
    tab.cmd('Emulation.setTouchEmulationEnabled', enabled=True, maxTouchPoints=1)
    coords = tab.js('''(()=>{
      const c=state.hand.find(x=>!x.is_spy && x.allowed_layers.includes(1));
      if(!c) return null;
      const source=document.querySelector('#hand-cards [data-hand-index="'+c.index+'"]');
      source.scrollIntoView({block:'nearest',inline:'nearest'});
      const target=document.querySelector('[data-drop-player="0"][data-drop-layer="1"][data-drop-meridian="0"]');
      const a=source.getBoundingClientRect(), b=target.getBoundingClientRect();
      return {sx:a.left+a.width/2, sy:a.top+a.height/2, tx:b.left+b.width/2, ty:b.top+b.height/2};
    })()''')
    assert coords is not None
    assert 0 <= coords['sx'] <= width and 0 <= coords['sy'] <= height
    assert 0 <= coords['tx'] <= width and 0 <= coords['ty'] <= height
    tab.js("window._phoneDragTrace=[];['pointerdown','pointermove','pointerup','pointercancel'].forEach(n=>document.addEventListener(n,e=>{if(e.pointerType==='touch'){let hit=document.elementFromPoint(e.clientX,e.clientY)?.closest('.cell'),board=document.querySelector('#board-container');window._phoneDragTrace.push({type:n,x:e.clientX,y:e.clientY,target:e.target?.className,hit:hit?.className,meridian:hit?.dataset.dropMeridian,scroll:board.scrollLeft,boardLeft:board.getBoundingClientRect().left})}},true))")
    start = {'x': coords['sx'], 'y': coords['sy'], 'id': 1}
    tab.cmd('Input.dispatchTouchEvent', type='touchStart', touchPoints=[start])
    tab.cmd('Input.dispatchTouchEvent', type='touchMove', touchPoints=[{'x': coords['sx'], 'y': coords['sy']-20, 'id': 1}])
    tab.wait("!!cardDrag && cardDrag.dragging")
    destination = tab.js('''(()=>{const r=document.querySelector('[data-drop-player="0"][data-drop-layer="1"][data-drop-meridian="0"]').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2}})()''')
    tab.cmd('Input.dispatchTouchEvent', type='touchMove', touchPoints=[{'x': destination['x'], 'y': destination['y'], 'id': 1}])
    tab.cmd('Input.dispatchTouchEvent', type='touchEnd', touchPoints=[])
    try:
        tab.wait("!!state.board.p0[0][0]", timeout=5)
    except AssertionError:
        raise AssertionError({'coords': coords, 'trace': tab.js('window._phoneDragTrace'), 'hint': tab.js('document.querySelector(".drag-hint").textContent'), 'log': tab.js('state.log')})
