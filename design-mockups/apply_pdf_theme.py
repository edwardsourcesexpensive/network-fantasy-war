#!/usr/bin/env python3
"""Aplicar el tema visual de NFW a los PDF existentes sin cambiar su contenido.

Requiere PyMuPDF y Pillow. Ejemplo:
  python design-mockups/apply_pdf_theme.py --output-dir /tmp/nfw-themed

Los originales preservados están en design-mockups/pdf-baselines/. Los archivos
resultantes se inspeccionan y comparan antes de reemplazar los PDF distribuidos.
"""
from __future__ import annotations

import argparse
import io
import re
from pathlib import Path

import fitz
from PIL import Image, ImageEnhance, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'design-mockups' / 'pdf-baselines'
ART = ROOT / 'webui' / 'static' / 'card-art' / 'sellador' / '_m2@2x.webp'
TITLE_FONT = ROOT / 'webui' / 'multiplayer' / 'static' / 'fonts' / 'CinzelDecorative-Regular.ttf'
FILES = {
    'NFW-Reglas-Jugador.pdf': (255.12, False),
    'rules-reference-comprehensive.pdf': (226.77, False),
    'ui-guide.pdf': (240.94, True),
    'deck-guide.pdf': (240.94, True),
    'webui/static/NFW-Reglas-Jugador.pdf': (255.12, False),
}
# Colores usados por los generadores existentes, de RGB PDF a la paleta del juego.
PALETTE = {
    b'0.102 0.102 0.1804': b'0.059 0.063 0.067',
    b'0.0863 0.1294 0.2431': b'0.118 0.110 0.122',
    b'0.9137 0.2706 0.3765': b'0.831 0.706 0.478',
    b'0.3098 0.7647 0.9686': b'0.769 0.686 0.761',
    b'0.8784 0.8784 0.8784': b'0.925 0.894 0.835',
    b'0.5882 0.5882 0.6275': b'0.765 0.725 0.671',
    b'0.2353 0.2353 0.3137': b'0.353 0.306 0.247',
}
COLOR = re.compile(rb'(?<![0-9.\x00])([0-9.]+ [0-9.]+ [0-9.]+) (rg|RG)\b')


def recolor(data: bytes) -> tuple[bytes, int]:
    changes = 0
    def replace(m):
        nonlocal changes
        value = PALETTE.get(m.group(1))
        if value is None:
            return m.group(0)
        changes += 1
        return value + b' ' + m.group(2)
    return COLOR.sub(replace, data), changes


def jpg_art(size: tuple[int, int], brightness: float) -> bytes:
    with Image.open(ART) as source:
        image = ImageOps.fit(source.convert('RGB'), size, method=Image.Resampling.LANCZOS,
                             centering=(.5, .45))
    image = ImageEnhance.Brightness(image).enhance(brightness)
    output = io.BytesIO()
    image.save(output, format='JPEG', quality=88, optimize=True)
    return output.getvalue()


def new_stream(doc, data: bytes) -> int:
    xref = doc.get_new_xref()
    doc.update_object(xref, '<<>>')
    doc.update_stream(xref, data)
    return xref


def add_cover_art(doc, page, header_height: float, feature: bool) -> None:
    original = page.get_contents()
    if len(original) != 1:
        raise ValueError('La portada no tiene el único flujo de contenido esperado')
    before = original[0]
    stream = doc.xref_stream(before)
    # Los rectángulos originales de fondo deben quedar antes de la ilustración,
    # y el texto existente después. El separador de color queda fuera del área.
    index = stream.find(b'BT ')
    if index < 0:
        raise ValueError('No se encontró el texto de la portada')
    prefix, suffix = stream[:index], stream[index:]
    # El primer texto es el título de portada; se recompone en la tipografía
    # del juego, manteniendo el texto y la secuencia de lectura originales.
    span = page.get_text('dict')['blocks'][0]['lines'][0]['spans'][0]
    title = span['text']
    if title.lower() != 'network fantasy war':
        raise ValueError(f'Título inesperado en portada: {title!r}')
    end_token = suffix.find(b') Tj ET')
    start_title = suffix.rfind(b'BT ', 0, end_token)
    if start_title < 0 or end_token < 0:
        raise ValueError('No se encontró el operador del título')
    pre_title = suffix[:start_title]
    post_title = suffix[end_token + len(b') Tj ET'):]
    width, height = page.rect.width, page.rect.height
    font = fitz.Font(fontfile=str(TITLE_FONT))
    font_size = min(26, 26 * (width - 96) / font.text_length(title, fontsize=26))
    text_width = font.text_length(title, fontsize=font_size)
    page.insert_font(fontname='NFWTitle', fontfile=str(TITLE_FONT))
    page.insert_text(fitz.Point((width - text_width) / 2, span['origin'][1]), title,
                     fontname='NFWTitle', fontsize=font_size, color=(.91, .80, .61), overlay=True)
    page.insert_image(fitz.Rect(0, 0, width, header_height),
                      stream=jpg_art((1200, 510), .30), overlay=True)
    if feature:
        area = fitz.Rect(52, 285, width - 52, height - 58)
        if any(area.intersects(fitz.Rect(w[:4])) for w in page.get_text('words')):
            raise ValueError('La ilustración inferior cubriría texto existente')
        page.insert_image(area, stream=jpg_art((750, 750), .78), overlay=True)
    refs = page.get_contents()
    # PyMuPDF wraps the existing page in separate q/Q streams on insertion;
    # retain only the new image-paint streams when rebuilding the layer order.
    images = [ref for ref in refs if ref != before and b'/fzImg' in doc.xref_stream(ref)]
    titles = [ref for ref in refs if ref != before and b'/NFWTitle ' in doc.xref_stream(ref)]
    if len(images) != (2 if feature else 1) or len(titles) != 1:
        raise ValueError('No se pudo verificar el orden de capas de portada')
    doc.update_stream(before, prefix)
    pre_ref, post_ref = new_stream(doc, pre_title), new_stream(doc, post_title)
    ordered = [before, *images, pre_ref, titles[0], post_ref]
    doc.xref_set_key(page.xref, 'Contents', '[' + ' '.join(f'{i} 0 R' for i in ordered) + ']')


