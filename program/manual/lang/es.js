// Texto del manual (español). Mismas claves y marcas que ko.js.
window.MANUAL = window.MANUAL || {};
window.MANUAL.es = {
  ui: {
    title: "Manual de Frame Sisters", sub: "FrameForge 1.0.1 · Frame Search · Frame Brush", toc: "Índice", fold: "Plegar", unfold: "Desplegar",
    notes: "Notas", top: "Arriba", back: "Volver al texto", shot: "Captura pendiente", lang: "Idioma", sisters: "Las tres hermanas", copy: "Copiar", copied: "Copiado", select: "Seleccionado. Ctrl+C", src: { m: "medido", c: "código", o: "oficial" },
    search: "Manual de Frame Sisters: instalación, tu primer LoRA, los siete pasos, Frame Search, Frame Brush y glosario.",
  },
  shots: {"install-what": "img/es/shot-install-what.webp", "install-parts": "img/es/shot-install-parts.webp", "home": "img/es/shot-home.webp", "install-finish": "img/es/shot-install-finish.webp", "s1": "img/es/shot-s1.webp", "s2": "img/es/shot-s2.webp", "s3": "img/es/shot-s3.webp", "s4": "img/es/shot-s4.webp", "s5": "img/es/shot-s5.webp", "s6": "img/es/shot-s6.webp", "s6-run": "img/es/shot-s6-run.webp", "s7": "img/es/shot-s7.webp", "fs": "img/es/shot-fs.webp", "brush": "img/es/shot-brush.webp"},
  sisters: [
    { img: "forge", name: "Forge-chan", app: "FrameForge (FF)", text: "La mayor, herrera. Reúne imágenes y las entrena como LoRA.", to: "ff" },
    { img: "search", name: "Search-chan", app: "Frame Search (FS)", text: "La mediana, detective. Busca los personajes que más se dibujan últimamente.", to: "fs" },
    { img: "brush", name: "Brush-chan", app: "Frame Brush", text: "La pequeña, pintora. Te ayuda a dibujar dentro de ComfyUI.", to: "brush" },
  ],
  body: String.raw`
Este manual es para quien entrena un LoRA por primera vez. Si lo lees en orden llegarás desde la [[install|instalación]] hasta [[walk|tu primer LoRA]]; las palabras que no conozcas están en el [[terms|glosario]].

Frame Sisters son tres cosas. **[[ff|FrameForge]]** es un programa de Windows que te lleva en una sola ventana desde reunir imágenes hasta aprobar un [[t-lora|LoRA]]; **[[fs|Frame Search]]** es un programa pequeño que muestra un ranking de personajes; y **[[brush|Frame Brush]]** es un conjunto de nodos de dibujo que se usan dentro de [[t-comfy|ComfyUI]].

== Instalación | install

=== Qué necesitas | need

| Elemento | Detalles |
| Sistema operativo | Windows 10 (1809 o posterior) u 11, de 64 bits |
| Tarjeta gráfica | No hace falta para recopilar y seleccionar((Sin tarjeta gráfica, el etiquetado se hace con la CPU y es lento.)). El [[s6|entrenamiento]] y la puntuación de calidad necesitan una tarjeta NVIDIA |
| Memoria gráfica | En la pantalla de entrenamiento se elige 8 GB, 12 GB o 16 GB o más. Solo se ha probado con 16 GB (RTX 5080) |
| Espacio en disco | Mira la [[sizes|tabla de tamaños]] de abajo |
| Internet | Durante la instalación se descarga lo necesario |

=== Tamaños | sizes

| Componente | Descarga | Instalado |
| FrameForge (siempre) | unos 2,4 GB((Menos en un PC sin tarjeta NVIDIA. En una prueba descargó unos 1,1 GB y ocupó unos 1,5 GB.)) | unos 3,3 GB |
| Entrenamiento de LoRA (opcional) | unos 10 GB | unos 13 GB |
| Puntuación de calidad (opcional, requiere entrenamiento) | unos 6 GB((Mientras se instala hacen falta unos 8 GB libres.)) | unos 1,4 GB |
| Nodos de ComfyUI (opcional) | menos de 1 MB | menos de 1 MB |
| Otros modelos base (solo si los usas) | unos 7 GB cada uno | unos 7 GB cada uno |

=== Pasos de instalación | setup

> **Si el Control inteligente de aplicaciones está activado, Windows 11 puede bloquear el instalador** porque no está firmado, y no admite excepciones para una sola aplicación. Para instalar hay que desactivarlo en todo el PC: Seguridad de Windows > Control de aplicaciones y explorador > Control inteligente de aplicaciones. Esto reduce la protección frente a todas las aplicaciones, y la decisión es tuya. Las actualizaciones recientes de Windows permiten volver a activarlo sin reinstalar, aunque en algunos PC no se puede ([[https://support.microsoft.com/en-us/topic/what-is-smart-app-control-285ea03d-fa88-4d56-882e-6698afdb7003|página de Microsoft]]).

1. Ejecuta el instalador ~~FrameForge-Setup~~. El instalador está en English, 한국어, 日本語, Español, 简体中文 y 繁體中文.
2. Lee la ventana que muestra qué se va a instalar, por qué y cuánto ocupa. No se instala nada en Windows; todo va a la carpeta que elijas.
3. Acepta la licencia (MIT) y elige la carpeta de instalación.
4. Elige los componentes. Activa lo que necesites entre ~~Entrenamiento de LoRA (Anima)~~, ~~Puntuaciones de calidad~~ y ~~Nodos de FrameForge para ComfyUI~~. ~~Frame Search~~ viene activado; desactívalo si no lo quieres.
5. Si elegiste el entrenamiento, aparece la ventana de licencias de los modelos de IA. [[t-anima|Anima]] es para uso no comercial.
6. Si elegiste los nodos, te pide la carpeta ~~custom_nodes~~ de ComfyUI. ComfyUI no se instala con el programa, así que instálalo antes.
7. Pulsa instalar. Se abre una ventana negra que descarga lo necesario y puede tardar bastante. Al terminar puedes abrir el programa.

> Si la instalación se interrumpe, pulsa ~~Instalación de FrameForge (repetir)~~ en el menú Inicio. Sigue desde donde se quedó.

[shot: install-what | Instalador | La pantalla con qué se instala, por qué y cuánto ocupa]
[shot: install-parts | Instalador | Elección de componentes: Frame Search, entrenamiento, puntuación, nodos de ComfyUI]
[shot: install-finish | Instalador | La pantalla de instalación completada]

=== Primer arranque | first

Abre ~~FrameForge~~ desde el escritorio o el menú Inicio. Empieza en el idioma que elegiste en el instalador. El idioma se cambia en ~~🌐 Language~~, arriba en la primera pantalla.

=== Desinstalar | remove

Ejecuta ~~Desinstalar FrameForge~~ en el menú Inicio, o quítalo desde las aplicaciones instaladas de Windows. Tus imágenes, datos de entrenamiento y LoRA se quedan en la carpeta. Aparte te pregunta si también quieres borrar los modelos de IA descargados. Elige ~~No~~ si ComfyUI lee esos modelos.

== Entrena tu primer LoRA | walk

Aquí entrenarás un LoRA de [[t-character|personaje]] con imágenes que ya tienes en tu PC. Si no tienes, puedes empezar descargándolas en [[s1|Recopilar]].

=== Prepara las imágenes | w-ready

Pon en una carpeta entre 20 y 50 imágenes buenas de un mismo personaje((Es una recomendación. Para un personaje con 150 imágenes o menos se recomiendan 16 repeticiones por imagen.)). Usa solo imágenes que tengas permiso de usar.

=== Paso a paso | w-steps

1. En la primera pantalla, en ~~Empezar algo nuevo~~, pulsa ~~Elegir carpeta~~ y escoge la carpeta. Se salta la recopilación y vas a [[s2|2. Recortar]]. Los archivos originales no cambian.
2. En Recortar, arregla las imágenes con márgenes con ~~Recortar así~~. También puedes dejarlas y pulsar ~~Siguiente: Primera selección~~ abajo a la derecha.
3. En la [[s3|primera selección]], quita solo las imágenes inservibles con ~~Descartar (D)~~. Las que no pulses se conservan. Después pulsa ~~Siguiente: etiquetado~~.
4. En [[s4|Etiquetado]], pulsa ~~Añadir etiquetas~~ y espera. Luego pulsa ~~Siguiente: selección final~~.
5. En la [[s5|selección final]], comprueba que el nombre del personaje sea correcto y quita las imágenes raras. Pulsa ~~Siguiente: entrenamiento~~.
6. En la pantalla de [[s6|entrenamiento]], pon el ~~Nombre del LoRA~~ y en ~~Qué aprender~~ elige ~~Personaje~~. Deja el modelo base, la cantidad y la intensidad recomendados. Pulsa ~~Empezar a entrenar~~.
7. Cuando salga la primera muestra, comprueba que los colores no estén rotos y pulsa ~~Entrenar así~~.
8. Al terminar, en [[s7|7. Comparar y aprobar]] pulsa ~~Aprobar~~ en el guardado que te guste. Si instalaste los nodos, actualiza la lista de ComfyUI y aparecerá.

> Si tienes ComfyUI o un juego abiertos mientras entrenas, puede faltar memoria gráfica y la tarea se quedará en cola.

== Los siete pasos de FrameForge | ff

Los números de la izquierda son los pasos. ~~Artistas~~ es la primera pantalla y cada trabajo es una tarjeta((En la pantalla, un trabajo se llama "artista", aunque sea un conjunto de imágenes de un personaje.)). ~~Continuar~~ en una tarjeta te lleva al paso donde estabas. El botón grande de abajo a la derecha pasa al siguiente.

=== Igual en todas partes | common

- La barra superior muestra lo que está en marcha. Al pulsarla se abre ~~Tareas en curso~~, donde puedes ~~Detener~~ o ~~Quitar~~. Etiquetado, puntuación y entrenamiento van de uno en uno.
- ~~Abrir ComfyUI~~ arranca ComfyUI o abre su página.
- ~~Copiar información del error~~ prepara un texto para pegar al pedir ayuda. El nombre de usuario, las rutas, los datos de inicio de sesión y los nombres de artistas se ocultan solos.
- Si cierras la ventana, la recopilación y el etiquetado se detienen y podrás seguir después. Un LoRA que ya se está entrenando sigue entrenando.
- Para quitar un trabajo de la lista, pulsa ~~Quitar de la lista~~. Las imágenes se quedan y con ~~Reabrir~~ vuelve. ~~Eliminar definitivamente~~ lo manda a la papelera.

[shot: home | Artistas | Las tres formas de empezar y dos o tres tarjetas de trabajo]

=== Paso 1: Recopilar | s1

Empieza en ~~Empezar algo nuevo~~ de la primera pantalla con una de estas tres formas.

| Forma | Qué hace |
| ~~Descargar de una URL~~ | Pon un canal o vídeo de YouTube, o la dirección de un artista de pixiv, y pulsa ~~Empezar a descargar~~ |
| ~~Usar tus imágenes~~ | ~~Elegir carpeta~~ o ~~Elegir archivos~~. Vas directo a [[s2|Recortar]] |
| ~~Descargar de Danbooru~~ | Elige las ~~Etiquetas incluidas~~, orden, periodo, clasificación y cantidad, y pulsa ~~Empezar a descargar~~ |

**YouTube**: busca en los vídeos las distintas ilustraciones 2D y se queda solo con el mejor fotograma de cada una. En ~~Shorts iniciales~~ decides cuántos bajar; después solo se descargan los nuevos. Los vídeos para miembros no se pueden descargar.

**pixiv**: la primera vez, pulsa ~~Instalar~~ para el descargador (gallery-dl) e inicia sesión en el navegador que se abre. Puedes probar antes con ~~Solo 5 de prueba~~.

**Danbooru**: escribe unas letras en la casilla y elige en la lista de etiquetas que aparece. Lo más seguro es escribir el nombre en inglés. Si eliges un periodo puedes dejar la palabra clave vacía. En ~~Etiquetas excluidas~~ hay botones de grupo como ~~Excluir otros trajes~~. Aunque marques ~~Incluir NSFW~~, las imágenes de personajes infantiles se excluyen siempre.

> Respetar los derechos de las imágenes descargadas y las condiciones de cada sitio es responsabilidad tuya.

[shot: s1 | 1. Recopilar | Palabras clave de Danbooru, etiquetas excluidas, orden, periodo, clasificación y cantidad]

=== Paso 2: Recortar | s2

Recorta márgenes, divide en viñetas las imágenes largas como los webtoons y agrupa las imágenes iguales. Los originales no cambian. También puedes pasar sin hacer nada.

- Pestaña ~~Márgenes~~: la línea de puntos es el recorte sugerido. Usa ~~Recortar todo según lo sugerido~~, o ~~Recortar así~~ / ~~No recortar~~ en cada imagen.
- Pestaña ~~Imágenes largas~~: con ~~Dividir a mano~~ marca dónde cortar y pulsa ~~Dividir así~~. Al pulsar un trozo queda fuera del entrenamiento.
- Pestaña ~~Imágenes iguales~~: elige ~~Dejar solo la principal~~ o ~~Son imágenes distintas~~.

[shot: s2 | 2. Recortar | La pestaña de márgenes, el recuadro de puntos y el recorte a la derecha]

=== Paso 3: Primera selección | s3

Pulsa solo lo que quieras tirar. Lo que no pulses se conserva((En las descargas de YouTube, las imágenes que el programa da por seguras se conservan sin pulsar nada.)).

| Tecla | Qué hace |
| F | ~~Conservar (F)~~ |
| D | ~~Descartar (D)~~ |
| Z | ~~Deshacer (Z)~~ |
| Flechas | Moverse entre imágenes |
| Space | Ver en grande |

Si instalaste la puntuación de calidad, pulsa ~~Puntuar~~ para ver con ~~Menor puntuación primero~~. Usa la puntuación solo para ordenar.

[shot: s3 | 3. Primera selección | La cuadrícula y los botones Conservar y Descartar a la derecha]

=== Paso 4: Etiquetado | s4

A las imágenes conservadas se les ponen [[t-tag|etiquetas]] y [[t-caption|descripciones (caption)]]. Basta con pulsar ~~Añadir etiquetas~~. Si hay un entrenamiento en marcha, espera en la cola hasta que termine.

Para corregir etiquetas, selecciona imágenes y pulsa ~~Quitar~~ o ~~Añadir~~. Se guarda al momento.

[shot: s4 | 4. Etiquetado | La cuadrícula y la pantalla para añadir y quitar etiquetas]

=== Paso 5: Selección final | s5

Decide qué imágenes entran en el entrenamiento. Las dudosas se juntan en ~~Revisar primero~~; para los personajes sin nombre, escribe el nombre una vez en ~~Grupos sin nombre~~ y se aplica a todo el grupo. Con ~~Ver proporciones~~ ves las franjas de edad y los personajes más frecuentes.

| Tecla | Qué hace |
| D | ~~Pensándolo mejor, floja (D)~~. Queda en el registro de tus gustos |
| R | ~~Para equilibrar (R)~~. No queda registrado |
| F | ~~Volver a incluir (F)~~ |
| G | ~~Bien (G)~~ |
| 1 a 4 | Elegir la franja de edad |

> Las imágenes para adultos de personajes infantiles se excluyen siempre.

[shot: s5 | 5. Selección final | La pestaña Revisar primero y los botones de la derecha]

=== Paso 6: Entrenamiento | s6

Elige el ~~Modelo base~~ (Anima, Illustrious, SDXL, Pony), ~~Qué aprender~~ (estilo o personaje), la ~~Cantidad de entrenamiento~~ y la ~~Intensidad~~. Ya vienen rellenos los valores recomendados según tu número de imágenes; puedes entrenar así tal cual.

- Para un personaje, las etiquetas activadas en ~~Rasgos ligados al nombre~~ se quitan de las descripciones, para que solo con el nombre salga ese aspecto.
- Con ~~Ver la primera imagen antes de empezar~~ activado, antes de entrenar dibuja una y espera. Desactívalo si te vas enseguida.
- En cada guardado sale una [[t-sample|muestra]]. Puedes ~~Pausar~~ o ~~Terminar aquí~~. Si se corta, sigue con ~~Reanudar~~.

:::fold Número de imágenes y cantidad recomendados
| Base | Estilo: funciona bien con | Personaje: funciona bien con |
| Anima | 100 o más | 20 a 50 |
| Illustrious, SDXL, Pony | 50 o más | 20 a 50 |

La pantalla calcula la cantidad recomendada según tus imágenes. Para un personaje con 150 imágenes o menos son 16 repeticiones por imagen.
:::

:::fold ¿Cuánto tarda?
El tiempo aparece debajo de ~~Cantidad de entrenamiento~~. Toma como referencia una RTX 5080 e incluye dibujar las muestras en cada guardado.
:::

Si el estilo no ha calado lo suficiente, vuelve a entrenar en ~~Fuerte~~; si las imágenes se estropean o salen todas iguales, en ~~Suave~~.

[shot: s6 | 6. Entrenamiento | Los cuatro grupos de ajustes y el botón Empezar a entrenar]
[shot: s6-run | 6. Entrenamiento | La barra de progreso y las muestras durante el entrenamiento (datos de ejemplo)]

=== Paso 7: Comparar y aprobar | s7

A la izquierda está el ~~Original~~ y hacia la derecha los guardados con más entrenamiento. Elige uno cuya cara y ropa se parezcan al original sin estropearse((Más entrenamiento no siempre es mejor.)).

- ~~Aprobar~~: envía ese guardado a la lista de ComfyUI. Si instalaste los nodos, aparece en la carpeta ~~FrameForge~~ dentro de ComfyUI.
- ~~Conservar los elegidos y descartar el resto~~, ~~Descartar este LoRA entero~~: los archivos descartados se recuperan desde la papelera de Windows.
- ~~Dar por terminado~~: lo pasa a los trabajos terminados, al final de la lista de artistas.

[shot: s7 | 7. Comparar y aprobar | La columna original, las de guardados y el botón Aprobar (datos de ejemplo)]

== Frame Search | fs

Un programa hermano que muestra en un ranking los personajes que más se dibujan. Abre ~~Frame Search~~ desde el menú Inicio. Si no lo instalaste, vuelve a ejecutar el instalador y actívalo.

1. Elige la pestaña ~~Danbooru~~ o ~~pixiv~~.
2. Elige el periodo: ~~1 día~~, ~~3 días~~, ~~1 semana~~, ~~1 mes~~ o ~~Siempre~~. pixiv no tiene 3 días ni Siempre.
3. Si no hay lectura o es antigua, lee solo. Tarda unos minutos. Para actualizar, pulsa ~~Volver a leer~~.
4. Pulsa ~~Traer de Danbooru~~ en un personaje que te guste y su etiqueta pasa a la casilla de palabras clave de FrameForge. La descarga la empiezas tú en FrameForge.

En ~~Más~~ hay cifras de referencia, como el número de imágenes subidas. Desactiva ~~Ocultar personajes que representan al jugador (Sensei, Comandante…)~~ para verlos también.

> La cifra de X (Twitter) es el número de imágenes de Danbooru cuya fuente es x.com. No es una medida exacta de popularidad.

[shot: fs | Frame Search | Una pantalla de ranking con varias tarjetas (datos de ejemplo)]

== Frame Brush (ComfyUI) | brush

Un conjunto de nodos para escribir etiquetas en casillas, apilar LoRA y generar imágenes dentro de [[t-comfy|ComfyUI]]. Se instalan si activas ~~Nodos de FrameForge para ComfyUI~~ al [[install|instalar]].

=== Cómo abrirlo | b-open

1. Reinicia ComfyUI.
2. En el menú ~~Flujo de Trabajo~~ abre ~~Explorar plantillas~~ y elige ~~Frame Brush (4in1)~~ en ~~ComfyUI-FrameForge~~((Los nombres del menú pueden variar un poco según la versión de ComfyUI.)).

La primera vez trae un ejemplo de 2B (NieR: Automata) y la lista de LoRA vacía. Puedes escribir encima del texto de las casillas. En una prueba con una imagen por modelo (semilla 42), Anima, IL y Pony dibujaron una 2B reconocible y el SDXL 1.0 original no.

=== Qué hace cada nodo | b-nodes

| Nodo | Qué hace |
| ~~Brush Prompt~~ | Escribes las etiquetas de ~~Positivo~~ y ~~Negativo~~ en casillas. Carga combinaciones guardadas desde ~~📐 Planos~~ |
| ~~Brush LoRA~~ | Apila LoRA con ~~+ Añadir LoRA~~ y ajusta su fuerza. Los LoRA aprobados también aparecen aquí |
| ~~Brush Imagen~~ | ~~▶ Dibujar~~ (Ctrl+Enter). Ajusta semilla y tamaño; si te gusta, ~~📐 Guardar plano~~ |
| ~~Brush Laboratorio XY~~ | Dibuja una tabla variando CFG, pasos, LoRA, etc. (hasta 64 imágenes) |
| ~~Brush Coreano~~ | Convierte una escena escrita en coreano en frases en inglés y las pone en la casilla positiva |

- ~~Ampliar a 4K~~, hires y ~~Re-estilo~~ aparecen bajo la imagen según su tipo. ~~Re-estilo~~ solo funciona con imágenes de IL, Pony y SDXL.
- ~~Brush Coreano~~ necesita un modelo de traducción aparte. La primera vez que lo pulses te dice qué archivos bajar y dónde ponerlos((El modelo predeterminado ocupa unos 5,2 GB.)).

- Las etiquetas y valores recomendados con los que empieza cada modelo están en [[quality|etiquetas de calidad por modelo]].

[shot: brush | Frame Brush (4in1) en ComfyUI | Los nodos de prompt e imagen y Brush-chan]

== Etiquetas de calidad por modelo | quality

Las etiquetas de calidad se ponen delante para obtener imágenes más limpias. Abajo está lo que Frame Brush rellena al principio para cada modelo. En ~~Brush Prompt~~ son la casilla ~~Calidad~~ de ~~Positivo~~ y la casilla ~~Básico~~ de ~~Negativo~~, plegadas al principio. Al cambiar de modelo arriba en ~~Brush Imagen~~, cambian también las dos. Para usarlas en otro sitio, pulsa ~~Copiar~~.

=== Anima | q-anima

[copy: Positivo | masterpiece, best quality, score_7]
[copy: Negativo | worst quality, low quality, score_1, score_2, score_3, blurry, jpeg artifacts, text, speech bubble]

| Pasos | CFG | Sampler (scheduler) |
| 30 | 4,5 | er_sde (sgm_uniform) |

- Conviene saber: las etiquetas van en minúsculas y con espacios, y las de artista empiezan por @.
- La [[https://huggingface.co/circlestone-labs/Anima|guía oficial]] difiere un poco. Añade safe al positivo y en el negativo pone artist name y chromatic aberration en lugar de text y speech bubble. De 30 a 50 pasos, CFG de 4 a 5.
- Algunos usuarios dicen que etiquetas como score_7 cambian el estilo. Si no te gusta el estilo, prueba a quitarla.

=== Illustrious (IL) | q-il

[copy: Positivo | masterpiece, best quality]
[copy: Negativo | worst quality, bad quality, low quality, lowres, bad anatomy, bad hands, text, speech bubble, signature, watermark]

| Pasos | CFG | Sampler (scheduler) |
| 30 | 6 | euler_ancestral (normal) |

- Conviene saber: alargar mucho las etiquetas de calidad y negativas puede dejar la imagen borrosa.
- La [[https://civitai.com/models/827184|guía oficial]] de WAI-illustrious añade amazing quality al positivo y usa un negativo más corto: bad quality, worst quality, worst detail, sketch, censor. CFG de 5 a 7; la v17 usa de 15 a 30 pasos.

=== Pony | q-pony

[copy: Positivo | score_9, score_8_up, score_7_up, source_anime]
[copy: Negativo | score_4, score_5, score_6, worst quality, low quality, bad anatomy, text, speech bubble, signature, watermark]

| Pasos | CFG | Sampler (scheduler) |
| 28 | 7 | euler_ancestral (normal) |

- Conviene saber: Pony necesita las etiquetas score para rendir bien. Palabras como masterpiece no hacen falta.
- La [[https://civitai.com/models/257749/pony-diffusion-v6-xl|guía oficial]] escribe también score_6_up, score_5_up y score_4_up en el positivo, y dice que casi nunca hacen falta etiquetas negativas. 25 pasos, Euler a, clip skip 2. ComfyUI ya lee los modelos de la familia SDXL como con clip skip 2, así que no hay que cambiar nada.
- Poner score_4, score_5, score_6 en el negativo no viene de la guía oficial; es costumbre entre usuarios.

=== SDXL | q-sdxl

[copy: Positivo | anime illustration, best quality]
[copy: Negativo | worst quality, low quality, lowres, bad anatomy, bad hands, text, signature, watermark]

| Pasos | CFG | Sampler (scheduler) |
| 30 | 6 | dpmpp_2m (karras) |

- Conviene saber: el modelo SDXL original no es solo de anime, por eso se pone anime illustration en el positivo.
- La [[https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0|página oficial]] no da etiquetas de calidad, negativas, CFG ni sampler recomendados. Las etiquetas de arriba las decidió el programa, y negativas así son habituales entre usuarios.

== Problemas frecuentes | stuck

:::fold La instalación no terminó
Pulsa ~~Instalación de FrameForge (repetir)~~ en el menú Inicio. Sigue desde donde se quedó. Comprueba también el espacio libre y la conexión. Si la instalación falla, la última pantalla lo dice y los detalles quedan en setup.log, en la carpeta de instalación.
:::

:::fold Dice que falta memoria
Cierra los programas que usan mucha memoria, como ComfyUI o juegos, y vuelve a pulsar. Sigue donde estaba. El entrenamiento baja a un ajuste que ahorra memoria y continúa. Va algo más lento, pero el resultado es el mismo.
:::

:::fold No hay espacio en disco
Libera espacio y vuelve a pulsar. Puedes descartar los LoRA que no uses en el [[s7|paso 7]].
:::

:::fold El botón Empezar a entrenar no responde
Comprueba que haya imágenes para entrenar y que el archivo del modelo base esté listo. Si dice ~~Aún no está listo~~, vuelve a ejecutar el [[setup|instalador]] y activa ~~Entrenamiento de LoRA (Anima)~~, o ejecuta una vez ~~train_setup.bat~~ en la carpeta del programa. Para otras familias, pulsa ~~Descargar original (7 GB)~~ o ~~Elegir mi archivo~~.
:::

:::fold Falla la descarga de YouTube
Los vídeos para miembros no se pueden descargar. Si descargas mucho en poco tiempo, YouTube puede bloquearte un rato. Inténtalo más tarde.
:::

:::fold Dice que no encuentra ComfyUI
Arranca ComfyUI tú y vuelve a pulsar ~~Abrir ComfyUI~~.
:::

:::fold Un LoRA aprobado no aparece en ComfyUI
Actualiza la lista de ComfyUI o reinícialo. Si no activaste los nodos al instalar, vuelve a ejecutar el [[setup|instalador]] y activa ~~Nodos de FrameForge para ComfyUI~~ para conectarlo.
:::

:::fold Una ventana mostró un error
Pulsa ~~Copiar información del error~~ y pégalo en tu consulta. Lo que estaba guardado sigue ahí.
:::

== Glosario | terms

=== LoRA | t-lora
Un archivo pequeño que añade un estilo o un personaje concreto a una IA de imágenes ya existente.

=== Entrenamiento | t-bake
Enseñar un LoRA. La tarjeta gráfica trabaja mucho rato. → [[s6|6. Entrenamiento]]

=== Modelo base, checkpoint | t-base
El archivo grande de IA de imágenes al que se añade el LoRA. Un LoRA entrenado para una base solo funciona bien en la misma familia.

=== Anima | t-anima
El modelo base predeterminado de FrameForge. El modelo y los LoRA hechos con él son para uso no comercial. Las imágenes que generes sí pueden usarse comercialmente.

=== Etiqueta (tag) | t-tag
Una palabra corta que dice qué hay en la imagen, como ~~1girl~~ o ~~smile~~. Sigue el sistema de etiquetas de Danbooru.

=== Descripción (caption) | t-caption
El conjunto de etiquetas que acompaña a cada imagen. La IA lo lee al entrenar.

=== LoRA de estilo, LoRA de personaje | t-character
El de estilo aprende una forma de dibujar; el de personaje, el aspecto de una persona.

=== Muestra | t-sample
Una imagen que se dibuja una y otra vez con las mismas etiquetas durante el entrenamiento para ver cuánto ha calado.

=== Guardado | t-save
Un LoRA guardado a mitad del entrenamiento. Se comparan en el paso 7.

=== ComfyUI | t-comfy
Un programa aparte que ejecuta IA de imágenes. No se instala con FrameForge.

=== Danbooru | t-danbooru
Un sitio de imágenes con etiquetas bien organizadas.

== Para expertos (puedes saltarlo) | adv

Capítulo para quien tenga curiosidad por las tripas del programa. No hace falta para usarlo. Cada número indica de dónde sale: {m} medido por nosotros, {c} escrito en el programa 1.0.1, {o} publicado por sus creadores. Las velocidades se midieron solo en una RTX 5080 16GB; no se dan las de otras tarjetas.

=== Cómo se fijan los valores recomendados | adv-steps

Un LoRA aprende según los pasos totales, no según las veces que ve una imagen. **Pasos totales = número de imágenes × repeticiones por imagen**. El programa divide un objetivo de pasos entre el número de imágenes para fijar las repeticiones, sin pasar de un tope. Un LoRA de personaje con 150 imágenes o menos usa 16 repeticiones por imagen. {c}

| Modelo | Estilo: pasos objetivo / tope de repeticiones / intensidad | Personaje: pasos objetivo / tope de repeticiones / intensidad |
| Anima | 8.000 / 20 / Fuerte | 1.500 / 60 / Fuerte |
| Illustrious | 8.000 / 60 / Normal | 2.000 / 60 / Normal |
| SDXL | 8.000 / 60 / Normal | 2.000 / 60 / Normal |
| Pony | 3.500 / 60 / Fuerte | 2.000 / 60 / Fuerte |

La intensidad es la tasa de aprendizaje. {c}

| Modelo | Suave | Normal | Fuerte |
| Anima | 0,00002 | 0,00005 | 0,0001 |
| Illustrious, SDXL | 0,00005 | 0,0001 | 0,0003 |
| Pony | 0,0001 | 0,0002 | 0,0004 |

:::fold ¿Por qué aprende más suave hacia el final?
Anima sube despacio la tasa al principio (hasta 100 pasos), la mantiene y en los últimos dos quintos la baja a una décima. La familia SDXL la sube durante la primera veinteava parte y luego la baja suavemente (cosine) hasta el final. {c}
:::

:::fold ¿Cuándo se hacen las muestras y los guardados?
Con 10 repeticiones o menos, cada media vuelta; con 20 o menos, cada vuelta; con más, de modo que no haya más de 20 guardados en total. {c}
:::

:::fold ¿Qué es un LoRA con -average en el nombre?
Un promedio de los guardados intermedios que pesa más los últimos. Cerca del 90 % viene del último cuarto. No se crea con menos de 4 guardados. {c}
:::

:::fold ¿Cuánto se puede confiar en estas recomendaciones?
El valor de estilo de Anima se comprobó con un solo LoRA y el tope de 20 repeticiones es aproximado. El valor de personaje de Anima reúne cinco textos de otras personas. La familia SDXL solo se entrenó hasta 1.002 pasos, así que tiene menos base que Anima, y el SDXL original es el que menos. {c} Mira los resultados y ajusta.
:::

:::fold Otros valores fijos
El tamaño del LoRA (rank) es 32; alpha es 32 en Anima y 16 en la familia SDXL. Resolución de entrenamiento 1024, una imagen cada vez (batch 1), AdamW8bit, bf16, semilla 42. Anima entrena dejando vacío el 5 % de las descripciones. {c}
:::

=== Memoria gráfica | adv-vram

Al elegir 8 GB, 12 GB o 16 GB o más en ~~Tarjeta gráfica~~, los ajustes cambian así. Los de 8 y 12 GB no se han probado en tarjetas de ese tamaño. La "memoria libre" es la que el programa calcula que necesita antes de empezar. {c}

| Opción | Anima | Familia SDXL |
| 16 GB o más | Por defecto. Unos 11.000 MB libres, muestras 1152×1728 | Por defecto. Unos 10.500 MB libres, muestras 832×1216 |
| 12 GB | Ahorro de memoria nivel 1. Unos 8.500 MB, muestras 832×1216 | Por defecto. Unos 10.500 MB, muestras 832×1216 |
| 8 GB | Ahorro nivel 2 (mueve parte a la memoria del PC). Unos 6.500 MB | Ahorro de memoria (fp8). Unos 7.200 MB, muestras 640×960 |

:::fold ¿Qué pasa si falta memoria durante el entrenamiento?
Si solo falla una muestra, se redibuja más pequeña o se salta y el entrenamiento sigue. Si se detuvo, puedes continuar con un ajuste que ahorre más. Si aún no hay ningún guardado, como último recurso el tamaño del LoRA baja a 16 y la resolución a 768. {c}
:::

=== Cuándo se usa la tarjeta gráfica y cuánto tarda | adv-time

| Tarea | Tarjeta gráfica |
| Recopilar, recortar márgenes | No se usa {c} |
| Distinguir las escenas dibujadas en vídeos | No se usa {c} |
| Etiquetado | Se usa si hay NVIDIA {c} |
| Puntuación de calidad | Se usa si hay NVIDIA {c} |
| Entrenamiento y muestras | Requiere NVIDIA {c} |

Etiquetado, puntuación y entrenamiento esperan en una sola cola y van de uno en uno; nunca dos a la vez. {c}

| En una RTX 5080 16GB | Anima | Familia SDXL |
| Un paso | unos 1,19 s {m} | unos 0,78 s {m} |
| Una muestra | unos 47 s {m} | unos 8 s {m} |
| Archivo LoRA terminado | unos 92 MB {m} | unos 170 MB {m} |

El tiempo estimado de la pantalla de entrenamiento también toma esta tarjeta como referencia. Crece con el número de muestras.

:::fold ¿Cuánto disco hace falta?
El programa ocupa unos 3,3 GB, el entrenamiento añade unos 13 GB, la puntuación unos 1,4 GB (unos 6 GB de descarga al instalar) y cada modelo base adicional unos 7 GB. Durante el entrenamiento se guardan estados para reanudar, de unos 300 MB cada uno, como máximo los dos últimos, y se borran al terminar. {c}
:::

=== Etiquetas, duplicados, orden de Danbooru | adv-tags

| Elemento | Valor |
| Puntuación para que el etiquetador ponga una etiqueta general | 0,35 o más {c} |
| Puntuación para que ponga el nombre de un personaje | 0,95 o más {c} |
| Puntuación mínima que se guarda | 0,05 {c} |
| Misma imagen en un vídeo | si el 70 % o más de una pantalla está contenido en la otra {c} |
| Escenas vecinas consideradas iguales | si difieren menos del 2 % {c} |

:::fold Reglas para añadir etiquetas a las de Danbooru
Las imágenes con menos de 20 etiquetas del sitio se completan hasta 20. Con 20 o más, solo se añade hasta el 30 % del número de etiquetas del sitio. No se añade nada por debajo de 0,35, y si ya hay una etiqueta que debe ser única, como el largo o color del pelo, no se añade otra. Los cuatro números se pueden cambiar en la ventana del programa. {c}
:::

:::fold ¿Qué orden usa la popularidad de Danbooru?
El programa descarga primero por el orden popular de Danbooru (order:rank) y, si no basta, sigue por puntuación del último año y luego de siempre. Si fijas un periodo, se salta el de un año. {c} El orden popular combina puntuación y hora de subida y abarca las imágenes de los últimos 2 días. **Valor = log3(puntuación) + (hora de subida − 2005-05-24) ÷ 35.000 segundos**. [[https://github.com/danbooru/danbooru/blob/master/app/models/post.rb|Código de Danbooru]] {o}
:::

:::fold Algunas imágenes de Danbooru no se descargan
Sin iniciar sesión solo se pueden pedir dos etiquetas, así que se pide por la más rara y el resto se filtra después de descargar. Las imágenes para adultos de personajes marcados como niños se excluyen siempre, sin interruptor para desactivarlo. {c}
:::

=== Dónde están los archivos | adv-files

Dentro de la carpeta de instalación. {c}

| Carpeta / archivo | Contenido |
| artists | Registros y elecciones de cada trabajo (artista) |
| datasets | Imágenes y descripciones preparadas para entrenar |
| loras / nombre | Archivo final, guardados intermedios, sample (muestras), train.log |
| loras_approved | LoRA aprobados. ComfyUI lee de aquí |
| models, trainer | Modelos descargados y herramientas de entrenamiento |

=== Preguntas frecuentes | adv-qa

:::fold Quiero cambiar yo los ajustes de entrenamiento
En pantalla puedes cambiar repeticiones, intensidad, tarjeta gráfica y etiquetas de muestra. El resto no tiene archivo de ajustes: está en train.py (la parte options) y recipes.py, en la carpeta de instalación. Editarlos puede impedir entrenar, y reinstalar los restaura. {c}
:::

:::fold Cerré la ventana o se apagó el PC entrenando
Al cerrar la ventana el entrenamiento sigue. Si se detuvo o se apagó el PC, pulsa ~~Reanudar~~. Continúa desde el último guardado, o desde el principio si aún no había ninguno. Mientras entrena se evita que el PC entre en suspensión. {c}
:::

:::fold ¿Dónde miro si hay un error?
~~Copiar información del error~~ copia de una vez la tarjeta gráfica, el paso en que estabas y los últimos errores. Correos, nombres de usuario, nombres de artista y textos que parezcan tokens se ocultan. Léelo antes de pegarlo. El registro del entrenamiento es train.log, dentro de loras. {c}
:::

:::fold ¿Toca los archivos de ajustes de ComfyUI?
Al instalar los nodos se añade una entrada de FrameForge a extra_model_paths.yaml. El original se conserva una vez como extra_model_paths.yaml.before-frameforge, y al desinstalar solo se quita esa entrada. {c}
:::

:::fold Si desinstalo, ¿se borran mis imágenes y LoRA?
No. Imágenes, datos de entrenamiento, LoRA y ajustes se quedan. Al desinstalar pregunta aparte si borrar los modelos descargados. Los modelos base de Illustrious, Pony y SDXL se conservan. {c}
:::
`,
};
