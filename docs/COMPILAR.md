# Compilar y probar LinePipes

Proyecto Gradle con Forge 1.20.1 (47.4.10), Java 17 y el plugin `net.neoforged.moddev.legacyforge` 2.0.103.

## Compilar

En el espacio de trabajo local de desarrollo:

```powershell
$p = "C:\Users\angel\Documents\Proyectos OpenBot\01_Activos\Mod Pipes"
$env:JAVA_HOME = "$p\tools\jdk-17.0.21.1+2"
$env:Path = "$env:JAVA_HOME\bin;$p\tools\gradle-8.14.3\bin;$env:Path"
cd "$p\prototipo-linepipes"
gradle build --no-daemon --console=plain
```

En un clon normal del repo, con Java 17 y Gradle 8.14.3 instalados:

```powershell
gradle build --no-daemon --console=plain
```

Salen `build\libs\linepipes-<version>.jar` y `build\libs\linepipes-<version>-sources.jar`. La version se define en `gradle.properties` (`mod_version`, ahora `1.3.2`); `build.gradle` valida que sea SemVer y la pasa al nombre del jar, al manifiesto y a `mods.toml`. El historial esta en `CHANGELOG.md` y el procedimiento para subir de version en el `README.md`, seccion `Version e historial`.

Para una compilacion limpia que borre jars viejos de `build\libs`: `gradle clean build --no-daemon --console=plain`.

## Probar sin servidor

```powershell
python tools\check_models.py
```

No necesita servidor ni Java: valida los 4 tiers de tuberias y puertos (blockstates, modelos, direccion de las flechas, texturas de bloque/item/collar por tier, loot tables, recetas, las 6 direcciones de `PipePortRenderer` y los idiomas `en_us`/`es_es`/`es_mx`). Desde la 0.8.0 exige y decodifica por completo los `*_frame.png` de los 4 tiers, valida el nucleo de 13 elementos y cada brazo de 9 con 4 caras `#side` y tapa `#cap` exterior, y comprueba que no haya caras coplanares solapadas dentro de un modelo ni entre nucleo y brazos. Desde la 0.8.1 exige `"render_type": "minecraft:cutout"` en los 364 modelos de tuberia y valida los 7 modelos, texturas, receta, loot y tag del Adaptador, alpha 0/255 con pixeles transparentes y opacos en `*_core.png` y `*_arm.png` de los 4 tiers, y alpha 255 en todos los pixeles de `*_frame.png`, `*_cap.png` y `*_socket.png`. Desde la 0.8.2 exige el vidrio del nucleo `[6.0, 6.0, 6.0]`..`[10.0, 10.0, 10.0]`; `test_v082.py` (23 comprobaciones, sin servidor ni Java) valida ademas la `VoxelShape` 5.45..10.55, las cajas de `COLLARS`/`BANDS`/`SOCKETS`, los modelos delgados y el mapeo UV de la banda en las 24 caras laterales (extraccion e insercion) y las 12 tapas. Desde la 0.8.3 los 6 PNG de triangulos (`*_arm.png` y `port_indicator_extract/insert.png`) se instalan byte a byte con su SHA-256 (check_models queda en 2732: 2726 base + 6 de las 2 claves de mensaje nuevas en los 3 idiomas) y `test_v083.py` (18 comprobaciones, sin servidor las estaticas) valida esas texturas, la auto-orientacion al colocar, la desconexion manual con `Shift + clic derecho` y su NBT. Desde la 0.8.4 no hay brazo hacia un contenedor sin puerto (modelos y texturas sin cambios; `check_models.py` sigue en 2732) y `test_v084.py` (8 comprobaciones: 2 estaticas y 6 en servidor) valida la regla nueva: sin puerto no hay `CONNECTIONS` ni brazo, instalar con item o comando conecta y transfiere, quitar con `Shift + llave` desconecta, tuberia-tuberia y desconexion manual siguen funcionando, y colocar contra un cofre deja la cara `IN` con el brazo oculto hasta instalar el puerto.

## Probar con el servidor de prueba

Las suites del Hito 3 son `tools/test_h3f1.py`, `tools/test_h3f2.py` y `tools/test_h3f3.py`; las del Hito 4 son `tools/test_h4f1.py`, `tools/test_h4f2.py` y `tools/test_h4f3.py` (ademas de las suites historicas).