def add_frame(page) -> None:
    r = page.rect
    shape = page.new_shape()
    shape.draw_rect(fitz.Rect(15, 12, r.width - 15, r.height - 12))
    shape.finish(color=(.47, .38, .26), width=.5, stroke_opacity=.65)
    # Pequeñas marcas de esquina, sin cubrir el área de texto.
    for x, y, dx, dy in ((22, 19, 1, 1), (r.width-22, 19, -1, 1),
                          (22, r.height-19, 1, -1), (r.width-22, r.height-19, -1, -1)):
        shape.draw_line(fitz.Point(x, y), fitz.Point(x + dx*12, y))
        shape.draw_line(fitz.Point(x, y), fitz.Point(x, y + dy*12))
    shape.finish(color=(.75, .63, .43), width=.65, stroke_opacity=.75)
    shape.commit(overlay=True)


def build(source: Path, destination: Path, header_height: float, feature: bool) -> None:
    doc = fitz.open(source)
    baseline = [(p.get_text(), [(round(w[0], 2), round(w[1], 2), round(w[2], 2), round(w[3], 2), w[4])
                               for w in p.get_text('words')]) for p in doc]
    total = 0
    for page in doc:
        for ref in page.get_contents():
            data, count = recolor(doc.xref_stream(ref))
            if count:
                doc.update_stream(ref, data)
            total += count
    if total == 0:
        raise ValueError(f'Sin colores conocidos en {source}')
    add_cover_art(doc, doc[0], header_height, feature)
    for page in doc:
        add_frame(page)
    destination.parent.mkdir(parents=True, exist_ok=True)
    doc.save(destination, garbage=4, deflate=True)
    doc.close()
    verify = fitz.open(destination)
    if len(verify) != len(baseline):
        raise AssertionError(f'Cambió el número de páginas: {destination}')
    for i, page in enumerate(verify):
        words = [(round(w[0], 2), round(w[1], 2), round(w[2], 2), round(w[3], 2), w[4])
                 for w in page.get_text('words')]
        original_text, original_words = baseline[i]
        if page.get_text() != original_text:
            raise AssertionError(f'Cambió el texto en {destination}, página {i+1}')
        if i == 0:
            # Las tres palabras del título tienen tipografía nueva; todo el resto
            # conserva exactamente su posición y el título debe caber en la portada.
            if [w[4] for w in words[:3]] != [w[4] for w in original_words[:3]] or words[3:] != original_words[3:]:
                raise AssertionError(f'Cambió la geometría fuera del título en {destination}')
            if not all(35 <= w[0] < w[2] <= page.rect.width - 35 and 20 <= w[1] < w[3] < header_height for w in words[:3]):
                raise AssertionError(f'El título excede la portada en {destination}')
        elif words != original_words:
            raise AssertionError(f'Cambió la geometría en {destination}, página {i+1}')
    print(f'{destination}: {len(verify)} páginas, {total} cambios de color, texto intacto y portada recompuesta')
    verify.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir', type=Path, default=SOURCE)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.resolve() == args.source_dir.resolve():
        parser.error('El directorio de salida debe ser distinto del de origen')
    for name, (height, feature) in FILES.items():
        build(args.source_dir / name, args.output_dir / name, height, feature)


if __name__ == '__main__':
    main()
