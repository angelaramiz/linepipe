# Contexto de LinePipes

## Qué es

LinePipes es un mod de tuberías para **Minecraft 1.20.1 (Forge 47.4.10)** donde la tubería no solo
transporta objetos: **decide a qué estación de la línea va cada uno**. La versión actual es la
**1.3.2** (ver `CHANGELOG.md`).

La idea es la de una línea de ensamblaje: un mismo ramal alimenta varias estaciones y cada objeto
va a la que le toca. Si una estación se llena, el objeto sigue buscando otra; si ninguna lo acepta,
no sale de la fuente.

## De dónde viene

Este repo nace dentro del proyecto de investigación **Mod Pipes** del espacio de trabajo local:

1. Primero se estudiaron mods de referencia de Minecraft 1.20.1: BuildCraft Community Edition,
   Classic Pipes (J4gm) y Pretty Pipes (Ellpeck). El detalle está en `REFERENCIAS.md`.
2. Se probó a cargar BuildCraft CE 8.0.34 para Forge 1.20.1 en un servidor de prueba, y se compiló
   Classic Pipes 1.1.7 para Forge 1.20.1 como referencia.
3. Se hizo un primer prototipo mínimo propio en Fabric 1.20.1 (`Mod Pipes 0.1.0`, fuera de este
   repo): una tubería de cobre que solo movía objetos de un cofre a otro.
4. LinePipes es el prototipo propio para **Forge 1.20.1** que añade el despacho: en lugar de una
   tubería por función, una sola red con varias salidas ordenadas y filtrables.

Los repositorios de referencia no se copian en este repo; solo se documentan como contexto y
enlaces en `REFERENCIAS.md`.

## Decisiones de diseño

- **Liquidos multi-canal (H6-F1, 1.2.0).** Las tuberias de liquidos (`<metal>_liquid_line_pipe[_2x|_4x|_8x|_16x]`, 4 metales x 5 grosores, Tier 1-5; 16x exclusivo de liquidos) tienen canales independientes segun el grosor (1, 2, 4, 6 y 9) que nunca mezclan fluidos, usan la misma red, flechas, mismo metal, Adaptador con tope del grosor minimo (caudal y canales efectivos, incluido 8x-16x) y puertos que las de items, integrándose con `ForgeCapabilities.FLUID_HANDLER`. Sin puerto no conectan a tanques. Incluyen tanque de prueba `linepipes:test_tank` (4 x 16 000 mB), filtros de fluido editables con cubeta o `/linepipes fluidfilter`, nombres con Tier en 3 idiomas y HUD opcional de Jade con canales exactos del grosor, `Canales en uso: X/max`, fluido y mB (vacios resumidos en 1 linea en 8x/16x). Los canales de NBT antiguo que exceden el grosor quedan dormidos y preservados sin exponerse. En 3D el 1x conserva el tubo legado con marco, cristal y sello verde; de 2x a 16x cada tramo es una carcasa continua con una ventana grande de vidrio transparente y marco metalico perimetral por cada cara lateral (sin travesanos ni subdivisiones), sello slime perimetral, una flecha de flujo por cara y canales internos azulados visibles en rejilla 2x1/2x2/3x2/3x3 (2x 9,4x4,2; 4x 9,4x9,4; 8x 14,6x9,4; 16x 14,6x14,6 px); bocas oscuras solo en puntas libres, puertos o Adaptador (tapas sin cambios), uniones continuas porque las bocas de los brazos van rehundidas 0,53 px. 388 modelos de liquidos, iconos de cubo con rejilla frontal y vidrio lateral con marco, y formas de colision propias.
- **Una sola pieza por cara.** Cada cara del tubo es un puerto de conexión configurable (no hay una
  tubería distinta para extraer, otra para insertar, otra para filtrar).
