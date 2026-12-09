# NFW — arte pintado para la ventana de carta

Decisión tomada: **ilustración pintada** (no vectorial) dentro de la ventana de arte.
El marco, el tablero y los sellos siguen siendo SVG procedural.

Ventana real en la carta: 134 × 96 unidades de 160 × 240 → proporción **1.4:1**.
Pedir las imágenes en **3:2 horizontal** y recortar al centro; así sobra margen para
reencuadrar por carta sin volver a generar.

---

## Fórmula de prompt

    [SUJETO] · [OFICIO] · [LUZ] · [PALETA] · [COMPOSICIÓN] · [NEGATIVOS]

y el bloque fijo que va en todas:

    OFICIO:    painted digital illustration, oil-on-canvas brush texture,
               visible brushwork, fine craquelure, painterly edge control
    LUZ:       dramatic chiaroscuro, single warm rim light, deep shadows,
               atmospheric haze and volumetric dust motes
    PALETA:    desaturated earth base, one saturated faction accent only,
               no rainbow colors, unified grade
    COMPOSICIÓN: heroic low-angle, subject fills the frame, focal point at
               the upper third, dark vignette edges, no empty sky
    NEGATIVOS:  no text, no letters, no watermark, no card frame, no border,
               no ui, no collage, no photobash seams, no lens flare

Resolución: 1536 × 1024 (o 1024 × 682 si el servicio es limitado).
Nunca generar la carta completa — solo la ventana de arte. El marco lo pone el código.

---

## Banco de arquetipos: 13 facciones × 3 motivos = 39 imágenes

Con 39 imágenes bien elegidas, las 367 cartas quedan cubiertas: cada carta toma el
arquetipo de su facción según su rol, y la variación entre cartas de la misma facción
se hace por reencuadre y zoom distintos sobre la misma pintura (el generador acepta
`art_focus` por carta).

| Facción | Acento | Paleta / materiales | Motivo A | Motivo B | Motivo C |
|---|---|---|---|---|---|
| Sellador | violeta #8e5cff | piedra sellada, cera, vitral, oro gastado | sello de cera gigante sobre grimorio abierto, manos entrelazadas en juramento | catedral en ruinas con sellos de luz flotando | monje encapuchado ante un códice encadenado |
| Guerrero | ámbar #ff8a3d | cuero, hierro forjado, sangre seca, polvo | guerrero de perfil, hacha al hombro, tormenta de polvo | filas de lanzas contra cielo de ceniza | yelmo abollado sobre escudo partido |
| Político | azul #4fc3f7 | mármol, seda, lacre, bronce | orador en balcón de piedra, multitud borrosa abajo | mesa de consejo con mapas y velas | mano firmando un decreto, anillo de sello |
| Saboteador | verde ácido #a3e635 | cuero negro, veneno, cuchillos, humo | figura agazapada en tejado bajo la lluvia | cadenas cortadas cayendo en el vacío | frascos de veneno y una daga sobre terciopelo |
| Alquimista | amarillo #ffeb3b | vidrio, mercurio, humo químico, latón | matraz gigante con líquido luminoso, manos manchadas | laboratorio abarrotado de alambiques | crisol ardiente derramando metal |
| Militar | rojo óxido #ef5350 | acero, pólvora, estandartes rasgados | formación de escudos al unísono | cañón y cureñas en el barro | oficial señalando el horizonte, estandarte al viento |
| Festivo | magenta #e91e63 | faroles, papel picado, vino, máscaras | multitud en fiesta nocturna, faroles encendidos | máscara ceremonial sobre altar de flores | brindis con copas de vino a la luz de velas |
| Monstruo | verde oscuro #6b8f3a | escamas, colmillos, barro, niebla | criatura emergiendo de la niebla, solo silueta y ojos | coloso dormido bajo un bosque | mandíbula abierta en primer plano extremo |
| Sabio | azul acero #93c5fd | pergamino, tinta, astrolabio, polvo de biblioteca | anciano leyendo a la luz de una vela | biblioteca infinita en perspectiva | constelaciones dibujadas sobre un mapa antiguo |
| Naturaleza | verde jade #8bc34a | raíces, musgo, corteza, agua | árbol colosal con raíces que abrazan ruinas | ciervo entre helechos y niebla | enredadera creciendo sobre un escudo caído |
| Logistrón | cian #00e5ff | engranajes, cable de cobre, vapor, hierro | máquina de asedio con engranajes visibles | taller de cadenas y poleas | autómata cargando un fardo enorme |
| Espía | gris azulado #94a3b8 | sombras, capa, tinta invisible, lente | silueta en un pasillo de luz oblicua | carta lacrada abierta a medias | ojo tras una rendija |
| Incoloro | gris cálido #a8a29e | piedra, tela cruda, madera, ceniza | mercader con carreta en camino de tierra | monumento anónimo invadido por la hierba | pilas de suministros y monedas |

Si una facción necesita más variedad: añadir Motivo D por facción antes de repetir
zoom. Repetir la misma pintura en dos cartas de la misma facción es aceptable;
repetirla en facciones distintas, no.

---

## Nombres de archivo

    static/card-art/<faccion>/<slug>.webp     ← 512 × 341, calidad 82 (tablero y mano)
    static/card-art/<faccion>/<slug>@2x.webp  ← 1024 × 682 (detalle y PDF impreso)

`<slug>` = nombre de la carta en minúsculas, sin tildes, espacios → guion
(`Baluarte Inamovible` → `baluarte-inamovible`). El generador busca por slug exacto;
si no lo encuentra, cae al arquetipo de la facción (`_faction.webp`) y, si tampoco
existe, al sigilo procedural actual. Nunca queda un hueco en blanco.

## Tinte y coherencia

Cada pintura entra a la carta con un grado común: contraste +8, saturación −12,
viñeta, y un `feColorMatrix` de tinte de facción al 12 % encima. Así 39 imágenes de
manos distintas (o de tres servicios distintos) terminan pareciendo un solo mazo.

## Dónde se genera

Esta máquina no puede: sin GPU (AMD Lucienne iGPU), 10 GB de RAM, 21 GB de disco libre.
Stable Diffusion local está descartado — minutos por imagen en CPU y sin espacio para
los pesos de SDXL. Rutas reales:

1. **Tú, en cualquier interfaz de imagen** (ChatGPT, Midjourney, Gemini, Flux en web):
   39 imágenes en una tarde, pegas este archivo como guía de estilo.
2. **API**: si me pasas una clave de un servicio de imágenes, escribo el generador por
   lote (prompt por carta desde `prototype/card.py`, reintentos, control de gasto) y
   tú solo supervisas el lote.
