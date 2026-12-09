#!/usr/bin/env python3
"""Genera el banco de 39 ilustraciones pintadas de NFW vía Nous Portal.

Modelo: google/gemini-nano-banana-2.1 (imagen, ~$0.036 por imagen).
Salida: static/card-art/<faccion>/_m{1,2,3}.webp  (512) y _m{1,2,3}@2x.webp (1024)

Uso:
    NOUS_API_KEY=... python design-mockups/gen_art.py            # todo lo que falte
    NOUS_API_KEY=... python design-mockups/gen_art.py sellador   # solo una facción
    NOUS_API_KEY=... python design-mockups/gen_art.py --cost     # estimar gasto

Reanudable: si el archivo destino ya existe, se salta (no vuelve a cobrar).
"""
from __future__ import annotations

import base64
import io
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

API = "https://inference-api.nousresearch.com/v1/chat/completions"
MODEL = "google/gemini-nano-banana-2.1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART_DIR = os.path.join(ROOT, "webui", "static", "card-art")
RAW_DIR = os.path.join(os.path.expanduser("~"), ".hermes", "cache", "scratch", "art-raw")

STYLE = (
    "painted digital illustration, oil-on-canvas brush texture, visible brushwork, "
    "fine craquelure, painterly edge control, dramatic chiaroscuro, single warm rim light, "
    "deep shadows, atmospheric haze and volumetric dust motes, "
    "neutral true-to-life colour palette, natural materials and lighting, no colour cast, "
    "no stylised faction tint, "
    "heroic low angle, subject fills the frame, focal point at the upper third, dark vignette edges"
)
NEG = (
    "no text, no letters, no numbers, no watermark, no signature, no card frame, no border, "
    "no ui, no collage, no photobash seams, no lens flare, no logo"
)

# faccion -> (slug, acento, materiales, [motivo A, motivo B, motivo C])
BANK: dict[str, tuple[str, str, str, list[str]]] = {
    "SELLADOR": ("sellador", "violet #8e5cff", "sealed stone, wax, stained glass, worn gold", [
        "a giant wax seal stamped into an open grimoire, hands clasped in an oath above it",
        "a ruined cathedral with seals of violet light floating in the air",
        "a hooded monk before a chained codex on a stone lectern",
    ]),
    "GUERRERO": ("guerrero", "amber #ff8a3d", "leather, forged iron, dried blood, dust", [
        "a warrior in profile, axe over the shoulder, dust storm behind",
        "rows of spears against an ash-grey sky",
        "a dented helm resting on a split shield",
    ]),
    "POLITICO": ("politico", "azure #4fc3f7", "marble, silk, sealing wax, bronze", [
        "an orator on a stone balcony, blurred crowd below",
        "a council table with maps and candles",
        "a hand signing a decree, heavy signet ring catching the light",
    ]),
    "SABOTEADOR": ("saboteador", "acid green #a3e635", "black leather, poison, knives, smoke", [
        "a crouching figure on a rooftop in the rain",
        "severed chains falling into empty darkness",
        "poison vials and a dagger laid on velvet",
    ]),
    "ALQUIMISTA": ("alquimista", "yellow #ffeb3b", "glass, mercury, chemical smoke, brass", [
        "a giant flask of luminous liquid, stained hands around it",
        "a crowded laboratory of alembics and copper tubes",
        "a burning crucible spilling molten metal",
    ]),
    "MILITAR": ("militar", "rust red #ef5350", "steel, gunpowder, torn banners", [
        "a shield formation locking together as one",
        "a cannon and its carriages sunk in mud",
        "an officer pointing at the horizon, banner snapping in the wind",
    ]),
    "FESTIVO": ("festivo", "magenta #e91e63", "lanterns, cut paper, wine, masks", [
        "a crowd at a night festival, lanterns lit",
        "a ceremonial mask on an altar of flowers",
        "a toast with wine cups by candlelight",
    ]),
    "MONSTRUO": ("monstruo", "dark green #6b8f3a", "scales, fangs, mud, fog", [
        "a creature emerging from fog, only silhouette and eyes",
        "a colossus asleep beneath a forest",
        "an open jaw in extreme close-up",
    ]),
    "SABIO": ("sabio", "steel blue #93c5fd", "parchment, ink, astrolabe, library dust", [
        "an old man reading by candlelight",
        "an infinite library in perspective",
        "constellations drawn on an ancient map",
    ]),
    "NATURALEZA": ("naturaleza", "jade green #8bc34a", "roots, moss, bark, water", [
        "a colossal tree whose roots embrace ruined arches",
        "a stag among ferns and fog",
        "a vine growing over a fallen shield",
    ]),
    "LOGISTRON": ("logistron", "cyan #00e5ff", "gears, copper cable, steam, iron", [
        "a siege engine with visible gears",
        "a workshop of chains and pulleys",
        "an automaton hauling an enormous burden",
    ]),
    "ESPIA": ("espia", "blue-grey #94a3b8", "shadows, cloak, invisible ink, lens", [
        "a silhouette in a corridor of oblique light",
        "a sealed letter half opened",
        "an eye behind a gap in a door",
    ]),
    "INCOLORO": ("incoloro", "warm grey #a8a29e", "stone, raw cloth, wood, ash", [
        "a merchant with a cart on a dirt road",
        "an anonymous monument overgrown with grass",
        "piles of supplies and coins",
    ]),
}