- **El puerto es un item aparte de la tubería.** Desde la 0.3.0, `linepipes:port` se instala en una
  cara del tubo junto a un inventario; sin puerto, esa cara no intercambia nada y desde la 0.8.4
  tampoco tiene brazo, socket ni hitbox hacia el contenedor (`CONNECTIONS=false`): la tubería solo
  se conecta con otras tuberías del mismo tier y con contenedores a través de un puerto instalado.
  Instalar el puerto recalcula `CONNECTIONS` (y limpia `Disconnected` de esa cara); quitarlo devuelve
  la cara a `CONNECTIONS=false` si toca un contenedor. Desde la 0.7.0 cualquier puerto
  de los 4 tiers (cobre, hierro, oro, netherita) se instala en cualquier tubería y la GUI muestra la
  cuadrícula exacta de su tier (1×3, 2×3, 3×3 o 3×5), con el tier y la velocidad efectiva en el
  subtítulo; en Inserción añade los controles de prioridad y orden.
- **Las flechas dirigen el flujo y el modo del puerto.** Cada brazo lleva una flecha `in` (entra a
  la unión) u `out` (sale de la unión). Los objetos solo pasan entre dos tubos si las flechas
  continúan el mismo sentido. En una cara con puerto instalado, `in` es modo Extracción (banda
  ámbar activa) y `out` es modo Inserción (banda azul activa); la llave gira la flecha y cambia el
  modo al instante, y pausado se ve gris con aspa. Desde la 0.8.3 una tubería nueva nace orientada
  según se coloca: la cara que toca el bloque anterior (tubería del mismo tier o inventario) queda
  en `in` y el resto en `out`; si el bloque anterior no conecta, las seis nacen en `out`. Las
  flechas ya orientadas no se reescriben al cambiar vecinos ni al recargar; si el bloque anterior
  es un inventario sin puerto, esa cara nace `in` aunque el brazo esté oculto hasta instalar el
  puerto. Con `Shift + clic derecho` y la llave, una cara entre tuberías del mismo tier se
  desconecta o reconecta a mano (y la opuesta a la vez); con puerto instalado, la llave agachada
  sigue quitando el puerto. Una cara hacia un contenedor sin puerto nunca se conecta a mano.
- **Configuración en el bloque.** Modos, prioridad, orden, reglas, flechas, puertos, filtros y
  caras desconectadas a mano se guardan en el propio bloque (`Ports`, `PortFilters`, `Disconnected`,
  flechas en el blockstate) y sobreviven a recargar el mundo.
- **Tiers y ritmo de fábrica.** Cuatro tiers de tubería y puerto: cobre 1 ítem/ciclo (2/s, 3 slots),
  hierro 4 (8/s, 6 slots), oro 16 (32/s, 9 slots) y netherita 32 (64/s, 15 slots). Un ciclo cada 10
  ticks (medio segundo) por red; solo conectan tuberías del mismo tier y cada red reparte su
  presupuesto en round-robin entre sus fuentes activas, siempre limitado por el tier más bajo entre
  tubería, puerto fuente y puerto destino.
- **Backpressure.** Si ninguna salida acepta un objeto, no se saca nada de la fuente; no se tiran
  objetos al piso ni se pierden.
- **Compatibilidad por comandos.** `/linepipes info`, `run`, `mode`, `priority`, `order`, `filter`,
  `mark`, `arrow`, `port` y `recipes` permiten configurar y diagnosticar sin abrir la pantalla.
- **Marcador de puerto opcional.** `linepipes:port_marker` sobre un inventario fuerza Entrada o
  Salida en las caras con puerto que lo toquen; la flecha sigue decidiendo si el objeto entra o
  sale físicamente. La interfaz del puerto tiene prioridad y borra la marca antigua al
  activar/pausar el puerto.

## Recorrido de versiones

