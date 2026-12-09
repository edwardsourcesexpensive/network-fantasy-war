import base64
import math
import os
import re
import zlib

# Faction Palette (hue=highlight, deep=recessed, hot=glow accent, ink=deep dark)
FACTIONS_PALETTE = {
    "SELLADOR":    dict(hue="#8e5cff", deep="#221430", hot="#c9a6ff", ink="#0f0718"),
    "GUERRERO":    dict(hue="#ff8a3d", deep="#3a1300", hot="#ffc48a", ink="#1b0800"),
    "POLITICO":    dict(hue="#4fc3f7", deep="#002d40", hot="#a8e2ff", ink="#00141d"),
    "SABOTEADOR":  dict(hue="#a3e635", deep="#1a2e00", hot="#d2ff7a", ink="#0a1200"),
    "ALQUIMISTA":  dict(hue="#ffeb3b", deep="#332400", hot="#fff89c", ink="#140f00"),
    "MILITAR":     dict(hue="#ef5350", deep="#3a0707", hot="#ffb2b2", ink="#190202"),
    "FESTIVO":     dict(hue="#e91e63", deep="#3a0014", hot="#ff9fc2", ink="#190008"),
    "MONSTRUO":    dict(hue="#6b8f3a", deep="#172400", hot="#addb74", ink="#090f00"),
    "SABIO":       dict(hue="#93c5fd", deep="#001833", hot="#d2e7ff", ink="#000a16"),
    "NATURALEZA":  dict(hue="#8bc34a", deep="#132600", hot="#c2f080", ink="#070f00"),
    "LOGISTRON":   dict(hue="#00e5ff", deep="#00242d", hot="#80f3ff", ink="#001014"),
    "ESPIA":       dict(hue="#94a3b8", deep="#18202d", hot="#cbd5e1", ink="#090c12"),
    "INCOLORO":    dict(hue="#a8a29e", deep="#211e1d", hot="#d6d3d1", ink="#0e0c0c"),
}

W, H = 160, 240

def fmt(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")

def bevel_path(cut, inset=0.0):
    """Octagonal card frame with cut corners."""
    x0, y0 = 1.0 + inset, 1.0 + inset
    x1, y1 = float(W) - 1.0 - inset, float(H) - 1.0 - inset
    c = float(cut)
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
    """Heraldic rosette built from tapered spokes."""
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
    return (f"M{fmt(x)} {fmt(y+sy*ln)} L{fmt(x)} {fmt(y)} L{fmt(x+sx*ln)} {fmt(y)}"
            f" M{fmt(x+sx*2.6)} {fmt(y+sy*(ln-3))} L{fmt(x+sx*2.6)} {fmt(y+sy*2.6)}"
            f" L{fmt(x+sx*(ln-3))} {fmt(y+sy*2.6)}")

def centerpiece(cx, cy, w=13):
    return (f"M{fmt(cx-w-9)} {fmt(cy)} H{fmt(cx-w)} "
            f"M{fmt(cx+w)} {fmt(cy)} H{fmt(cx+w+9)} "
            f"M{fmt(cx)} {fmt(cy-w*0.78)} L{fmt(cx+w*0.78)} {fmt(cy)} "
            f"L{fmt(cx)} {fmt(cy+w*0.78)} L{fmt(cx-w*0.78)} {fmt(cy)} Z")

def wrap_text(text, width):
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

def slugify(s):
    s = s.lower().strip()
    s = re.sub(r'[áàäâ]', 'a', s)
    s = re.sub(r'[éèëê]', 'e', s)
    s = re.sub(r'[íìïî]', 'i', s)
    s = re.sub(r'[óòöô]', 'o', s)
    s = re.sub(r'[úùüû]', 'u', s)
    s = re.sub(r'ñ', 'n', s)
    s = re.sub(r'[^a-z0-9\-_ ]', '', s)
    s = re.sub(r'[\s\-]+', '-', s)
    return s

ART_BASE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "webui", "static", "card-art",
)
EXT_FAMILIES = ("webp", "png", "jpg", "jpeg")