COST_PER_IMAGE = 0.036


def build_prompt(faction: str, motif: str) -> str:
    slug, accent, materials, _ = BANK[faction]
    return (
        f"A single wide horizontal 3:2 card illustration. SUBJECT: {motif}. "
        f"Palette: neutral, natural, true-to-life colours, no coloured accent; "
        f"materials: {materials}. "
        f"STYLE: {STYLE}. NEGATIVE: {NEG}. "
        f"Frame the whole picture as a painting only."
    )


def call_api(prompt: str, api_key: str, attempts: int = 3) -> bytes:
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "modalities": ["image", "text"],
        "image_config": {"aspect_ratio": "3:2"},
    }
    data = json.dumps(body).encode()
    last_err = None
    for i in range(attempts):
        req = urllib.request.Request(
            API, data=data,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                payload = json.load(r)
            imgs = payload["choices"][0]["message"].get("images") or []
            if not imgs:
                raise RuntimeError("respuesta sin imágenes")
            url = imgs[0]["image_url"]["url"]
            cost = payload.get("usage", {}).get("cost")
            if cost:
                print(f"    coste ${cost:.4f}", flush=True)
            return base64.b64decode(url.split(",", 1)[1])
        except (urllib.error.HTTPError, urllib.error.URLError, RuntimeError, KeyError) as e:
            detail = ""
            if isinstance(e, urllib.error.HTTPError):
                detail = e.read()[:200].decode("utf-8", "replace")
            last_err = f"{type(e).__name__}: {e} {detail}"
            wait = 4 * (i + 1)
            print(f"    reintento {i+1}/{attempts} en {wait}s — {last_err}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"fallo tras {attempts} intentos: {last_err}")


def save_webp(jpg: bytes, faction_slug: str, idx: int) -> tuple[str, str]:
    return _write_webp(jpg, faction_slug, f"_m{idx}", f"{faction_slug}_m{idx}")


def _write_webp(jpg: bytes, faction_slug: str, basename: str, raw_stem: str) -> tuple[str, str]:
    from PIL import Image

    out_dir = os.path.join(ART_DIR, faction_slug)
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)
    raw_path = os.path.join(RAW_DIR, f"{raw_stem}.jpg")
    with open(raw_path, "wb") as fh:
        fh.write(jpg)

    im = Image.open(io.BytesIO(jpg)).convert("RGB")
    # Normaliza a 3:2 exacto recortando al centro
    tw, th = 3, 2
    w, h = im.size
    if w / h > tw / th:
        nw = int(h * tw / th)
        im = im.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
    else:
        nh = int(w * th / tw)
        im = im.crop((0, (h - nh) // 2, w, (h + nh) // 2))

    p1 = os.path.join(out_dir, f"{basename}.webp")
    p2 = os.path.join(out_dir, f"{basename}@2x.webp")
    im.resize((1024, 683), Image.LANCZOS).save(p2, "WEBP", quality=88, method=4)
    im.resize((512, 341), Image.LANCZOS).save(p1, "WEBP", quality=82, method=4)
    return p1, p2


def pending(factions: list[str]) -> list[tuple[str, int]]:
    out = []
    for fac in factions:
        slug = BANK[fac][0]
        for i in range(1, 4):
            if not os.path.exists(os.path.join(ART_DIR, slug, f"_m{i}.webp")):
                out.append((fac, i))
    return out


# ─── Modo por carta: una pintura distinta para cada una de las 367 ─────────

ROLE = {
    "ESPIA": "a lone operative half-hidden in shadow",
    "LOGISTRON": "a machine-or-logistics subject, industrial and worked",
}


def norm_faction(name: str) -> str:
    f = str(name).upper()
    for a, b in (("Í", "I"), ("Ó", "O"), ("É", "E"), ("Á", "A"), ("Ú", "U"), ("Ñ", "N")):
        f = f.replace(a, b)
    return f if f in BANK else "INCOLORO"


def per_card_prompt(card) -> str:
    fac = norm_faction(card.color.name if hasattr(card.color, "name") else card.color)
    _, accent, materials, _ = BANK[fac]
    role = ""
    if getattr(card, "is_spy", False):
        role = f"The subject is {ROLE['ESPIA']}. "
    elif getattr(card, "is_logistron", False):
        role = f"The subject is {ROLE['LOGISTRON']}. "
    abilities = getattr(card, "abilities", None) or []
    hint = ""
    if abilities:
        hint = f"Mood hint from its power: {abilities[0].description[:120]}. "
    return (
        f"A single wide horizontal 3:2 trading-card illustration that interprets the title "
        f"\"{card.name}\" literally and heroically as a fantasy subject — one clear focal figure, "
        f"creature, object or scene that a viewer would name exactly that. "
        f"{role}{hint}"
        f"Palette: neutral, natural, true-to-life colours, no coloured accent or stylised grade; "
        f"materials of this faction: {materials}. "
        f"STYLE: {STYLE}. NEGATIVE: {NEG}. "
        f"Do not put the title or any lettering in the picture."
    )


def per_card_todo(only: list[str] | None) -> list:
    sys.path.insert(0, ROOT)
    from prototype.card import ALL_CARDS
    from prototype.visuals import slugify

    out = []
    for c in ALL_CARDS:
        fname = c.color.name if hasattr(c.color, "name") else str(c.color)
        if only and norm_faction(fname).lower() not in only:
            continue
        f_slug = slugify(fname)
        c_slug = slugify(c.name)
        if not os.path.exists(os.path.join(ART_DIR, f_slug, f"{c_slug}.webp")):
            out.append((c, f_slug, c_slug))
    return out


def run_per_card(argv: list[str]) -> int:
    import concurrent.futures as cf

    only = [a.lower() for a in argv if not a.startswith("--")]
    todo = per_card_todo(only or None)
    for a in argv:
        if a.startswith("--limit="):
            todo = todo[:int(a.split("=", 1)[1])]
    workers = 4
    for a in argv:
        if a.startswith("--workers="):
            workers = max(1, int(a.split("=", 1)[1]))
    max_cost = 0.0
    for a in argv:
        if a.startswith("--max-cost="):
            max_cost = float(a.split("=", 1)[1])

    if "--cost" in argv:
        print(f"{len(todo)} cartas sin pintura propia × ${COST_PER_IMAGE} ≈ ${len(todo)*COST_PER_IMAGE:.2f}")
        print(f"con {workers} hilos: ~{len(todo)*40/workers/60:.0f} min")
        return 0
    if not todo:
        print("cada carta ya tiene su propia pintura.")
        return 0

    api_key = os.environ.get("NOUS_API_KEY")
    if not api_key:
        print("Falta NOUS_API_KEY en el entorno.")
        return 1

    print(f"{len(todo)} imágenes por generar, {workers} hilos, techo ${max_cost or '∞'}")
    spent = [0.0]
    done = [0]
    failed = []

    def job(item) -> None:
        c, f_slug, c_slug = item
        if max_cost and spent[0] >= max_cost:
            return
        try:
            jpg = call_api(per_card_prompt(c), api_key)
            _write_webp(jpg, f_slug, c_slug, f"{f_slug}__{c_slug}")
            spent[0] += COST_PER_IMAGE
            done[0] += 1
            print(f"[{done[0]}/{len(todo)}] {c.name} → {f_slug}/{c_slug}.webp "
                  f"(acum ${spent[0]:.2f})", flush=True)
        except Exception as e:  # noqa: BLE001 — se reporta al final
            failed.append((c.name, str(e)[:120]))
            print(f"[fallo] {c.name}: {str(e)[:120]}", flush=True)

    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(job, todo))

    print(f"listo: {done[0]} generadas, {len(failed)} fallidas, gasto ≈${spent[0]:.2f}")
    for n, e in failed[:10]:
        print(f"  · {n}: {e}")
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if "--per-card" in argv:
        return run_per_card([a for a in argv if a != "--per-card"])

    args = [a for a in argv if not a.startswith("--")]
    factions = [f for f in BANK if not args or f in [a.upper() for a in args]]
    if not factions:
        print("faccción desconocida. opciones:", ", ".join(BANK))
        return 2

    todo = pending(factions)
    if "--cost" in sys.argv:
        print(f"{len(todo)} imágenes pendientes × ${COST_PER_IMAGE} ≈ ${len(todo)*COST_PER_IMAGE:.2f}")
        return 0

    if not todo:
        print("nada pendiente: el banco está completo.")
        return 0

    api_key = os.environ.get("NOUS_API_KEY")
    if not api_key:
        print("Falta NOUS_API_KEY en el entorno.")
        return 1

    print(f"{len(todo)} imágenes por generar con {MODEL}")
    spent = 0.0
    for n, (fac, idx) in enumerate(todo, 1):
        slug, _, _, motifs = BANK[fac]
        motif = motifs[idx - 1]
        print(f"[{n}/{len(todo)}] {fac} m{idx}: {motif}", flush=True)
        jpg = call_api(build_prompt(fac, motif), api_key)
        p1, _ = save_webp(jpg, slug, idx)
        spent += COST_PER_IMAGE
        print(f"    → {p1}", flush=True)
        time.sleep(random.uniform(1.0, 2.0))  # cortesía de rate limit

    print(f"listo. gasto estimado ${spent:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