| Versión | Fecha | Qué aportó |
|---|---|---|
| `0.1.0` | 2026-12-12 | Primera versión jugable: red de tuberías, modos de cara, prioridad, demanda, orden, distancia, filtros por objeto/etiqueta/mod y comandos. |
| `0.2.0` | 2026-12-27 | Flechas que dirigen el flujo, llave de tubería, puerto de conexión con interfaz y filtros, marcador de puerto, recetas, texturas de cobre mate, pestaña creativa y JEI, ritmo de 1 objeto por ciclo. |
| `0.3.0` | 2026-12-27 | El puerto pasa a ser el item `linepipes:port` instalable y desinstalable; sin puerto instalado no hay flujo; comandos `port ... install|remove`; receta e icono del puerto. |
| `0.3.1` | 2026-12-27 | Romper en creativo no duplica puertos ni filtros; `port ... clear` y `remove` devuelven los objetos al suelo; el despacho prueba los siguientes destinos válidos y el espacio libre se valida por casilla. |
| `0.4.0` | 2026-12-27 | El puerto instalado se dibuja sobre el tubo con collar de cobre e indicador de modo (`extract`/`insert`/`both`/`off`); inventario sin puerto muestra boca oscura; estado visual `Visuals` sincronizado con `getUpdateTag`/`getUpdatePacket` y `sendBlockUpdated`. |
| `0.4.1` | 2026-12-27 | Caché de red por dimensión, distancia desde la fuente, resiliencia con chunks descargados y límite de 4096 tubos por componente. |
| `0.4.2` | 2026-12-27 | Cofres dobles como un solo inventario, hornos por cara, tolvas con backpressure y correcciones de drops en creativo. |
| `0.5.0` | 2026-12-27 | GUI del puerto con cara e inventario visible, shift-clic del inventario a filtros, botones de prioridad y orden, y quitar puerto agachado lo devuelve al inventario. |
| `0.5.1` | 2026-12-27 | Traducción `es_mx`, limpieza de marcas huérfanas al romper o reemplazar inventarios, `mods.toml` actualizado y documentación sin contraseña RCON en texto plano. |
| `0.6.0` | 2026-12-27 | Corrección crítica del render del puerto por `Direction` (sin `ordinal()`); modo por flecha (`in`=Extracción ámbar, `out`=Inserción azul, pausado gris con aspa); GUI única según el modo activo con layout de ancho completo, elipsis en el encabezado, filtros separados conservados y drops sin pérdida; pruebas `test_v060.py` y `check_models.py` con validación de caras. |
| `0.7.0` | 2026-12-27 | Cuatro tiers de tuberías y puertos (cobre/hierro/oro/netherita) con velocidad 2/8/32/64 ítems/s y filtros de 3/6/9/15 slots; conexión solo entre tuberías del mismo tier, presupuesto compartido por red y límite por el tier más bajo; `PortTiers` en NBT con migración 0.6.0→cobre; drops exactos por tier; renderer con collar por tier; GUI única con cuadrícula por tier y velocidad efectiva; recetas, loot tables, idiomas y `test_v070.py`. |
| `0.7.1` | 2026-12-27 | Hotfix visual tras QA en `runClient`: iconos `iron_port.png`, `gold_port.png` y `netherite_port.png` regenerados como PNG RGBA válidos (píxel transparente de 4 bytes en `gen_tiers.py`); `check_models.py` decodifica todos los PNG bajo `textures/` (CRC, zlib, filtros y píxeles); 3 px más de aire vertical bajo el título en `PortScreen`. |
| `0.7.2` | 2026-12-28 | Iconos 16×16 aprobados por Angel para las 4 tuberías y los 4 puertos en `textures/item/`; los modelos de ítem de tubería pasan a `minecraft:item/generated` con `layer0` propio y `check_models.py` valida modelos e iconos con decodificación PNG completa; el bloque 3D no cambia. |
| `0.8.0` | 2026-12-28 | Rediseño 3D de las tuberías de los 4 tiers estilo Thermal/Pipez: marco metálico del tier con ventana de vidrio al centro (núcleo de 13 elementos, brazos de 9), 20 PNG 16×16 opacos con `*_frame.png` y 52 modelos de referencia copiados tal cual; `check_models.py` valida la nueva geometría, decodifica los `*_frame.png` y comprueba que no haya caras coplanares solapadas; render sólido, colisión, blockstates, iconos de ítem y `PipePortRenderer` sin cambios. |
| `0.8.1` | 2026-12-28 | Ventanas de vidrio transparente estilo cristal vanilla (`minecraft:cutout`): 8 PNG nuevos `*_core.png` y `*_arm.png` (alpha 0/255, destellos y flecha legible) y 52 modelos con `render_type`; sin cambios de geometría, blockstates, colisión, iconos ni renderizador. `check_models.py` exige `render_type`, alpha 0/255 con ambos tipos de píxel en las ventanas y alpha 255 en marco, tapa y boca. |
| `0.8.2` | 2026-12-28 | Tuberías más delgadas (~5 px con marco, postes 5.45..10.55) con `VoxelShape` y puertos proporcionados (collar 5.15..10.85, banda 4.85..11.15, boca 5.10..10.90); 52 modelos nuevos copiados tal cual (solo cambian `from`/`to`). `PipePortRenderer` dibuja `BANDS` con `drawBandBox(..., Direction port)` y rotación cíclica `k` explícita por `Direction` (sin `ordinal()`) para que la flecha siga el eje del tubo: 24/24 caras laterales correctas y tapas intactas. `check_models.py` OK 2726 con vidrio `[6,6,6]`..`[10,10,10]`; nuevo `test_v082.py` (23 comprobaciones). |
| `0.8.3` | 2026-12-28 | Triángulo puro (sin palito) en las 4 texturas `*_arm.png` y en los indicadores `port_indicator_extract/insert.png` (6 PNG verificados byte a byte; modelos, UV, blockstates, `PipePortRenderer` y tabla `k` sin cambios). `PipeBlock.getStateForPlacement` orienta la cara contra el bloque anterior en `in` (y el resto en `out`) al colocar, para tender la línea sin corregir a mano; los refrescos de conexiones no reescriben flechas. `Shift + clic derecho` con `pipe_wrench`: si la cara/brazo objetivo tiene puerto lo quita como antes; si no, alterna la desconexión manual (`Disconnected[6]` en NBT, `CONNECTIONS=false`, simétrica con la vecina del mismo tier, sin flujo, con mensaje y sonido), y `targetArm` incluye las caras desconectadas para reconectar. Nuevo `test_v083.py` (18 comprobaciones); `check_models.py` OK 2732 (2726 base + 6 de las 2 claves nuevas en los 3 idiomas). |
| `0.8.4` | 2026-12-28 | Sin puerto no hay brazo ni conexión hacia un contenedor: `computeConnections` exige `hasPort` en caras a inventario (y `pipeEntity` null cuenta como sin puerto); `installPort`/`uninstallPort` recalculan `CONNECTIONS` por un camino común (`refreshPortConnections` con `setBlock` si cambia e invalidación de red), instalar limpia `Disconnected` y quitar junto a un contenedor deja `CONNECTIONS=false`; `getStateForPlacement` conserva `in` contra un inventario sin puerto aunque el brazo esté oculto; `Shift + llave` no conecta caras a contenedor sin puerto; `LineNetwork.collectPorts` sigue exigiendo puerto y `CONNECTIONS=true`. `test_v083.py` actualizado, nuevo `test_v084.py` (8 comprobaciones), `test_v082.py` y `check_models.py` sin cambios; `mod_version=0.8.4`. |