Las pruebas de integracion usan RCON en `127.0.0.1:25575` (contrasena `<RCON_PASSWORD>` en el servidor local de pruebas, mundo plano en `-2..8 / 99..101`). Hay que tener el servidor Forge 1.20.1 encendido con el jar nuevo en `mods` y RCON habilitado en `server.properties`:

```properties
enable-rcon=true
rcon.port=25575
rcon.password=<RCON_PASSWORD>
```

Sustituye `<RCON_PASSWORD>` por la contrasena de tu servidor local; no escribas contrasenas reales en archivos versionados. Si defines la variable de entorno `RCON_PASSWORD`, usa ese valor tambien en el archivo local `server.properties` del servidor de pruebas.

Desde `prototipo-linepipes`:

```powershell
python tools\test_linepipes.py
python tools\test_arrows.py
python tools\test_port_marks.py
python tools\test_wrench.py
python tools\test_port_filters.py
python tools\test_port_item.py
python tools\test_v031.py
python tools\test_v040.py
python tools\test_v041.py
python tools\test_v042.py
python tools\test_v132_prioridad_extraccion.py
python tools\test_v050.py
python tools\test_v051.py
python tools\test_v060.py
python tools\test_v070.py
python tools\test_v082.py
python tools\test_v083.py
python tools\test_v084.py
python tools\test_h3f1.py
python tools\test_h3f2.py
python tools\test_h3f3.py
python tools\test_h4f1.py
python tools\test_h4f2.py
python tools\test_h4f3.py
python tools\test_h5f1.py
python tools\test_h6f1.py
```

