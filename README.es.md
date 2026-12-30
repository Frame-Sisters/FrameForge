# FrameForge

<p align="center">
  <a href="https://github.com/Frame-Sisters/FrameForge/releases/latest/download/FrameForge-Setup.exe"><img src=".github/download-es.png" width="340" alt="Descargar FrameForge para Windows"></a>
</p>

<p align="center"><b>Gratis. Pulsa el botón de arriba y el instalador se descarga al momento.</b> Versión 1.0.0 · Windows 10 (1809 o posterior) u 11, 64 bits · el instalador ocupa unos 12 MB y descarga el resto durante la instalación.</p>

<p align="center"><sub><a href="https://github.com/Frame-Sisters/FrameForge/issues/new/choose">Informar de un problema</a> · En FrameForge, el botón <b>Copiar información del error</b>, abajo a la izquierda, copia lo que hay que pegar.</sub></p>

> **Puede aparecer un cuadro azul «Windows protegió su PC».** El instalador no está firmado. Pulsa **Más información** y después **Ejecutar de todas formas**.

> **Si el Control inteligente de aplicaciones está activado, Windows 11 puede bloquear el instalador** porque no está firmado, y no admite excepciones para una sola aplicación. Para instalar hay que desactivarlo en todo el PC: Seguridad de Windows > Control de aplicaciones y explorador > Control inteligente de aplicaciones. Esto reduce la protección frente a todas las aplicaciones, y la decisión es tuya. Las actualizaciones recientes de Windows permiten volver a activarlo sin reinstalar, aunque en algunos PC no se puede ([página de Microsoft](https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003)).

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · **Español** · [简体中文](README.zh-Hans.md) · [繁體中文](README.zh-Hant.md)

![Las tres Frame Sisters](program/manual/img/sisters.png)

Un programa de Windows que te lleva desde recopilar imágenes hasta aprobar un LoRA en una sola ventana. Hecho para quien entrena su primer LoRA.

1. **Recopilar** de YouTube, pixiv, Danbooru o tu propia carpeta
2. **Recortar**: quitar bordes y dividir imágenes largas
3. **Primera selección**
4. **Etiquetado**
5. **Selección final**
6. **Entrenamiento**: Anima, Illustrious, SDXL, Pony
7. **Comparar y aprobar**: los LoRA aprobados aparecen en ComfyUI

También incluye: **Frame Search**, una clasificación de personajes (puedes dejarlo fuera al instalar), y **Frame Brush**, nodos de dibujo para ComfyUI.

![Lista de artistas, la primera pantalla](program/manual/img/es/shot-home.webp)

*Lista de artistas, la primera pantalla*

![Entrenamiento: barra de progreso y muestras (datos de ejemplo)](program/manual/img/es/shot-s6-run.webp)

*Entrenamiento: barra de progreso y muestras (datos de ejemplo)*

![Comparar y aprobar (datos de ejemplo)](program/manual/img/es/shot-s7.webp)

*Comparar y aprobar (datos de ejemplo)*

## Frame Search

Un programa que muestra en un ranking los personajes que más se dibujan.

![Pantalla de ranking de Frame Search (datos de ejemplo)](program/manual/img/es/shot-fs.webp)

- Ver el ranking de Danbooru o de pixiv por periodo
- Pulsa **Traer de Danbooru** en un personaje que te guste y su etiqueta pasa directamente a FrameForge

Puedes no instalarlo. Ábrelo con **Frame Search** en el menú Inicio.

## Frame Brush

Un conjunto de nodos para escribir etiquetas en casillas, apilar LoRA y generar imágenes dentro de ComfyUI. Si ya usas ComfyUI, aquí lo tienes: pruébalo.

![Frame Brush (4in1) en ComfyUI](program/manual/img/es/shot-brush.webp)

- **Brush Prompt**: etiquetas positivas y negativas en casillas separadas
- **Brush LoRA**: varios LoRA, cada uno con su fuerza
- **Brush Imagen**: dibujar, con semilla y tamaño
- **Brush Laboratorio XY**: comparar ajustes en una tabla
- **Brush Coreano**: convierte una escena escrita en coreano en frases en inglés

Activa **Nodos de FrameForge para ComfyUI** en el instalador, reinicia ComfyUI y abre la plantilla **Frame Brush (4in1)**. Con el código fuente también puedes copiar la carpeta `program\ComfyUI-FrameForge` en `custom_nodes` de ComfyUI (así no se descarga ningún modelo).

**Brush Coreano** necesita su propio modelo de traducción (unos 5,2 GB el predeterminado). La primera vez que lo pulses te dice qué archivos bajar y dónde ponerlos.

## Requisitos

- Windows 10 (1809 o posterior) u 11, 64 bits
- Una tarjeta gráfica NVIDIA para el entrenamiento y las puntuaciones de calidad (probado con una RTX 5080 de 16 GB; hay ajustes de 8 GB y 12 GB, pero no se han probado en tarjetas reales de esos tamaños)
- Espacio en disco: unos 3,3 GB para el programa, unos 13 GB más para entrenar LoRA, unos 1,4 GB más para las puntuaciones de calidad (hacen falta unos 8 GB libres al instalarlas) y unos 7 GB por cada modelo base adicional

## Instalación

1. Ejecuta `FrameForge-Setup.exe`. Antes de instalar muestra qué se va a instalar, por qué y cuánto ocupa. El instalador está en English, 한국어, 日本語, Español, 简体中文 y 繁體中文.
2. Elige las partes que necesitas (entrenamiento, puntuaciones de calidad, nodos de ComfyUI). Si quieres los nodos, instala antes ComfyUI.
3. Si la instalación se interrumpe, elige «Instalación de FrameForge (repetir)» en el menú Inicio.

Sin el instalador: `powershell -ExecutionPolicy Bypass -File program\installer\setup.ps1 -Train`

Para desinstalar, usa «Desinstalar FrameForge» en el menú Inicio. Al desinstalar se conservan en la carpeta tus imágenes, datos de entrenamiento y LoRA.

## Manual

Haz doble clic en [`manual/index.html`](program/manual/index.html), en la carpeta de instalación; se abre sin internet. Va desde la instalación hasta tu primer LoRA. Elige el idioma arriba (English, 한국어, 日本語, Español, 简体中文, 繁體中文); las capturas cambian con el idioma. Para el porqué de los valores recomendados, los ajustes de memoria y la ubicación de los archivos, abre el último capítulo, «Para expertos».

## Licencia

MIT, Copyright (c) 2026 Bissu ([LICENSE](LICENSE)). Los modelos y herramientas descargados tienen sus propias condiciones ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)). El modelo Anima y los LoRA creados con él son para uso no comercial.

Respetar los derechos de las imágenes descargadas, las condiciones de cada sitio y la licencia de cada modelo es responsabilidad tuya.