| `0.9.0` | 2026-12-28 | Hito 3 completo: H3-F1 Netherite sustituye a Diamante (32/ciclo, 15 filtros, recursos, recetas, tags, migracion `MissingMappingsEvent`, resistencia 1200); H3-F2 Round-Robin del Hierro persistente en NBT (`RoundRobinTurn`), prioridad/orden fijan el anillo y todas las salidas validas reciben turnos iguales; H3-F3 oxidacion visual/funcional del Cobre (4 etapas, ciclo 10/20/40/80 ticks, encerado con panal), impulso x2 del Oro (ciclo 5 ticks, 64 items/s) y Netherite con capacidad 64/128/256/512 items/s por grosor y `freeSpaceFor` sin tope fijo de 64; 91 modelos, `check_models.py` 4629 OK y 204/204 comprobaciones en 20 suites. |
| `1.2.0` | 2026-12-28 | Hito 6 completo: H6-F1 tuberias de liquidos multi-canal (20 bloques/items 1x-16x con Tier 1-5 en el nombre, canales 1/2/4/6/9 segun grosor; 1x de 1 canal, 2x con agua y lava simultaneas sin mezcla), misma red/mismo metal/Adaptador con caudal y canales efectivos al minimo (incluido 8x-16x), integracion Forge FLUID_HANDLER, puertos reutilizados con filtros de fluido, tanque de prueba 4x16 000 mB, persistencia NBT de canales y dormidos de NBT antiguo, 388 modelos de liquidos (1020 de bloque), carcasas continuas de vidrio con marco, Jade opcional con canales exactos/Canales en uso/fluido/mB; 25 suites y 237/237 comprobaciones. |
| `1.1.0` | 2026-12-28 | Hito 5 completo: H5-F1 tuberias inalambricas con Perla de Ender en 4 metales x 5 tiers de alcance (T1 mismo chunk, T2 3x3, T3 5x5, T4 toda la dimension, T5 interdimensional), enlace 1:1 con Perla/comando, solo con ambos chunks cargados sin forzar carga, velocidad/filtros/Adaptador conservados, 20 bloques/items y 260 modelos, Jade opcional con tier de alcance/enlace/estado; 24 suites y 228/228 comprobaciones. |
| `1.0.0` | 2026-12-28 | Hito 4 completo: H4-F1 grosores exponenciales 1x/2x/4x/8x en los 4 metales con 364 modelos, recetas con mas material y buffer interno sin GUI de 4/8/16/32 items persistente y con drops exactos; H4-F2 integracion opcional con Jade 11.13.1+forge (compileOnly, plugin aislado, HUD con metal/grosor/capacidad/estado/buffer); H4-F3 Adaptador universal bloque/item que conecta grosores distintos del mismo metal con tope del tramo mas lento, sin mezclar metales y sin conexion a contenedores sin puerto; 23 recetas, check_models 26119 OK y suites h4f1/h4f2/h4f3. |
El detalle de cada versión está en `CHANGELOG.md`.

