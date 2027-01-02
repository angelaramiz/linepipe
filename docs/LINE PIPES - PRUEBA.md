# Prueba de carga y despacho: LinePipes

La prueba inicial (12 de diciembre de 2026) se hizo con `linepipes-0.1.0.jar`; las secciones del 27 de diciembre corresponden a las versiones `0.2.0` y `0.3.0`. El historial de versiones está en `../CHANGELOG.md`.

## Pruebas v1.3.2 – prioridad en los puertos de extracción

- **`tools/test_v132_prioridad_extraccion.py`:** nueva suite 8/8 de la prioridad de extracción. Estática: NBT `ExtractPriorities`, setter/clamp 0..99, `DATA_EXTRACT_PRIORITY`, botones 8/9 en Extracción, comando `extract`, Jade en 3 idiomas, arbitraje `higherPrioritySources`/`applyHigherPriorityClaims`, apagado por redstone, versión 1.3.2/docs/jar. Servidor: (a) dos barriles con carbón (prioridades 5 y 0) al mismo horno: el de 5 se vacía primero, el de 0 permanece intacto hasta que se acaba, horno <=64 y conservación 128/128; (b) alta prioridad apagada por bloque de redstone, sin ítem o con filtro whitelist que no deja salir carbón: el de 0 llena 32+32 sin huecos y el de 5 no entrega; (c) tres extractores (5/3/0) y dos destinos con prioridades de inserción cruzadas (5/0) y filtros carbón/hierro: sin sobre-envío, conservación exacta 128 hierro + 64 carbón y el extractor de 0 espera y luego ocupa el hueco liberado; (d) empate 5/5 en cobre: alternan 1 a 1 en 8 pulsos (round-robin estable); (e) guardar/recargar conserva prioridad de inserción 4 y extracción 9; NBT 1.3.1 real editado en el `.mca` sin `ExtractPriorities` carga con extracción 0; (f) Cobre 1x con prioridad 99 mueve 1 por pulso (no acelera); GUI Extracción con bot (data 10, botones 8/9, clamp 99/0, orden 10/11 rechazado sin tocar `Priorities`/`Orders`); Jade del puerto muestra `Extraction priority: 5` e `Insertion priority: 2`.
- **Actualizadas:** `test_v060.py` (vista Extracción acepta prioridad 8/9 y rechaza orden/inserción; layout con 2 botones de prioridad fuera de `if (!extracting)` y 2 de orden dentro), `test_h5f1.py`, `test_h6f1.py`, `test_h9f1.py`, `test_v131_banca.py`, `test_v083.py`, `test_v084.py` (versión/1.3.2, mensaje de carga y jar) y `test_v129_shift.py` (`HAND 8` para abrir la GUI con mano vacía en mundo limpio). Resto de suites sin cambios funcionales.
- **Verificación final v1.3.2 (2-ene-2027):** `./gradlew clean build --offline` **BUILD SUCCESSFUL**; `./gradlew test --offline` **BUILD SUCCESSFUL** (`:test NO-SOURCE`); `check_models.py` **OK, 18.822 comprobaciones**; jar `linepipes-1.3.2.jar` 785.871 bytes SHA-256 `98a42e2bc9131259d4cfdee1d4c7521c473a194cf28f89d0026b56d0dc8fa0f3`; sources 469.943 bytes SHA-256 `f40e79cbc529cfbaea1f98fbe5cd473b5ab61338c5a5eb8ad97a32d8796879c1`; **66 suites, 0 fallidas, 0 omitidas**. Las 7 suites con bot que no arrancaron en la corrida larga (`test_v128_port_break`, `test_v129_gold_wear`, `test_v129_iron_rust`, `test_v129_paquete`, `test_v129_shift`, `test_v131_banca`, `test_v132_prioridad_extraccion`) se re-ejecutaron en mundo limpio y quedaron en verde; logs originales en `logs/suites-dirty-original/` y finales en `logs/suites/`. Capturas reales Forge 1.20.1 (cliente en español): `01-gui-extraccion-prioridad-5.png`, `02-gui-extraccion-prioridad-6-tras-plus.png`, `03-jade-puerto-extraccion-prioridades.png`, `04-comando-priority-extract-7-y-jade.png`.

## Pruebas v1.3.1 – parche de flechas, banca 4/2, campo objetivo, escala y promesas

- **`tools/test_v131_flechas.py`:** 1.049 comprobaciones sin servidor; calcula la dirección real de cada cara con `PipeGeoModels.VERTICES` y la textura 16×16 para 6 direcciones × extracción/inserción × 4 tiers × 4 grosores × OUT/IN y acoples de ítem/líquido; falla con los 240 errores de los modelos 1.3.0 y pasa con 1.3.1. `check_models.py` OK (18.816 comprobaciones).
- **`tools/test_v131_banca.py`:** 7/7; definición 10/9/4/64/2/1, GUI 4+2 sin solapamientos, migración 1.3.0 con agrupación/NBT/límites de pila/`PendingDrops` persistente y una sola descarga en servidor, salida llena y reanudación, bloque de miel + 4 botellas restantes en 2 casillas, 3 salidas distintas y 5 ingredientes distintos sin consumir ni perder, transferencia por puertos con 64 tablones → 128 palos en 2 pilas de 64, objetivo 100 exacto, redstone (apagada/encendida/pausa) y campo objetivo editable con protocolo de botón (-123→123, dígitos 256, clamp 99999→32767 y 0→1, vacío no cambia, botones +10/-1 y sincronización a un segundo jugador).
- **`tools/test_v131_escala.py`:** 26 comprobaciones de la fórmula de escala del ítem en tránsito contra las aberturas reales de los modelos 1x..8x (4.000/5.360/6.687/8.345 px), margen y jitter.
- **`tools/test_v131_promesas.py`:** 8/8; horno lleno sin acumulación (0 en tránsito) y reanudación al liberar, dos barriles (64+64) al mismo horno sin sobre-envío, filtro de inserción que rechaza sin prometer ni extraer, horno con troncos por arriba y carbón por el lado sin cruzar slots, inventario llenado por otra vía con sobrante retenido y reanudado sin pérdida, rotura a mitad de entrega conservando 32/32, migración de Buffer antiguo con 36 acumulados (entrega completa o retención sin ruta) y recta de 200 tramos con 20 puertos.
- **Actualizadas:** `test_h3f2.py`, `test_h4f1.py`, `test_h4f2.py`, `test_h5f1.py`, `test_v128_transporte_local.py`, `test_v129_paquete.py`, `test_h9f1.py`, `test_h9f2.py`, `test_h9f3.py` (4/2, 52 casillas, versión 1.3.1, sin Buffer interno, sin partición fija).
- **Verificación final v1.3.1:** `./gradlew clean build --offline` BUILD SUCCESSFUL; `./gradlew test --offline` BUILD SUCCESSFUL (`:test NO-SOURCE`); jar `linepipes-1.3.1.jar` (781.030 bytes, SHA-256 `24794f1d14f29d269b1a2c151aac0368693ca33b1e1fa262604aac7d81a52dba`); `check_models.py` OK con 18.816 comprobaciones; `test_v131_flechas.py` 1.049 OK; `test_v131_escala.py` 26 OK; **65 suites, 0 fallidas** (63 suites de servidor + 2 estáticas). Suites con bot (`h6f1`, `h7f3..5`, `h8f1..6`, `h8f9`, `h9f1..3`, `v131_banca`) re-ejecutadas en mundo limpio tras la limitación conocida de `prismarine-chunk` con paletas directas de 19 bits; `h3f3` 7/7 con `h3test`. Capturas reales en `capturas/` (flechas de puertos y tuberías E/W y N/S, GUI 4/2 con campo editable y en edición, ítem 1x tronco y plano dentro del tubo).

## Pruebas v1.3.0 – Hito 9: Banca automática

- **H9-F1 – Banca 3x3 (`tools/test_h9f1.py`, 6/6):** una sola banca (`auto_crafting_bench`, sin tiers), `AutoCraftingBenchDefinition.BASE` 10 ticks/9 entrada/64 por ingrediente/18 salida/9 fantasmas; recetas con forma (palos 4 planos → 8 palos), sin forma (tronco → 8 tablones), datapack con `/reload` (2 esmeraldas) y retirada del datapack; estados vacío/inválido/no compatible; GUI real con bot: fantasmas con PICKUP izquierdo/derecho copiando 1, QUICK_MOVE borrando, SWAP/CLONE/THROW/PICKUP_ALL/QUICK_CRAFT no-op e inventario intacto, shift-clic a entrada y vuelta, rechazo de ajenos, retiro manual de salida y recuperación de sobrantes al cambiar receta; ruta completa cofre→puerto→tubería→puerto→banca→puerto→tubería→puerto→cofre (4 tablones → 8 palos exactos), sin puerto no conecta, puerto OFF corta y reactiva, extracción no saca ingredientes, producto propio/ajenos rechazados, filtros blanco/negro y meta NBT; faltan ingredientes, salida llena y parcial (62+8=70 palos), pastel no apilable con 3 cubetas restantes; persistencia de patrón/entrada/salida/progreso al descargar/recargar chunk; romper suelta 1 banca + contenido real sin fantasmas; quitar el puerto conserva la banca. `check_models.py` 18.807 comprobaciones OK.

- **H9-F2 – Existencias y redstone (`tools/test_h9f2.py`, 6/6):** objetivo N=3 con mesa (resultado 1) fabrica 3 y para, al retirar 1 reanuda consumiendo 4 planos; palos x4 con N=5 produce 8 y conserva el excedente; modo continuo agota ingredientes; N=0/-4 rechazados sin cambiar el objetivo; botones GUI +1/+10/-1/-10, continuo y redstone con bot; cofre con 2 mesas y N=3 fabrica solo 1; cofre doble y dos rutas/puertos al mismo cofre cuentan una vez; filtro negro bloquea destino y la salida propia llena 3; redstone vanilla con palanca en los 3 modos (banca nueva REQUIRE_ON), pausa a mitad conserva progreso/ingredientes, apagada deja salir productos, N/modo/continuo persisten; recta de 20 tubos de oro con N=2 entrega 2 y conserva 24 planos (sin sobreproducir); dos bancas con destino compartido producen 2 en total; destino en chunk descargado deja `esperando_chunks` sin consumir y al recargar completa 3.

- **H9-F3 – Líneas encadenadas (`tools/test_h9f3.py`, 7/7):** línea de tres bancas (tronco → tablones → palos → antorchas con carbón por puerto propio) con objetivos 2/3/4, 4 antorchas finales, sobrantes exactos 2 tablones + 3 palos, tránsito vacío, estados `objetivo_alcanzado` y balance de material 4/4 + carbón 1/1 estable; línea sin puerto intermedio no transfiere y dos bancas adyacentes no se transfieren directamente; red compartida con filtros whitelist (tronco y carbón a bancas distintas); contrapresión con cofre final lleno (4 antorchas retenidas y liberadas) y con banca intermedia apagada por redstone (4 tablones retenidos y reanudación); ciclo entre bancas de 9 lingotes ↔ bloque durante ticks limitados conserva 9 unidades en cada muestra y el servidor responde; guardar/recargar con tablones en tránsito por 15 tuberías conserva el material y completa 4 antorchas con objetivos 2/3/4.

- **Verificación final v1.3.0:** `./gradlew clean build --offline` **BUILD SUCCESSFUL**; jar `linepipes-1.3.0.jar` (755.622 bytes, SHA-256 `6b78280ae3872e38905522bbcc1541f7c69a30d44fa57d080aafe8f76c7c4b6e`); `./gradlew test --offline` **BUILD SUCCESSFUL** (`:test NO-SOURCE`); `python3 tools/check_models.py` **OK, 18.807 comprobaciones** (presupuesto 99 JSON, 511 elements, 2.534 caras, 257.849 bytes, 52 referencias de blockstate). Regresión completa: **61 suites, 354 comprobaciones OK, 0 fallidas, 0 omitidas** (`test_h9f1` 6/6, `test_h9f2` 6/6, `test_h9f3` 7/7). Nota de entorno: la corrida larga coincidió con compilación y clientes Forge de otro hito en el mismo host y sufrió pausas de servidor (>20 s), reconexiones RCON y el límite conocido de `prismarine-chunk` con paletas directas de 19 bits en chunks sucios; las suites afectadas se re-ejecutaron aisladas, en mundo limpio o sobre servidor recién reiniciado con el mismo jar y quedaron todas en verde (logs originales de la corrida larga en `logs/suites-carga/` y logs aprobados en `logs/suites/`). `test_h9f1`/`test_h9f2` esperan estados del servidor en vez de pausas fijas para tolerar carga; `test_h6f1`/`test_v082` ajustan sus expectativas estáticas a los 2 modelos y 8 variantes de blockstate de la banca. Capturas reales Forge 1.20.1 nuevas: `H9-F1-1..6` (flujo con ítems en tubería, GUI patrón/vista previa/ingredientes/resultado, tubería sin puerto, cofre final, salida llena, receta tras recargar), `H9-F2-1..6` + `H9-F2-5-gui` (objetivo/existencias/redstone, palanca encendida fabricando, cofre con 8 palos, reanudación 28/32, apagada con ingredientes y GUI, persistencia tras recargar) y `H9-F3-1..5` + `H9-F3-4b` (línea de 3 bancas, producto intermedio en tubería, cofre final 4 antorchas, detenida por contrapresión y reanudada con cofre liberado, línea tras guardar/recargar).

## Pruebas v1.2.9 (31 de diciembre de 2026)