def _first_existing(*relpaths):
    for rel in relpaths:
        for ext in EXT_FAMILIES:
            if os.path.exists(os.path.join(ART_BASE, f"{rel}.{ext}")):
                return f"{rel}.{ext}"
    return None


def _data_uri(url: str, prefer_2x: bool = False) -> str:
    """Convierte /card-art/<rel> en un data URI base64 (webp/png/jpg)."""
    rel = url.split("/card-art/", 1)[-1]
    if prefer_2x:
        rel2 = rel.replace(".webp", "@2x.webp")
        if os.path.exists(os.path.join(ART_BASE, rel2)):
            rel = rel2
    path = os.path.join(ART_BASE, rel)
    if not os.path.exists(path):
        return ""
    ext = os.path.splitext(rel)[1].lower().lstrip(".")
    mime = {"webp": "image/webp", "png": "image/png", "jpg": "image/jpeg",
            "jpeg": "image/jpeg"}.get(ext, "image/webp")
    with open(path, "rb") as fh:
        return f"data:{mime};base64,{base64.b64encode(fh.read()).decode('ascii')}"


def get_faction_art(faction_name, card_name, static_dir="/card-art"):
    """Return (art_url, focus) for a card.

    Resolución: imagen propia de la carta → motivo de facción asignado de forma
    estable por hash del nombre → cualquier motivo existente → arte de facción →
    None (el SVG cae al sigilo procedural).
    `focus` varía el recorte horizontal para que cartas que comparten pintura no
    se vean idénticas: xMinYMid / xMidYMid / xMaxYMid.
    """
    f_slug = slugify(str(faction_name))
    c_slug = slugify(str(card_name))
    h = zlib.crc32(c_slug.encode("utf-8")) if c_slug else 0
    focus = ("xMinYMid", "xMidYMid", "xMaxYMid")[h % 3]

    rel = None
    if c_slug:
        rel = _first_existing(f"{f_slug}/{c_slug}")
    if rel is None:
        rel = _first_existing(f"{f_slug}/_m{1 + (h % 3)}")
    if rel is None:
        for k in (1, 2, 3):
            rel = _first_existing(f"{f_slug}/_m{k}")
            if rel:
                break
    if rel is None:
        rel = _first_existing(f"{f_slug}/_faction")
    if rel is None:
        rel = _first_existing("incoloro/_faction")
    if rel is None:
        return None, focus
    return f"{static_dir}/{rel}", focus


def get_faction_art_url(faction_name, card_name, static_dir="/card-art"):
    """Compat: solo la URL (o None si no hay pintura disponible)."""
    url, _ = get_faction_art(faction_name, card_name, static_dir)
    return url


