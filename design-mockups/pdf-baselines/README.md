# Origen y tema de los PDF de Network Fantasy War

Los PDF de esta carpeta conservan las versiones previas al cambio visual de 2026-12-09. Son la base para cambiar la apariencia sin reescribir las reglas ni las listas. Hay dos versiones distintas de `NFW-Reglas-Jugador.pdf`: la de la raíz y la que usa la interfaz individual en `webui/static/`. Conservar ambas por separado.

Para preparar una versión temática en una carpeta distinta:

```sh
python design-mockups/apply_pdf_theme.py --output-dir /ruta/de/salida
```

El programa requiere PyMuPDF y Pillow. En esta máquina puede ejecutarse con `/home/edu/.venvs/pdf/bin/python`. Usa las fuentes locales del juego y la ilustración de `webui/static/card-art/sellador/_m2@2x.webp`; no necesita red. Comprueba en cada página que el texto extraído sea idéntico y que todo excepto el título de portada mantenga sus coordenadas. Las portadas usan Cinzel Decorative y la paleta oscura y dorada del juego.

La salida es una preparación para inspección: no reemplaza automáticamente los PDF publicados. Después de revisar las portadas y el texto, copiar las cuatro salidas a la raíz y la quinta a `webui/static/`. Si se regeneran PDF nuevos desde sus generadores de contenido, proporcionar una carpeta con la misma estructura mediante `--source-dir`; validar contenido y diseño antes de sustituir cualquier archivo. No tratar estas copias históricas como una fuente actualizada de reglas o de mazos.

El cambio visual de 2026-12-09 no actualizó el contenido. La guía de interfaz aún describe elementos del diseño anterior y la guía de mazos conserva su lista histórica: las listas del código vigente pueden diferir.
