from webui.multiplayer.app import app


def test_lobby_has_preview_and_explicit_solo_start():
    html = app.test_client().get('/').get_data(as_text=True)
    assert 'deck-preview-solo' in html
    assert 'deck-preview-host' in html
    assert 'deck-preview-joiner' in html
    assert 'id="btn-solo"' in html
    assert 'onclick="createSoloRoom()"' in html
    assert 'function previewDeck(' in html
    assert '/api/card-svg/' in html
    assert "document.createElement('button')" in html
    assert "link.href = '/api/card-svg/'" in html
    assert "position:absolute;top:8px;right:8px;z-index:90" in html


def test_mystical_lobby_retains_play_and_resource_actions():
    html = app.test_client().get('/').get_data(as_text=True)
    assert 'class="lobby-masthead"' in html
    assert '/card-art/sellador/_m1@2x.webp' in html
    assert 'class="mode-description"' in html
    assert "document.body.classList.add('configuring')" in html
    assert "document.body.classList.remove('configuring')" in html
    for action in ('showSolo()', 'showCreate()', 'showJoin()', 'showDecks()', 'showCartas()', 'showHelp()'):
        assert action in html


def test_game_menu_has_animated_atmospheric_scene_and_reduced_motion():
    html = app.test_client().get('/').get_data(as_text=True)
    assert 'class="menu-scene"' in html
    assert '/card-art/sellador/_m2@2x.webp' in html
    assert 'class="scene-motes"' in html
    assert 'class="scene-sigil"' in html
    assert 'grid-template-columns:repeat(3,max-content)' in html
    assert 'prefers-reduced-motion:reduce' in html


def test_title_screen_supplies_local_fantasy_fonts_and_horizontal_modes():
    client = app.test_client()
    html = client.get('/').get_data(as_text=True)
    assert '/static/fonts/UncialAntiqua-Regular.ttf' in html
    assert '/static/fonts/CinzelDecorative-Regular.ttf' in html
    assert 'game-menu-horizontal' in html
    assert '#phase-mode{align-self:center;' in html
    assert '@media(hover:hover)' in html
    assert 'body.configuring .lobby-masthead h1 br{display:block}' in html
    for path in ('/static/fonts/UncialAntiqua-Regular.ttf', '/static/fonts/CinzelDecorative-Regular.ttf'):
        assert client.get(path).status_code == 200


def test_deck_selection_uses_shared_game_menu_layout():
    html = app.test_client().get('/').get_data(as_text=True)
    for phase in ('solo', 'create', 'join'):
        assert f'id="phase-{phase}" class="panel deck-chooser hidden"' in html
    assert "div.classList.add('deck-list')" in html
    assert "label.className = 'deck-list-label'" in html
    assert "name.className = 'deck-name'" in html
    assert "faction.className = 'deck-factions'" in html
    assert '.panel.deck-chooser:not(#phase-mode):not(.hidden)' in html


def test_card_catalog_uses_illustrated_card_faces():
    html = app.test_client().get('/').get_data(as_text=True)
    catalog = html.split('async function showCartas()', 1)[1].split('// ═══ Fullscreen', 1)[0]
    assert '/api/card-svg/' in catalog
    assert "loading = 'lazy'" in catalog
    assert "factionArt[c.color]" not in catalog