def card_to_svg(card_def, compact=False, static_dir="/card-art", embed_art=True):
    """Render a beautiful, high-fidelity SVG representation of a CardDef."""
    # Convert name/details safely from CardDef class or dict
    if hasattr(card_def, "name"):
        card = dict(
            name=card_def.name,
            faction=card_def.color.name if hasattr(card_def.color, "name") else str(card_def.color),
            grado=getattr(card_def, "grado", 0) or getattr(card_def, "grade", 0) or 0,
            hp=card_def.hp,
            d=card_def.damage_bonus,
            v=card_def.link_capacity,
            layers=list(card_def.allowed_layers) if hasattr(card_def, 'allowed_layers') and isinstance(card_def.allowed_layers, (list, set, tuple)) else ([card_def.allowed_layers] if hasattr(card_def, 'allowed_layers') and isinstance(card_def.allowed_layers, int) else [1]),
            abilities=[(a.ability_type.name, a.description) for a in card_def.abilities] if card_def.abilities else []
        )
    else:
        card = card_def

    # Align faction name (quita tildes: «Político» → «POLITICO»)
    faction_upper = str(card["faction"]).upper()
    if faction_upper.startswith("COLOR."):
        faction_upper = faction_upper[6:]
    faction_upper = (faction_upper.replace("Í", "I").replace("Ó", "O")
                     .replace("É", "E").replace("Á", "A").replace("Ú", "U")
                     .replace("Ñ", "N"))
    if faction_upper not in FACTIONS_PALETTE:
        faction_upper = "INCOLORO"

    f = FACTIONS_PALETTE[faction_upper]
    hue, deep, hot, ink = f["hue"], f["deep"], f["hot"], f["ink"]
    bands = max(1, min(3, card["grado"])) # Ensure 1-3 bounds

    uid = slugify(card["name"])

    if compact:
        art_x, art_y, art_w, art_h = 13, 22, 134, 128
    else:
        art_x, art_y, art_w, art_h = 13, 22, 134, 96

    acx, acy = art_x + art_w / 2, art_y + art_h / 2
    sigil_r = 33 if not compact else 40

    p = []
    A = p.append

    # SVG Container Wrapper (W,H = 160, 240)
    A(f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" viewBox="0 0 160 240" id="card-{uid}">')

    # ── DEFS DEFINITION ──────────────────────────────────────────────────
    A('<defs>')
    # Drop shadow
    A(f'<filter id="drop-{uid}" x="-25%" y="-15%" width="150%" height="135%">')
    A('  <feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#000" flood-opacity=".75"/>')
    A('</filter>')
    # Subtle metal gradient
    A(f'<linearGradient id="steel-{uid}" x1="0" y1="0" x2="0" y2="1">')
    A(f'  <stop offset="0" stop-color="{deep}"/>')
    A(f'  <stop offset=".03" stop-color="rgba(255,255,255,.14)"/>')
    A(f'  <stop offset=".08" stop-color="{hue}" stop-opacity=".75"/>')
    A(f'  <stop offset=".30" stop-color="{deep}"/>')
    A(f'  <stop offset=".55" stop-color="{deep}"/>')
    A(f'  <stop offset=".92" stop-color="{hue}" stop-opacity=".45"/>')
    A(f'  <stop offset="1" stop-color="{deep}"/>')
    A('</linearGradient>')
    # Internal Plate
    A(f'<linearGradient id="plate-{uid}" x1="0" y1="0" x2="0" y2="1">')
    A('  <stop offset="0" stop-color="#1b1226"/>')
    A('  <stop offset=".5" stop-color="#0a0610"/>')
    A('  <stop offset="1" stop-color="#040206"/>')
    A('</linearGradient>')
    # Name Plate
    A(f'<linearGradient id="name-{uid}" x1="0" y1="0" x2="1" y2="0">')
    A(f'  <stop offset="0" stop-color="{deep}" stop-opacity=".55"/>')
    A(f'  <stop offset=".18" stop-color="{ink}"/>')
    A(f'  <stop offset=".82" stop-color="{ink}"/>')
    A(f'  <stop offset="1" stop-color="{deep}" stop-opacity=".55"/>')
    A('</linearGradient>')
    # Dynamic Radial background for missing art
    A(f'<radialGradient id="art-fallback-{uid}" cx=".5" cy=".42" r=".75">')
    A(f'  <stop offset="0" stop-color="{deep}"/>')
    A(f'  <stop offset=".55" stop-color="{ink}"/>')
    A(f'  <stop offset="1" stop-color="#05030a"/>')
    A('</radialGradient>')
    # Seal Glow
    A(f'<radialGradient id="seal-{uid}" cx=".42" cy=".34" r=".8">')
    A(f'  <stop offset="0" stop-color="{hue}" stop-opacity=".85"/>')
    A(f'  <stop offset=".65" stop-color="{deep}" stop-opacity=".85"/>')
    A(f'  <stop offset="1" stop-color="{ink}"/>')
    A('</radialGradient>')
    # Center Gem
    A(f'<radialGradient id="gem-{uid}" cx=".35" cy=".3" r=".75">')
    A('  <stop offset="0" stop-color="#ffffff"/>')
    A(f'  <stop offset=".35" stop-color="{hot}"/>')
    A(f'  <stop offset="1" stop-color="{hue}"/>')
    A('</radialGradient>')
    # Vignette
    A(f'<radialGradient id="vig-{uid}" cx=".5" cy=".5" r=".78">')
    A('  <stop offset=".62" stop-color="#000" stop-opacity="0"/>')
    A('  <stop offset="1" stop-color="#000" stop-opacity=".5"/>')
    A('</radialGradient>')
    # Photographic Film-Grain overlay (turbulent noise)
    A(f'<filter id="grain-{uid}" x="0" y="0" width="100%" height="100%">')
    A('  <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" stitchTiles="stitch"/>')
    A('  <feColorMatrix type="saturate" values="0"/>')
    A('</filter>')
    # Grado neutro para la ventana de arte: sin tinte de facción, sin dominante
    # de color. Solo un ajuste mínimo de contraste/saturación para que las
    # pinturas se asienten sobre el marco oscuro sin alterar su paleta.
    A(f'<filter id="tint-{uid}">')
    A('  <feColorMatrix type="matrix" values="')
    s_sat, c_con = 0.94, 1.05
    lr, lg_, lb = 0.2126, 0.7152, 0.0722
    off = -0.5 * (c_con - 1.0)          # re-centra el contraste
    for i, lr_i in enumerate((lr, lg_, lb)):
        row = [c_con * lr_i * (1 - s_sat) for _ in range(3)]
        row[i] = c_con * (lr_i * (1 - s_sat) + s_sat)
        A(f'    {row[0]:.4f} {row[1]:.4f} {row[2]:.4f} 0.0000 {off:.4f}')
    A('    0.0000 0.0000 0.0000 1.0000 0.0000"/>')
    A('</filter>')
    A('</defs>')

    # ── CARD BASE OUTER ──────────────────────────────────────────────────
    A(f'<g filter="url(#drop-{uid})">')
    A(f'  <path d="{bevel_path(13)}" fill="url(#steel-{uid})"/>')
    A('</g>')
    A(f'<path d="{bevel_path(13)}" fill="none" stroke="rgba(255,255,255,.28)" stroke-width=".6"/>')
    A(f'<path d="{bevel_path(13, 2.2)}" fill="none" stroke="rgba(0,0,0,.55)" stroke-width=".8"/>')

    # Inner Recessed Plate
    A(f'<path d="{bevel_path(9, 5)}" fill="url(#plate-{uid})"/>')
    A(f'<path d="{bevel_path(9, 5)}" fill="none" stroke="rgba(0,0,0,.7)" stroke-width=".9"/>')
    A(f'<path d="{bevel_path(9, 6.4)}" fill="none" stroke="rgba(255,255,255,.10)" stroke-width=".5"/>')

    # Engraved Orla Hairlines (Grado-dependent band density)
    for i in range(bands):
        A(f'<path d="{bevel_path(11, 7.6 + i*2.4)}" fill="none" '
          f'stroke="rgba(255,255,255,{0.14 - i*0.05:.2f})" stroke-width=".45"/>')

    # ── ART WINDOW ──────────────────────────────────────────────────────
    art_url, art_focus = get_faction_art(card["faction"], card["name"], static_dir)
    has_art = bool(art_url)
    # SVG cargado dentro de <img> no puede traer recursos externos: se incrusta
    # la pintura como data URI para que se vea igual en <img>, CSS y PDF.
    art_href = ""
    if has_art:
        art_href = art_url if not embed_art else _data_uri(art_url)
        has_art = bool(art_href)

    # Recessed Dark Background
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" fill="url(#art-fallback-{uid})"/>')

    if has_art:
        A(f'<g filter="url(#tint-{uid})">')
        A(f'  <image x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" '
          f'         href="{art_href}" preserveAspectRatio="{art_focus} slice"/>')
        A('</g>')
    else:
        # Sin pintura disponible: sigilo procedural de facción
        A(f'<g opacity=".14" stroke="{hot}" stroke-width=".35">')
        A(f'  <path d="{rays(acx, acy, 8, 78, 44)}"/>')
        A('</g>')

        k = sigil_r / 33.0
        A('<g opacity="0.94">')
        A(f'  <path d="{scallop(acx, acy, sigil_r)}" fill="url(#seal-{uid})" opacity=".85"/>')
        A(f'  <path d="{scallop(acx, acy, sigil_r)}" fill="none" stroke="rgba(0,0,0,.45)" stroke-width=".5"/>')
        A(f'  <circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(26*k)}" fill="none" '
          f'          stroke="rgba(255,255,255,.32)" stroke-width=".7"/>')
        A(f'  <circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(22.5*k)}" fill="none" '
          f'          stroke="rgba(255,255,255,.14)" stroke-width=".4"/>')
        A(f'  <path d="{rosette(acx, acy, 7*k, 24.5*k, 8)}" fill="{hot}" opacity=".50"/>')
        A(f'  <path d="{rosette(acx, acy, 4*k, 15*k, 4, .34)}" fill="#fff" opacity=".24"/>')
        A(f'  <circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(6.2*k)}" fill="url(#gem-{uid})"/>')
        A(f'  <circle cx="{fmt(acx)}" cy="{fmt(acy)}" r="{fmt(6.2*k)}" fill="none" stroke="rgba(255,255,255,.5)" stroke-width=".5"/>')
        A('</g>')

    # Vignette & Film-Grain texture overlays
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" fill="url(#vig-{uid})"/>')
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" '
      f'      fill="#000" filter="url(#grain-{uid})" opacity=".15"/>')

    # Outer Border frame highlight
    A(f'<rect x="{art_x}" y="{art_y}" width="{art_w}" height="{art_h}" rx="3" fill="none" '
      f'      stroke="rgba(0,0,0,.75)" stroke-width="1.1"/>')
    A(f'<rect x="{art_x+1.2}" y="{art_y+1.2}" width="{art_w-2.4}" height="{art_h-2.4}" rx="2.2" '
      f'      fill="none" stroke="rgba(255,255,255,.18)" stroke-width=".5"/>')

    # Ornamental Corner Brackets
    for bx, sx in ((art_x + 4.5, 1), (art_x + art_w - 4.5, -1)):
        for by, sy in ((art_y + 4.5, 1), (art_y + art_h - 4.5, -1)):
            A(f'<path d="{corner_bracket(bx, by, sx, sy, 9)}" fill="none" '
              f'        stroke="rgba(255,255,255,.30)" stroke-width=".7"/>')

    # ── NAMEPLATE ────────────────────────────────────────────────────────
    np_y = 152 if compact else 122
    base_fs = 11.4 if compact else 9.6
    # Auto-shrink long names so they never touch the nameplate edges
    name_fs = min(base_fs, (base_fs * 20.0) / max(len(str(card["name"])), 1))
    A(f'<rect x="13" y="{np_y}" width="134" height="18" rx="2" fill="url(#name-{uid})"/>')
    A(f'<rect x="13" y="{np_y}" width="134" height="18" rx="2" fill="none" stroke="rgba(0,0,0,.6)" stroke-width=".7"/>')
    A(f'<rect x="14" y="{np_y+1}" width="132" height="1" fill="rgba(255,255,255,.18)"/>')
    A(f'<text x="80" y="{fmt(np_y+13.2)}" text-anchor="middle" '
      f'      font-family="Georgia,\'Times New Roman\',serif" '
      f'      font-size="{name_fs}" font-weight="bold" letter-spacing=".35" fill="#f3ecff">{card["name"]}</text>')

    if compact:
        # Mini bottom ornamentation
        A(f'<path d="{centerpiece(80, np_y + 30)}" fill="none" '
          f'      stroke="rgba(255,255,255,.30)" stroke-width=".8"/>')
    else:
        # Faction name, Grado, Layer
        layers = card.get("layers", 1)
        if isinstance(layers, (list, tuple, set)):
            layers_str = "/L".join(map(str, layers))
        else:
            layers_str = str(layers)
        A(f'<text x="80" y="148.6" text-anchor="middle" font-family="Georgia,serif" font-size="5.8" '
          f'      font-style="italic" letter-spacing=".5" fill="rgba(240,230,255,.72)">'
          f'  {faction_upper} · Grado {card["grado"]} · L{layers_str}</text>')

        # ── RULES PANEL ──────────────────────────────────────────────────
        A('<rect x="15" y="152" width="130" height="43" rx="2" fill="rgba(0,0,0,.35)"/>')
        A('<rect x="15" y="152" width="130" height="43" rx="2" fill="none" '
          '      stroke="rgba(255,255,255,.10)" stroke-width=".5"/>')
        top, bottom = 160.5, 191.5
        buddy = 115.0  # ancho útil en unidades
        fits = None
        for fs in (5.9, 5.6, 5.3, 5.0, 4.7, 4.4, 4.1):
            line_h = round(fs * 1.42, 2)
            gap = round(fs * 0.62, 2)
            chars = max(18, int(buddy / (fs * 0.48)))
            blocks = [(a, wrap_text(d, chars)) for a, d in card["abilities"]]
            total = sum(len(ls) * line_h for _, ls in blocks) + gap * max(0, len(blocks) - 1)
            fits = (fs, line_h, gap, blocks, total)
            if total <= bottom - top:
                break
        fs, line_h, gap, blocks, total = fits
        y = top
        for bi, (atype, lines) in enumerate(blocks):
            dot = {"GENERAL": "#5ce08a", "ACTIVE": "#4fc3f7", "FORMACION": "#ffd166"}.get(atype, "#bbb")
            A(f'<circle cx="20.5" cy="{fmt(y-2.0)}" r="1.5" fill="{dot}" opacity=".90"/>')
            for li, ln in enumerate(lines):
                if y > bottom:  # no cabe: cierra con puntos suspensivos
                    if li == 0 and bi == len(blocks) - 1:
                        A(f'<text x="25.5" y="{fmt(bottom)}" font-family="Georgia,serif" '
                          f'      font-size="{fs}" fill="rgba(235,228,255,.90)">…</text>')
                    break
                if y + line_h > bottom + 0.1 and bi < len(blocks):
                    ln = ln.rstrip(" ,;.") + "…"
                A(f'<text x="25.5" y="{fmt(y)}" font-family="Georgia,serif" font-size="{fs}" '
                  f'      fill="rgba(235,228,255,.90)">{ln}</text>')
                y += line_h
            y += gap

    # ── STAT PLATES (BOTTOM) ─────────────────────────────────────────────
    def plate(cx, cy, val, label, color, r=10.6):
        s = []
        s.append(f'<path d="{hexagon(cx, cy, r)}" fill="url(#plate-{uid})" '
                 f'      stroke="{color}" stroke-width=".9"/>')
        s.append(f'<path d="{hexagon(cx, cy, r-1.6)}" fill="none" stroke="rgba(255,255,255,.16)" stroke-width=".4"/>')
        s.append(f'<text x="{fmt(cx)}" y="{fmt(cy+2.8)}" text-anchor="middle" '
                 f'      font-family="Georgia,serif" font-size="10.2" font-weight="bold" fill="{color}">{val}</text>')
        if not compact:
            s.append(f'<text x="{fmt(cx)}" y="{fmt(cy+r+4.6)}" text-anchor="middle" '
                     f'      font-family="Georgia,serif" font-size="4.4" letter-spacing=".6" '
                     f'      fill="rgba(240,232,255,.45)">{label}</text>')
        return "".join(s)

    stats_cy = 195 if compact else 208
    A(plate(40, stats_cy, card["d"], "DAÑO", hot))
    A(plate(80, stats_cy, card["v"], "VÍNC", "#8ed0ff"))
    A(plate(120, stats_cy, card["hp"], "VIDA", "#ff9aa2"))

    A('</svg>')
    return "\n".join(p)