## Cómo se relaciona con los referentes

- **Classic Pipes (J4gm)** demuestra que se puede cubrir mucho terreno con familias de tuberías
  especializadas (cobre, cobre avanzada, netherita, hierro, red de tuberías para ordenar y fabricar).
  LinePipes elige el camino contrario: una sola tubería base y toda la inteligencia en puertos por
  cara y flechas.
- **Pretty Pipes (Ellpeck)** popularizó la idea de tubería simple + módulos de tres niveles
  (extracción, recuperación, filtro, velocidad, prioridad, artesanía) y la llave para cubrir
  conexiones. LinePipes toma la separación entre la tubería y su pieza de conexión, pero usa un
  único item de puerto con interfaz en vez de un catálogo de módulos.
- **BuildCraft / BuildCraft Community Edition** es la referencia histórica del transporte por
  tuberías (y la inspiración declarada de Classic Pipes). La prueba de carga de BCCE en el servidor
  de trabajo está resumida en `PRUEBA-CARGA.md`.

## Estructura del repo

| Ruta | Contenido |
|---|---|
| `src/main/java/com/connie/linepipes/` | Código del mod (bloque, block entity, red de despacho, puerto, llave, comandos, pantalla). |
| `src/main/resources/` | `mods.toml`, texturas, modelos, blockstate, recetas y traducciones (`en_us`, `es_es`, `es_mx`). |
| `tools/` | Generadores de texturas/modelos y pruebas automáticas (`check_models.py`, `test_*.py`). |
| `docs/` | Esta documentación: diseño, pruebas, compilación, contexto y referencias. |
| `build.gradle`, `settings.gradle`, `gradle.properties` | Construcción con ForgeGradle/ModDevGradle; `mod_version` es la versión oficial. |
| `CHANGELOG.md` | Historial de versiones. |

## Estado y límites

- Probado en servidor Forge 1.20.1 con RCON: despacho, flechas, puertos, filtros, comandos,
  persistencia y ritmo.
- Pendiente de prueba visual en cliente: pantalla del puerto, botones, arrastre de objetos,
  clic derecho real con el puerto, con la llave y con el marcador, y aspecto de las texturas/iconos.