- `test_linepipes.py` (8 pruebas): secuencia de estaciones, filtros por item, backpressure, prioridad, etiqueta, overflow e info.
- `test_arrows.py` (6): flechas que dirigen el flujo y uniones que bloquean.
- `test_port_marks.py` (10): marcador de puerto Entrada/Salida, alias, item, ritmo y persistencia.
- `test_wrench.py` (5): flechas por comando, blockstate, item/receta de la llave y giro de flechas.
- `test_port_filters.py` (10): filtros de extraccion e insercion, listas blanca/negra, metadatos y NBT `PortFilters`.
- `test_port_item.py` (7): item `linepipes:port`, sin puerto no hay flujo, `port ... install/remove`, filtros que exigen puerto y NBT `Ports`.
- `test_v040.py` (7): estado visual sincronizado (`Visuals`/`Ports`) al instalar, quitar, cambiar modo (pull/push/off/auto por flecha), marcar puertos y girar la flecha.
- `test_v041.py` (10): distancia desde la fuente, invalidación inmediata de la caché de red, red con bucle y ramas y resiliencia con un chunk descargado.
- `test_v042.py` (13): cofres dobles (extracción, inserción, capacidad de 54 casillas y dos puertos sin auto-transferencia), hornos (fundible por `UP`, combustible por lado, resultado por `DOWN` y rechazo de ítems inválidos sin pérdida), tolvas (inserción con backpressure y extracción) y drops al romper/quitar/limpiar puertos con bot mineflayer en supervivencia y creativo.
- `test_v050.py` (14): prioridad y orden (persistencia, invalidación de caché, despacho y botones de la GUI), encabezado con cara e inventario, shift-clic del inventario a las casillas visibles del modo activo (3 en cobre), quitar puerto agachado al inventario (último hueco con 35/36 casillas) y caída al suelo por comando sin jugador.
- `test_v051.py` (9): traducción `es_mx` y `mods.toml` (`check_models.py` y comprobaciones estáticas), contraseña RCON fuera de la documentación, versión vigente en `gradle.properties`/`CHANGELOG.md` y limpieza de marcas huérfanas al romper o reemplazar un inventario marcado y colocar uno nuevo en la misma posición.
- `test_h8f9.py`: H8-F9 placas metalicas cerradas en liquidos.
- `test_v060.py` (13): validación del renderizador por `Direction` y `check_models.py`, layout de la GUI única y elipsis en `en_us`/`es_es`/`es_mx`, traducciones y versión/documentación, modo por flecha, giro con la llave actualizando `Visuals`, GUI de Extracción y GUI de Inserción con rechazo de controles de la otra vista, shift-clic al filtro visible lleno, despacho al girar flechas, puerto pausado y drops de ambos filtros tras alternar modos.
- `test_v070.py` (16): los 4 tiers de tuberías y puertos, interfaz y documentación de la 0.7.0; conexión solo entre el mismo tier, velocidad 1/4/16/32 por ciclo, lotes multi-stack, combinaciones mixtas, filtros de 3/6/9/15 slots, GUI por tier con velocidad efectiva, drops exactos, retiro con llave agachado, rotura en supervivencia/creativo y migración NBT 0.6.0.
- `test_v082.py` (23, sin servidor): modelos delgados de 0.8.2, `VoxelShape` 5.45..10.55 en `PipeBlock.java`, cajas nuevas de `PipePortRenderer.java` y flechas de la banda (`drawBandBox`) con v1->v0 = `opposite(port)` en 24/24 caras laterales y 12/12 tapas con el mapeo original.
- `test_v083.py` (18; 9 estaticas sin servidor y 9 con servidor y bot, actualizadas a la regla de puertos 0.8.4): los 6 PNG de triangulos 0.8.3 con su SHA-256 y alpha, `getStateForPlacement` (cofre -> tuberia -> tuberia -> tuberia, `west_arrow=in`/`east_arrow=out`, junto al cofre sin puerto `west=false,east=true`; barril sin puerto al lado `south=false`; todo `out` contra piedra), `Shift + clic derecho` con llave que desconecta/reconecta la union entre tuberias (`CONNECTIONS=false`, sin flujo), persistencia NBT de `Disconnected` al descargar/recargar el chunk y tras `neighborChanged`, precedencia del puerto (con puerto solo al oeste `west=true,east=false`; tras quitarlo `west=false,east=false`; los Shift siguientes no reconectan) y clic derecho normal `in <-> out`.
- `test_v084.py` (8; 2 estaticas sin servidor y 6 con servidor y bot): contrato de la regla nueva (`hasPort` obligatorio hacia inventarios, `installPort`/`uninstallPort` recalculan por un camino comun, limpieza de `Disconnected`, placement conserva `IN`, `collectPorts` exige puerto+`CONNECTIONS`), version/documentacion 0.8.4, y los 5 casos de servidor: sin puerto no hay conexion ni transferencia; instalar con item o comando conecta y mueve los 4 objetos; quitar con `Shift + llave` desconecta y deja de transferir; tuberia-tuberia del mismo tier y desconexion manual siguen funcionando; colocar contra un cofre deja `west=false` con `west_arrow=in` y al instalar el puerto aparece el brazo `west=true`; carga de chunk de un mundo 0.8.3 con `west=true` guardado y sin puerto en el BlockEntity lo recalcula a `west=false` sin romper la tuberia ni tocar flechas.
- `test_v031.py` (8): drops al romper en creativo/supervivencia, `port ... remove/clear` y destino alternativo.
- `test_h3f1.py` (7): H3-F1 Netherite (recursos, registro, recetas, tags, idiomas, alias, migracion `MissingMappingsEvent`/ordinal 3, explosion TNT y rotura por jugador).
- `test_h3f2.py` (5): H3-F2 Round-Robin del Hierro (reparto parejo, salida llena/desconectada omitida y reincorporada sin acaparar, `RoundRobinTurn` persistente).
- `test_h6f1.py` (9): H6-F1 tuberias multi-canal para liquidos (20 bloques 1x-16x, 388 modelos con una ventana grande de vidrio con marco perimetral por cara lateral 2x-16x, sin travesanos, una flecha por cara y canales internos en rejilla, tapas de punta y blockstates de 52 entradas sin cambios, 1x legado sin cambios, iconos de carcasa con rejilla frontal y vidrio lateral con marco, canales 1/2/4/6/9 por grosor, 1x con un solo canal rechaza el segundo fluido, 2x con agua y lava simultaneas sin mezcla, filtros de fluido con cubeta/comando, sin puerto sin conexion, misma red/mismo metal/Adaptador con caudal y canales efectivos al minimo incluido 8x-16x, tabla de capacidad de 20 combinaciones, tanque de prueba, persistencia NBT de canales y NBT antiguo con canales dormidos, nombres Tier 1-5 en 3 idiomas, Jade con/sin mod real con el maximo de canales de cada grosor) y documentacion 1.2.0.
- `test_h5f1.py` (10): H5-F1 tuberias inalambricas con Perla de Ender (T1 mismo chunk, T2 3x3, T3 5x5, T4 toda la dimension, T5 interdimensional), enlace 1:1, ambos chunks cargados sin forzar carga, velocidad y filtros, Adaptador/mismo metal/puerto, Jade con y sin mod real y documentacion 1.1.0.
- `test_h3f3.py` (7): H3-F3 oxidacion/encerado del Cobre, impulso del Oro, capacidad de Netherite por grosor y handler de limite 1024 (`tools/h3f3_testmod`, jar auxiliar `h3test-1.0.0.jar` que no forma parte del mod; se compila con `gradle build` dentro de `tools/h3f3_testmod` y solo hace falta para la ultima comprobacion).
- `test_h4f1.py` (5): H4-F1 grosores 1x/2x/4x/8x en los 4 metales, 364 modelos, recetas con mas material, tabla de capacidades, buffer 4/8/16/32 con persistencia NBT y drops exactos al romper, sin GUI.
- `test_h4f2.py` (3): H4-F2 Jade 11.13.1+forge opcional (`compileOnly`), plugin aislado, datos de HUD con metal/grosor/capacidad/estado/buffer y carga con y sin Jade.
- `test_h4f3.py` (6): H4-F3 Adaptador universal entre grosores del mismo metal, tope del tramo mas lento, sin conexion directa entre grosores, sin mezcla de metales y regla de sin puerto sin contenedor.

