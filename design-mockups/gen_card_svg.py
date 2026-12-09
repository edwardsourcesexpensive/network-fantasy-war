#!/usr/bin/env python3
"""Procedural SVG card mockup for NFW.

Builds a single card face from code — no raster assets, no external fonts.
Everything (frame bevel, filigree, seal sigil, hex stat plates) is generated
from the card's own fields, so the same generator renders all 370 cards.

Output: card-svg-sellador.html (open in a browser).
"""
import math

# ── card data (from prototype/card.py: Baluarte Inamovible) ────────────────
CARD = dict(
    name="Baluarte Inamovible",
    faction="Sellador",
    grado=1,
    hp=5, d=0, v=2,
    layers=[1],
    abilities=[
        ("GENERAL", "Guardaespaldas del grimorio: redirige hasta 3 de daño del grimorio a sí mismo"),
        ("GENERAL", "Al final del turno: recupera 1 HP"),
    ],
)

# ── faction palette (one entry per Color) ─────────────────────────────────
FACTIONS = {
    "Sellador":    dict(hue="#8e5cff", deep="#3b1d6b", hot="#c9a6ff", ink="#150c22"),
    "Guerrero":    dict(hue="#ff8a3d", deep="#5c2a0d", hot="#ffc48a", ink="#22120a"),
    "Politico":    dict(hue="#4fc3f7", deep="#123a52", hot="#a8e2ff", ink="#0a1720"),
}

W, H = 160, 240