- No hay animación del objeto viajando por el tubo. El puerto instalado sí se dibuja en el cliente con `PipePortRenderer` (collar de cobre e indicador de modo por cara), y desde la 0.8.4 un inventario sin puerto no muestra brazo ni boca (la cara queda oculta hasta instalar el puerto); el aspecto en un cliente real queda pendiente de comprobar con el jar nuevo.
- Items y liquidos multi-canal (1, 2, 4, 6 o 9 canales por tuberia de liquidos segun grosor 1x-16x, sin mezcla); sin energia. Sin hilos: una red se procesa desde el tubo de menor coordenada.
- Hito 4 (v1.0.0): grosores 1x/2x/4x/8x con buffer interno 4/8/16/32, Jade opcional (QA visual con Jade real en `runClient` a cargo de mine) y Adaptador universal entre grosores del mismo metal.
- Hito 5 (v1.1.0): tuberias inalambricas con Perla de Ender T1..T5 (mismo chunk, 3x3, 5x5, toda la dimension, interdimensional), enlace 1:1, solo con ambos chunks cargados, velocidad/filtros/Adaptador conservados y Jade opcional con tier de alcance, enlace y estado.
- Hito 6 (v1.2.0): tuberias multi-canal para liquidos con 5 grosores 1x-16x (Tier 1-5; 16x solo liquidos), canales independientes 1/2/4/6/9 segun grosor, misma red/mismo metal/Adaptador con caudal y canales efectivos al minimo, puertos y filtros de fluido, tanque de prueba, persistencia NBT sin mezcla (canales sobrantes de NBT antiguo conservados dormidos) y Jade opcional con canales, fluido y mB.

- Parche menor 1.2.0 (modelos compartidos): 98 plantillas de geometria y 57 enlaces de bloque sustituyen a los 1.020 modelos JSON; blockstates proxy (58 referencias) y un `IDynamicBakedModel` cliente que compone y retexturiza los quads segun el `BlockState`. Resuelve el OOM de Forge 1.20.1-47.4.10 + Jade 11.13.1 con `-Xmx4G` y `-Xmx3G` (verificado en cliente real, 0 plantillas sin hornear); sin cambios de aspecto, IDs, propiedades, recetas, `VoxelShape`, NBT ni red.


- Hito 7 – Fixes (mismo 1.2.0): H7-F1 familia unica Ender sin metal (5 bloques/items `wireless_line_pipe_t1..t5`, cadena de 5 recetas, alias de migracion de los 15 ids con metal, velocidad Ender NETHERITE 32/ciclo, conexiones fisicas con cualquier metal sin mezclar redes, NBT `WirelessPeer` intacto); H7-F2 puerto con forma/colision propias (`PipePortShapes`, cache LRU 512), `dynamicShape`, sincronizacion en ambas BlockEntity y hit-test comun `PipeHitTest`; H7-F3 Shift+clic con Puerto sobre cofre/barril/tanque instala en la tuberia adyacente cara opuesta sin consumir si no aplica; H7-F4 llave por parte apuntada (puerto alterna Extraccion<->Insercion limpiando PortMarks, Shift quita; brazo desconecta/reconecta; cara del nucleo reconecta); H7-F5 formas compuestas en direcciones reales (`parts[1 + Direction.ordinal()]`) para items 1x-8x, Ender y liquidos 1x-16x. `check_models` OK (98 plantillas, 1214 elements, 43 refs), `gradlew clean build` OK y 30 suites 260/260.


- H8-F9 (mismo 1.2.0, 30 de diciembre de 2026): liquidos con placas metalicas industriales cerradas 1x..16x (sin vidrio, ventana, slime, canales visibles ni alternancia con llave); 16x cubo completo 0..16, secciones cuadradas proporcionales y 2x continua; texturas 16x16 de placa (2-3 tonos, borde oscuro, remaches claros) y boca (marco grueso, hueco oscuro) para 1/2/4/6/9 canales; Cobre con oxidacion por tick y encerado con panal; acople liquido con placa del tier y reductor escalonado (sin placeholder); 34 plantillas de liquido y presupuesto 72 JSON / 352 elements (<=98/<=1214); items/recetas sin cambios; `test_h8f9.py` 7/7 y capturas reales -Xmx4G de 1x/2x/16x, puntas, oxidacion y acople.