Cada montaje de prueba coloca los bloques y instala los puertos con `/linepipes port <pos> <cara> install` antes de llenar cofres.

## Regenerar texturas y modelos

```powershell
node tools\gen-textures.mjs
python tools\gen_pipe_wrench.py
python tools\gen_port.py
python tools\gen_port_visual_textures.py
python tools\gen_assets.py
python tools\gen_port_marker.py
python tools\gen_tiers.py
python tools\gen_thickness.py
python tools\gen_adapter.py
python tools\gen_wireless.py
python tools\gen_liquid.py
```

Ninguno usa librerias externas. `gen-textures.mjs` dibuja `pipe_core.png`, `pipe_arm.png` y `pipe_cap.png`; `gen_pipe_wrench.py` dibuja `item/pipe_wrench.png`; `gen_port.py` dibuja `item/port.png`; `gen_port_visual_textures.py` dibuja `pipe_socket.png`, `port_collar.png` y `port_indicator_extract/insert/both/off.png`; `gen_assets.py` escribe los modelos de cobre (cada brazo normal e `_in`), su blockstate con `<cara>_arrow`, la loot table y el modelo del item; `gen_port_marker.py` dibuja `item/port_marker.png`; `gen_netherite.py` genera los recursos de Netherite desde las plantillas de Diamante (paleta carbon/violaceo, recetas con `netherite_ingot`); `gen_copper_oxidation.py` genera las 12 texturas y 39 modelos de las etapas de oxidacion del Cobre y el blockstate de 52 entradas. `gen_thickness.py` replica los 91 modelos base en 2x/4x/8x (364 modelos de tuberia), genera blockstates, iconos, recetas con mas material, loot y traducciones por grosor; `gen_adapter.py` genera texturas, 7 modelos, blockstate, receta, loot, tag y nombres del Adaptador; `gen_wireless.py` genera las 20 tuberias inalambricas (260 modelos, texturas con perlas T1..T5, iconos, recetas, loot, tag y textos). `gen_liquid.py` genera las 20 tuberias de liquidos 1x-16x con placas metalicas cerradas H8-F9: 34 plantillas `liq_*` (core y tapa por grosor, 6 brazos en 1x..8x; 16x cubo completo 0..16), 34 plantillas en total con `proxy`/`test_tank` y 72 JSON/352 elements en `models/block`; sin vidrio, ventana, canales visibles ni slime. Texturas 16x16 opacas de placa (`frame`: borde oscuro, centro liso, remaches claros) y boca (`mouth`: marco grueso y hueco oscuro), con 4 etapas de oxidacion y encerado del Cobre; iconos metalicos cerrados; blockstates proxy unicos, recetas, loot, tag, textos Tier 1-5, acoples con placa metalica y el tanque de prueba (`gen_liquid.py` + `gen_couplings.py`); `gen_adapter.py` genera los tetones del Adaptador de 0.06 a 2.56 px. Para 1.2.0 los recursos vigentes son los del repo; `gen_tiers.py`/`gen_assets.py` se conservan como referencia historica.


## Modelos compartidos (parche menor 1.2.0)