def fmt(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


# ── geometry helpers ──────────────────────────────────────────────────────
def bevel_path(cut, inset=0):
    """Octagonal card frame with cut corners."""
    x0, y0 = 1 + inset, 1 + inset
    x1, y1 = W - 1 - inset, H - 1 - inset
    c = cut
    return (f"M{fmt(x0+c)} {fmt(y0)} H{fmt(x1-c)} L{fmt(x1)} {fmt(y0+c)} "
            f"V{fmt(y1-c)} L{fmt(x1-c)} {fmt(y1)} H{fmt(x0+c)} "
            f"L{fmt(x0)} {fmt(y1-c)} V{fmt(y0+c)} Z")


def scallop(cx, cy, r, teeth=26, depth=2.6):
    """Wax-seal edge: alternating radius polygon."""
    pts = []
    n = teeth * 2
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = r + (depth if i % 2 == 0 else 0)
        pts.append(f"{fmt(cx+rr*math.cos(a))},{fmt(cy+rr*math.sin(a))}")
    return "M" + " L".join(pts) + " Z"


def rosette(cx, cy, r_in, r_out, spikes=8, taper=0.28):
    """Heraldic four/eight-point rosette built from tapered spokes."""
    d = []
    for i in range(spikes):
        a = 2 * math.pi * i / spikes - math.pi / 2
        w = 2 * math.pi / spikes * taper
        sx, sy = cx + r_in * math.cos(a - w), cy + r_in * math.sin(a - w)
        mx, my = cx + r_out * math.cos(a), cy + r_out * math.sin(a)
        ex, ey = cx + r_in * math.cos(a + w), cy + r_in * math.sin(a + w)
        d.append(f"M{fmt(sx)} {fmt(sy)} L{fmt(mx)} {fmt(my)} L{fmt(ex)} {fmt(ey)} Z")
    return " ".join(d)


def hexagon(cx, cy, r):
    pts = []
    for i in range(6):
        a = math.pi / 6 + math.pi / 3 * i
        pts.append(f"{fmt(cx+r*math.cos(a))},{fmt(cy+r*math.sin(a))}")
    return "M" + " L".join(pts) + " Z"


def rays(cx, cy, r0, r1, n=40):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        out.append(
            f"M{fmt(cx+r0*math.cos(a))} {fmt(cy+r0*math.sin(a))} "
            f"L{fmt(cx+r1*math.cos(a))} {fmt(cy+r1*math.sin(a))}"
        )
    return " ".join(out)


def corner_bracket(x, y, sx, sy, ln=11):
    """L-shaped double bracket for the art-window corners."""
    return (f"M{fmt(x)} {fmt(y+sy*ln)} L{fmt(x)} {fmt(y)} L{fmt(x+sx*ln)} {fmt(y)}"
            f" M{fmt(x+sx*2.6)} {fmt(y+sy*(ln-3))} L{fmt(x+sx*2.6)} {fmt(y+sy*2.6)}"
            f" L{fmt(x+sx*(ln-3))} {fmt(y+sy*2.6)}")


def centerpiece(cx, cy, w=13):
    """Bottom ornament: diamond flanked by hairlines."""
    return (f"M{fmt(cx-w-9)} {fmt(cy)} H{fmt(cx-w)} "
            f"M{fmt(cx+w)} {fmt(cy)} H{fmt(cx+w+9)} "
            f"M{fmt(cx)} {fmt(cy-w*0.78)} L{fmt(cx+w*0.78)} {fmt(cy)} "
            f"L{fmt(cx)} {fmt(cy+w*0.78)} L{fmt(cx-w*0.78)} {fmt(cy)} Z")


def wrap(text, width):
    """Cheap word wrap in characters."""
    words, lines, cur = text.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if len(trial) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def card_svg(card, uid="a", compact=False):
    f = FACTIONS[card["faction"]]
    hue, deep, hot, ink = f["hue"], f["deep"], f["hot"], f["ink"]
    bands = card["grado"]          # grado drives ornament density

    if compact:
        art_x, art_y, art_w, art_h = 13, 22, 134, 128
        art_h = 128
    else:
        art_x, art_y, art_w, art_h = 13, 22, 134, 96
    acx, acy = art_x + art_w / 2, art_y + art_h / 2
    sigil_r = 33 if not compact else 40

    p = []
    A = p.append

    # ── card face ────────────────────────────────────────────────────────
    A(f'<g filter="url(#drop-{uid})">')
    A(f'<path d="{bevel_path(13)}" fill="url(#steel-{uid})"/>')
    A("</g>")
    A(f'<path d="{bevel_path(13)}" fill="none" stroke="rgba(255,255,255,.28)" stroke-width=".6"/>')
    A(f'<path d="{bevel_path(13, 2.2)}" fill="none" stroke="rgba(0,0,0,.55)" stroke-width=".8"/>')

    # inner recessed plate
    A(f'<path d="{bevel_path(9, 5)}" fill="url(#plate-{uid})"/>')
    A(f'<path d="{bevel_path(9, 5)}" fill="none" stroke="rgba(0,0,0,.7)" stroke-width=".9"/>')
    A(f'<path d="{bevel_path(9, 6.4)}" fill="none" stroke="rgba(255,255,255,.10)" stroke-width=".5"/>')

    # engraved hairline + hairline second ring (grado ornament)
    for i in range(bands):
        A(f'<path d="{bevel_path(11, 7.6 + i*2.4)}" fill="none" '
          f'stroke="rgba(255,255,255,{0.14 - i*0.05:.2f})" stroke-width=".45"/>')

    # ── art window ───────────────────────────────────────────────────────
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" fill="url(#art-{uid})"/>')
    A(f'<g opacity=".20" stroke="{hot}" stroke-width=".35">'
      f'<path d="{rays(acx, acy, 8, 78, 44)}"/></g>')
    # sigil: seal ring + rosette + core gem (radius scales with the window)
    k = sigil_r / 33.0
    A(f'<path d="{scallop(acx, acy, sigil_r)}" fill="url(#seal-{uid})" opacity=".92"/>')
    A(f'<path d="{scallop(acx, acy, sigil_r)}" fill="none" stroke="rgba(0,0,0,.45)" stroke-width=".5"/>')
    A(f'<circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(26*k)}" fill="none" '
      f'stroke="rgba(255,255,255,.32)" stroke-width=".7"/>')
    A(f'<circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(22.5*k)}" fill="none" '
      f'stroke="rgba(255,255,255,.14)" stroke-width=".4"/>')
    A(f'<path d="{rosette(acx, acy, 7*k, 24.5*k, 8)}" fill="{hot}" opacity=".55"/>')
    A(f'<path d="{rosette(acx, acy, 4*k, 15*k, 4, .34)}" fill="#fff" opacity=".28"/>')
    A(f'<circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(6.2*k)}" fill="url(#gem-{uid})"/>')
    A(f'<circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(6.2*k)}" fill="none" stroke="rgba(255,255,255,.5)" stroke-width=".5"/>')
    # vignette + grain over the art
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" fill="url(#vig-{uid})"/>')
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" '
      f'fill="#000" filter="url(#grain-{uid})" opacity=".16"/>')
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" fill="none" '
      f'stroke="rgba(0,0,0,.75)" stroke-width="1.1"/>')
    A(f'<rect x="{art_x+1.2}" y="{art_y+1.2}" width="{art_w-2.4}" height="{art_h-2.4}" rx="2.2" '
      f'fill="none" stroke="rgba(255,255,255,.18)" stroke-width=".5"/>')
    # corner brackets inside the art window
    for bx, sx in ((art_x + 4.5, 1), (art_x + art_w - 4.5, -1)):
        for by, sy in ((art_y + 4.5, 1), (art_y + art_h - 4.5, -1)):
            A(f'<path d="{corner_bracket(bx, by, sx, sy, 9)}" fill="none" '
              f'stroke="rgba(255,255,255,.34)" stroke-width=".7"/>')

    # ── nameplate ────────────────────────────────────────────────────────
    np_y = 152 if compact else 122
    name_fs = 11.4 if compact else 10.2
    A(f'<rect x="13" y="{np_y}" width="134" height="18" rx="2" fill="url(#name-{uid})"/>')
    A(f'<rect x="13" y="{np_y}" width="134" height="18" rx="2" fill="none" stroke="rgba(0,0,0,.6)" stroke-width=".7"/>')
    A(f'<rect x="14" y="{np_y+1}" width="132" height="1" fill="rgba(255,255,255,.18)"/>')
    A(f'<text x="80" y="{fmt(np_y+13.2)}" text-anchor="middle" font-family="Georgia,\'Times New Roman\',serif" '
      f'font-size="{name_fs}" letter-spacing=".35" fill="#f3ecff">{card["name"]}</text>')

    if compact:
        # simplified face: no rules text, ornament in its place
        A(f'<path d="{centerpiece(80, np_y + 30)}" fill="none" '
          f'stroke="rgba(255,255,255,.30)" stroke-width=".8"/>')
    else:
        # type / layer line
        A(f'<text x="80" y="148.6" text-anchor="middle" font-family="Georgia,serif" font-size="6" '
          f'font-style="italic" letter-spacing=".5" fill="rgba(240,230,255,.72)">'
          f'{card["faction"]} · Grado {card["grado"]} · L{"/L".join(map(str, card["layers"]))}</text>')

        # ── rules panel ──────────────────────────────────────────────────
        A('<rect x="15" y="153" width="130" height="48" rx="2" fill="rgba(0,0,0,.34)"/>')
        A('<rect x="15" y="153" width="130" height="48" rx="2" fill="none" '
          'stroke="rgba(255,255,255,.10)" stroke-width=".5"/>')
        y = 162.5
        for atype, desc in card["abilities"]:
            dot = {"GENERAL": "#5ce08a", "ACTIVE": "#4fc3f7", "FORMACION": "#ffd166"}.get(atype, "#bbb")
            A(f'<circle cx="20.5" cy="{fmt(y-2.1)}" r="1.7" fill="{dot}" opacity=".95"/>')
            for ln in wrap(desc, 42):
                A(f'<text x="25.5" y="{fmt(y)}" font-family="Georgia,serif" font-size="6.05" '
                  f'fill="rgba(235,228,255,.90)">{ln}</text>')
                y += 8.2
            y += 3.2

    # ── stat plates ──────────────────────────────────────────────────────
    def plate(cx, cy, val, label, color, r=10.6):
        s = []
        s.append(f'<path d="{hexagon(cx, cy, r)}" fill="url(#plate-{uid})" '
                 f'stroke="{color}" stroke-width=".9"/>')
        s.append(f'<path d="{hexagon(cx, cy, r-1.6)}" fill="none" stroke="rgba(255,255,255,.16)" stroke-width=".4"/>')
        s.append(f'<text x="{fmt(cx)}" y="{fmt(cy+2.6)}" text-anchor="middle" '
                 f'font-family="Georgia,serif" font-size="10" font-weight="bold" fill="{color}">{val}</text>')
        if not compact:
            s.append(f'<text x="{fmt(cx)}" y="{fmt(cy+r+4.6)}" text-anchor="middle" '
                     f'font-family="Georgia,serif" font-size="4.4" letter-spacing=".6" '
                     f'fill="rgba(240,232,255,.45)">{label}</text>')
        return "".join(s)

    stats_cy = 195 if compact else 208
    A(plate(40, stats_cy, card["d"], "DAÑO", hot))
    A(plate(80, stats_cy, card["v"], "VÍNC", "#8ed0ff"))
    A(plate(120, stats_cy, card["hp"], "VIDA", "#ff9aa2"))

    return "".join(p)


def defs(uid):
    f = FACTIONS[CARD["faction"]]
    hue, deep, hot, ink = f["hue"], f["deep"], f["hot"], f["ink"]
    return f"""
  <defs>
    <linearGradient id="steel-{uid}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{deep}"/>
      <stop offset=".03" stop-color="rgba(255,255,255,.14)"/>
      <stop offset=".08" stop-color="{hue}" stop-opacity=".75"/>
      <stop offset=".30" stop-color="{deep}"/>
      <stop offset=".55" stop-color="{deep}"/>
      <stop offset=".92" stop-color="{hue}" stop-opacity=".45"/>
      <stop offset="1" stop-color="{deep}"/>
    </linearGradient>
    <linearGradient id="plate-{uid}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#221a30"/>
      <stop offset=".5" stop-color="#120c1c"/>
      <stop offset="1" stop-color="#0a0710"/>
    </linearGradient>
    <linearGradient id="name-{uid}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{deep}" stop-opacity=".55"/>
      <stop offset=".18" stop-color="{ink}"/>
      <stop offset=".82" stop-color="{ink}"/>
      <stop offset="1" stop-color="{deep}" stop-opacity=".55"/>
    </linearGradient>
    <radialGradient id="art-{uid}" cx=".5" cy=".42" r=".75">
      <stop offset="0" stop-color="{deep}"/>
      <stop offset=".55" stop-color="{ink}"/>
      <stop offset="1" stop-color="#05030a"/>
    </radialGradient>
    <radialGradient id="seal-{uid}" cx=".42" cy=".34" r=".8">
      <stop offset="0" stop-color="{hue}" stop-opacity=".85"/>
      <stop offset=".65" stop-color="{deep}" stop-opacity=".85"/>
      <stop offset="1" stop-color="{ink}"/>
    </radialGradient>
    <radialGradient id="gem-{uid}" cx=".35" cy=".3" r=".75">
      <stop offset="0" stop-color="#ffffff"/>
      <stop offset=".35" stop-color="{hot}"/>
      <stop offset="1" stop-color="{hue}"/>
    </radialGradient>
    <radialGradient id="vig-{uid}" cx=".5" cy=".5" r=".72">
      <stop offset=".55" stop-color="#000" stop-opacity="0"/>
      <stop offset="1" stop-color="#000" stop-opacity=".72"/>
    </radialGradient>
    <filter id="drop-{uid}" x="-25%" y="-15%" width="150%" height="135%">
      <feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#000" flood-opacity=".75"/>
    </filter>
    <filter id="grain-{uid}" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" stitchTiles="stitch"/>
      <feColorMatrix type="saturate" values="0"/>
    </filter>
    <filter id="glow-{uid}" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>"""


def page():
    uid = "a"
    card = card_svg(CARD, uid)
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<title>NFW — prueba de carta SVG procedural</title>
<style>
  html,body{{margin:0;background:#07060c;color:#cfc7e0;
    font-family:Georgia,'Times New Roman',serif}}
  .wrap{{max-width:1100px;margin:0 auto;padding:32px 20px 60px}}
  h1{{font-size:19px;letter-spacing:.6px;font-weight:normal;color:#e9e2ff}}
  .sub{{font-size:12.5px;color:#8d84a8;margin:6px 0 30px;line-height:1.6;max-width:70ch}}
  .row{{display:flex;gap:34px;flex-wrap:wrap;align-items:flex-start}}
  .item{{text-align:center}}
  .cap{{font-size:11px;color:#7d749b;margin-top:11px;letter-spacing:.4px}}
  .table{{background:
      radial-gradient(ellipse at 50% 20%,#1b1430 0%,#0a0812 55%,#05040a 100%);
    padding:22px;border-radius:10px;box-shadow:inset 0 0 60px #000}}
  .phone{{width:172px;background:#100c1c;padding:6px;border-radius:14px;
    box-shadow:0 0 0 1px #2a2140,0 14px 30px rgba(0,0,0,.7)}}
  svg{{display:block}}
  .note{{margin-top:34px;font-size:12px;color:#8d84a8;line-height:1.75}}
  .note b{{color:#cfc2ff;font-weight:normal}}
  code{{font-family:ui-monospace,monospace;font-size:11px;color:#9fe6c0}}
</style></head><body><div class="wrap">
  <h1>Carta NFW — SVG procedural (sin imágenes)</h1>
  <p class="sub">Generada por código desde los campos de la carta: facción → paleta y sigilo;
  grado → densidad de orla; D/V/HP → placas hexagonales. Nada de PNG, nada de fuentes externas.</p>

  <div class="row">
    <div class="item"><div class="table">
      <svg width="340" height="510" viewBox="0 0 160 240">{defs("big")}{card_svg(CARD, "big")}</svg>
    </div><div class="cap">2× — tamaño de inspección</div></div>

    <div class="item">
      <div class="table" style="padding:16px">
        <svg width="160" height="240" viewBox="0 0 160 240">{defs("one")}{card_svg(CARD, "one")}</svg>
      </div><div class="cap">1× — mano real</div>
    </div>

    <div class="item">
      <div class="phone">
        <svg width="160" height="240" viewBox="0 0 160 240">{defs("ph")}{card_svg(CARD, "ph")}</svg>
      </div><div class="cap">Ancho de celular</div>
    </div>

    <div class="item">
      <div class="table" style="padding:16px">
        <svg width="96" height="144" viewBox="0 0 160 240">{defs("sm")}{card_svg(CARD, "sm", compact=True)}</svg>
        <div style="height:8px"></div>
        <svg width="52" height="78" viewBox="0 0 160 240">{defs("tn")}{card_svg(CARD, "tn", compact=True)}</svg>
      </div><div class="cap">Tablero (96 px) y sello (52 px) — modo compacto</div>
    </div>
  </div>

  <p class="note">
    <b>Qué se puede generar sin dibujar nada:</b> bisel metálico del marco, orla de esquina,
    escudo de sello con borde festoneado, roseta heráldica, rayos radiales, gemas, placas
    hexagonales, tipografía y máscaras de viñeta y grano.<br>
    <b>Qué no:</b> ilustración pintada dentro de la ventana de arte — eso sigue siendo imagen
    (generada o dibujada). El marco es lo que hace que la captura lea como «TCG real».<br>
    <b>Costo:</b> esta carta son ~9 KB de texto SVG, idénticos a 52 px y a 300 dpi.
  </p>
</div></body></html>"""


if __name__ == "__main__":
    out = "card-svg-sellador.html"
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page())
    print("wrote", out)