- **Agregado – Herrumbre del Hierro y raspado (`tools/test_v129_iron_rust.py`):** `IronOxidation` 3 etapas, 24000 ticks (config), ciclo 10/15/20 ticks (1x 8 -> 5.33 -> 4 items/s medido en vivo), panal encierra/congela, hacha raspa Cobre/Hierro bajando una etapa o quitando cera, gasta 1 de durabilidad, no rompe ni abre GUI, etapa nueva no-op; round-robin local 4/4/4 con el cruce corroido; Oro/Netherite sin rust; NBT viejo carga como nueva.
- **Agregado – Desgaste abrasivo del Oro (`tools/test_v129_gold_wear.py`):** `GoldWear` pulida -> rayada -> gastada; info y flujo natural 1x items 64 -> 51.2 -> 42.67/s y liquidos ~4000 -> 3200 -> 2667 mB/s; umbrales 100000/200000/400000/800000 items y 1M/16M mB; lava x4 (1000 mB cuentan 4000) frente a agua; reparacion con pepita por etapa; panal/hacha no aplican; Jade/info con etapa y progreso; NBT viejo pulido; Netherite de items y liquidos sin cambios tras uso y lava.
- **Punto 1 – Shift-clic en el GUI del puerto (`tools/test_v129_shift.py`):** `PortMenu.quickMoveStack()` mueve stacks solo entre inventario principal y hotbar; prueba con fusión parcial (40+30 -> 64+6 y vuelta 64+6+6) sin pérdida ni duplicado, filtros intactos y filtro vacío que nunca recibe ítems; matriz completa de `ClickType` sobre filtros con inventario idéntico, sin drops y CLONE en creativo no-op.
- **Punto 2 – Líneas rectas largas (`tools/test_v129_lineas.py`):** `LinePipesConfig` registrado como config `SERVER` con `maxTransitHops = 1024`, `maxSinkScanHops = 1024` (coherente: efectivo >= tránsito) y `maxSinkScanNodes = 16384`; rectas de 300 y 600 tuberías de oro entregan 128 ítems forzados + 128 naturales (256/256) y MSPT medido con `forge tps` durante el tránsito natural.
- **Punto 3 – Paquete a tubo más delgado (`tools/test_v129_paquete.py`):** paquete de 32 ítems en Netherita 8x -> Netherita 1x por acople T3 y por Adaptador: se parte en trozos de 4 según `bufferCapacity` del tubo destino; el primer pulso entrega 4 y retiene 28 `HELD` en origen; 8 pulsos entregan 32/32 sin perder ni duplicar.
- **Punto 4 – Round-Robin de Hierro local (`tools/test_v129_round_robin.py`):** regla confirmada por el PM: solo reparten los cruces de Hierro, cada uno con su turno; los cruces de Cobre/Oro/Netherita/Ender nunca reparten (mejor puntaje). 4 salidas/32 -> 8/8/8/8; 5 salidas/20 -> 4/4/4/4/4 y 23 -> 5/5/5/4/4; 4c rama Cobre: directos 4/4, rama 4 y todo a su mejor destino (4/0/0); 4d rama Hierro: directos 4/4 y rama 2/1/1; salida llena saltada (30 -> 10/10/10 entre las otras 3); prioridades distintas solo cambian el orden (total 4/4/4); salida de tier bajo (rama Cobre) baja de 4 a 1 ítem/pulso manteniendo 4/4/4. `test_h8f8` actualizado: Hierro→Oro con 2 puertos da 6/0; espejo Hierro→Hierro da 3/3. Capturas reales Forge 1.20.1 nuevas de las 7 escenas en `capturas/v129/hoja-round-robin-hierro-v129.png`; las capturas de deterioro (herrumbre, desgaste Oro, interacciones y Netherite con lava) están en `hoja-deterioro-v129.png` y sus 14 PNG.
- **Verificación final v1.2.9:** `./gradlew clean build --offline` BUILD SUCCESSFUL; `check_models.py` OK con **18.668 comprobaciones**; **58 suites, 335 comprobaciones OK, 0 fallidas, 0 omitidas**. `test_v129_lineas` 3/3 con rectas de 300 y 600 (256/256 cada una; MSPT medio 1.883/2.64 ms y máx 3.891/7.347 ms, TPS 20). `test_v129_round_robin` 8/8, `test_v129_shift` 4/4, `test_v129_paquete` 3/3, `test_v129_iron_rust` 7/7, `test_v129_gold_wear` 8/8. Nota de entorno: en la corrida larga 5 suites no arrancaron el bot mineflayer porque `prismarine-chunk` no admite la paleta directa de 19 bits que el servidor moddeado escribe en chunks sucios; se re-ejecutaron aisladas en mundo limpio con el mismo jar y pasaron (4/4, 8/8, 7/7, 3/3 y 4/4). Logs originales y aprobados incluidos en `logs/suites/` y `logs/fallos-arranque-bot/`.

## Pruebas 1.2.0 (28 de diciembre de 2026)