`python3 tools/check_models.py` valida las 98 plantillas de `models/block/geo/`, los 57 enlaces de `model_bindings.json` y los 58 blockstates proxy, con limites automaticos: <150 JSON en `models/block`, <3.073 elements escritos, <4.000 KB de JSON de modelos y <=1.516 referencias de blockstate. La regeneracion usa `tools/onex_geometry.json` (geometria canonica 1x) y `tools/model_templates.py`: `gen_assets.py` -> `gen_tiers.py` -> `gen_netherite.py` -> `gen_copper_oxidation.py` -> `gen_thickness.py` -> `gen_adapter.py` -> `gen_wireless.py` -> `gen_liquid.py`; las fuentes de texturas curadas (PNG) no se modifican en este parche. Cliente: `PipeModelBindings.java`, `DynamicPipeBakedModel.java`, `DynamicPipeModels.java` y los eventos `ModelEvent.RegisterAdditional`/`ModifyBakingResult` de `ClientSetup.java`; solo se cargan en cliente (Forge 1.20.1-47.4.10). Probado con exito en cliente real con Jade 11.13.1+forge en `-Xmx4G` y `-Xmx3G` (sin OOM, 0 plantillas sin hornear).


## Hito 7 – Fixes (H7-F1..F5, mismo 1.2.0)

- **Pruebas nuevas:** `python3 tools/test_h7f1.py` (familia Ender unica, recetas, alias, conexiones fisicas de cualquier metal sin mezclar y velocidad Ender), `test_h7f2.py` (forma/colision de puertos, hit-test y sincronizacion), `test_h7f3.py` (Shift+clic con Puerto sobre cofre/tanque con bot), `test_h7f4.py` (llave por parte apuntada con bot), `test_h7f5.py` (formas en direcciones reales y hit-test en todos los grosores/direcciones). Las pruebas con bot requieren el servidor Forge con RCON y `tools/bot` (node + mineflayer); ejecutar una suite cada vez, no en paralelo.
- **Comandos de diagnostico:** `/linepipes shape <pos>` imprime las cajas de seleccion/colision, la mascara `Puertos` y `dynamicShape`; `/linepipes hit <pos> <x> <y> <z> <cara>` imprime la parte apuntada (`CORE`/`ARM`/`PORT` y direccion).
- **Modelos:** `check_models.py` admite como maximo 98 plantillas en `models/block/geo/` y valida la familia Ender unica de 5 bloques (`wireless_line_pipe_t1..t5`), 43 blockstates/referencias proxy y 42 bloques enlazados. `gen_wireless.py` regenera solo esos 5 bloques y limpia los recursos obsoletos con metal.
- **Hit-test y formas:** `PipePortShapes` (cache LRU 512), `PipeHitTest` (`BlockHitResult`/`UseOnContext`) y `dynamicShape` en `LinePipes.pipeProperties`; `PipeBlock` indexa `parts[1 + Direction.ordinal()]`; el cliente (`DynamicPipeBakedModel`) y los recursos optimizados de ac3da62 no cambian.


## H8-F9 - Liquidos con placas metalicas cerradas (mismo 1.2.0)

- **Generadores:** `python3 tools/gen_liquid.py` regenera 34 plantillas `liq_*` (core/tapa por grosor y 6 brazos en 1x..8x; 16x cubo completo), texturas `liquid_<metal>[_<etapa>]_pipe_{frame,mouth}.png`, iconos cerrados, recetas/loot/tag/idiomas y `model_bindings.json` con paletas `frame`/`mouth`, `palette_property: oxidation` para Cobre y layouts 1x..16x; `python3 tools/gen_couplings.py` regenera los 7 acoples (los 4 liquidos usan la placa del tier, sin `placeholder_metal`). `python3 tools/check_models.py` valida el presupuesto vigente (72 JSON, 352 elements, 1.905 caras, 123.310 bytes, 44 blockstates) y 15.953 comprobaciones.
- **Pruebas:** `python3 tools/test_h8f9.py` (7/7: estatico, formas 16x y 2x continua, oxidacion/encerado con bot, transferencia 2x), `test_h6f1.py`, `test_h8f3.py`, `test_h7f5.py` (16x cubo + hit CORE), `test_v082.py` y demas suites actualizadas al contrato F9.
- **Cliente real:** capturas con `-Xmx4G` de los 4 metales en 1x, 2x y 16x, puntas por canal (1/2/4/6/9), oxidacion del Cobre en 2x y acople liquido escalonado 2x Cobre <-> 8x Netherita con `liquid_coupling_t3`. No se cambian items, recetas ni comportamiento de red de los liquidos.
