# Task Log — Network Fantasy War TCG

## CURRENT STATUS (2026-12-09)

**Local: playable. Deployed: DOWN. UI redesign: card faces and first multiplayer tabletop pass implemented locally; more work remains.**

### Tabletop redesign (2026-12-09, latest)
- `webui/multiplayer/templates/mp-game.html`: restrained tabletop colours, L1/L2/L3 rails and territory plates, gold link styling, 44 px mobile controls and board slots, horizontally scrollable board/hand and mobile scroll hint. The board and SVG links share a scrollable stage.
- Board selection no longer references an out-of-scope `cell`; flipping now redraws links; the base-layer highlight follows the current player's actual L1. Fullscreen control moved into the toolbar to avoid covering mobile buttons.
- Verified in a real local Chromium session versus the bot: start game, play two cards, select a played card, link them, flip board; link coordinates update. At 390 px, page width stayed 390 px, board scrolls to 800 px, controls are 44 px, and scrolled link endpoint alignment measured 0 px difference. Desktop and mobile screenshots inspected.
- Full test suite: 33 passed, 1 skipped. The redesign and `tests/test_tabletop_ui.py` are in the local commit; push to `origin/main` awaits confirmation. The single-player `/card-art/` route was corrected and tested alongside multiplayer. Test server is on `http://localhost:5002/` for this session; existing :5001 server was not stopped and may serve the older template.
- Remaining UI work: improve board-card representation and readability on phones, extend treatment to lobby and standalone single-player if desired, and implement interaction feedback/motion. Current phone board intentionally scrolls horizontally, not fit-to-width; full playthrough and real two-person multiplayer not yet tested.
- Independent audit follow-up (not yet measured): inspect the legacy implicit `event.target` in `selectBoardCell`, provide a linking-in-progress cue, test attack targeting in both paths, and profile whether `renderHand()` replacing all card images causes repeat transfers. Board mini-cards still use emoji, not compact painted SVGs. Preserve the existing `data-cid` contract when changing board markup.


- Rediseño visual (2026-12-09): card faces now come from code + painted art.
  - `prototype/visuals.py` (24 KB): `card_to_svg()`, neutral luma grade + vignette (no faction colour filter), physical `webp/png/jpg/jpeg` lookup, `embed_art=True` data URI.
  - Art complete: 812 WebP files in `webui/static/card-art/<faccion>/` (367 cards × 1x+2x + 39 archetype fallbacks), 0 cards missing art, 56 MB total.
  - `design-mockups/`: `gen_art.py`, `gen_card_svg.py`, `art-prompts.md`, `card-svg-sellador.html` (4.7 MB).
  - Routes live in both apps: `GET /api/card-svg/<name>` (slug or name, accents OK) and `GET /card-art/<path>`; multiplayer also `GET /galeria` (367 faces by faction).
  - UI: `webui/templates/game.html` and `multiplayer/templates/mp-game.html` render `<img src="/api/card-svg/...">` inside `.mtg-card` with `pointer-events:none`.

### Verified this session (real output, 2026-12-09 18:10 -03)
- Local multiplayer app running on :5001 (pid 291394, started 18:03) — `/`, `/galeria`, `/api/decks`, `/tutorial`, `/tutorial-ataque`, `/rules` all 200; `/api/card-svg/<name>` 200 by name and by slug.
- `pytest -q` → 26 passed, 1 skipped.
- Railway `https://network-fantasy-war-production.up.railway.app/` → HTTP 404, `x-railway-fallback: true`, `server: railway-hikari`, body `{"status":"error","code":404,"message":"Application not found"}`. The hostname is not currently routed to an application. Verify or restore the service and domain in Eduardo's Railway account before deployment; a push alone will not establish that routing.

### Open items
1. Check Railway service and hostname in Eduardo's account and restore routing as needed. Any remote push requires Eduardo's confirmation and exact destination; then verify the deployed feature.
2. The visual redesign, 812 WebPs, mockups, tests and this log are in the local commit; push has not yet been authorized for the named destination.
3. Many unrelated files show modified with identical insert/delete counts. `git diff --ignore-space-at-eol --stat` showed only the four intended pre-existing UI code changes; inspect file-by-file before cleaning line endings. Do not use `git checkout -- .` because it would discard real uncommitted work.
4. Before the local commit, remote `main` was verified at `46eee61` via `git ls-remote`; recheck the remote before pushing.

## History

- 2026-08-13: all 8 decks rebalanced to exactly 50 cards, no silent drops (`38b4d60`).
- 2026-08-02: ability registry unified — 258/375 abilities implemented (69%), 10/17 hooks.
- 2026-08-01: state serializers unified in `prototype/serialize.py`; architecture review shipped candidates 4+2.
- 2026-07-28: modifier dispatch system (Phase E).