- **Version:** `mod_version=1.2.0`; H6-F1 con el 5.º grosor 16x solo para liquidos, canales dinamicos 1/2/4/6/9, nombres Tier 1-5, Adaptador con canales efectivos y **ajuste visual de liquidos: una ventana grande de vidrio con marco perimetral por cada cara lateral** (sin travesanos ni subdivisiones), sello verde perimetral, una flecha de flujo por cara (sentido out/in), tubos/canales internos visibles en rejilla 2x1/2x2/3x2/3x3 y rejillas de bocas oscuras solo en las puntas (igual que cb2f115); 1x sin cambios; commit atomico sobre `cb2f1158149063e02ecc42228a1bd35c57edab5d7ff29f49ae936e15b671e357`; bundle incremental `cb2f115..HEAD`, ref `main`, y jar `linepipes-1.2.0.jar`.
- **`python3 tools/check_models.py`:** **32011 comprobaciones OK** (4 tiers fisicos x 4 grosores = 364 modelos + 7 del Adaptador + 260 de las 20 inalambricas + 388 de las 20 tuberias de liquidos + tanque de prueba; carcasas: nucleo de 30 elementos con 1 vidrio grande #window por cara y 24 barras de marco perimetrales sin travesanos, 6 tapas de punta metalicas con 2/4/6/9 bocas #mouth sin cambios, brazos cortos (5+N) o con 4 vidrios grandes + 4 flechas + 12 barras de marco + N tubos #channel, overlays flow_z/flow_y con 4 flechas recortadas UV 3..13 y N tubos internos, multipart de 52 entradas sin cambios, iconos de cubo con frente de bocas y laterales de vidrio con marco/slime, texturas mouth/window/channel opacas o cutout con sello, 16 texturas originales frame/core/arm/cap sin cambios, cero caras coplanares dentro y entre piezas, 16x de 14-15 px y dentro del bloque; recetas, loot, tags e idiomas; tetones del Adaptador de 0.06 a 2.56 px; tuberias de items sin 16x).
- **H6-F1 `python3 tools/test_h6f1.py`:** **9/9 OK**: contrato estatico (20 bloques/items, 388 modelos de liquidos: 1x legado de 13/9 con vidrio y sello verde; 2x-16x con nucleo de 30 elementos, 1 vidrio grande por cara, 24 barras perimetrales, sin #glass ni travesanos; tapas de 3/5/7/10 sin cambios; brazos de 29/33/37 (2x/4x/8x vertical) con 4 vidrios grandes, 4 flechas UV [3,3,13,13] y N tubos #channel, o 7/9/11/14 en los cortos; flows de 6/8/10/13 con 4 flechas + N tubos; blockstates de 13/52 entradas sin cambios; texturas originales + mouth/window/channel; iconos de carcasa con rejilla frontal y vidrio lateral con marco y 1x legado; 16x de 14-15 px; `ArmState` 729 estados; receta 1x con bola de slime; recetas 2x/4x/8x/16x con rinde 2/1/1/1; loot, tag, tanque 4x16000 mB, nombres Tier 1-5 en 3 idiomas, tuberias de items sin cambios, tabla de caudal/buffer/canales, contrato Java/NBT/`IFluidHandler`/puertos/llave/comandos/canales dinamicos/Adaptador, `LiquidPipeBlock` con `BUNDLE_TUBE`/`BUNDLE_GAP`/`BUNDLE_BULGE = 0.02F`/`bundleParts`, Jade compileOnly aislado, version/docs 1.2.0 y `check_models`); multi-canal 2x con agua y lava a la vez en sus 2 canales (1000 mB/ciclo por canal, 2000 total), cada una en su tanque, sin mezcla y con 2000 mB conservados; 1x con un solo canal acepta un unico fluido y rechaza el segundo simulataneo mientras el canal esta ocupado (el otro queda intacto en la fuente) y lo acepta al vaciar el canal; filtros de insercion (agua a A, lava a B con cubeta resuelta) y de extraccion (solo lava sale) sobre Gold 2x y comandos add/list/clear/blacklist/whitelist; sin puerto no hay brazo ni conexion a tanque, cofre sin `FLUID_HANDLER` rechaza el puerto, instalar conecta y quitar desconecta; tabla de capacidad de 20 combinaciones con canales 1/2/4/6/9, metales distintos aislados, grosores distintos sin Adaptador no conectan (1x/2x y 8x/16x), Adaptador 1x-2x con caudal 500/ciclo y 1 canal, Hierro 2x a 1000/ciclo y 2 canales, 4x con 4 canales, 16x con 8000/ciclo, 9 canales y buffer 32000, Adaptador 8x-16x a 4000/ciclo y 6 canales, puerto Cobre limita a 250/ciclo, Adaptador no mezcla metales y Adaptador 2x-1x con agua y lava limita a 1 canal efectivo; persistencia NBT de 400 mB de agua + 400 mB de lava en 2x tras guardar/descargar/recargar chunk, con tanques intactos y entrega separada de 400+400 al vaciar el destino, y NBT antiguo de 4 canales en 1x/2x con los canales sobrantes conservados dormidos, Jade/info solo activos y transferencia solo del canal activo; Jade/diagnostico con canales exactos 1/2/4/6/9, capacidad, flujo, `Canales en uso: X/max`, info de red, flechas/modo/puertos y log con `JadePlugin` y `LinePipes 1.2.0 listo` sin errores de clases Jade; interaccion real con bot mineflayer (llave, puerto y cubeta). Las lecturas de persistencia NBT y Jade se mantienen deterministas con los modos en `off` durante la preparacion y espera de un despacho natural antes del ciclo forzado.
- **Regresion (24 suites previas, 228/228 comprobaciones OK, 0 omitidas):** total **25 suites, 237/237**.
- **Regresion de suites y `check_models`:** `test_v082` sigue en 23/23 con **1.020 modelos de bloque** (388 de liquidos; mismos modelos y blockstates que cb2f115, sin cambios de conteo).
- **Jade real y sin Jade:** con Jade 11.13.1+forge el servidor registra `com.connie.linepipes.JadePlugin` y `/linepipes jade` informa `Jade cargado: si`; sin el jar de Jade el mod carga (`LinePipes 1.2.0 listo`), `/linepipes jade` informa `Jade cargado: no` y el log no tiene `ERROR` ni errores de clases Jade.
- **Compilacion:** `./gradlew clean build --no-daemon --console=plain` BUILD SUCCESSFUL; jar `linepipes-1.2.0.jar` sin clases `snownee/jade`.
- **Supuestos:** canales por bloque segun grosor: 1 (1x), 2 (2x), 4 (4x), 6 (8x) y 9 (16x); capacidad por canal = 4 lotes de ciclo (Cobre 1000/2000/4000/8000/16000, Hierro 2000/4000/8000/16000/32000, Oro 4000/8000/16000/32000/64000, Netherita 8000/16000/32000/64000/128000 mB en 1x/2x/4x/8x/16x); caudal por canal = Cobre 250/500/1000/2000/4000, Hierro 500/1000/2000/4000/8000, Oro 1000/2000/4000/8000/16000, Netherita 2000/4000/8000/16000/32000 mB/ciclo; 16x exclusivo de liquidos (Tier 5) y las tuberias de items conservan 4 grosores. Carcasas 2x-16x con envolventes 9,4x4,2 / 9,4x9,4 / 14,6x9,4 / 14,6x14,6 px; una ventana grande de vidrio transparente con marco perimetral de 4 barras por cara lateral (sin travesanos) y sello slime perimetral; una flecha de flujo por cara lateral, tamano adaptado a la abertura y sentido out/in; canales internos opacos azulados visibles en rejilla 2x1/2x2/3x2/3x3 en tramos rectos/aislados y brazos; en codos/T/cruces el nucleo muestra el vidrio grande con marco y sello sin overlay de canales/flechas (los brazos conservan los suyos); bocas oscuras 2x1/2x2/3x2/3x3 solo en puntas libres/puertos/Adaptador (tapas y puertas sin cambios respecto a cb2f115); las bocas de los brazos van rehundidas 0.53 px y quedan ocultas en uniones del mismo grosor; brazos cortos de 0,7 px macizos. El fluido real no se renderiza dentro del tubo (sigue en Jade/comandos); los canales internos son textura estatica azulada, sin BER ni cambios de red/NBT. 1x, VoxelShape (`BUNDLE_BULGE=0.02F`), Adaptador y puertos sin cambios; NBT antiguo con 4 canales en 1x/2x conserva los sobrantes como dormidos; tanque de prueba `linepipes:test_tank` de 4 x 16 000 mB incluido en el mod; Jade muestra metal, Tier, grosor, flujo/capacidad por canal, canales exactos del grosor con nombre de fluido y mB, `Canales en uso: X/max` y puertos, con los vacios resumidos en una linea compacta en 8x/16x; los puertos de liquidos no tienen renderizador 3D propio (solo los de items).
- **Pendiente:** QA visual en `runClient` con Jade real y capturas (carcasas 2x/4x/8x/16x aisladas con una ventana grande de cristal con marco y sello por lateral y canales 2x1/2x2/3x2/3x3 visibles detras, flechas una por cara en rectos, lineas rectas sin bocas en las uniones, codos/T/cruces con vidrio grande sin mosaico, puntas con puerto/Adaptador, 1x legado, iconos, HUD con 6 y 9 canales, tanque, cubeta/llave en cliente) a cargo de mine.

## Pruebas del parche menor de modelos compartidos (1.2.0, 28 de diciembre de 2026)

- **Version:** `mod_version=1.2.0` (sin cambiar); commit sobre `0293ff51c6049868e10d72a3be34d7e29ddfef589d0cb649e84f43bb7c6857c2`; bundle incremental `0293ff5..HEAD`.
- **Presupuesto (`python3 tools/check_models.py`):** **21.534 comprobaciones OK**; imprime `Presupuesto de modelos: 98 JSON, 1214 elements, 4982 caras, 329923 bytes (329.9 KB), 58 referencias de blockstate.` Limites exigidos: <150 JSON (98), <3.073 elements (1.214), <4.000 KB (329,9 KB con bytes/1000; 322,2 KiB), <=1.516 referencias (58), sin JSON obsoletos. El validador comprueba plantillas/centinelas, enlaces de los 57 bloques, blockstates proxy, geometria 1x y de carcasas, texturas, iconos, recetas, loot, tags e idiomas.
- **Antes / despues por familia:**

| Familia | JSON antes -> despues | elements antes -> despues | KB antes -> despues | refs bloque antes -> despues |
|---|---|---|---|---|
| Fisicas 1x-8x (incl. oxidacion) | 364 -> 28 plantillas `item_*` | 3.388 -> 268 | 3.740,0 -> 95,3 | 364 -> 16 |
| Liquidos 1x | 52 -> 0 propias (reutiliza `item_1x`) | 484 -> 0 | 532,2 -> 0,0 | 52 -> 4 |
| Liquidos 2x-16x | 336 -> 60 plantillas `liq_*` | 5.968 -> 918 | 4.369,0 -> 224,0 | 832 -> 16 |
| Inalambricas | 260 -> 1 plantilla `wireless_core` (+ brazos `item_1x`) | 2.440 -> 14 | 2.683,2 -> 4,8 | 260 -> 20 |
| Adaptador | 7 -> 7 plantillas `adapter_*` | 7 -> 7 | 8,7 -> 3,3 | 7 -> 1 |
| Tanque | 1 -> 1 plantilla `test_tank` | 7 -> 7 | 7,7 -> 2,4 | 1 -> 1 |
| Proxy | 0 -> 1 `proxy.json` (usado por 57 blockstates) | 0 -> 0 | 0,0 -> 0,1 | 0 -> 0 |
| **Total** | **1.020 -> 98** | **12.294 -> 1.214** | **11.340,7 -> 329,9** | **1.516 -> 58** |

  Caras/quads de plantilla horneados al arrancar: **4.982** (96 referenciadas = 4.940; proxy 0; tanque 42) frente a 58.556 caras de los 1.020 modelos previos. La cache perezosa de quads retexturizados puede llegar como maximo teorico a 59.650 quads si se visitasen todas las paletas y variantes; en el mundo de prueba solo se horneo lo visible.
- **Cliente real Forge 1.20.1-47.4.10 + Jade 11.13.1+forge (produccion, Xvfb/llvmpipe, sin audio ni narrador):**
  - `-Xmx4G`: inicio hasta pantalla de titulo sin OOM; log `LinePipes cliente: 57 bloques dinamicos, 620852 estados enlazados, 96 plantillas de geometria, 0 sin hornear`; Jade carga `VanillaPlugin`, `UniversalPlugin`, `CorePlugin` y `com.connie.linepipes.JadePlugin`; 0 texturas faltantes/modelos sin hornear; heap tras GC 2.191.129 KB usados de 4.096 MB. Solo errores de entorno (narrador `flite` y OpenAL).
  - `-Xmx3G`: mismo arranque hasta pantalla de titulo sin OOM; heap tras GC 2.183.811 KB usados de 3.072 MB; 0 avisos de texturas/modelos.
  - `-Xmx3G` en mundo de prueba (singleplayer, Forge + Jade): se colocaron tuberias de liquidos 1x/2x/4x/8x/16x de varios metales, una linea de 16x, una de 8x, un codo 4x, una vertical 2x, tuberias fisicas, una inalambrica, un Adaptador y oxidacion; el jugador cargo en `(6.5, 120, 7.5)` y el log registro `LinePipes cliente: primer componente dinamico horneado (78 quads, ranura particle frame)`; captura `/var/tmp/opencode/client-prod/screenshots/2026-12-28_21.35.59.png` con tuberias renderizadas y tooltip Jade de `Gold Line Pipe (4x Huge)`; 0 OOM y 0 errores de modelo; heap tras GC 2.372.460 KB usados de 3.072 MB. Los avisos de registros no identificados de ese mundo provienen de copiar un guardado del servidor de pruebas y no aparecen en el arranque limpio.
- **Suites:** `test_h6f1.py` **9/9** (contrato estatico adaptado a plantillas/enlaces/proxy/Java cliente + 8 pruebas de servidor y bot); 24 suites previas **228/228**; total **25 suites, 237/237**. `gradlew clean build` BUILD SUCCESSFUL.
- **Supuestos/decisiones:** proxy de variante unica + `IDynamicBakedModel` cliente en lugar de rotaciones multipart (las rotaciones/hijos seguian multiplicando quads/predicados por estado); plantillas con centinelas y retexturizado por paleta; `in` por giro de UV 180 de `side` y flujo por rotacion de quads; 1x, puntas, iconos, `VoxelShape`, recetas, NBT, red y texturas curadas sin cambios.

## Pruebas 1.1.0 (28 de diciembre de 2026)

- **Version:** `mod_version=1.1.0`; fase H5-F1 (tuberias inalambricas con Perla de Ender) en un commit atomico sobre v1.0.0 `30085d3`; bundle `linepipe-1.1.0.bundle` (`30085d3..HEAD`, ref `main`) y jar `linepipes-1.1.0.jar`.
- **`python3 tools/check_models.py`:** **29265 comprobaciones OK** (364 modelos de tuberias fisicas + 7 del Adaptador + 260 de las 20 tuberias inalambricas; blockstates, texturas, recetas, loot, tags e idiomas).
- **H5-F1 `python3 tools/test_h5f1.py`:** **10/10 OK**: contrato estatico (20 bloques/items, 260 modelos, recetas encadenadas con Perla/Ojo de Ender, textos en 3 idiomas, grosor 1x y estado reducido, LineNetwork con nodos por dimension, Jade aislado, jar sin clases Jade, version/docs 1.1.0); T1 mismo chunk (4/ciclo, 8 items en 2 ciclos) y fuera de alcance en otro chunk (`out_of_range`, 0 movidos) mas alcance efectivo minimo T1+T5; T2 3x3 chunks (dx=1 mueve, dx=2 out_of_range); T3 5x5 (dx=2 mueve, dx=3 out_of_range); T4 toda la dimension (Overworld a 6 chunks mueve 4, T4+T4 entre Overworld y Nether out_of_range); T5 interdimensional Overworld<->Nether con Netherita (linked y 32 items/ciclo movidos en un ciclo); chunks cargados (al descargar el chunk destino estado `chunk_unloaded`, posicion lejana no cargada sin forzar, 0 movidos, fuente intacta; al recargar el enlace NBT persiste, vuelve `linked` y completa 16/16 en destino); velocidad/filtros/Adaptador (Iron inalambrico T2 4/ciclo 8/s, filtros whitelist dejan pasar solo hierro; Netherita fisica 2x + Adaptador + inalambrica 1x = red de 3 tubos con grosor 1x y 32/ciclo, sin Adaptador no conecta); reglas (Cobre-Hierro rechazado, sin puerto no hay brazo/conexion ni flujo, con puertos mueve 4); Jade opcional (`/linepipes jade` muestra metal, tier de alcance, enlace y estados `linked`/`no_peer`/`out_of_range`; con Jade real registra `JadePlugin`, sin Jade informa `Jade cargado: no` y el log no tiene errores de clases Jade).
- **Regresion (24 suites, 228/228 comprobaciones OK, 0 omitidas):** las 23 suites previas **218/218** (20 historicas 204 + H4 14) + H5-F1 **10/10**.
- **Compilacion:** `gradle test --no-daemon --console=plain` y `gradle clean build --no-daemon --console=plain` BUILD SUCCESSFUL; `./gradlew build` BUILD SUCCESSFUL; `linepipes-1.1.0.jar`.
- **Supuestos:** enlace 1:1 con Perla de Ender (A y B) o `/linepipes wireless link`, mismo metal, ambos chunks cargados sin forzar carga, reenlazar reemplaza la pareja; alcance efectivo = menor tier de ambos extremos; fuera de alcance el enlace queda `out_of_range` y no transfiere; T4 cubre toda la dimension actual y T5 cualquier dimension; tuberias inalambricas 4 metales x 5 tiers con grosor 1x, buffer 4 y sin oxidacion/encerado (Cobre fisico intacto); Jade 11.13.1+forge compileOnly muestra metal, tier de alcance, capacidad, enlace, estado del enlace y buffer.
- **Pendiente:** QA visual en `runClient` con Jade real (HUD de tuberia inalambrica: alcance, enlace y estado), aspecto 3D de los 20 bloques, enlace con Perla de Ender en cliente y chunk descargado a cargo de mine.

## Pruebas 1.0.0 (28 de diciembre de 2026)

- **Version:** `mod_version=1.0.0`; commits H4-F1 `d8c8303316c90d6f3b374723b1f995e169356afbea5daebaf11a21b35f35391f` (grosores y buffer), H4-F2 `560114f62c2b5a7dbdc6c02e2f67d5e23fd2f7ea6c46ed2df626ad3b8f740610` (Jade opcional) y H4-F3 (Adaptador universal); el bundle `linepipe-1.0.0.bundle` cubre `41bc5cf..HEAD` con ref `main`.
- **`python3 tools/check_models.py`:** **26119 comprobaciones OK** (4 tiers x 4 grosores = 364 modelos de tuberia + 7 del Adaptador; blockstates, texturas, recetas, loot, tags e idiomas).
- **H4-F1 `python3 tools/test_h4f1.py`:** **5/5 OK**: contrato estatico (16 bloques/items, 364 modelos, recetas con coste creciente 2/5/13/21, nombres por grosor en 3 idiomas, buffer 4/8/16/32 y sin GUI); tabla de capacidades por comando; los 16 bloques existen con su grosor y buffer en `/linepipes info` y mueven por ciclo 1/4/16/16 (Cobre), 4/8/16/32 (Hierro), 16/32/64/128 (Oro) y 32/64/128/256 (Netherita); Cobre 8x con destino de 1 hueco extrae 16, entrega 1 y retiene 15 en su buffer 32, y al liberar hueco salen primero los 15 y luego 1 nuevo conservando el total; 15 lingotes sobreviven a `save-all` + descarga/recarga del chunk (15/32), al romper caen exactamente 15 lingotes + 2 puertos y una tuberia nueva arranca vacia.
- **H4-F2 `python3 tools/test_h4f2.py`:** **3/3 OK**: Jade 11.13.1+forge solo `compileOnly` y sin clases `snownee.jade` en el jar; plugin `@WailaPlugin` con proveedor servidor/cliente y nucleo aislado; datos de HUD correctos (Cobre 2x expuesto/encerado con buffer 5/8, Netherita 8x 256/ciclo 512/s, Cobre 1x oxidado 0.25/s); carga sin errores sin Jade y con Jade 11.13.1+forge real instalado en el servidor, que registra `com.connie.linepipes.JadePlugin`.
- **H4-F3 `python3 tools/test_h4f3.py`:** **6/6 OK**: Adaptador bloque/item con 7 modelos, blockstate de caras, receta, loot, tag e idiomas; Hierro 1x - Adaptador - Hierro 2x conecta como red de 2 tubos con grosor 1x y mueve 4/ciclo; Netherita 4x - Adaptador - Netherita 8x rinde como 4x (128/ciclo, 256/s) y no 256/ciclo; Hierro 1x junto a Hierro 2x sin Adaptador no conecta y no mueve; el Adaptador no mezcla Cobre con Hierro, no acepta puertos y sin puerto la tuberia no conecta al cofre; al instalarlo fluye a 1/ciclo; un Adaptador compartido con Cobre 1x/2x y un Hierro aislado solo deja pasar la red de Cobre.
- **Regresion (23 suites, 218/218 comprobaciones OK, 0 omitidas):** las 20 suites previas **204/204** (`test_linepipes` 8, `test_arrows` 6, `test_port_filters` 10, `test_port_item` 7, `test_port_marks` 10, `test_wrench` 5, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13, `test_v050` 14, `test_v051` 9, `test_v060` 13, `test_v070` 16, `test_v082` 23, `test_v083` 18, `test_v084` 8, `test_h3f1` 7, `test_h3f2` 5, `test_h3f3` 7) + Hito 4 **14/14**.
- **Compilacion:** `gradle test --no-daemon --console=plain` BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle clean build --no-daemon --console=plain` BUILD SUCCESSFUL; `linepipes-1.0.0.jar`.
- **Supuestos:** buffer 4/8/16/32 items por bloque; capacidades Cobre 1/4/16/16 (2/8/32/32/s), Hierro 4/8/16/32 (8/16/32/64/s), Oro 16/32/64/128 a 5 ticks (64/128/256/512/s), Netherita 32/64/128/256 (64/128/256/512/s); Jade compilado contra 11.13.1+forge; el Adaptador no mezcla metales y aplica el grosor minimo (tramo mas lento) de la red.
- **Pendiente:** QA visual en `runClient` con Jade real (HUD), grosores 3D, buffer y Adaptador a cargo de mine.

## Pruebas 0.9.0 (28 de diciembre de 2026)

- **Version:** `mod_version=0.9.0`; commits H3-F1 `0bddd5368b34a80b939f17a58c2197d96bd5cf77b7ab452a3132faa6bb6334f8`, H3-F2 `d590df4cda879b3906448ac688e4ccf6d31cd746b6ee6eade022e0302638992d` y H3-F3 (commit final del hito).
- **`python3 tools/check_models.py`:** **4629 comprobaciones OK** (4 tiers, 91 modelos: 52 base + 39 de oxidacion del Cobre; blockstate de Cobre con 52 entradas; texturas y alpha validados).
- **H3-F1 `python3 tools/test_h3f1.py`:** **7/7 OK** (3 estaticas + 4 en servidor/bot): recursos y nombres de Netherite en 3 idiomas, recetas con `netherite_ingot`, tag `mineable/pickaxe`, ausencia de recursos Diamond, `MissingMappingsEvent` para `diamond_line_pipe`/`diamond_port`, `check_models`, bloque/item/recetas cargadas, 32 items/ciclo y 64 items/s, alias `netherite`/`netherita`, migracion del ordinal 3 de `PortTiers` devolviendo `netherite_port`, TNT que destruye Cobre y no Netherite, y rotura en supervivencia con bot.
- **H3-F2 `python3 tools/test_h3f2.py`:** **5/5 OK** (1 estatica + 4 en servidor): cruce de Hierro con 3 salidas y 24 objetos -> 8/8/8; salida llena omitida (12/0/12) y al vaciarse reincorporada sin acaparar (8/8/8); salida sin puerto omitida (6/0/6) y al reinstalarla recibe 4 de 12 como las demas; `RoundRobinTurn` persiste al descargar/recargar el chunk y el siguiente objeto va a la salida B (turno 4 % 3 = 1), no reinicia en A.
- **H3-F3 `python3 tools/test_h3f3.py`:** **7/7 OK**: contrato estatico; 4 etapas de oxidacion con ciclo 10/20/40/80 ticks y velocidad efectiva 2/1/0.50/0.25; avance real con `OxidationTicks=11995` -> exposed en ~0.6 s; encerado con panal via bot (`waxed=true`, consume 1 panal) y congelacion de la oxidacion; ralentizacion natural (sin oxidar >=3 objetos en ~2.3 s, oxidado <=1); Oro con impulso x2 (info y `capacity`, >=64 objetos en ~1.3 s frente a Hierro); capacidad Netherite 1x/2x/4x/8x = 64/128/256/512 items/s y Cobre 8x=32; handler de prueba con limite de slot 1024 y stack maximo 1024 (`tools/h3f3_testmod`, jar `h3test-1.0.0.jar` fuera del jar del mod): destino con 100 big_stack preexistente acepta 32 (sin tope fijo 64) y barril vanilla limita a 64 por slot.
- **Regresion historica (17 suites, 185/185 OK, 0 omitidas):** `test_linepipes.py` 8, `test_arrows.py` 6, `test_port_filters.py` 10, `test_port_item.py` 7, `test_port_marks.py` 10, `test_wrench.py` 5, `test_v031.py` 8, `test_v040.py` 7, `test_v041.py` 10, `test_v042.py` 13, `test_v050.py` 14, `test_v051.py` 9, `test_v060.py` 13, `test_v070.py` 16, `test_v082.py` 23, `test_v083.py` 18, `test_v084.py` 8. Total Hito 3: **204/204** comprobaciones en 20 suites.
- **Compilacion:** `gradle test --no-daemon --console=plain` BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle clean build --no-daemon --console=plain` BUILD SUCCESSFUL; `linepipes-0.9.0.jar` (225960 bytes, SHA-256 `2936d44297beab17434cc6577ee1b9bc56b148d9986b85c01d6c99f14d0dc0de`).
- **Supuestos documentados:** oxidacion del Cobre 12000 ticks por etapa, mezcla de patina 35/65/100%, ciclo 10/20/40/80 ticks y tope de 32 items/s en 8x; impulso del Oro x2 con ciclo natural de 5 ticks (64 items/s efectivos) manteniendo 16 por ciclo forzado.
- **Pendiente:** QA visual en `runClient` (capturas de las 4 etapas de oxidacion, encerado, Oro y Netherite) a cargo de mine.

## Pruebas 0.8.4 (28 de diciembre de 2026)

- `python tools/check_models.py`: **2732 comprobaciones OK** (modelos, texturas, recetas, loot tables, idiomas y renderizador sin cambios; la regla nueva no añade claves de idioma).
- `python tools/test_v082.py`: **23/23 comprobaciones OK** (tubería delgada y flechas de banda sin cambios).
- `python tools/test_v083.py`: **18/18 comprobaciones OK** (9 estáticas y 9 en servidor, actualizadas a la regla 0.8.4):
  - colocación encadenada cofre → tubería → tubería → tubería: la tubería junto al cofre sin puerto queda `west=false,east=true` con `west_arrow=in`; un barril sin puerto al sur deja `south=false`; contra piedra todo `out`;
  - instalar puertos oeste/este en los extremos mueve los 4 objetos de punta a punta sin girar flechas;
  - `Shift + llave` entre tuberías sigue desconectando/reconectando la unión simétrica con `Disconnected` persistente y flujo cortado; junto a barriles sin puerto las caras ya están en `false` y la llave no las conecta;
  - precedencia: oro entre dos barriles con puerto solo al oeste tiene `west=true,east=false`; el clic normal alterna `in ↔ out`; quitar el puerto devuelve el ítem y deja `west=false,east=false`; los Shift siguientes no reconectan el oeste.
- `python tools/test_v084.py`: **8/8 comprobaciones OK** (2 estáticas sin servidor y 6 en servidor con bot mineflayer):
  1. tubería junto a cofre sin puerto: `CONNECTIONS=false` en esa cara, sin brazo, y 0 objetos transferidos;
  2. instalar puerto con el ítem (clic derecho sobre la tubería) y con `/linepipes port ... install`: `CONNECTIONS=true` en ambas caras y los 4 objetos llegan al barril;
  3. quitar el puerto con `Shift + llave`: `west=false`, puerto devuelto al inventario y sin transferencia;
  4. tubería con tubería del mismo tier conecta y mueve objetos; `Shift + llave` desconecta la unión (sin flujo) y repetirlo la reconecta;
  5. colocar la primera tubería contra un cofre: brazo oculto (`west=false`), `west_arrow=in`; al instalar el puerto aparece el brazo (`west=true`) sin girar flechas.
  - extra: mundo 0.8.3 simulado (`west=true` guardado en blockstate y `Ports` sin puerto en el BlockEntity): al descargar/recargar el chunk se recalcula `west=false`, la tubería sigue en pie, conserva sus flechas y el cofre queda intacto.
- Suites de servidor anteriores: **136/136 comprobaciones OK** en 15 suites (`test_linepipes.py` 8, `test_arrows.py` 6, `test_port_marks.py` 10, `test_wrench.py` 5, `test_port_filters.py` 10, `test_port_item.py` 7, `test_v031.py` 8, `test_v040.py` 7, `test_v041.py` 10, `test_v042.py` 13, `test_v050.py` 14, `test_v051.py` 9, `test_v060.py` 13 y `test_v070.py` 16), con el bot mineflayer disponible y 0 omitidas.
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL con `linepipes-0.8.4.jar` (180434 bytes, SHA-256 `b0bb01115264b3235cdf93339e76e62e3806c60a7df6d426c90c6f975892003e`).
- Verificación visual en cliente real (`runClient`) pendiente para el QA de Angel.

## Pruebas 0.8.3 (28 de diciembre de 2026)

- `python tools/check_models.py`: **2732 comprobaciones OK**: las 2726 base con las 6 texturas nuevas de triángulos (los 52 modelos sin cambios y 0 caras coplanares solapadas) más 6 comprobaciones de las 2 claves de mensaje nuevas (`face_disconnected`/`face_reconnected`) en los 3 idiomas.
- Paquete `linepipes-v083-triangle-textures.zip` (2324 bytes, SHA-256 `0c3ec1e0d83b67ac665f43d272b7b3b985f1aa1e39e999d222c68570d7d48c7e`): los 6 PNG quedaron instalados byte a byte en `src/main/resources/assets/linepipes/textures/block/` con los SHA-256 de la tarea (`port_indicator_extract` `7f5977b2…e83c`, `port_indicator_insert` `4c17898e…6914`, los 4 `*_arm` idénticos `0f6f0ce5…f833`). Sin cambios en modelos, UV, blockstates, `PipePortRenderer` ni la tabla `k`.
- `python tools/test_v083.py`: **18/18 comprobaciones OK** (9 estáticas sin servidor y 9 en servidor Forge 1.20.1 con RCON y bot mineflayer):
  - `getStateForPlacement`: cofre → tubería → tubería → tubería colocado con jugador; cada tubería nace con `west_arrow=in` y `east_arrow=out` (resto `out`), la cadena mueve los 4 objetos de punta a punta; un barril/piedra añadido después cambia `CONNECTIONS` sin reorientar flechas; contra piedra las 6 flechas quedan en `out`.
  - `Shift + clic derecho` con llave sobre la cara este de la tubería 1: `Disconnected` `[0,0,0,0,0,1]` y `[0,0,0,0,1,0]`, `CONNECTIONS=false` en ambas caras, puertos y flechas intactos y 0 objetos movidos; repetirlo desde una cara no-brazo reconecta ambas (el brazo desconectado más cercano) y vuelve el flujo. Con vecino barril solo cambia esa cara.
  - Persistencia NBT: `Disconnected` sobrevive a `save-all flush` + descarga/recarga del chunk, sigue desconectado tras `neighborChanged` al colocar/quitar bloques vecinos y la llave reconecta tras la recarga.
  - Precedencia: clic derecho normal alterna `in ↔ out` sin tocar `CONNECTIONS`; `Shift + clic derecho` sobre cara con puerto lo quita y devuelve el ítem de su tier; sin puerto alterna desconexión/reconexión.
- Suites de servidor: **145/145 pruebas OK** (las 136 anteriores más las 9 nuevas con bot mineflayer, 0 omitidas).
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL con `linepipes-0.8.3.jar` (SHA-256 `c22ef9c704d1067c371a00a0e9fe4dbfc4bf4ba947506607d4d6e66042b6caa5`).
- Verificación visual en cliente real (`runClient`) pendiente para el QA de Angel.

## Pruebas 0.8.2 (28 de diciembre de 2026)

- `python tools/check_models.py`: **2726 comprobaciones OK**, con el vidrio del núcleo `[6.0, 6.0, 6.0]`..`[10.0, 10.0, 10.0]`, los 52 modelos delgados con `render_type: minecraft:cutout`, y 0 caras coplanares solapadas.
- Paquete `linepipes-v082-slim-models.zip` (37176 bytes, SHA-256 `db006966645e5182ab69c24776c815249fec99f229591fb798462520fe16f3da`): los 52 modelos JSON quedaron instalados tal cual; frente a 0.8.1 solo cambian `from`/`to` y las 20 texturas no cambian.
- `VoxelShape` 5.45..10.55 en `PipeBlock.java` y cajas nuevas de `COLLARS`/`BANDS`/`SOCKETS` en `PipePortRenderer.java`; `drawBandBox(..., Direction port)` con rotación cíclica `k` explícita por `Direction` (sin `ordinal()`) deja **24/24** caras laterales correctas para extracción e inserción y **12/12** tapas con el mapeo original (`python tools/test_v082.py`: **23/23 comprobaciones OK**).
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas; `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL con `linepipes-0.8.2.jar` (SHA-256 `8bc4af3ee8dd57788b97a485783c77c69dc6ffdea197742e2481e97a48e7a352`).
- Verificación visual en cliente real (`runClient`) pendiente para el QA de Angel.

## Pruebas 0.8.1 (28 de diciembre de 2026)

- `python tools/check_models.py`: **2726 comprobaciones OK**, con `"render_type": "minecraft:cutout"` en los 52 modelos de tubería, alpha 0/255 con píxeles transparentes y opacos en `*_core.png` y `*_arm.png` de los 4 tiers, alpha 255 completo en `*_frame.png`, `*_cap.png` y `*_socket.png`, y los 38 PNG del mod decodificados completos.
- Paquete `linepipes-v081-cutout-glass.zip` (263941 bytes, SHA-256 `eed5a16e6e7ddfe2bf40a4de4049b01ed0f2c4fc8d9c555d1f0b27d6d1b269f4`): los 8 PNG nuevos `*_core.png` y `*_arm.png` y los 52 modelos JSON quedaron instalados byte a byte; `*_cap.png`, `*_frame.png`, `*_socket.png`, iconos de ítem, collares e indicadores sin cambios.
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas; `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL con `linepipes-0.8.1.jar` (SHA-256 `f92ee4451606e049175f52469e715f5d1e7f4d987f6094a6aded43e5ea1656a9`).
- Verificación visual en cliente real (`runClient`) pendiente para el QA de Angel.

## Pruebas 0.8.0 (28 de diciembre de 2026)

- `python tools/check_models.py`: **2638 comprobaciones OK**, con los 4 tiers, los 38 PNG del mod decodificados completos (CRC, zlib, filtros y píxeles RGBA), los 4 `*_frame.png` nuevos incluidos, núcleo de 13 elementos, brazos de 9 con 4 caras `#side` y tapa `#cap` exterior, y 0 caras coplanares solapadas dentro de cada modelo o entre núcleo y brazos.
- Paquete `linepipes-v080-block-textures.zip` (SHA-256 `142f743360342e56550d057809a70d06791eaa205391f321d3c14996931ac0da`): los 20 PNG quedaron instalados byte a byte en `textures/block/` y los 52 modelos JSON de `reference/models/block/` copiados tal cual en `models/block/`, sin recolorear ni modificar. Iconos de ítem de 0.7.2, collares de puerto e indicadores de modo sin cambios.
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas; `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL con `linepipes-0.8.0.jar` (SHA-256 `a7407f1723ecc07469d301e271dcffacf4bfeb7d20071b56a7b01fa982c9ff87`).
- Verificación visual en cliente real (`runClient`) pendiente para el QA de Angel.

## Pruebas 0.7.2 (28 de diciembre de 2026)

- `python tools/check_models.py`: **1686 comprobaciones OK**, con los 4 modelos de ítem de tubería usando `minecraft:item/generated` y `layer0` propio, los 4 iconos nuevos `textures/item/*_line_pipe.png` y la decodificación completa de los 34 PNG del mod (CRC, zlib, filtros y píxeles RGBA).
- Paquete aprobado `linepipes-v072-icons-16x16.zip` (SHA-256 `8f2eddb7bdf14ee8d92c3f945b4e448ecc414bf7a37dde2009a2a23dde6917ca`): los 8 PNG quedaron instalados byte a byte en `textures/item/`, sin recolorear ni modificar.
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas; `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL con `linepipes-0.7.2.jar` (SHA-256 `5ef3f5cc4f76d08f6d80e28f64a172e83182fceb2dfca3099180903b819682f6`).
- Verificación visual en cliente real (`runClient`) pendiente para el QA de Angel.

## Pruebas 0.7.1 (27 de diciembre de 2026)

- `python tools/check_models.py`: **1670 comprobaciones OK**, incluida la decodificación completa de los 30 PNG bajo `textures/` (CRC, zlib, filtros y píxeles RGBA).
- `tools/gen_tiers.py`: píxel transparente corregido a 4 bytes RGBA; regenerados `iron_port.png`, `gold_port.png` y `diamond_port.png` (16×16 RGBA válidos).
- `PortScreen`/`PortMenu`: 3 px más de aire bajo el título (`TIER_Y=19`, `CONTEXT_Y=29`, `MODE_Y=39`, panel 319 px) sin solapes en `Prioridad`, `Orden` ni los 15 slots de Diamante.
- Suites de servidor: **136/136 pruebas OK**; `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL con `linepipes-0.7.1.jar`.

## Pruebas 0.7.0 (27 de diciembre de 2026)

- `python tools/check_models.py`: **1639 comprobaciones OK** sobre los 4 tiers de tuberías y puertos (modelos, blockstates, texturas, recetas, loot tables, idiomas y las 6 direcciones por `Direction` de `PipePortRenderer`).
- `python tools/test_v070.py`: **16 pruebas** en servidor Forge 1.20.1 con RCON y bot mineflayer: no conexión entre tiers distintos y líneas paralelas aisladas; velocidad exacta por ciclo 1/4/16/32 ítems cada 10 ticks y cadencia natural; lote multi-stack y repartido entre 4 destinos; combinaciones mixtas puerto/tubería; presupuesto compartido y round-robin; slots de filtro 3/6/9/15 y slots ocultos ignorados; `/linepipes info` y recetas; rechazo de reemplazo; drops exactos por `PortTier`; rotura en supervivencia y creativo; retiro con llave agachado y mano vacía; GUI única por tier con velocidad efectiva; migración NBT 0.6.0 con persistencia real.
- Las suites anteriores se actualizaron a los slots de cobre (3) y la GUI dinámica; el resumen completo se anota en `CHANGELOG.md`.



Fecha: 12 de diciembre de 2026.

## Entorno

- Servidor Forge 1.20.1 (47.4.10), Java 17.0.21.1, 2 GB de RAM.
- Mod: `linepipes-0.1.0.jar`, sin otros mods de tuberías cargados.
- Pruebas por RCON sobre un mundo plano de prueba, área `-2..8 / 99..101`.
- Script: `prototipo-linepipes/tools/test_linepipes.py`.

## Montaje

```
[cofre fuente 0,100,0] -- [tubo 1] -- [tubo 2] -- [tubo 3]
                                        |             |
                             [cofre A 2,100,1]  [cofre B 3,100,1]
```

La cara oeste del tubo 1 es `pull`. Las caras sur de los tubos 2 y 3 son `push`.

## Resultado

| # | Prueba | Esperado | Resultado |
|---|---|---|---|
| 1 | Secuencia de estaciones | 64 hierro se llenan en A y B queda vacía | pasa |
| 2 | Filtro de item en A | 32 cobre en A, 32 hierro en B | pasa |
| 3 | Estaciones llenas | la fuente queda intacta, 0 movidos | pasa |
| 4 | Prioridad 5 en B | B recibe los 32 hierro, A nada | pasa |
| 5 | Filtro por etiqueta `#forge:ingots` | A acepta 16 hierro | pasa |
| 6 | Overflow: A llena de piedra | B recibe los 48 hierro | pasa |
| 7 | `/linepipes info` | lista 3 tubos y 3 puertos con modo, prioridad, orden y llenado | pasa |

Salida real de la prueba 7:

```
Red de 3 tubos, controlador en 1, 100, 0
Puertos: 3
  0, 100, 0 cara west modo pull prio 0 orden 4 dist 0 lleno 4% reglas 0
  2, 100, 1 cara south modo push prio 0 orden 3 dist 1 lleno 100% reglas 0
  3, 100, 1 cara south modo push prio 0 orden 3 dist 2 lleno 3% reglas 0
```

## Qué quedó comprobado

- El grafo de red detecta los tubos conectados y los puertos de inventario.
- El reparto respeta prioridad, demanda (llenar una estación antes de pasar a la siguiente),
  orden y distancia.
- Los filtros por item y por etiqueta funcionan y una cara con permitir se vuelve lista blanca.
- No se pierden items: sin destino válido, la fuente no se vacía.
- La configuración persiste en la tubería (probado al recargar el mundo entre pruebas).

## Sin comprobar

- Aspecto visual en cliente: no hay perfil 1.20.1 con sesión de Minecraft aquí.
- Compatibilidad con máquinas de otros mods (solo se probó con cofres).
- Rendimiento en redes grandes (la prueba usa 3 tubos y 3 puertos).

## Marcador de puerto (27 de diciembre de 2026)

`tools/test_port_marks.py`, mismo servidor Forge 1.20.1. Montaje: barriles en fuente `0,100,0`, estación A `2,100,1` y estación B `3,100,1`, con tubos en `1,100,0`, `2,100,0` y `3,100,0`.

| # | Prueba | Esperado | Resultado |
|---|---|---|---|
| 1 | Fuente INPUT + estaciones OUTPUT | 64 hierro en A, B vacía, fuente 0 | pasa |
| 2 | A OUTPUT + fuente auto | A recibe los 64, B nada | pasa |
| 3 | A OUTPUT con 20, fuente auto con 10, B vacía | A 30, B 0, fuente 0 y estable | pasa |
| 4 | A INPUT con 30, colector OUTPUT vacío | A 0, colector 30, B 0 y estable | pasa |
| 5 | Quitar marca (`clear`) | vuelve el reparto auto (21 / 22 / 21) | pasa |
| 6 | Alias `entrada`/`salida`, marca inválida y tubo como posición | acepta alias y rechaza con mensaje claro | pasa |
| 7 | Item `linepipes:port_marker` | existe y se invoca con `/summon` | pasa |
| 8 | Ritmo: 1 item por ciclo y 1 ciclo cada medio segundo | un `run` mueve 1; 3 items salen solos en ~2,5 s | pasa |
| 9 | Persistencia tras reiniciar el servidor | `/linepipes info` muestra `marca input` | pasa |

Las 8 pruebas anteriores de `test_linepipes.py` siguen pasando sin marcas y con el ritmo nuevo (1 item por ciclo; auto reparte 21 / 21 / 22). El ritmo se probó en `test_port_marks.py`: tras llenar 3 items y forzar un ciclo, hay 1 en destino a los 0,2 s y los 3 a los 2,8 s sin forzar nada.

**Sin comprobar:** el clic derecho del jugador con el marcador en el cliente (no hay sesión de Minecraft en el servidor de prueba). El registro del item, el comando, la lógica de red y el guardado sí están probados.

## Recetas y catalogo (27 de diciembre de 2026)

- `linepipes recipes` en el servidor: `linepipes:line_pipe` cargada y `linepipes:port_marker` cargada.
- `test_linepipes.py`: 8 de 8 tras el cambio.
- Creativo: la pestaña LinePipes añade los dos items; además la tubería va a Bloque de redstone y el marcador a Herramientas y utilidades.
- JEI: al ser recetas de crafteo normales, JEI las lista automáticamente con su receta y en la lista de ingredientes.
- Textura del marcador: `item/port_marker.png` (16x16) incluida en el jar.

**Sin comprobar:** la pantalla de JEI y las pestañas de creativo dentro del cliente. Requiere reiniciar el juego para cargar el jar nuevo.

## Texturas de cobre mate con flechas (27 de diciembre de 2026)

- `tools/gen-textures.mjs` genera `pipe_core.png` (caja de unión con casquillo), `pipe_arm.png` (placas con tuercas y flecha) y `pipe_cap.png` (brida del extremo), todas de 16x16.
- `tools/gen_assets.py` genera los modelos con UV completa por cara y el giro de la flecha por cara. Comprobado con las tablas de `FaceInfo` de 1.20.1: en los 24 lados con flecha de los 6 brazos, la flecha apunta hacia fuera en la dirección del brazo (norte, sur, este, oeste, arriba, abajo).
- El jar se compiló (`BUILD SUCCESSFUL`) con las tres texturas y los modelos nuevos; `linepipes recipes` sigue dando las dos recetas cargadas.
- `test_linepipes.py`: 8 de 8. `test_port_marks.py`: todas en OK, incluido el ritmo y la persistencia.

**Sin comprobar:** cómo se ven las texturas y las flechas dentro del cliente y en JEI. Requiere cerrar Minecraft por completo y volver a abrirlo para cargar el jar nuevo. La vista previa adjunta es un montaje isométrico aproximado hecho con las texturas y los modelos reales, sin la iluminación del juego.

## Flechas manuales con llave (27 de diciembre de 2026)

- **Llave de tubería** `linepipes:pipe_wrench`: icono 16x16 de cobre (`pipe_wrench.png`), receta de 3 lingotes de cobre en diagonal y 1 palo, en la pestaña LinePipes y en Herramientas y utilidades.
- **Flechas por brazo:** cada brazo tiene dos modelos (`line_pipe_arm_<cara>.json` hacia fuera y `line_pipe_arm_<cara>_in.json` hacia dentro). El bloque guarda la propiedad `<cara>_arrow` (`out` por defecto, o `in`) y el blockstate elige el modelo.
- `check_models.py` (sin servidor): 244 comprobaciones OK. Comprueba que las 24 caras con flecha apuntan hacia fuera en los modelos normales y hacia dentro en los `_in`, que el blockstate cubre los 13 estados (núcleo y 6 brazos × 2 sentidos), texturas, recetas e idiomas.
- `test_wrench.py` en servidor: 5 de 5.
  - Tubería nueva: las 6 flechas nacen en `out`.
  - `/linepipes arrow` con `in`, `dentro`, `toggle`, `girar`: cambia solo el brazo pedido y rechaza dirección inválida o posición sin tubería.
  - Las 6 propiedades `<cara>_arrow` aceptan `in` y `out`.
  - `linepipes:pipe_wrench` registrado (item invocado y leído con `/data get`) y su receta cargada: `linepipes recipes` da las 3 recetas.
  - Transporte con flechas en `in`: entonces las flechas solo cambiaban el dibujo y el reparto seguía igual (4 en A, fuente vacía). Desde el cambio siguiente las flechas dirigen el flujo; ver la sección nueva.
- Persistencia: tras apagar y volver a encender el servidor, `execute if block 1 100 0 linepipes:line_pipe[west_arrow=in,east_arrow=in,up_arrow=in,down_arrow=out]` respondió `Test passed`.
- `test_linepipes.py` 8 de 8 y `test_port_marks.py` todas en OK tras el cambio.

**Sin comprobar en cliente:** el clic derecho real de la llave sobre un brazo, el giro visual de la flecha al instante y el aspecto de la llave en mano, inventario y JEI. El servidor y los modelos están comprobados; para verlo hay que cerrar Minecraft por completo y volver a abrirlo con el jar nuevo. La vista previa adjunta es un montaje isométrico aproximado con las texturas y los modelos reales.

## Flechas que dirigen el flujo y puerto de conexión con interfaz (27 de diciembre de 2026)

### Flechas funcionales

- Cada brazo es entrada (`in`, la flecha apunta a la unión) o salida (`out`, apunta hacia fuera). Un objeto solo cruza entre dos tubos si la flecha del primero sale hacia el segundo y la del segundo entra desde el primero; las otras tres parejas bloquean la unión. En un brazo que toca inventario, `in` saca de él y `out` mete en él.
- Una tubería nueva nace con las seis flechas en `out`: no tiene entradas y no mueve nada hasta alinear el camino. Para una línea oeste→este: brazos oeste en `in` y brazos este en `out`.
- `tools/test_arrows.py`: 6 de 6.
  - Tubería nueva toda en `out`: 8 objetos en la fuente y 0 movidos.
  - Flechas al este sin tocar modos: los 8 objetos llegan a A.
  - Unión P1-P2 con 4 parejas de flechas: solo pasa con P1 este `out` y P2 oeste `in`; `in`/`out`, `out`/`out` e `in`/`in` bloquean.
  - Flechas al oeste: A (sur `in`) como fuente vacía sus 5 objetos en SRC y B no recibe.
  - Girar el brazo sur de A a `in` lo saca de destinos: los 6 objetos de SRC siguen hasta B.
  - Bifurcación con A como fuente (sur `in`, rumbo a B abierto): los 5 objetos van a B y SRC no recibe.
- `tools/test_wrench.py`: 5 de 5 (estado de las flechas, comando `/linepipes arrow`, receta e item, y que girar las flechas basta para mover 3 objetos sin tocar modos). Se ajustaron las pruebas para no exigir un número exacto de movimientos forzados cuando el tick automático ya movió alguno.
- `tools/test_linepipes.py`: 8 de 8. `tools/test_port_marks.py`: todas en OK. La marca antigua sigue mandando sobre el modo de la cara; si la marca y la flecha se contradicen (por ejemplo Salida con flecha `in`), el puerto queda bloqueado hasta girar la flecha o quitar la marca (probado en `test_port_marks.py`).

### Puerto de conexión con interfaz y filtros

- **Interfaz:** `PortMenu` + `PortScreen` (registrados en `linepipes:port`). Se abre con clic derecho a mano vacía en un tubo que toque inventario. Dos columnas: Extracción e Inserción. Cada una tiene botones `Extraer`/`Insertar`, `Lista blanca`/`Lista negra`, `Metadatos` y 9 casillas de filtro. El objeto de la casilla es la entrada del filtro; clic en la casilla lo devuelve.
- **Filtros:** `PortFilter` por cara y lado (extracción e inserción), guardados en el NBT `PortFilters` del bloque del tubo. Lista vacía = sin filtro. Metadatos No compara solo el tipo de objeto; Sí exige el mismo NBT (nombre, encantamientos, daño...). Si se rompe el tubo, las entradas de los filtros caen al suelo.
- **Comandos:** `/linepipes port <pos> <cara> extract|insert add <objeto>|clear|list|whitelist|blacklist|meta on|off`.
- `tools/test_port_filters.py`: 10 de 10.
  - Extracción lista blanca: sale el cobre (8) y el hierro (8) se queda. Extracción lista negra: se bloquea el cobre (5) y sale el hierro (5).
  - Inserción lista blanca: a A solo entra el hierro (6); el cobre se queda. Inserción lista negra: el hierro no entra y el cobre sí (4).
  - Metadatos No (por defecto): un filtro de hierro normal también saca hierro con NBT (4 + 4 a A).
  - Metadatos Sí: el filtro de hierro normal solo saca el normal (4 a A) y el hierro con NBT se queda (4 en SRC); un filtro con NBT (`minecraft:iron_ingot{LinePipesTest:1b}`) solo saca esa variante (3 a A, 3 normales se quedan).
  - Inserción con metadatos Sí: solo entra el hierro normal; la variante con NBT se queda en la fuente.
  - Lista llena a las 9 entradas, repetidos rechazados y `clear` la deja en 0/9.
  - NBT `PortFilters` escrito en el bloque con la lista, `Whitelist` y `MatchNbt`.
- **Persistencia tras reiniciar el servidor:** `execute if block 1 100 0 linepipes:line_pipe[west_arrow=in,east_arrow=in,up_arrow=in,down_arrow=out]` respondió `Test passed`; el filtro de extracción siguió en lista negra, metadatos Sí y cobre; el de inserción en lista blanca, metadatos No y hierro; `linepipes info` mostró `filtroExtraer[negra 1 con meta] filtroMeter[blanca 1 sin meta]`.
- `tools/check_models.py` (sin servidor): 253 comprobaciones OK. El jar 0.2.0 pesa 80266 bytes y contiene `PortFilter`, `PortMenu`, `PortScreen` y `ClientSetup`.
- **Versionado:** la versión se define solo en `gradle.properties` (`mod_version=0.2.0`); el jar sale como `linepipes-0.2.0.jar`, el manifiesto lleva `Implementation-Version: 0.2.0` y `mods.toml` `version="0.2.0"`. El jar `0.1.0` anterior queda archivado en `salidas\versiones\` del espacio de trabajo local. El servidor de prueba cargó el 0.2.0 sobre el mundo existente (aviso de Forge `linepipes (version 0.1.0 -> 0.2.0)`), con las 3 recetas cargadas y las flechas y filtros guardados intactos.

**Sin comprobar en cliente:** abrir la pantalla con clic derecho, pulsar sus botones, arrastrar objetos a las casillas de filtro y ver la sincronización en vivo. El lado servidor (menú registrado, datos, filtros, comandos, persistencia) está probado. Requiere cerrar Minecraft por completo y volver a abrirlo con el jar nuevo.

## Puerto de conexión como item aparte (27 de diciembre de 2026, versión 0.3.0)

En la 0.2.0 el puerto era implícito en cada cara del tubo que tocaba un inventario. En la 0.3.0 el puerto es un item propio, `linepipes:port` (Puerto de conexión), que se instala en la cara del tubo junto al inventario. Sin puerto instalado, esa cara no intercambia nada.

- **Item y receta:** `linepipes:port` registrado, receta cargada (`linepipes recipes`: las 4 recetas cargadas) y textura `item/port.png` generada por `tools/gen_port.py`. En la pestaña LinePipes y en Herramientas y utilidades; JEI la muestra como receta normal.
- **Uso en juego (lógica server-side):** `PortItem.useOn` instala el puerto en la cara con inventario (`PipeBlock.inventoryFaceFor`), gasta 1 unidad si no es creativo y abre la interfaz; si el puerto ya está, solo abre la pantalla. Con la mano vacía, clic derecho con agachado quita el puerto, devuelve el item y hace caer los objetos de sus filtros. `PipeBlock.use` solo abre la pantalla si hay un puerto instalado en esa cara o en otra del mismo tubo.
- **Estado:** los puertos instalados se guardan como `Ports` (un byte por cara, orden down/up/north/south/west/east) en el NBT del bloque; los filtros siguen en `PortFilters`. Romper el tubo hace caer un puerto por cada cara que lo tuviera y los objetos de los filtros.
- **Comandos:** `/linepipes port <pos> <cara> install` y `remove`. `install` rechaza caras sin inventario o con puerto repetido; los comandos `extract`/`insert` rechazan caras sin puerto instalado.
- **Flujo:** `LineNetwork.collectPorts` ignora las caras sin puerto instalado; el resto de la lógica (flechas, modos, marcas, prioridad y filtros) no cambia.
- `tools/check_models.py` (sin servidor): **264 comprobaciones OK** (modelo y textura del puerto, receta, claves de idioma nuevas y las de la interfaz).
- `tools/test_port_item.py`: **7 de 7**.
  - Item `linepipes:port` registrado y las 4 recetas cargadas.
  - Sin puertos instalados: 8 objetos en la fuente y 0 movidos aunque las flechas y los modos estén bien; `info` muestra `Puertos: 0`.
  - Instalar por comando en SRC, A y B: los 8 objetos salen hacia A; `info` muestra `Puertos: 3`.
  - `install` rechaza una cara sin inventario; repetir `install` avisa; `extract add`/`list` sin puerto instalado responden con error claro; `Ports` escrito en NBT (`[0B, 0B, 0B, 0B, 1B, 0B]` en la cara oeste).
  - Quitar el puerto de A lo saca de destinos (4 objetos derivados a B) y limpia su filtro; reinstalarlo reactiva A (4 objetos a A). Quitar el puerto de la fuente bloquea toda la salida; reinstalarlo la reabre.
  - `Ports` persiste con los bytes esperados en cada tubo.
- **Pruebas existentes adaptadas:** cada montaje instala los puertos en las caras que tocan los barriles/cofres antes de probar el flujo. `test_linepipes.py` 8/8, `test_arrows.py` 6/6, `test_wrench.py` 5/5, `test_port_marks.py` todas en OK y `test_port_filters.py` 10/10.
- **Versión y jar:** `gradle.properties` pasó a `mod_version=0.3.0`; `linepipes-0.3.0.jar` pesa 86608 bytes (SHA-256 `87323712F8BBC225...`) y el jar `0.2.0` queda archivado en `salidas\versiones\` del espacio de trabajo local. El servidor cargó la 0.3.0 sobre el mundo existente (aviso de Forge `linepipes (version 0.2.0 -> 0.3.0)`).
- **Persistencia tras reiniciar el servidor:** tras `save-all flush`, apagar y encender, `data get block` devolvió `Ports` con los bytes guardados en los tubos, `linepipes info` mantuvo los puertos y filtros (`filtroExtraer[negra 1 con meta]`, `filtroMeter[negra 1 sin meta]` en las caras guardadas), y las 4 recetas seguían cargadas. El mundo de prueba quedó con los tubos 1 y 2 colocados por la última prueba.

**Sin comprobar en cliente (0.3.0):** el clic derecho real con el item Puerto sobre la tubería (instalar y abrir la pantalla), el clic derecho a mano vacía sobre un puerto instalado, el clic agachado para quitarlo, el arrastre de objetos a las casillas y el aspecto del icono nuevo en inventario/JEI. El registro, la lógica de instalación/quitado, el flujo, los comandos, el NBT y la persistencia están probados en servidor.

## Correcciones 0.3.1 (27 de diciembre de 2026)

- **Rotura por jugador con bot (mineflayer):** en supervivencia caen la tubería, el puerto instalado y los objetos de sus filtros; en creativo no cae ninguno de esos objetos. La rotura sin jugador (`setblock`) sigue tirando puerto y filtros.
- **Comandos:** `port ... remove` devuelve `linepipes:port` y los objetos de sus filtros; `port ... clear` deja caer solo los objetos de ese filtro y conserva el puerto y el filtro del otro lado.
- **Destino alternativo:** con un puesto de pociones de prioridad 5 (no acepta lingotes de hierro) el hierro sigue hasta el barril B; con botellas de vidrio el puesto sí las recibe y el hierro va a B.
- **Suite:** `test_v031.py` 8/8 (estable en 5 repeticiones), `test_linepipes.py` 8/8, `test_arrows.py` 6/6, `test_port_marks.py` 10/10, `test_wrench.py` 5/5, `test_port_filters.py` 10/10, `test_port_item.py` 7/7. `check_models.py`: 264 comprobaciones OK.

## Puerto instalado dibujado y estado visual sincronizado (27 de diciembre de 2026, versión 0.4.0)

- **Render:** `PipePortRenderer` (registrado en `ClientSetup` como `BlockEntityRenderer` de la tubería) dibuja sobre cada cara con puerto un collar de cobre con brida y una banda indicadora según el modo efectivo: ámbar para extracción (`extract`), azul para inserción (`insert`), verde para ambos (`both`) y gris con aspa para apagado (`off`). Una cara junto a inventario sin puerto muestra un brazo con boca oscura (`pipe_socket`), sin collar ni banda. El blockstate conserva solo sus 13 entradas originales (sin propiedades nuevas, para no multiplicar estados).
- **Sincronización:** `PipeBlockEntity` guarda `Visuals` (un byte por cara, orden DOWN/UP/NORTH/SOUTH/WEST/EAST; 0 none, 1 extract, 2 insert, 3 both, 4 off), lo incluye en `getUpdateTag()` (`saveWithoutMetadata`) y devuelve `ClientboundBlockEntityDataPacket.create(this)` en `getUpdatePacket()`. Instalar/quitar puerto, cambiar modo por comando o interfaz, y marcar Entrada/Salida/limpiar en el inventario recalculan `Visuals` y llaman a `sendBlockUpdated`. Al cargar un chunk, el refresco se aplaza al primer tick del servidor (`visualDirty`) para no bloquear el hilo de carga.
- **Texturas:** `tools/gen_port_visual_textures.py` genera `port_collar.png`, `pipe_socket.png` y `port_indicator_extract/insert/both/off.png` (16x16). `check_models.py`: **276 comprobaciones OK** (incluye las 6 texturas nuevas y valida PNG 16x16).
- **Pruebas en servidor:** `test_v040.py` **7/7**: `Visuals`/`Ports` en cero sin puertos; instalar west lo marca `both` y quitarlo `none`; modos `pull=extract`, `push=insert`, `off=off`, `auto=both`; marcador Entrada/Salida/limpiar actualiza el visual; la flecha se conserva; cara entre tuberías rechaza puerto; `Ports` y `Visuals` persisten con `save-all`. Suite completa: `test_v031.py` 8/8, `test_linepipes.py` 8/8, `test_arrows.py` 6/6, `test_port_marks.py` 10/10, `test_wrench.py` 5/5, `test_port_filters.py` 10/10, `test_port_item.py` 7/7 (61/61 en total). `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.4.0.jar` SHA-256 `0602b3fb6fc05dd8583877e389b035e7ad2b4b16553b7cd438c170c10b4a5360`.
- **Sin comprobar en cliente real:** no hay cliente gráfico en este entorno, así que no se ha visto el render en pantalla; se validan la compilación del renderizador, las texturas y el estado `Visuals` sincronizado en servidor.

## Cofres dobles, hornos, tolvas, creativo y drops (27 de diciembre de 2026, versión 0.4.2)

- **Cofres dobles:** `LineNetwork` reconoce las dos mitades de un cofre doble como un solo inventario (`inventoryKey` canónico a la mitad de menor coordenada). Dos puertos en mitades del mismo cofre cuentan como un único puerto y `destinations` excluye la misma clave de inventario, así que no hay auto-transferencia entre mitades. La extracción desde una mitad ve los objetos de la otra, la inserción y `freeSpaceFor` usan las 54 casillas combinadas.
- **Hornos con varias caras:** `collectPorts` ahora deduplica por identidad del handler (cofres, barriles y tolvas comparten handler entre caras) y por clave canónica solo en cofres dobles. Antes deduplicaba solo por posición y un horno con puertos en `UP`, lateral y `DOWN` perdía dos de ellos. Ahora se conservan los tres (cada uno con el handler de su cara vía `getCapability` con la cara opuesta a la del tubo) y el despacho no devuelve objetos al mismo horno del que salen.
- `tools/test_v042.py` (servidor Forge con RCON): **13/13** (estable en 3 ejecuciones seguidas).
  - Cofre doble: extracción por una mitad de objetos guardados en la otra; inserción con las 54 casillas llenas (backpressure) y paso al liberar una casilla de la mitad opuesta; dos puertos en mitades del mismo cofre doble sin auto-transferencia (`Puertos: 1`, 0 movidos, objetos intactos).
  - Horno: fundible (`raw_iron`) por `UP`, combustible (`coal`) por la cara lateral, resultado (`iron_ingot`) por `DOWN`; un ítem no combustible (`iron_ingot`) ofrecido al lateral se rechaza por esa cara y cae al destino alternativo sin perderse ni bloquear el combustible; el resultado fundido esperado sale por abajo hacia su cofre.
  - Tolva: inserción con backpressure cuando las 5 casillas están llenas y paso al liberar una; extracción desde la tolva hacia la tubería con entrega completa.
  - Drops y creativo: rotura sin jugador con 2 puertos y 4 objetos de filtro (caen todos una sola vez); rotura real con bot mineflayer en supervivencia (cae tubería + 2 puertos + 4 filtros) y en creativo (no cae nada); `port ... remove` y `port ... clear` dejan caer solo el puerto/los filtros correspondientes, conservan el puerto y la otra cara, y romper después no duplica nada; total de objetos conservado.
- **Suite completa:** `test_linepipes` 8/8, `test_arrows` 6/6, `test_port_marks` 10/10, `test_wrench` 5/5, `test_port_filters` 10/10, `test_port_item` 7/7, `test_v031` 8/8, `test_v040` 7/7, `test_v041` 10/10 y `test_v042` 13/13 = **84/84 pruebas OK**. `python tools/check_models.py`: **276 comprobaciones OK**. `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.4.2.jar` (SHA-256 `289b7f5bf3cd3fe93ff2ffd0007bfefeceaa5136819e6b591ab2f6800dcc7dc9`).
- **Sin comprobar en cliente real:** el render visual del puerto y las pantallas siguen pendientes de un cliente gráfico; la lógica de servidor, NBT, drops y persistencia están cubiertos por la suite.

## Pantalla del puerto mejorada (27 de diciembre de 2026, versión 0.5.0)

- **Encabezado con contexto:** `PortScreen` dibuja bajo el título la cara del tubo y el nombre traducido del inventario vecino. `PortMenu.connectedInventoryName` obtiene el nombre del bloque en el servidor y lo envía en los datos extra de apertura del menú; el bot de pruebas lee el paquete Forge `fml:play` de apertura y comprueba que la cara oeste muestra `block.minecraft.barrel` y la cara sur `block.minecraft.furnace` en el mismo tubo, con título `container.linepipes.port`.
- **Botones de prioridad y orden:** `PortMenu` añade los datos 6 y 7 (`DATA_PRIORITY`, `DATA_ORDER`) y los botones 8..11; `PortScreen` dibuja etiqueta, valor y botones `-`/`+`. Los cambios se prueban con el bot enviando clics de botón: el valor que llega por `ContainerData` cambia, el NBT `Priorities`/`Orders` del bloque cambia en el acto, se respetan los límites 0..99 y el siguiente despacho usa el nuevo valor (prioridad 1 en la cara sur vence al orden; orden 0 en la cara sur vence al orden 1 de la norte).
- **Shift-clic a filtros:** desde el inventario del jugador, un shift-clic mueve un solo objeto real (de 5 hierro quedan 4 en el inventario y 1 en la casilla 0 del filtro de extracción); un segundo shift-clic no duplica; con modo `push` el objeto va a la casilla 9 (primer filtro de inserción); con el filtro preferido lleno 9/9 va al primer hueco del otro filtro; shift-clic desde la casilla de filtro lo devuelve al inventario y el total de objetos se conserva siempre.
- **Quitar puerto agachado:** con la mano vacía, el clic agachado quita el puerto y mete `linepipes:port` en el inventario del jugador (probado también con 35/36 casillas llenas: ocupa el último hueco libre y no cae al suelo). El comando `/linepipes port ... remove` sin jugador sigue dejando el puerto en el suelo. La rama de inventario totalmente lleno (`Inventory.add` devuelve `false`) está implementada en `PipeBlockEntity.uninstallPort(..., player)`; en supervivencia normal no coincide con mano vacía porque la casilla seleccionada forma parte de las 36 casillas, así que la prueba cubre el caso 35/36 y la caída por comando.
- **Pruebas:** `tools/test_v050.py` **14/14 OK** (estable en ejecuciones repetidas), `tools/check_models.py` **282 comprobaciones OK**, suite completa **98/98 OK** (84 anteriores + 14 nuevas) y `gradle build --no-daemon --console=plain` BUILD SUCCESSFUL con `linepipes-0.5.0.jar` (SHA-256 `713eb627737dbbc51018253b211c27443395b73c9eb8da1f7e5bc16857eafd7e`).
- **Sin comprobar en cliente gráfico real:** la pantalla se ha probado con el bot mineflayer interpretando el paquete Forge de apertura de menú y enviando clics/botones reales al servidor; falta ver el render visual de la pantalla y sus textos en un cliente con interfaz gráfica.

## Render por cara y GUI única por modo (27 de diciembre de 2026, versión 0.6.0)

- **Bug crítico de render corregido:** `PipePortRenderer` indexaba `COLLARS`, `BANDS` y `SOCKETS` con `direction.ordinal()`, pero las tablas estaban en orden `SOUTH, NORTH, EAST, WEST, UP, DOWN` y `Direction.ordinal()` en 1.20.1 es `DOWN=0, UP=1, NORTH=2, SOUTH=3, WEST=4, EAST=5`; cada puerto se dibujaba en otra cara (un puerto `NORTH` pintaba la banda en `EAST`). Ahora las tres tablas son `EnumMap<Direction, float[][]>` con claves explícitas: `DOWN` en `y=0`, `UP` en `y=16`, `NORTH` en `z=0`, `SOUTH` en `z=16`, `WEST` en `x=0` y `EAST` en `x=16`. `tools/check_models.py` verifica las 6 direcciones × 3 tablas contra su cara geométrica (coordenada exterior, centrado y banda/boca) y prohíbe `ordinal()` en el renderizador: **504 comprobaciones OK**.
- **Modo por flecha:** en una cara con puerto, la flecha `in` es modo Extracción (banda ámbar activa) y `out` es modo Inserción (banda azul activa); pausado (`off`) se dibuja gris con aspa. `PipeBlockEntity.effectiveMode` deriva el modo de la flecha salvo pausa o marca de puerto; `LineNetwork.collectPorts` despacha con ese modo. `PipeBlock.setArrow` (usado por la llave y por `/linepipes arrow`) llama a `PipeBlockEntity.onArrowChanged`, que actualiza `Visuals`, `sendBlockUpdated` y la caché de red al instante. `/linepipes mode pull|push` también giran la flecha; `auto` sigue la flecha actual y `off` pausa. Pausado, girar la flecha mantiene el gris con aspa; al reactivar manda la flecha nueva.
- **GUI de vista única:** `PortMenu` y `PortScreen` muestran solo el modo activo. En Extracción: indicador «Modo: Extracción», botón `Extraer: Sí/No`, `Lista blanca/negra`, `Metadatos`, 9 casillas del filtro de extracción y el inventario del jugador. En Inserción: indicador «Modo: Inserción», botón `Insertar: Sí/No`, lista, metadatos, controles `-`/`+` de Prioridad y Orden, 9 casillas del filtro de inserción y el inventario. Son 45 casillas en total (9 filtro + 36 jugador). Los botones de la otra vista no se dibujan y `clickMenuButton` rechaza sus identificadores.
- **Layout y elipsis:** botones de 176 px en panel de 200 px, rejilla 3x3 centrada en `x=73`, prioridad/orden en `y=168/188` solo en Inserción y márgenes de 8 px o más en `en_us`, `es_es` y `es_mx`. `PortScreen.ellipsize` recorta el encabezado cara + inventario con `...` cuando supera el ancho útil (184 px); por ejemplo «Cara: abajo · Inventario: Caja de shulker» termina en `...` en vez de cortarse a mitad de palabra.
- **Filtros y drops:** `PortFilters.Extract` e `Insert` se guardan por separado; alternar la flecha conserva ambos (objetos, lista blanca/negra y metadatos). `quickMoveStack` mueve 1 objeto real del inventario a la primera casilla libre de las 9 visibles (si están llenas no usa el filtro oculto) y devuelve al inventario desde una casilla de filtro. Al quitar el puerto o romper el tubo caen todos los objetos de ambos filtros (y el puerto) sin pérdida ni duplicación.
- **Traducciones:** claves nuevas `linepipes.port.mode.extract`, `linepipes.port.mode.insert`, `linepipes.port.filter.extract`, `linepipes.port.filter.insert` y `linepipes.message.arrow_mode`, más tooltips actualizados, con exactamente las mismas claves en `en_us.json`, `es_es.json` y `es_mx.json`.
- **Pruebas:** `tools/test_v060.py` **13/13 OK** (renderizador + `check_models.py`, layout/elipsis en 3 idiomas, traducciones, versión/docs; en servidor: modo por flecha y `Visuals` por comando, conservación de filtros y despacho por modo, llave real con bot mineflayer cambiando `Visuals` al instante, GUI de Extracción, GUI de Inserción, filtro visible lleno, despacho con giro de flechas por llave, puerto pausado entre giros y drops de ambos filtros tras alternar). `test_v040.py` y `test_v050.py` actualizados al nuevo modelo de flecha/GUI única; `test_v051.py` con comprobación de versión vigente. `check_models.py`: **504 comprobaciones OK**. Suite completa de servidor: **120/120 pruebas OK** (`test_linepipes` 8, `test_arrows` 6, `test_port_marks` 10, `test_wrench` 5, `test_port_filters` 10, `test_port_item` 7, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13, `test_v050` 14, `test_v051` 9 y `test_v060` 13), con el bot mineflayer disponible. `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.6.0.jar` (SHA-256 `936f6536ae515f1a86389e22eefa880e830804b4a114a8a1f6cb8d270b93c463`). La verificación visual en cliente real con `runClient` de la 0.6.0 queda pendiente (la 0.5.1 se verificó en vivo y de ahí salió el bug de caras corregido aquí).

## Nota sobre el mundo de prueba

El mundo de `prueba_servidor` venía de la prueba de BuildCraft Community Edition.
Al arrancar sin ese mod, Forge retiró sus bloques del mundo (aviso de "unidentified mappings").
No había construcciones hechas a mano ahí; el mundo queda reutilizable.


## Pruebas del Hito 7 – Fixes (H7-F1..F5, 29 de diciembre de 2026, mismo 1.2.0)

- **Commits (sobre `ac3da62`, push fast-forward a `main`):** F1 `0de4bf18c1649d92094ced03c436ab35bfda049c05afccc0cb0c5701373ba545`; F2 `a0ef5348ba540efef4f62db4450ef7961e5c88be974d6e03be8a20a600e506df`; F3 `8e5d795589723b2ca4508d9ad670d430d38fa326bdfa1f6ec737e97e9ecd7aa4`; F4 `3248082f7343d62f6950397a3b51411df3e9c31a3ccb93ee91cab27dfda8727e`; F5 `c1efc3ff197f2fe74d49415250d74680adbe19620f506ab4ce58df91011d68be`. Cada fase compila y conserva las 98 plantillas de `models/block/geo/` (1.214 elements, 329,9 KB), ahora con 43 blockstates/referencias proxy y 42 bloques enlazados (5 Ender sin metal).
- **F1:** `test_h7f1.py` 4/4 y `test_h5f1.py` 10/10: familia única Ender de 5 bloques/items, cadena de 5 recetas sin lingotes, nombres exactos en `en_us`/`es_es`/`es_mx`, alias de migración de los 15 ids con metal, `WirelessPeer` (`Dimension`/`Pos`/`Tier`/`Range`), velocidad Ender 32 items/ciclo (64/s), conexiones físicas con Cobre/Hierro/Oro/Netherita a 1/4/16/32 items por ciclo y ausencia de mezcla entre Cobre y Hierro (cada red ve 2 tubos y 0 transferencias cruzadas).
- **F2:** `test_h7f2.py` 5/5: `dynamicShape` activo; selección == colisión con puertos en las 6 caras para items y Ender; quitar un puerto elimina su caja; escalado perpendicular en 2x/4x/8x y líquidos 1x-16x; sincronización tras descargar/recargar chunk; `/linepipes hit` devuelve PORT/ARM/CORE y `/linepipes shape` expone forma, colisión, máscara y `dynamicShape`.
- **F3:** `test_h7f3.py` 5/5 con bot mineflayer real: sin puerto no hay conexión (v0.8.4); Shift+clic con Puerto sobre cofre y barril instala en la cara opuesta de la tubería adyacente y consume 1; repetir no consume; sin tubería o con piedra no consume; tanque+líquidos instala y consume; cofre+líquidos y tanque+items no consumen; instalación directa sobre tubería conservada; flujo real posterior.
- **F4:** `test_h7f4.py` 5/5 con bot: puerto alterna Extracción(in/pull) ↔ Inserción(out/push) limpiando marcas INPUT/OUTPUT con prioridad; Shift+llave quita el puerto y devuelve `linepipes:port`; brazo desconecta/reconecta; cara este del núcleo sin brazo reconecta esa dirección; cuerpo conserva el respaldo de brazo más cercano; líquidos replican las reglas. Se actualizó `test_v083.py` (estático al contrato H7-F4 y reconexión por cara del núcleo) y el cursor del bot de pruebas al centro de la cara pulsada; `test_v060`, `test_v070`, `test_v084`, `test_h6f1` siguen en verde.
- **F5:** `test_h7f5.py` 4/4: 60 combinaciones (items 1x-8x, Ender y líquidos 1x-16x × 6 direcciones) con un solo brazo conectado verifican que selección == colisión, que solo aparece el brazo de esa dirección (sin el bug secuencial) y que hit-test devuelve ARM/CORE; forma compuesta con 6 brazos y 6 puertos; bot gira la flecha de cada uno de los 6 brazos y desconecta/reconecta cada cara desde brazo o cara del núcleo.
- **Verificación global:** `./gradlew clean build` BUILD SUCCESSFUL; `python3 tools/check_models.py` OK (budget 98 JSON, 1.214 elements, 4.982 caras, 329,9 KB, 43 referencias); 30 suites en verde: 25 suites previas 237/237 (incluye `test_h6f1.py` 9/9) + 5 nuevas H7 23/23 = **260/260 comprobaciones OK, 0 fallos**. Artefactos `linepipe-1.2.0-hito7.bundle` y `linepipes-1.2.0.jar` en `tarea-c-my8dlg0z-5b4a/` y `/var/tmp/opencode/` con bytes y SHA-256 en el reporte de entrega.


## Pruebas del Hito 8, parche v1.2.5 y verificacion global (29 de diciembre de 2026, mismo 1.2.0)

### Contexto de historial

`origin/main` ya estaba en `893b8e3` (H8-F1) cuando llego el encargo del parche v1.2.5 con base `32ee5df` y la instruccion expresa **sin force-push**. Por eso el historial publicado es fast-forward: `32ee5df` → H8-F1 (`893b8e3`) → correccion de regresiones de LineNetwork tras H8-F1 (`9f1f2ee`) → parche v1.2.5 en un commit propio (`83b4daf`) → H8-F2 (`40ada98`) → H8-F3 (`5d84ba4`) → H8-F4 (commit de cierre documental, SHA en el reporte). No se reescribio `main`.

- **Correccion previa al parche (`9f1f2ee`):** restaura el cuello de botella de `LineNetwork` (inicializacion `null` del grosor minimo), las cifras nominales historicas (Oro 32 items/s + impulso x2 64; Cobre con oxidacion 2/1/0.50/0.25) y el presupuesto no acoplado por tier/grosor; conserva `Shapes.or(base, PORT_MASKS...)` en `PipePortShapes`; traduce `linepipes.coupling.tier` en es_es/es_mx; `PipeCouplings` solo consulta block entity/estado de la vecina si su chunk esta cargado (`isLoaded`), evitando forzar la carga de chunks ajenos que rompia `test_v041`.

### Suite completa

- **30 suites existentes: 260/260 OK** (`test_linepipes` 8, `test_arrows` 6, `test_port_filters` 10, `test_port_item` 7, `test_port_marks` 10, `test_wrench` 5, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13, `test_v050` 14, `test_v051` 9, `test_v060` 13, `test_v070` 16, `test_v082` 23, `test_v083` 18, `test_v084` 8, `test_h3f1` 7, `test_h3f2` 5, `test_h3f3` 7, `test_h4f1` 5, `test_h4f2` 3, `test_h4f3` 6, `test_h5f1` 10, `test_h6f1` 9, `test_h7f1` 4, `test_h7f2` 5, `test_h7f3` 5, `test_h7f4` 5, `test_h7f5` 4).
- **Parche v1.2.5:** `test_v125_jade_puerto.py` 3/3: contrato estatico (accessor.getHitResult + PipeHitTest + buildPort + reemplazo de `Identifiers.CORE_OBJECT_NAME` + pie `Component` gris sin `SubTextElement` + `registerBlockIcon` para `PipeBlock`/`LiquidPipeBlock`/Ender + claves en 3 idiomas), items (titulo/metal/tier, ▲ Extraccion / ▼ Insercion, cara y bloque destino, filtros 1/6 whitelist Iron Ingot, limite efectivo 1/4/16/32 items/ciclo, pie `in Iron Pipe (1x)`, nucleo y brazo conservan tooltip normal, varios filtros listados), liquidos y Ender (250 mB/ciclo en cobre 1x, canal 1 y 2, 4000 mB/ciclo y pie `(16x)`, Ender con limite 16 items/ciclo).
- **H8:** `test_h8f1.py` 6/6, `test_h8f2.py` 5/5, `test_h8f3.py` 3/3, `test_h8f4.py` 3/3 = 17/17, con bot mineflayer real para instalar, quitar y transferir en items y liquidos, rechazos sin consumir, retencion de canales sobrantes, formas/hit/rotura/NBT recargado, limites reales por lado menor, recetas en cadena, textos en 3 idiomas, Jade de acoples y documentacion.
- **Total:** **35 suites, 280/280 comprobaciones OK, 0 fallidas, 0 omitidas**, ejecutadas en serie contra el servidor Forge 1.20.1-47.4.10 con RCON y bot mineflayer. Logs por suite en `/var/tmp/opencode/final-tests3/`.

### Modelos y build

- `./gradlew clean build --no-daemon --console=plain`: **BUILD SUCCESSFUL**; jar `build/libs/linepipes-1.2.0.jar` sin clases `snownee/jade`.
- `python3 tools/check_models.py`: **OK, 21.072 comprobaciones**; presupuesto **98 JSON en `models/block` (tope 140 del encargo, 98 del check), 1.214 elements, 4.982 caras, 329.923 bytes (329,9 KB), 43 referencias de blockstate, 42 bloques enlazados**; `models/item` **56** JSON (49 + 7 acoples); 7 recetas nuevas de acoples.
- `model_bindings.json` anade la seccion `couplings` (paletas por tier para items T1-T3 y liquidos T1-T4 con `placeholder_metal: true`, y layouts de `liquid_geometry` 2x/4x/8x/16x) sin alterar `geometries` ni `blocks`.

### Cliente real `-Xmx4G` y `-Xmx3G`

- Arranque de Forge 1.20.1-47.4.10 + Jade 11.13.1+forge en `client-prod` con `linepipes-1.2.0.jar` final y render software llvmpipe (`xvfb-run`).
- **`-Xmx4G`** (`/var/tmp/opencode/h8-client-4g.log`): llega a pantalla de titulo; log `LinePipes cliente: 42 bloques dinamicos, 559412 estados enlazados, 96 plantillas de geometria, 0 sin hornear`, carga `JadePlugin` y atlas de texturas; 0 `OutOfMemory`; solo errores de entorno (narrador `flite`, OpenAL).
- **`-Xmx3G`** (`/var/tmp/opencode/h8-client-3g.log`): mismo arranque y mismas lineas (`42 bloques dinamicos, 559412 estados enlazados, 96 plantillas, 0 sin hornear`, `JadePlugin`, atlas); 0 `OutOfMemory`, 0 errores de modelos/texturas.
- No se fijo apariencia final de liquidos: por indicacion de Angel quedan con geometria parametrizable y placeholder metalico simple (`couplings.liquid.tiers`, `placeholder_metal: true`).


### Correccion QA visual v1.2.5 en cliente real con Jade (commit de correccion encima de `b01bf25`)

La QA visual de mine con Forge 1.20.1-47.4.10 + Jade 11.13.1+forge detecto tres fallos de render que el contrato servidor de `test_v125_jade_puerto.py` no cubria:

- **Pie encimado:** `SubTextElement` devuelve tamano `(0,0)` en Jade 11 (es para overlays sobre iconos), asi que el pie se pintaba sobre `LinePipes`. Corregido: el pie es un `Component` normal con estilo gris (`ChatFormatting.GRAY`), que ocupa su propia linea.
- **Titulo sin reemplazar:** el encabezado seguia siendo el nombre de la tuberia y el del puerto salia como segunda linea. Corregido en `PipeJadeProvider.appendTooltip`: si `PORT_POINTED`, `tooltip.remove(Identifiers.CORE_OBJECT_NAME)`, `tooltip.add(0, lines.get(0), Identifiers.CORE_OBJECT_NAME)` y las demas lineas van despues; en nucleo/brazo no se toca.
- **Icono sin reemplazar:** `JadePlugin.registerClient` no llamaba a `registerBlockIcon`; ahora registra `PipeJadeProvider.INSTANCE` para `PipeBlock.class` y `LiquidPipeBlock.class` (`WirelessPipeBlock` hereda de `PipeBlock`). `getIcon` devuelve el item del puerto cuando se apunta a `PORT` y conserva el icono de la tuberia en nucleo/brazo.

**Verificacion real en cliente (capturas 1280x720, Xvfb llvmpipe, `-Xmx3G`):**

| Captura | Objetivo apuntado | Resultado observado |
|---|---|---|
| `jade-v125-items.png` | Puerto oeste de `iron_line_pipe` (Tier 2) junto a cofre | Titulo `Iron Port (Tier 2)`, icono de puerto de hierro, `▲ Extraction`, `Face: west · Block: Chest`, `Filters: 1/6 · whitelist · Iron Ingot`, `Effective limit: 4 items/cycle`, pie gris `in Iron Pipe (1x)` en linea propia |
| `jade-v125-liquidos16x.png` | Puerto oeste de `liquid_line_pipe_16x` (Tier 3) junto a tanque | Titulo `Gold Port (Tier 3)`, icono de puerto de oro, `Face: west · Block: Test Tank (4 tanks · 16,000 mB each)`, `Filters: 1/9 · whitelist · Water`, `Effective limit: 4000 mB/cycle`, `Assigned channel: 1`, pie `in Copper Liquid Pipe (16x)` |
| `jade-v125-ender.png` | Puerto oeste de `wireless_line_pipe_t2` (Tier 3) junto a cofre | Titulo `Gold Port (Tier 3)`, icono de puerto de oro, `Face: west · Block: Chest`, `Filters: 1/9 · whitelist · Gold Ingot`, `Effective limit: 16 items/cycle`, pie `in Ender Pipe (1x)` |
| `jade-v125-nucleo-item.png` | Nucleo de la misma `iron_line_pipe` | Tooltip normal de tuberia: `Iron Line Pipe (1x Normal)`, icono de tuberia, `Metal: Iron · Thickness: Normal (1x)`, etc., sin lineas de puerto |

Logs de los arranques reales: `/var/tmp/opencode/qa-item.log`, `/var/tmp/opencode/qa-liquid16.log`, `/var/tmp/opencode/qa-ender.log`, `/var/tmp/opencode/qa-core-item.log` (`JadePlugin` cargado, 42 bloques dinamicos, 559412 estados, 96 plantillas, 0 sin hornear, sin OOM). Las capturas se copian tambien a la carpeta de la tarea `tarea-c-my8livz0-3633`. Tras la correccion: `gradlew clean build` BUILD SUCCESSFUL, `check_models.py` OK (21.072 comprobaciones, presupuesto 98/1.214/329.923 bytes) y **35 suites, 280/280 comprobaciones OK** (30 existentes 260/260 + `test_v125_jade_puerto` 3/3 + H8 17/17), con logs en `/var/tmp/opencode/fixqa-tests/`.


## Hito 8 - H8-F9: liquidos con placas metalicas industriales (30 de diciembre de 2026, mismo 1.2.0)

- **Alcance:** sustitucion visual completa de los liquidos 1x..16x: solo placas metalicas cerradas (sin cristal, ventana, canales visibles, slime, variante con ventana ni alternancia con llave). Placas 16x16 opacas de 2-3 tonos (borde perimetral oscuro, centro liso, 4 remaches claros), bocas oscuras con marco grueso para 1/2/4/6/9 canales, uniones continuas por UV proyectada sobre la cara del bloque, 16x cubo completo 0..16 y secciones proporcionales 1x/2x/4x/8x (corrige la 2x que alternaba carcasa y tramos delgados). Cobre con oxidacion `none/exposed/weathered/oxidized` (tick en `LiquidPipeBlockEntity`, NBT `OxidationTicks`) y encerado con panal; acople liquido con placa metalica y reductor escalonado; items/recetas sin cambios.
- **Modelos:** `python3 tools/check_models.py` -> **OK, 15.953 comprobaciones**; presupuesto **72 JSON, 352 elements, 1.905 caras, 123.310 bytes, 44 referencias de blockstate** (<=98/<=1214); 34 plantillas de liquido (`liq_1x..8x_core/tip`, `liq_1x..8x_arm_{6 caras}`, `liq_16x_core/tip`); sin texturas `liquid_*_pipe_{core,arm,cap,window,channel}.png`; solo `frame` y `mouth` por metal/etapa (Cobre 4 etapas -> 8 texturas nuevas).
- **Pruebas nuevas/actualizadas:** `tools/test_h8f9.py` **7/7 OK** (estatico F9, formas 16x cubo completo Cobre/Oro, 2x recta continua 4.40..11.60, oxidacion por tick 11999->12000 a exposed, encerado con panal via bot y bloqueo de oxidacion, transferencia 500 mB/ciclo en 2x); `test_h6f1.py` 9/9, `test_h8f3.py` 3/3, `test_h7f5.py` 4/4, `test_v082.py` 23/23; resto de suites en verde tras actualizar expectativas F6/F8/F9. `gradlew clean build` BUILD SUCCESSFUL; jar `build/libs/linepipes-1.2.0.jar`.
- **Verificacion visual real (cliente Forge 1.20.1 + Jade, `-Xmx4G`):** `f9-1x.png`, `f9-2x.png`, `f9-16x.png` (4 metales en fila cada grosor, sin vidrio/slime, 16x cubo completo), `f9-tips.png` (puntas Cobre 1x 1 boca, Hierro 2x 2 bocas, Oro 4x 4 bocas, Netherita 16x 9 bocas con marco grueso), `f9-ox.png` (Cobre 2x en las 4 etapas), `f9-coupling4.png` (acople liquido T3 entre Cobre 2x y Netherita 8x con placa dorada y reductor escalonado). Logs en `/var/tmp/opencode/f9-*.log`.
### Correccion QA H8-F6 - bloque suelto visible tras romper como jugador

- Se reproduce y corrige el bloqueo de `loose_attachment` en `onRemove`: la colocacion se difiere al siguiente tick (`stash`) y se sincroniza bloque + BE (`sendBlockUpdated` + `ClientboundBlockEntityDataPacket`). `test_h8f6.py` **5/5 OK**, incluida la prueba con cliente mineflayer real (`DIG` + `BLOCK`) en supervivencia (items) y creativo (liquidos); el cliente ve el bloque suelto sin recargar chunk y el servidor conserva puerto/filtro sin duplicar items.
- Sin doble drop: `PipeBlock`/`LiquidPipeBlock.onRemove` ya no anaden un drop manual del bloque; el loot table vanilla suelta la tuberia una sola vez en supervivencia y nada en creativo. Verificado con `test_v031.py` 8/8, `test_v042.py` 13/13 y `test_v070.py` 16/16.

### Correccion QA H8-F9 - acople liquido sin z-fighting

- `test_h8f3.py` **4/4 OK**: nuevo caso T4 Cobre 1x <-> Netherita 16x con caja exterior del reductor en 15.99/16 (inset 0.01 px), seleccion==colision, hit COUPLING en ambas caras; capturas reales `-Xmx4G` `f9-fix2-coupling.png` y `f9-fix2-coupling-side.png` (anillos limpios, sin rayas de z-fighting en 1x/16x).

### Higiene de pruebas - mundo configurable

- `test_port_marks.py` localiza el archivo de persistencia con `LINEPIPES_WORLD_DIR` o `LINEPIPES_SERVER_DIR` (default `../server/world`), sin ruta fija `../prueba_servidor`; verificado con el mundo real del servidor de pruebas.
- `test_v041.py` y `test_h8f5.py` validan el estado final (inventarios/tanques) en lugar de exigir todos los movimientos en `run` forzado; estables en 3 repeticiones consecutivas pese al despacho natural del tick.

### Correccion QA H8-F6 ronda 2 - bloque suelto visible en cliente Forge real

- `LooseAdoption.stash` encola la adopcion con `dueTick = getTickCount() + 1` en una `ConcurrentLinkedQueue` y se vacia en `TickEvent.ServerTickEvent` END (`LooseAdoption.onServerTick` registrado en `LinePipes`), en lugar de `server.execute()` que corre de inmediato en el hilo del servidor. `LooseAttachmentBlock.placeLoose` envia `sendBlockUpdated(pos, old, placed, 3)` + paquete BE.
- `test_h8f6.py` **5/5 OK** (estatico cola/tick + cliente mineflayer real). Validacion adicional en cliente Forge 1.20.1 real `-Xmx4G`, rompiendo como jugador en creativo y supervivencia con clic real bajo Xvfb: `f6-fix-creative_immediate.png` y `f6-fix-survival_immediate.png` muestran el puerto suelto visible e interactuable (Jade `Iron Port (Tier 2)`, `loose port (no pipe)`) sin recargar chunk; logs `f6-fix-creative.log` y `f6-fix-survival.log`.

## Parche v1.2.8 - puerto con boca negra hundida y marco de modo

- La cara central del puerto (`port_indicator_{extract,insert,both,off}.png`, compartida por los 4 tiers con su collar metalico) cambia la flecha por una boca cuadrada negra con fondo negro 6x6 y paredes en escalon; el marco conserva el color del modo (ambar extraccion, azul insercion, verde ambos, gris apagado) y Jade mantiene `▲ Extraction` / `▼ Insertion`.
- `tools/test_v128_puerto.py`: 2/2 OK (estatico de texturas y 4 collares + servidor con los 4 tiers en extraccion e insercion). `check_models.py`: 15.978 comprobaciones OK al cerrar el punto 1 y 15.984 al cierre de v1.2.8 (suma las 6 claves de idioma nuevas de Jade). `test_v083.py` actualiza los SHA-256 de `port_indicator_extract.png` y `port_indicator_insert.png`; `test_v051.py` ignora valores de solo formato (`%s %s`) al comparar es_mx con en_us.

### Punto 2 - Jade de acople suelto sin "unknown ?"

- `PipeDisplayData.couplingSide` reemplaza el extremo libre de un acople por `linepipes.jade.coupling.no_pipe` (`no pipe` / `sin tubería`) en lugar de `unknown ?`; la plantilla `linepipes.jade.coupling` pasa a dos componentes de lado y las claves se anaden en `en_us`, `es_es` y `es_mx`. En liquidos `open channels` solo se muestra si hay vecino.
- `tools/test_v128_jade.py`: 3/3 OK (estatico + acople de items T2 y liquido T1 en bloque suelto con `... <-> no pipe`, sin `unknown`/`?`, y adopcion al colocar la tuberia nueva). `test_h8f4.py`: 3/3 OK.

### Punto 3 - Auditoria de registros duplicados (guardado viejo)

- **Resultado:** no es bug del codigo actual. `LinePipes.java` declara 56 ids de item y 44 de bloque, todos unicos; la familia Ender actual `wireless_line_pipe_t1..t5` aparece una sola vez como bloque y una sola vez como item.
- **Origen de los avisos:** `LegacyRegistryAliases.onMissingMappings` solo usa `mapping.remap()` y remapea 15 ids de bloque + 15 de item con metal a los 5 bloques/5 items actuales que ya existian con esos nombres para el Cobre en el guardado pre-H7-F1; eso produce los 30 avisos `registered twice` (15 bloques + 15 items) y los de id distinto. No se registra ningun item nuevo; no se cambia codigo.
- `tools/test_v128_registro.py`: 3/3 OK. Servidor Forge 1.20.1 con jar final arranca con 0 avisos `registered twice` / `did not get ID it asked for` / `Unidentified mapping` en un mundo actual.
