# Historial de cambios de LinePipes

Todos los cambios importantes del mod se anotan aquí, de la versión más reciente a la más antigua.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y la versión sigue
[SemVer](https://semver.org/lang/es/) (`MAYOR.MENOR.PARCHE`).

La versión oficial está en `gradle.properties` (`mod_version`). Este archivo cuenta qué cambió en cada una.

## [Sin publicar]

_Cambios ya hechos en el proyecto que todavía no tienen número de versión asignado._

### H8-F5 - Puerto sobre cofre/tanque y puerto suelto listo (mismo 1.2.0)

- **Instalacion desde la cara del inventario:** `PortItem.useOn` ya desviaba bloques no-tuberia a `useOnAdjacentInventory`; con Shift + clic derecho sobre la cara de un cofre/barril (`ITEM_HANDLER`) instala en la cara opuesta de la tuberia adyacente, y sobre un tanque (`FLUID_HANDLER`) en la de una tuberia de liquidos. Se conserva el consumo solo tras instalar, el sonido y los mensajes.
- **Sin tuberia en el lado:** si la celda adyacente a la cara pulsada esta vacia, el puerto no se pierde ni se rechaza: queda un bloque ligero `linepipes:loose_attachment` en esa posicion, mirando a la cara del cofre/tanque, con su tier, modo Extraccion (`PULL`, flecha `in`) y filtros. La primera tuberia de la familia que se coloque ahi reemplaza el bloque (es reemplazable por tuberias de su familia) y adopta el puerto automaticamente sin reinstalarlo. Si se pulsa con otro puerto sobre una cara ya ocupada, no se consume.
- **Soporte ligero:** `LooseAttachmentBlock`/`LooseAttachmentBlockEntity` no usan modelo JSON nuevo (blockstate proxy y render por codigo `LooseAttachmentRenderer` con las cajas de `PipePortShapes`/`PipeCouplingShapes`); conservan en NBT `Ports`, `PortTiers`, `PortModes`, `Arrows`, `Couplings` y filtros de items/fluidos. `getShape`/`getCollisionShape` son la union de las cajas de puertos/acoples, `PipeJadeProvider`/`JadePlugin` muestran el mismo tooltip de puerto con pie `puerto suelto (sin tuberia)`, y `PipeWrenchItem`/clic agachado con mano vacia giran el modo o quitan el puerto devolviendo el item con su NBT (`LooseAdoption`). `PortItem` tambien aplica ese NBT al reinstalar el item. `check_models.py` admite el blockstate extra `loose_attachment` manteniendo 98 plantillas y 1.214 elements.
- **Pruebas:** `tools/test_h8f5.py` (4/4) con bot mineflayer: cofre con tuberia adyacente (Shift+clic en la cara del cofre instala y transfiere), cofre sin tuberia (bloque suelto, Jade 0/9 y limite 16, repetir no consume, tuberia nueva lo adopta con limite efectivo 4 y transfiere), y tanque sin tuberia (bloque suelto liquido, canal 1 y 1000 mB/ciclo, adopcion y flujo de agua). `tools/test_h7f3.py` actualizado para el nuevo comportamiento sin tuberia.

### H8-F1 - Modulos de acople de items (mismo 1.2.0)

- **Items y tiers:** `linepipes:item_coupling_t1`, `item_coupling_t2` y `item_coupling_t3` (registrados en `LinePipes`, creativo y modelo/icono en `tools/gen_couplings.py`). El tier limita el grosor maximo de **ambos** lados de la union: **T1 hasta 2x, T2 hasta 4x, T3 hasta 8x**; todos los tiers unen metales distintos y/o grosores distintos. No ocupa bloque propio: se instala en la cara de una tuberia mirando a la tuberia vecina de la misma familia (items/Ender), y un solo modulo por union.
- **Instalacion:** `CouplingItem.useOn` usa `PipeHitTest` para tomar la cara apuntada (brazo/nucleo/cara; tambien se puede apuntar desde el otro lado de la union). Valida familia, grosor maximo, duplicado en cualquiera de las dos caras y ausencia de puerto en la union; rechaza sin consumir (mensajes `coupling_needs_neighbor`, `coupling_tier_too_small`, `coupling_duplicate`, `coupling_face_has_port`). Al instalar consume 1 en supervivencia, suena `ITEM_FRAME_ADD_ITEM` y llama a `PipeBlockEntity.installCoupling(face, tier)`.
- **NBT y sincronizacion:** `PipeBlockEntity` guarda `int[6] couplingTiers` en NBT `Couplings` (ByteArray de 6; 0 = ninguna cara, tier 1..3) en `saveAdditional`/`load` y lo sincroniza con `refreshVisualState`/`getUpdateTag`; `installCoupling`, `removeCoupling` y `uninstallCoupling` recalculan conexiones en ambas caras (`PipeBlock.refreshCouplingAt`) e invalidan `LineNetwork`. `PortItem`/`installPort` rechazan una cara con acople y el acople rechaza una cara con puerto.
- **Retiro y rotura:** Shift + `linepipes:pipe_wrench` apuntando al acople (`PipeHitTest.Part.COUPLING`) lo quita desde cualquier lado de la union y devuelve el item del mismo tier al inventario (o al suelo si no cabe), con sonido/mensaje `coupling_removed`. Clic normal de llave sobre el acople gira la flecha de ese brazo. Al romper la tuberia, `PipeBlock.onRemove` suelta los acoples propios como los puertos (respetando `suppressDrops` de creativo).
- **Formas e hit-test:** `PipeCouplingShapes` dibuja el reductor escalonado real en el lado menor (una rodaja por cada nivel 1x/2x/4x/8x hasta el grosor vecino) y un collar del tier en el lado mayor o igual; `PipePortShapes.withPorts` une nucleo+brazos+puertos+acoples con cache LRU acotada (incluye grosores vecinos en la clave). `PipeHitTest.Part` anade `COUPLING` en las 6 caras; `getShape`/`getCollisionShape` de `PipeBlock` incluyen los acoples en ambas caras.
- **Red y velocidades reales:** `PipeBlock.computeConnections` conecta simetricamente si hay acople valido (o conexion directa/Ender existente); `toggleManualConnection` propaga la desconexion manual por la union acoplada. `LineNetwork` mantiene `COUPLED_CACHE` (una entrada por nodo para no duplicar despachos), `edgeAllowed` solo cruza acoples validos (sin colar otros metales), y calcula el limite por lado menor comparando **unidades reales por segundo**: cada tuberia aporta `itemsPerCycleAtThickness * 20 / intervalo` (intervalo Cobre segun su oxidacion 10/20/40/80 ticks, Oro 5 ticks, resto 10 ticks), el intervalo de la red es el maximo de sus tubos y el presupuesto por ciclo es `round(min(items/s) * intervalo / 20)`. Se conserva el minimo entre red y puertos y el cuello de botella de grosor. Propiedades especiales documentadas: la oxidacion del Cobre mas avanzado de la red sigue alargando el ciclo y limitando su velocidad real; el impulso del Oro solo mantiene ciclo de 5 ticks si toda la red es Oro (con otro metal el ciclo comun es 10 ticks pero su velocidad real se respeta en el minimo); Round-Robin de Hierro se activa si la red contiene algun tubo de Hierro. `info` muestra la red acoplada, el tier representativo (lado mas lento), items/ciclo y items/s reales.
- **Pruebas:** `tools/test_h8f1.py` (6/6): estatico, bot instala/retira/transfiere, rechazos y lado inverso, conflicto puerto/acople, formas/hit/rotura/NBT recargado y limites reales (Cobre1x<->Oro8x 1/ciclo=2/s; Hierro1x<->Oro1x 4/ciclo=8/s; Cobre expuesto<->Oro1x 1/ciclo en 20 ticks=1/s; Oro1x<->Netherita1x 32/ciclo=64/s; Oro1x<->Oro2x 16/ciclo cada 5 ticks=64/s).

### H8-F2 - Modulos de acople de liquidos (mismo 1.2.0)

- **Items y tiers:** `linepipes:liquid_coupling_t1..t4` (registrados, creativo, iconos/modelos en `gen_couplings.py`). T1 hasta 2x, T2 hasta 4x, T3 hasta 8x, T4 hasta 16x; todos unen metales distintos y/o grosores distintos; un modulo por union.
- **Instalacion/retiro/rotura/formas:** mismo `CouplingItem` sobre `LiquidPipeBlock` (rechaza sin consumir familia equivocada, tier insuficiente, duplicado o cara con puerto; viceversa al instalar puerto). `LiquidPipeBlockEntity` guarda `Couplings` (ByteArray 6, tier 1..4), sincroniza con `refreshVisualState`/`getUpdateTag`/`getUpdatePacket`, `installCoupling`/`removeCoupling`/`uninstallCoupling` llaman a `LiquidPipeBlock.refreshCouplingAt` e invalidan `LiquidNetwork`; `LiquidPipeBlock.onRemove` suelta el acople propio como los puertos. `PipeWrenchItem` quita con Shift+llave apuntando al acople desde cualquier lado (devuelve el item del mismo tier) y con clic normal gira la flecha. `LiquidPipeBlock.computeConnections`/`toggleManualConnection` conectan simetricamente por acople; `getShape`/`getCollisionShape` usan `PipePortShapes.withPorts` con la mascara de acoples y `PipeHitTest.Part.COUPLING` en las 6 caras.
- **Red y canales:** `LiquidNetwork` recorre uniones acopladas (`liquidEdgeAllowed`, `liquidCoupled`) sin mezclar metales no acoplados; calcula el limite por lado menor en unidades reales (Gold 5 ticks, resto 10; `effectiveFluidPerCycle = round(min(mB/s) * intervalo / 20)`), aplicado en `runCycle`, `pumpSources` y `flushPipe`. Los canales efectivos de la red son los del grosor minimo (`PipeThickness.liquidChannels` 1/2/4/6/9): el canal i del menor corresponde al i del mayor; los canales sobrantes de los lados mayores quedan cerrados en esa union y conservan su contenido en NBT `Channels` (`roomForFluid`/`insertFluid` con `maxChannels`, y `flushPipe` solo recorre los primeros `maxChannels`); nunca se mezclan fluidos. Limite efectivo: minimo entre red y puertos, caudal del lado menor. `/linepipes info` lista los acoples liquidos con lados, tier y canales abiertos.
- **Pruebas:** `tools/test_h8f2.py` (5/5): estatico, bot instala/retira/transfiere entre Cobre 2x e Hierro 1x (500 mB/ciclo, 2000 mB totales), rechazos, retencion de agua canal 0 movida y lava canal 1 conservada 1000 mB en 4x<->1x, formas/hit/rotura/NBT recargado.

### H8-F3 - Modelo 3D escalonado por codigo y presupuesto de modelos (con ajuste de liquidos)

- **Renderer de items:** `PipeCouplingRenderer.renderItem` (llamado desde `PipePortRenderer`) dibuja las cajas reales de `PipeCouplingShapes.itemBoxes` en la cara de union: reductor escalonado en el lado menor (una rodaja por cada nivel 1x/2x/4x/8x intermedio hasta el grosor vecino) o collar del tier en el lado mayor/igual; funciona en las 6 direcciones sin importar donde se instalo. La textura de collar por tier (T1 cobre, T2 hierro, T3 oro) sale de `model_bindings.json` (`couplings.item.tiers`) via `PipeModelBindings.couplingTexture`, como `PipePortRenderer`; un mismo grosor con distinto metal muestra la union visual (collar).
- **Renderer de liquidos (ajuste de Angel):** `PipeCouplingRenderer.Liquid` se registra para `LIQUID_PIPE_ENTITY` en `ClientSetup.onRegisterRenderers` y dibuja la geometria escalonada parametrizable de `PipeCouplingShapes.liquidBoxes` basada en `tools/liquid_geometry.py` (layout, metrics, face_bounds, tip_face_cells, arm_body_box). Por indicacion de Angel el aspecto final de liquidos esta pendiente de diseno: se deja un **placeholder metalico simple** con textura de collar del tier en `couplings.liquid.tiers` (`placeholder_metal: true`), sin fijar vidrio ni franjas; la paleta y geometria son parametrizables para cambiarlas cuando llegue el diseno aprobado.
- **Presupuesto:** no se anade ningun modelo de bloque JSON: siguen **98 JSON / 1.214 elements / 4.982 caras / 329,9 KB** (limites de `check_models.py` intactos: 98/1.214); `models/item` pasa de 49 a **56** (7 iconos/modelos de item de acoples). `model_templates.save_bindings` conserva la seccion extra `couplings` generada por `gen_couplings.py` (paletas por tier + layouts de `liquid_geometry`), sin tocar `geometries`/`blocks` (42 bloques enlazados). `models/block` queda muy por debajo del tope de 140 JSON del encargo.
- **Pruebas:** `tools/test_h8f3.py` (3/3): presupuesto/recursos, renderer/registro y formas/hit en servidor para items Cobre1x<->Oro4x T2 y liquidos Cobre2x<->Netherita8x T3. Arranque real del cliente Forge 1.20.1-47.4.10 + Jade 11.13.1 con `-Xmx4G` y `-Xmx3G` verificado (ver PRUEBA.md).

### H8-F4 - Recetas, idiomas, Jade de acoples, pruebas y documentacion

- **Recetas (una cadena por familia):** items: T1 = 4 lingotes de hierro + 4 redstone + 1 cristal; T2 = 8 lingotes de oro alrededor de T1; T3 = 8 diamantes alrededor de T2. Liquidos (todos con slime ball para diferenciarlos): T1 = 4 hierro + 4 redstone + 1 slime ball; T2 = 4 oro + 4 slime ball alrededor de T1; T3 = 4 diamante + 4 slime ball alrededor de T2; T4 = 4 netherita + 4 slime ball alrededor de T3. Resultado 1 por receta; sin mezclar familias. Generadas por `tools/gen_couplings.py`.
- **Nombres y tooltips:** 7 items con nombres en `en_us`/`es_es`/`es_mx` (`Item Coupling T1 (up to 2x)`.., `Acople de ítems T1 (hasta 2x)`.., `Liquid Coupling T1..T4`/`Acople de líquidos T1..T4`) y tooltips de familia/estadisticas (`Tier N · une hasta Xx por lado · Shift + llave lo quita`), mensajes de instalacion/retiro/rechazo y claves Jade en los 3 idiomas.
- **Jade de acoples:** `PipeDisplayData.build` anade `Couplings` con `Face`, `Tier`, `SideAMetal`/`SideAThickness`, `SideBMetal`/`SideBThickness`, `EffectiveLimit` (minimo real items/s o mB/s por lado; en Ender se etiqueta Ender), `Liquid`, `OpenChannels`/`MaxChannels` (min/max de canales de ambos lados). `PipeJadeProvider` muestra `Acople Tn: metalA grosorA <-> metalB grosorB · límite N items/s` (o `mB/s`) y `canales abiertos X/Y` en liquidos, en tuberias normales, Ender y liquidos; `/linepipes jade <pos>` lo refleja.
- **Pruebas y documentacion:** `tools/test_h8f4.py` (3/3) valida recetas, nombres/tooltips/idiomas, Jade y bot mineflayer instalando/retirando/transfiriendo acople de items T2 (Cobre1x<->Oro4x, limite 2 items/s) y de liquidos T1 (Cobre2x<->Hierro1x, 1000 mB/s, canales abiertos 1/2). Documentado en CHANGELOG, README y DISENO.

### H8 + parche v1.2.5 - Verificacion final (mismo 1.2.0)

- **Commits (push fast-forward a `main`, sin force-push; `origin/main` ya tenia H8-F1 de `893b8e3`):** H8-F1 `893b8e34ef79aa82ad698e3b382944ac01f7f2d33dfd292a643bac74f1493a2b`; correccion de regresiones de red `9f1f2eee44e9d350c605342fd65d44d7c04122a4e848a5977fc73af8f42de7eb`; parche v1.2.5 `83b4dafd40b19520f3dc0efc2526bf3a3ea8ab0330e62bfbe9183e9e7b047135`; H8-F2 `40ada98acca40e9f7bec85b008dd074b75d6ee3f658ec88e9975cd71685a19aa`; H8-F3 `5d84ba4d01152dcdb6a31d38ea3c6b05af3cdf0771a3fb1a440b2fca9dea7176`; H8-F4 (este commit de cierre documental, SHA en el reporte).
- **Build y modelos:** `./gradlew clean build --no-daemon --console=plain` BUILD SUCCESSFUL; `python3 tools/check_models.py` OK con 21.072 comprobaciones y presupuesto intacto: **98 JSON en `models/block`, 1.214 elements, 4.982 caras, 329.923 bytes (329,9 KB), 43 referencias de blockstate, 42 bloques enlazados**; `models/item` 56 JSON (49 + 7 acoples). El jar no contiene clases `snownee/jade`.
- **Pruebas de servidor (Forge 1.20.1-47.4.10 + RCON + bot mineflayer):** **35 suites, 280/280 comprobaciones OK, 0 fallos**. Las **30 suites existentes siguen verdes: 260/260** (incluye `test_v041` 10/10 con chunks descargados, `test_v051` 9/9 en 3 idiomas, `test_v070` 16/16, `test_h3f3` 7/7, `test_h4f1` 5/5 y `test_h4f3` 6/6). Nuevas: `test_v125_jade_puerto.py` 3/3; H8 `test_h8f1.py` 6/6, `test_h8f2.py` 5/5, `test_h8f3.py` 3/3 y `test_h8f4.py` 3/3 (total H8 17/17). Ejecucion secuencial, una suite cada vez, sin fallos ni omitidas.
- **Cliente real Forge 1.20.1-47.4.10 + Jade 11.13.1+forge (`client-prod`, software GL llvmpipe):** arranque hasta pantalla de titulo con **`-Xmx4G`** y **`-Xmx3G`**, ambos sin OOM y con `LinePipes cliente: 42 bloques dinamicos, 559412 estados enlazados, 96 plantillas de geometria, 0 sin hornear` y `Jade/]: Start loading plugin at com.connie.linepipes.JadePlugin`; unicos errores de entorno: narrador `flite` y OpenAL. Logs: `/var/tmp/opencode/h8-client-4g.log` y `/var/tmp/opencode/h8-client-3g.log`.
- **Entrega:** bundle y jar en `/var/lib/openbot/OpenBot/Shared/canal/dev_mine/tarea-c-my8gon0j-a0ef/`, `.../tarea-c-my8h0ait-112a/` y `/var/tmp/opencode/`, con bytes y SHA-256 en el reporte.

### H7-F1 - Familia unica de tuberias Ender sin metal (mismo 1.2.0)

- **Una sola familia Ender (5 bloques e items):** se retiran las 20 variantes con metal (4 metales x T1..T5). Quedan `linepipes:wireless_line_pipe_t1`..`t5` (sin prefijo de metal), con `WirelessRange` T1 mismo chunk, T2 3x3, T3 5x5, T4 toda la dimension y T5 interdimensional. Nombres claros en `en_us` (`Ender Pipe T1 (same chunk)` .. `Ender Pipe T5 (interdimensional)`) y `es_es`/`es_mx` (`Tubería Ender T1 (mismo chunk)` .. `Tubería Ender T5 (interdimensional)`).
- **Una cadena de 5 recetas:** T1 = 4 cristales + 4 Perlas de Ender alrededor de `linepipes:line_pipe`; T2 = 8 Perlas alrededor de T1; T3 = 4 Ojos + 4 Perlas alrededor de T2; T4 = 8 Ojos alrededor de T3; T5 = 4 Obsidianas + 4 Ojos alrededor de T4. Sin lingotes de metal.
- **Velocidad y reglas:** la red formada solo por tuberias Ender usa `WirelessPipeBlock.ENDER_TIER = PipeTier.NETHERITE` (32 items/ciclo, 64 items/s a ciclo de 10 ticks); los puertos conservan su tier (su limite y slots de filtro) y `LineNetwork` mantiene prioridad, orden, Round-Robin del Hierro, filtros, flechas y oxidacion. Cuando una tuberia Ender esta unidad fisicamente a una linea de un metal, la red conserva la velocidad y reglas de ese metal (Cobre con su oxidacion, Hierro con Round-Robin, Oro con impulso de 5 ticks, Netherita) y la tuberia Ender actua como un tramo mas (`LineNetwork.belongsToTier`): asi las conexiones fisicas existentes de cualquier metal sobreviven a la migracion. Si una misma red Ender toca a la vez metales distintos, no despacha red propia y cada metal la ve solo en su propia red: nunca se mezclan metales entre si.
- **Conexiones fisicas y migracion:** `PipeBlock.computeConnections`/`toggleManualConnection` usan `physicallyCompatible`: mismo grosor y mismo metal, o Ender (sin metal) con cualquier metal del mismo grosor. `LegacyRegistryAliases.onMissingMappings` remapea los 15 ids de bloque y 15 de item con metal (`iron_/gold_/netherite_wireless_line_pipe_t1..t5`) al `wireless_line_pipe_tN` equivalente; los ids de Cobre ya son los nuevos. El block state (conexiones/flechas) y el NBT (puertos, filtros, `WirelessPeer` con `Dimension`, `Pos`, `Tier`, `Range` y cualquier otro dato) se conservan; el enlace sigue siendo 1:1 entre cualquier par de tiers T1..T5 con alcance efectivo minimo.
- **Recursos:** `tools/gen_wireless.py` pasa a generar 5 bloques/items, plantilla compartida `wireless_core` + brazos `item_1x_arm_*`, texturas Ender genericas `wireless_pipe_{frame,core,arm,cap}.png`, perlas `wireless_pearl_t1..t5`, 5 blockstates proxy, 5 enlaces en `model_bindings.json` (42 bloques dinamicos; 43 blockstates/referencias; se conservan las 98 plantillas de `models/block/geo/`), 5 iconos, 5 recetas, 5 loot tables, tag `mineable/pickaxe` y textos en los 3 idiomas. Se eliminan los 15 recursos obsoletos con metal. `check_models.py` admite hasta 98 plantillas (nunca mas), hasta 1214 elements, <=1516 referencias y valida la familia unica, la cadena de recetas, los nombres y la ausencia de recursos con metal.
- **Comandos, Jade y pruebas:** `LinePipes.pipeItems`/`creative` solo listan 5 items Ender; `PipeJadeProvider` y `PipeDisplayData` muestran `Ender · Range tier` sin metal; `/linepipes wireless info` dice `Tuberia Ender: alcance ...`; `WirelessLinks` ya no rechaza parejas por metal. `tools/test_h5f1.py` se actualiza (10/10) y se anade `tools/test_h7f1.py` (4/4): familia/recetas/alias, velocidad Ender 32/ciclo, conexiones fisicas con Cobre/Hierro/Oro/Netherita a sus velocidades (1/4/16/32 por ciclo) y no mezcla entre Cobre y Hierro.

### H7-F2 - Puerto con forma y colision propias + hit-test comun

- **Forma y colision del puerto:** `getShape` y el nuevo `getCollisionShape` de `PipeBlock` (items y Ender) y `LiquidPipeBlock` (liquidos 1x-16x) unen la forma base (nucleo+brazos) con las cajas visibles de cada puerto instalado en las 6 caras. Las cajas salen de `PipePortShapes`, que replica `PipePortRenderer.COLLARS` y `BANDS` escaladas en los ejes perpendiculares con `scalePerpendicular`/`widthFactor` del grosor. La seleccion y la colision coinciden con el collar y la banda dibujados.
- **Cache acotada y dynamicShape:** `PipePortShapes` precalcula 5 x 64 mascaras de puertos y guarda las formas combinadas en dos cache LRU de 512 entradas como maximo (items/Ender y liquidos). `LinePipes.pipeProperties` anade `.dynamicShape()` a los 4 metales: sin ello `BlockBehaviour.BlockStateBase` cachearia la forma de colision base sin puertos al registrar los estados (al depender ahora de la BlockEntity).
- **Sincronizacion cliente/servidor:** `PipeBlockEntity` y `LiquidPipeBlockEntity` exponen `portMask()` (6 bits). `LiquidPipeBlockEntity` anade `refreshVisualState()`, `getUpdateTag()`/`getUpdatePacket()` y llama a `refreshVisualState()` al instalar y quitar puertos; el PipeBlockEntity ya enviaba `sendBlockUpdated` en `refreshVisualState` y se conserva en installPort/uninstallPort. Al cambiar la mascara, la forma de seleccion/colision del cliente se actualiza sin reiniciar.
- **Hit-test comun (`PipeHitTest`):** convierte el impacto de `BlockHitResult` o `UseOnContext` a pixeles locales 0..16 y devuelve `Hit(Part, Direction)` con prioridad puerto (caja visible) > brazo conectado > nucleo (con la cara pulsada). Usa las mismas cajas de `PipeHitTest.coreBox/armBox` (items/Ender y carcasas de liquidos) y `PipePortShapes`. `PipeBlock.use`, `WirelessPipeBlock.use` y `LiquidPipeBlock.use` usan el hit-test para elegir el puerto apuntado (`portForHit`) antes de las heuristicas de respaldo.
- **Diagnostico:** `/linepipes shape <pos>` imprime forma, colision, mascara de puertos y `dynamicShape`; `/linepipes hit <pos> <x> <y> <z> <cara>` imprime parte y direccion del hit-test. `tools/test_h7f2.py` (5/5): estatico, 6 caras en items/Ender, escalado 1x-8x y liquidos 1x-16x, sincronizacion tras recargar chunk y hit-test.

### H7-F3 - Colocar el puerto contra el cofre o tanque

- **Shift + clic derecho con el Puerto sobre un inventario:** `PortItem.useOn` deriva los bloques que no son tuberia a `useOnAdjacentInventory`. Con Shift pulsado y el item Puerto en la mano, si la cara pulsada de un cofre, barril u otro inventario ofrece `ForgeCapabilities.ITEM_HANDLER`, se instala el puerto en la tuberia (items o Ender) adyacente a esa cara, en la cara de la tuberia opuesta a la clicada (`clickedPos.relative(clickedFace)` y `clickedFace.getOpposite()`).
- **Tanques con liquidos:** si el bloque pulsado ofrece `ForgeCapabilities.FLUID_HANDLER` y la tuberia adyacente es una `LiquidPipeBlock`, se instala el puerto de liquido en esa misma cara opuesta. Cofre + tuberia de liquidos o tanque + tuberia de items no instalan ni consumen.
- **Reutilizacion y consumo:** se extraen `installOnPipe`/`installOnLiquidPipe`, compartidos con la instalacion directa sobre la tuberia: mismo `installPort(face, tier)`, consumo de 1 solo tras instalar y en supervivencia, sonido `ITEM_FRAME_ADD_ITEM`, mensajes `port_installed`/`fluid_port_installed`/`port_already_installed` y apertura de la pantalla del puerto. Si no hay tuberia adyacente del tipo adecuado, si la cara no ofrece el handler o si ya hay puerto instalado, no se consume el item. Sin Shift el clic sigue su curso normal (abrir cofre, etc.).
- **Reglas v0.8.4 intactas:** `PipeBlock.computeConnections` y `LiquidPipeBlock.computeConnections` siguen exigiendo `hasPort(direction)` para conectar a inventarios/tanques; sin puerto no hay brazo ni flujo. La instalacion directa sobre una tuberia se conserva igual.
- **Pruebas:** `tools/test_h7f3.py` (5/5) con bot mineflayer real: cofre y barril, consumo, repetir sin consumir, sin tuberia/piedra, tanque con liquido, combinaciones incorrectas y flujo real posterior; `tools/test_v084.py` sigue cubriendo la instalacion directa.

### H7-F4 - Llave sobre el puerto, brazo y cara del nucleo

- **Decision por parte apuntada:** `PipeWrenchItem.useOn` y `useOnLiquid` usan el hit-test comun `PipeHitTest` (H7-F2) en lugar de las heuristicas de cara/mas cercano para decidir la accion.
- **Sobre un puerto:** clic derecho con `linepipes:pipe_wrench` sobre la caja visible de un puerto alterna su modo efectivo **Extraccion (in/pull) <-> Insercion (out/push)** mediante `PipeBlock.setArrow` (items/Ender) o `LiquidPipeBlock.setArrow` (liquidos). Como `PortMarks` tiene prioridad en `effectiveMode`, si el inventario vecino tiene una marca INPUT/OUTPUT el clic limpia primero esa marca (`PortMarks.setRole(..., null)`) y gira la flecha segun el modo efectivo actual; los filtros, el puerto y `CONNECTIONS` no se tocan. Un puerto pausado (`off`) conserva el comportamiento anterior: gira la flecha sin reactivarlo (test_v060). Shift + clic derecho sobre el puerto lo quita, devuelve su item, suena `ITEM_FRAME_REMOVE_ITEM` y muestra `port_removed` (misma precedencia puerto primero).
- **Sobre un brazo:** clic normal gira la flecha de ese brazo como antes; Shift + clic desconecta o reconecta esa cara y la opuesta del vecino fisicamente compatible (mismo metal/grosor o Ender) con `toggleManualConnection`, sonido `LEVER_CLICK` y mensajes `face_disconnected`/`face_reconnected`.
- **Sobre el cuerpo/nucleo:** se conserva el respaldo anterior de brazo conectado/desconectado mas cercano (`targetArm`, `portTarget`, `nearestPort`) para no romper el comportamiento de la llave en la tuberia. Ademas, si la cara pulsada del nucleo corresponde a una cara **manualmente desconectada sin brazo**, Shift + clic reconecta directamente esa direccion (`pipe.isDisconnected(pointed.direction())`).
- **Liquidos:** mismas reglas con `LiquidPipeBlockEntity.effectiveMode`, `PortMarks`, `LiquidPipeBlock.setArrow` y `LiquidPipeBlock.toggleManualConnection`.
- **Pruebas:** `tools/test_h7f4.py` (5/5) con bot mineflayer: alternar Extraccion/Insercion en puerto, marcas INPUT/OUTPUT con prioridad, quitar puerto con Shift, desconectar/reconectar brazo, reconectar desde la cara del nucleo sin brazo, respaldo de cuerpo/brazo y liquidos. Se actualizan `tools/test_v083.py` (estatico al contrato H7-F4 y reconexion por cara este del nucleo mediante Shift+llave) y el cursor del bot de pruebas (`tools/bot/port_gui.mjs`) al centro de la cara pulsada para simular el impacto real; `test_v060`, `test_v070`, `test_v084`, `test_h6f1`, `test_wrench`, `test_port_item`, `test_arrows` y `test_port_marks` siguen en verde.

### H7-F5 - Formas de seleccion y colision en direcciones reales + hit-test completo

- **Causa y correccion:** `PipeBlock` construia `parts[1..6]` en orden NORTH, SOUTH, WEST, EAST, DOWN, UP pero `getShape` marcaba los bits con `Direction.ordinal()` (DOWN, UP, NORTH, SOUTH, WEST, EAST): ningun brazo coincidia con su direccion. Ahora `parts[1 + Direction.X.ordinal()]` asigna cada caja a su direccion real para items 1x-8x y Ender; `LiquidPipeBlock.bundleParts` ya usaba `1 + direction.ordinal()` y se mantiene. `getShape`/`getCollisionShape` de ambos unen nucleo + brazos conectados + puertos en sus cajas reales (con `dynamicShape` y cache acotada de H7-F2).
- **Hit-test comun completo:** `PipeHitTest.coreBox/armBox` reproducen exactamente las cajas de `PipeBlock` y de `LiquidPipeBlock.bundleParts` (incluidas carcasas 2x-16x con labio 0.02 px), y `PipePortShapes` las cajas de puerto escaladas. `test(BlockState, BlockGetter, BlockPos, BlockHitResult|UseOnContext|Vec3)` convierte el impacto a pixeles locales y devuelve `CORE`, `ARM` o `PORT` con su direccion (prioridad puerto > brazo conectado > nucleo; si no cae dentro de ninguna caja conserva la cara pulsada como CORE para no romper clics en el borde).
- **Uso en toda la interaccion:** `use()` de `PipeBlock`, `WirelessPipeBlock` y `LiquidPipeBlock` usa el hit-test para el puerto apuntado; `installedPortFor`, `inventoryFaceFor` y `LiquidPipeBlock.fluidFaceFor` consultan el hit-test cuando hay brazo/puerto/nucleo apuntado y solo caen a la heuristica de cara mas cercana como respaldo; `PortItem` y `PipeWrenchItem` se apoyan en esas funciones/hit-test. Asi se puede configurar, conectar, desconectar, quitar puerto y abrir/cerrar la cara apuntando a cualquier brazo o puerto.
- **Pruebas:** `tools/test_h7f5.py` (4/4): 60 combinaciones (items 1x-8x, Ender y liquidos 1x-16x x 6 direcciones) con un solo brazo conectado comprueban que seleccion == colision, que solo aparece el brazo de esa direccion y que hit-test da ARM/CORE; forma compuesta con 6 brazos y 6 puertos; bot mineflayer con tuberia de 6 brazos gira la flecha de cada brazo y desconecta/reconecta cada cara desde el brazo o desde la cara del nucleo. `test_h7f2.py` (5/5) sigue en verde.

### H7 - Verificacion final del hito (mismo 1.2.0)

- **Commits por fase sobre ac3da62:** F1 `0de4bf18c1649d92094ced03c436ab35bfda049c05afccc0cb0c5701373ba545`, F2 `a0ef5348ba540efef4f62db4450ef7961e5c88be974d6e03be8a20a600e506df`, F3 `8e5d795589723b2ca4508d9ad670d430d38fa326bdfa1f6ec737e97e9ecd7aa4`, F4 `3248082f7343d62f6950397a3b51411df3e9c31a3ccb93ee91cab27dfda8727e`, F5 `c1efc3ff197f2fe74d49415250d74680adbe19620f506ab4ce58df91011d68be`; push fast-forward a main sin force-push.
- **Modelos/recursos:** se conservan 98 plantillas `models/block/geo/` (1.214 elements, 4.982 caras, 329,9 KB), 43 blockstates proxy y 43 referencias, 42 bloques dinamicos enlazados en `model_bindings.json` (5 Ender sin metal). `python3 tools/check_models.py` en verde con todas sus comprobaciones (incluida la familia Ender unica y la ausencia de recursos con metal). `./gradlew clean build` BUILD SUCCESSFUL.
- **Suites:** `test_h6f1.py` 9/9 y las 24 suites previas 228/228 (25 suites, 237/237), mas las 5 pruebas nuevas H7 (`test_h7f1.py` 4/4, `test_h7f2.py` 5/5, `test_h7f3.py` 5/5, `test_h7f4.py` 5/5, `test_h7f5.py` 4/4): **30 suites, 260/260 comprobaciones OK, 0 fallos**. Incluye bot mineflayer real en F1-F5, servidor Forge 1.20.1 con todos los comandos diagnosticos (`shape`, `hit`) y flujos reales de items/liquidos.

### Parche v1.2.5 - Jade muestra la informacion del PUERTO apuntado (mismo 1.2.0)

- **Problema:** al apuntar con Jade a un puerto instalado en la cara de una tuberia (por ejemplo cofre <- puerto <- tuberia de hierro), el tooltip seguia mostrando la tuberia. El contorno ya distinguia el puerto desde H7-F2/F5, pero Jade no.
- **Solucion:** `PipeJadeProvider.appendServerData` usa `accessor.getHitResult()` y el mismo `PipeHitTest.test` que el contorno; si la parte apuntada es `PORT`, envia el NBT de `PipeDisplayData.buildPort` (items/Ender o liquidos) en lugar del NBT de la tuberia. `PipeDisplayData` anade `PORT_POINTED`, tier del puerto, cara, modo efectivo (`pull`/`push`/`off`), bloque destino, slots usados/totales, filtro activo (lista blanca/negra, meta y entradas), limite efectivo en items/ciclo o mB/ciclo (minimo entre tier del puerto y tier de la tuberia al grosor de esta), canal asignado en liquidos (1 + numero de puertos instalados en caras de ordinal anterior) y datos de la tuberia para el pie.
- **Tooltip:** titulo con nombre del metal del puerto y Tier (`Puerto de cobre (Tier 1)` en es_mx/es_es, `Copper Port (Tier 1)` en en_us); modo con triangulo y color de siempre (`▲ Extraccion` ambar/naranja y `▼ Insercion` azul; `Pausado` gris si off); cara y bloque destino; `Filtros: usados/total · lista blanca/negra · entradas` o «sin filtros»; limite efectivo; canal asignado en liquidos; pie en gris pequeno como `Component` normal (corregido tras QA visual; ver abajo): `en Tuberia de hierro (1x)`, `en Tuberia Ender (1x)` o `en Tuberia de liquidos de cobre (1x)` (en ingles analogo). Si se apunta al nucleo o a un brazo (aunque haya puerto en otra cara), el tooltip de la tuberia queda exactamente como hoy.
- **Icono:** `PipeJadeProvider.getIcon` devuelve el item del puerto del tier correspondiente cuando se apunta a un puerto.
- **Diagnostico y pruebas:** `/linepipes jade <pos> [x y z face]` admite un punto de impacto y usa `summaryAt`/`buildPort`, de modo que `tools/test_v125_jade_puerto.py` verifica el mismo contrato servidor->cliente para items (4 tiers: slots 3/6/9/15 y limites 1/4/16/32), filtros, extraccion/insercion, nucleo/brazo, liquidos 1x/16x con filtro de agua y canal asignado, y Ender con puerto. Textos nuevos en `en_us`, `es_es` y `es_mx`. Los 30 suites existentes siguen en verde y `check_models.py` no cambia.

#### Correccion QA visual de v1.2.5 en cliente real (mismo 1.2.0)

- **Pie encimado:** `SubTextElement` de Jade 11 mide `(0,0)` (es para overlays sobre iconos), por lo que el pie `en Tuberia de hierro (1x)` se dibujaba encima de la linea azul `LinePipes`. `PipeJadeProvider.appendTooltip` usa ahora un `Component` normal en gris (`ChatFormatting.GRAY`) para el pie; el resto de lineas del puerto van como texto normal.
- **Titulo reemplazado:** cuando la parte apuntada es `PORT`, `PipeJadeProvider` hace `tooltip.remove(Identifiers.CORE_OBJECT_NAME)` y `tooltip.add(0, lines.get(0), Identifiers.CORE_OBJECT_NAME)` con el titulo del puerto (`Iron Port (Tier 2)` / `Puerto de hierro (Tier 2)`), y agrega las lineas restantes desde la segunda; ya no queda el nombre de la tuberia como encabezado ni una linea duplicada. Al apuntar al nucleo o a un brazo no se toca `CORE_OBJECT_NAME` y el tooltip de la tuberia queda igual.
- **Icono del puerto:** `JadePlugin.registerClient` registra ahora `registerBlockIcon(PipeJadeProvider.INSTANCE, PipeBlock.class)` y `registerBlockIcon(..., LiquidPipeBlock.class)`. `WirelessPipeBlock` hereda de `PipeBlock`, por lo que Ender queda cubierto por el registro de `PipeBlock`. `getIcon` devuelve el item del puerto del tier cuando `PORT_POINTED` y el icono original en nucleo/brazo.
- **Prueba de render real con Jade 11.13.1+forge:** cliente Forge 1.20.1-47.4.10 en mundo de QA copiado del servidor; capturas reales en `/var/lib/openbot/OpenBot/Shared/canal/dev_mine/tarea-c-my8livz0-3633/` (y `/var/tmp/opencode/`): `jade-v125-items.png`, `jade-v125-liquidos16x.png`, `jade-v125-ender.png` y `jade-v125-nucleo-item.png`. En las tres familias el titulo es el del puerto, el icono es el del puerto, el pie gris queda en su propia linea sobre `LinePipes` y al apuntar al nucleo vuelve el titulo/icono de la tuberia. `tools/test_v125_jade_puerto.py` actualizado (3/3) comprueba estaticamente el reemplazo de titulo, el pie sin `SubTextElement` y los registros de icono. Verificacion final: `gradlew clean build` OK, `check_models.py` OK (21.072 comprobaciones, 98 JSON/1.214 elements/329.923 bytes), 35 suites 280/280 OK (30 existentes 260/260 + `test_v125_jade_puerto` 3/3 + H8 17/17).

## [1.2.0] - 2026-12-28

Hito 6 completo de LinePipes: «Tuberias multi-canal para liquidos». Una sola fase H6-F1 en un commit atomico sobre v1.1.0 (`84325a5`). Es el ultimo hito de la hoja de ruta.

### H6-F1 - Tuberias multi-canal para liquidos

- **20 bloques e items (4 metales x 5 grosores, Tier 1-5):** `liquid_line_pipe`, `iron_liquid_line_pipe`, `gold_liquid_line_pipe`, `netherite_liquid_line_pipe` y sus variantes `_2x`, `_4x`, `_8x` y `_16x`. El **16x (Tier 5, Titanic/Titanica) es exclusivo de liquidos**: las tuberias de items conservan sus 4 grosores (1x-8x) sin cambios de bloque, receta, modelo ni nombre. Aspecto inicial (sustituido despues por las carcasas de vidrio con marco del rediseno inferior): marco metalico del tier + ventana de vidrio azulada con gota de agua y sello verde de slime visible en el borde interior de nucleo y brazos (texturas de bloque e iconos); **260 modelos** (20 x 13; 1x-8x copian la geometria fisica y 16x escala la 8x a **14-15 px dentro del bloque**), 16 texturas de bloque compartidas, 20 iconos, 20 blockstates de 13 entradas, 20 recetas, 20 loot tables, tag de pico y textos completos en `en_us`, `es_es` y `es_mx`. **Nombres con Tier** en los 3 idiomas para bloque e item: `Tubería de líquidos de cobre — Tier 1 (1x)` ... `Tier 5 (16x)` / `Copper Liquid Pipe — Tier 1 (1x)` ... `Tier 5 (16x)`. Recetas: 1x = tuberia fisica 1x del metal + 4 cristales + 1 bola de slime (intacta); 2x/4x/8x/16x = 8 lingotes del metal alrededor de la tuberia de liquidos del grosor anterior (2x rinde 2; 4x, 8x y 16x rinden 1).
- **Canales dinamicos por grosor (C1):** cada bloque tiene **1, 2, 4, 6 o 9 canales independientes** segun su grosor (1x, 2x, 4x, 8x, 16x) en `PipeThickness.liquidChannels()`/`PipeTier.liquidChannelsForThickness`; `LiquidPipeBlockEntity` reserva 9 huecos internos y solo expone como activos los del grosor. Cada canal guarda como maximo un fluido con su cantidad en mB (`Channels` en NBT); un fluido ocupa siempre un solo canal mientras quede hueco y nunca se mezcla con otro. Agua y lava avanzan a la vez por la misma linea cuando hay al menos 2 canales (Hierro 2x: 1000 mB/ciclo por canal, 2000 mB/ciclo total), y se entregan en tanques separados o segun los filtros de cada tanque destino. Una tuberia **1x (Tier 1) solo tiene 1 canal**: no acepta un segundo fluido simultaneo hasta vaciar ese canal o usar un grosor mayor.
- **Misma red y grosores que los items (C2):** red propia `LiquidNetwork` con nodos `(dimension, posicion)`, cache por componente e invalidacion, mismo grafo de flechas (`OUT` sale, `IN` entra), mismo metal obligatorio, Adaptador universal `linepipes:adapter` entre grosores del mismo metal (incluido 8x-16x) que limita **caudal y canales efectivos transferibles** al grosor minimo (cuello de botella, `FluidBudget.admits` con tope de fluidos distintos por ciclo), y regla de sin puerto sin conexion a tanques. Capacidad por canal (mB/ciclo): Cobre 250/500/1000/2000/4000, Hierro 500/1000/2000/4000/8000, Oro 1000/2000/4000/8000/16000 y Netherita 2000/4000/8000/16000/32000 en 1x/2x/4x/8x/16x; buffer por canal = 4 veces el caudal (Cobre 1000..16000, Hierro 2000..32000, Oro 4000..64000, Netherita 8000..128000 mB). `PipeTier.normalizeThickness` reconoce 16x sin aplastarlo a 8x; el escalado de items usa `normalizeItemThickness` (1/2/4/8) y no cambia. Oro mantiene su ciclo natural de 5 ticks; los puertos usan su tier y slots de filtro (3/6/9/15) con el minimo entre red y puertos.
- **Forge Fluid Handler y tanque de prueba:** integracion nativa con `ForgeCapabilities.FLUID_HANDLER` (`IFluidHandler`, `FluidStack`). Bloque `linepipes:test_tank` con 4 tanques independientes de 16 000 mB (nunca mezcla fluidos), persistente en NBT (`Tanks`), con modelos/texturas/icono/receta/loot/tag/textos, clic derecho con cubo (estilo Forge) y comandos `/linepipes tank fill|empty|info|get`.
- **Puertos y filtros de fluido:** se reutilizan los 4 items de puerto (`port`, `iron_port`, `gold_port`, `netherite_port`) sobre las caras de tuberias de liquidos que toquen un tanque; sin puerto no hay brazo ni conexion. La llave (`pipe_wrench`) gira la flecha, con `Shift` quita el puerto o desconecta la cara; `/linepipes mode|arrow|priority|order|port` funcionan sobre liquidos. Filtros `FluidFilter` por cara y sentido (extraccion/insercion, lista blanca/negra, slots activos segun tier, `FluidPortFilters` en NBT): se anaden con clic derecho con cubeta/contenedor de fluido sobre la cara con puerto (al filtro de extraccion si la flecha es `in`, al de insercion si es `out`) o con `/linepipes fluidfilter <pos> <cara> extract|insert add|clear|list|whitelist|blacklist <fluido|cubeta>`.
- **Estado reducido por memoria:** los blockstates de liquido usan `ArmState` por brazo (`none`/`out`/`in`), 3^6 = 729 estados por bloque (14 580 estados en los 20 bloques) en vez de 4096; el resto de bloques existentes conserva exactamente sus propiedades y ids de estado.
- **Persistencia NBT y NBT antiguo:** el contenido de cada canal se guarda en `Channels` (una entrada por canal con `Channel`, `Fluid` y `Amount`), limitado a la capacidad de los canales activos al cargar y con supervivencia a guardar/descargar/recargar el chunk sin mezclar fluidos ni perder mB. Los **canales dormidos** de NBT antiguo de 4 canales en 1x/2x (indices que superan el maximo del grosor) se conservan intactos en su indice, no se exponen como activos en Jade/info, no los mueve la red y se vuelven a guardar; si el grosor pasa a tener mas canales, reaparecen. El sobrante que no cabe en el tanque destino queda retenido en el canal y se entrega cuando hay hueco.
- **Jade opcional:** sigue siendo `compileOnly` 11.13.1+forge, sin clases `snownee.jade` en el jar. `PipeDisplayData` expone `Liquid`, `Tier`, `Thickness`, `ChannelCount`, `UsedChannels`, `ChannelCapacity`, `FluidPerCycle`, `FluidPerSecond`, `Channels` (indice, fluido y mB de los canales activos del grosor) y `Ports`; `PipeJadeProvider` pinta metal, Tier, grosor, flujo y capacidad por canal, **cada canal con nombre de fluido y mB** (`Canal 1: Agua 500/2000 mB` o «vacio»), `Canales en uso: X/max` y puertos. En 8x (6) y 16x (9) lista los canales ocupados y resume los vacios en una linea compacta (`linepipes.jade.liquid_empty_summary`). `/linepipes jade <pos>` y `/linepipes info <pos>` muestran exactamente los canales del grosor y `Canales en uso: X/max`; `/linepipes capacityfluid <tier> <grosor 1..16>` imprime caudal, buffer y canales. `JadePlugin` registra `LiquidPipeBlockEntity`/`LiquidPipeBlock` ademas de los de items; sin Jade el mod carga sin errores y `/linepipes jade` responde `Jade cargado: no`.
- **Pruebas:** `tools/test_h6f1.py` (9 comprobaciones): contrato estatico y `check_models` (20 bloques/items, 260 modelos, 16x de 14-15 px, receta 1x con bola de slime y sello verde, recetas encadenadas con rinde 2/1/1/1, nombres Tier 1-5 en 3 idiomas, tuberias de items sin cambios); agua+lava simultaneas en los 2 canales de Hierro 2x con conservacion; 1x de un solo canal rechaza el segundo fluido y lo acepta al vaciar el canal; filtros de fluido de insercion/extraccion y comandos; regla sin puerto y rechazo en cofre; tabla de capacidad de 20 combinaciones con canales 1/2/4/6/9, mismo metal/grosores, Adaptador 1x-2x, 2x, 4x, 16x, Adaptador 8x-16x a 4000/ciclo y 6 canales, Adaptador 2x-1x con 1 canal efectivo y puerto Cobre; persistencia NBT 400+400 mB en 2x tras descargar/recargar chunk, entrega separada y NBT antiguo de 4 canales en 1x/2x con dormidos preservados; Jade/diagnostico con canales exactos por grosor y `Canales en uso: X/max`; interaccion real con bot mineflayer.

### H6-F1 - Ajuste visual: una ventana grande de vidrio con marco por costado (mismo 1.2.0)

- **Un vidrio grande por cara lateral (2x/4x/8x/16x):** se elimina el mosaico de ventanitas por canal en las 4 caras paralelas al eje (costados, arriba y abajo). Cada cara es ahora **una sola ventana de vidrio transparente `minecraft:cutout`** que ocupa casi toda la cara, con **marco metalico perimetral del tier bien visible** (4 barras `#frame` por cara, sin travesanos ni subdivisiones internas) y **sello verde de slime** perimetral entre marco y vidrio (textura nueva `liquid_<metal>_pipe_window.png`: banda slime de 2 px de textura, centro transparente y pequeno brillo de cristal). Se aplica al nucleo, a los brazos con vidrio (2x/4x y 8x vertical) y a todas las caras expuestas de codos, T y cruces; los brazos cortos (16x y 8x horizontal, 0,7 px) siguen siendo collares macizos con placa de bocas.
- **Canales internos visibles:** a traves del vidrio grande se ven los tubos internos en su disposicion real 2x1/2x2/3x2/3x3 (un tubo por canal con textura nueva opaca `liquid_<metal>_pipe_channel.png`: borde oscuro y relleno de fluido azulado). En tramos rectos y bloque aislado los dibuja el overlay de flujo correspondiente (eje Z, X girado o Y); en los brazos largos van dentro de cada brazo. En codos/T/cruces el nucleo muestra el vidrio grande con marco y sello sin overlay de canales (misma regla que antes para flujos). El fluido real de cada canal sigue en Jade/comandos: no se anade renderizador dinamico ni BER y no se toca la red/NBT.
- **Flechas de flujo:** una por cara lateral (no una por canal), recortada de `arm.png` (UV 3..13, sin el anillo slime) y centrada en el vidrio grande; el tamano se adapta a la abertura. En los brazos se conserva el sentido segun `out`/`in`; en el nucleo, las flechas se muestran en tramos rectos y bloque aislado con sentido derivado de los estados out/in (overlays `flow_z`/`flow_y`, 25 entradas de multipart sin cambios); en codos/T/cruces el nucleo no pinta flechas y los brazos conservan las suyas.
- **Puntas y 1x sin cambios:** las 6 tapas de punta por bloque (placa metalica + 2/4/6/9 bocas `#mouth` con anillo verde), sus 96 modelos, `mouth.png`, el multipart de 52 entradas y los 13/9 modelos, icono, texturas y blockstate de 1x quedan intactos respecto a cb2f115. El `VoxelShape` de `LiquidPipeBlock.bundleParts()` no se toca (`BUNDLE_BULGE = 0.02F`); Adaptador, puertos, recetas, loot, tags, lang, nombres Tier 1-5, caudales, canales y logica de red/NBT tampoco cambian.
- **Modelos e iconos:** 388 modelos de liquidos (sin cambiar el total; 208 de nucleos/brazos y 32 overlays de flujo actualizados, 96 tapas y 16 blockstates intactos; 1.020 modelos de bloque en total). Nucleo: 30 elementos (6 vidrios grandes + 24 barras de marco perimetrales). Brazos con vidrio: 29/33/37 elementos (2x/4x/8x vertical; 3 barras de marco + 1 vidrio grande + 1 flecha por lateral + labio, placa, bocas y tubos internos); brazos cortos: 7/9/11/14 elementos. Overlays de flujo: 4 flechas + N tubos (6/8/10/13 elementos). 12 texturas nuevas en total respecto a 1.2.0 base (`mouth`, `window`, `channel` por metal); las 16 originales `frame/core/arm/cap` siguen intactas para 1x. Los 16 iconos de 2x-16x se regeneran con la rejilla frontal de bocas y, en las caras visibles, una ventana de vidrio azul con marco metalico y sello slime (sin mosaico); el icono de 1x no cambia.
- **Decisiones de producto documentadas:** (1) una ventana grande con marco perimetral por cada cara lateral, sin travesanos; (2) las flechas son una por cara en el vidrio grande (tamano adaptado a la abertura), conservando el sentido out/in; (3) los canales internos se muestran como tubos opacos azulados en rejilla real dentro del vidrio en tramos rectos/aislados y brazos; (4) codos/T/cruces usan el mismo vidrio grande con marco y sello, sin bocas ni overlay de canales/flechas en el nucleo; (5) se mantienen los brazos cortos macizos de 0,7 px y el nucleo de envolvente completo en 2x/8x verticales; (6) 1x, puntas, VoxelShape, Adaptador y puertos sin cambios; (7) el fluido real no se renderiza dentro del tubo (sigue en Jade/comandos).
- **Pruebas:** `tools/check_models.py` **32011 comprobaciones OK** (valida nucleo de 30 elementos con 1 vidrio grande por cara y 24 barras perimetrales sin travesanos, brazos con 4 vidrios grandes + 4 flechas + N tubos, overlays con 4 flechas + N tubos, texturas window/channel, iconos y 1x/puntas intactos). `tools/test_h6f1.py` **9/9** y regresion de 24 suites **228/228** (total **25 suites, 237/237**). `./gradlew clean build` BUILD SUCCESSFUL.

### H6-F1 - Parche menor: plantillas compartidas y modelo dinamico en el cliente (sin OOM, mismo 1.2.0)

- **Problema:** con 1.020 modelos de bloque (12.294 elements, 58.556 caras, 11.340,7 KB) y blockstates multipart de 13/52 entradas, Forge 1.20.1 + Jade con `-Xmx4G` agotaba el heap a los ~119 s durante `ModelBakery.bake -> MultiPart`: cada bloque tenia decenas de miles de estados posibles y se creaba un `MultiPartBakedModel` con sus predicados por estado (los liquidos suman 729 estados/bloque y las tuberias fisicas hasta 32.768).
- **Plantillas compartidas (disco):** se sustituyen los 1.020 JSON por **98 plantillas** en `assets/linepipes/models/block/geo/` (97 de geometria + `proxy.json`): `item_{1x,2x,4x,8x}_core/arm_*` (28; las comparten tuberias fisicas, oxidacion, liquidos 1x y brazos inalambricos), `liq_{2x,4x,8x,16x}_{core,arm_*,tip_*,flow_*}` (60), `wireless_core` (1), `adapter_core/arm_*` (7), `test_tank` y `proxy`. Cada plantilla conserva los elements exactos aprobados (comprobado contra los modelos anteriores) y usa texturas centinela; **1.214 elements**, **4.982 caras**, **329,9 KB** de JSON (antes 12.294 / 58.556 / 11.340,7 KB). `assets/linepipes/model_bindings.json` (36,6 KB) enlaza los **57 bloques dinamicos** con su tipo, geometria, ranuras y paletas (metal, etapa de oxidacion o tier inalambrico).
- **Blockstates proxy:** los 57 bloques dinamicos usan una unica variante `{"": {"model": "linepipes:block/geo/proxy"}}` (el tanque mantiene su variante a `geo/test_tank`). Son **58 blockstates y 58 referencias** (antes 1.516 referencias; limite <=1.516), sin multipart ni condiciones combinatorias. Las propiedades de blockstate, IDs, estados posibles, comportamiento de red y todo el contrato de servidor no cambian.
- **Modelo dinamico del cliente (RAM/horneado):** `ClientSetup` escucha `ModelEvent.RegisterAdditional` (hornea una vez las 96 plantillas referenciadas, 4.940 quads) y `ModelEvent.ModifyBakingResult` (`DynamicPipeModels`): sustituye el modelo de cada estado por un `DynamicPipeBakedModel` por bloque (implementa `IDynamicBakedModel`, `minecraft:cutout`) y asigna un grupo de modelo unico a los **620.852 estados** enlazados para que el cliente redibuje al cambiar brazos o flechas. `DynamicPipeBakedModel` compone nucleo + brazos + tapas + flujo segun el `BlockState` (misma semantica que el multipart anterior), retexturiza los quads de las plantillas por paleta, aplica el giro 180 de UV de la flecha `in` en la ranura `side` y las rotaciones de los overlays de flujo (`y=90/180/270`, `x=180`) con cache perezosa por componente/variante; no se crea un `MultiPartBakedModel` por estado. `PipeModelBindings` lee el JSON de enlaces desde el jar. Solo Java cliente; servidor, NBT, VoxelShape (`BUNDLE_TUBE=4.2F`, `BUNDLE_GAP=1.0F`, `BUNDLE_BULGE=0.02F`), `bundleParts()`, `LiquidPipeBlock`, redes y recetas no se tocan.
- **Generadores:** `gen_assets.py` escribe las 7 plantillas 1x (desde `tools/onex_geometry.json`, geometria canonica extraida de los modelos aprobados), `gen_thickness.py` las 21 escaladas `item_{2x,4x,8x}_*`, `gen_wireless.py` `wireless_core`, `gen_adapter.py` las 7 del Adaptador, `gen_liquid.py` las 60 de carcasas + `test_tank` y el proxy; `gen_tiers.py`, `gen_netherite.py` y `gen_copper_oxidation.py` dejan de duplicar modelos por metal/etapa (las paletas viven en `model_bindings.json`). `tools/model_templates.py` centraliza plantillas, centinelas y enlaces. Se borran los 1.020 JSON obsoletos; regenerar no los recrea.
- **Antes / despues (JSON / elements / KB / referencias de blockstate):**

| Familia | JSON antes -> despues | elements antes -> despues | KB antes -> despues | refs antes -> despues |
|---|---|---|---|---|
| Tuberias fisicas 1x-8x (incl. oxidacion) | 364 -> 28 plantillas `item_*` | 3.388 -> 268 | 3.740,0 -> 95,3 | 364 -> 16 |
| Liquidos 1x (4 metales) | 52 -> 0 propias (reutiliza `item_1x`, paleta `liquid_*`) | 484 -> 0 | 532,2 -> 0,0 | 52 -> 4 |
| Liquidos 2x-16x (carcasas) | 336 -> 60 plantillas `liq_*` | 5.968 -> 918 | 4.369,0 -> 224,0 | 832 -> 16 |
| Inalambricas (20 bloques) | 260 -> 1 plantilla `wireless_core` (+ brazos `item_1x`) | 2.440 -> 14 | 2.683,2 -> 4,8 | 260 -> 20 |
| Adaptador | 7 -> 7 plantillas `adapter_*` | 7 -> 7 | 8,7 -> 3,3 | 7 -> 1 |
| Tanque de prueba | 1 -> 1 plantilla `test_tank` | 7 -> 7 | 7,7 -> 2,4 | 1 -> 1 |
| Proxy del cliente | 0 -> 1 (`proxy.json`, referenciado por los 57 blockstates dinamicos) | 0 -> 0 | 0,0 -> 0,1 | 0 -> 0 (las 57 variantes ya cuentan en su familia) |
| **Total** | **1.020 -> 98** | **12.294 -> 1.214** | **11.340,7 -> 329,9** | **1.516 -> 58** |

  Quads de plantillas horneados al arrancar: **4.982** (96 plantillas referenciadas = 4.940; proxy 0 y tanque 42) frente a las 58.556 caras de los 1.020 modelos anteriores; los quads retexturizados por componente/paleta se crean bajo demanda en cache (maximo teorico si se visitaran todas las variantes/paletas: 59.650; en la partida de prueba solo se horneo lo visible).
- **Limites automaticos:** `check_models.py` exige <150 JSON en `models/block` (hay 98), <3.073 elements escritos (1.214), <4.000 KB de JSON (329,9 KB con bytes/1000; 322,2 KiB), <=1.516 referencias de blockstate (58) y conjunto exacto de plantillas sin JSON obsoletos.
- **Verificacion real del cliente (Forge 1.20.1-47.4.10 + Jade 11.13.1+forge, sin audio/narrador en el contenedor):**
  - `-Xmx4G`: arranque hasta pantalla de titulo sin OOM; `LinePipes cliente: 57 bloques dinamicos, 620852 estados enlazados, 96 plantillas de geometria, 0 sin hornear`; Jade carga `com.connie.linepipes.JadePlugin`; 0 texturas faltantes/modelos sin hornear (solo avisos de entorno: narrador `flite` y OpenAL). Heap tras GC: 2.191.129 KB usados de 4.096 MB.
  - `-Xmx3G`: mismo arranque y resultado sin OOM; heap tras GC: 2.183.811 KB usados de 3.072 MB.
  - `-Xmx3G` con mundo de prueba (Forge + Jade): jugador en `(6.5, 120, 7.5)`, tuberias de liquidos 1x-16x, fisicas, inalambrica, Adaptador y oxidacion colocadas; `LinePipes cliente: primer componente dinamico horneado (78 quads, ranura particle frame)`; captura `2026-12-28_21.35.59.png` con vidrio/marcos/sellos, canales y tooltip Jade del Gold Line Pipe (4x Huge); 0 OOM/0 errores de modelo; heap tras GC 2.372.460 KB usados de 3.072 MB. Los avisos de registros no identificados de ese mundo son del guardado copiado del servidor de pruebas, no aparecen en el arranque limpio.
- **Decisiones documentadas:** (1) usar blockstate proxy de variante unica + `IDynamicBakedModel` cliente en vez de rotaciones multipart, porque las rotaciones/hijos siguen multiplicando quads/predicados por estado y el OOM ocurre en `MultiPart`; (2) mantener las 98 plantillas con texturas centinela y retexturizar en el cliente por paleta, con 0 hijos por metal/etapa; (3) resolver el sentido `in` girando 180 grados la UV de la ranura `side` y el sentido del flujo con rotaciones de quad, conservando el aspecto; (4) conservar intactos 1x, puntas, iconos, `VoxelShape`, redes, NBT y recetas; (5) no tocar las texturas curadas (los generadores de texturas siguen siendo los mismos; el parche solo cambia geometria/enlaces).
- **Pruebas:** `python3 tools/check_models.py` **21.534 comprobaciones OK** (presupuesto de modelos, plantillas/centinelas, enlaces, blockstates proxy, geometria 1x y de carcasas, texturas, iconos, recetas, loot, tags e idiomas); `test_h6f1.py` **9/9**; `./gradlew clean build` BUILD SUCCESSFUL.

### Supuestos documentados

- **Canales y capacidad:** canales por bloque segun grosor: 1 (1x), 2 (2x), 4 (4x), 6 (8x) y 9 (16x); cada canal guarda un solo fluido y su capacidad en mB depende del metal y grosor de la tuberia (4 lotes de ciclo): Cobre 1000/2000/4000/8000/16000, Hierro 2000/4000/8000/16000/32000, Oro 4000/8000/16000/32000/64000 y Netherita 8000/16000/32000/64000/128000 mB en 1x/2x/4x/8x/16x. Caudal por canal en mB/ciclo: Cobre 250/500/1000/2000/4000, Hierro 500/1000/2000/4000/8000, Oro 1000/2000/4000/8000/16000 y Netherita 2000/4000/8000/16000/32000.
- **16x solo liquidos y carcasas de vidrio:** el quinto grosor anade bloques/items/recetas/modelos solo a las tuberias de liquidos (Tier 5); las tuberias fisicas de items siguen con 4 grosores y sus nombres/recetas/modelos originales. El 16x es una carcasa continua de 14,6x14,6 px (14-15 px dentro del bloque) con una ventana grande de vidrio por costado con marco perimetral, sello slime y una flecha por cara, canales internos azulados visibles en rejilla 3x3 y rejillas de bocas oscuras 3x3 en las puntas; comparte las 16 texturas originales y anade `mouth.png`, `window.png` y `channel.png` por metal; sin oxidacion ni encerado. Los grosores 2x/4x/8x usan el mismo metal con envolventes 9,4x4,2 / 9,4x9,4 / 14,6x9,4; el 1x conserva el tubo legado de 5,45..10,55 con vidrio y sello.
- **NBT antiguo:** un 1x/2x con 4 canales guardados conserva los canales sobrantes como dormidos en su indice (no se borran, no se mezclan, no se exponen ni transfieren). Es la decision documentada de producto para no perder fluidos de mundos ya guardados.
- **Red y puertos:** misma arquitectura de red, flechas, mismo metal, Adaptador con tope del grosor minimo (caudal y canales efectivos) y puertos reutilizados; el caudal efectivo es el minimo entre red y puertos. Sin puerto en la cara que toca el tanque no hay conexion ni flujo. Los tanques deben exponer `ForgeCapabilities.FLUID_HANDLER` (los bloques de fluido de Forge que no lo exponen no conectan).
- **Filtros:** por fluido (id de registro), lista blanca por defecto; un contenedor (cubeta u otro item con `IFluidHandlerItem`) se resuelve a su fluido con `FluidUtil.getFluidContained`. La lista vacia deja pasar cualquier fluido. Los filtros no guardan objetos, solo ids de fluido.
- **Tanque de prueba:** `linepipes:test_tank`, 4 tanques de 16 000 mB cada uno, sin mezcla interna, persistente en NBT, con receta propia; es una utilidad de prueba incluida en el mod, no forma parte de la progresion de tuberias.
- **Jade:** muestra metal, Tier, grosor, mB/ciclo y mB/s, capacidad por canal, canales del grosor (1/2/4/6/9) con nombre de fluido y mB (o vacio), `Canales en uso: X/max` y puertos; en 8x/16x resume los canales vacios en una linea compacta. La QA visual en `runClient` con Jade real y capturas la hace mine.
- **Memoria:** `ArmState` en los liquidos (729 estados/bloque) evita el OOM con 2 GB de heap; los blockstates de items, inalambricas y Adaptador no cambian.

### Pruebas y empaquetado

- `python3 tools/check_models.py`: **32011 comprobaciones OK** (4 tiers fisicos x 4 grosores + 7 Adaptador + 260 inalambricas + 388 modelos de liquidos con carcasas de vidrio grande, tapas de punta y overlays de flujo + tanque de prueba, texturas, recetas, loot, tags e idiomas).
- Suites: `test_h6f1.py` **9/9**; regresion de las 24 suites previas **228/228** (0 fallidas, 0 omitidas); total **25 suites, 237/237**.
- `./gradlew clean build` BUILD SUCCESSFUL; `linepipes-1.2.0.jar`; bundle incremental `cb2f115..HEAD`, ref `main`.

## [1.1.0] - 2026-12-28

Hito 5 completo de LinePipes: «Tuberias inalambricas con Perla de Ender». Una sola fase H5-F1 en un commit atomico sobre v1.0.0 (`30085d3`). El Hito 6 (multi-canal de liquidos) no se inicia.

### H5-F1 - 5 tiers de alcance inalambrico

- **20 bloques e items (4 metales x T1..T5):** para cada metal (Cobre, Hierro, Oro y Netherita) hay cinco tuberias inalambricas: T1 mismo chunk (1x1), T2 3x3 chunks, T3 5x5 chunks, T4 toda la dimension e T5 interdimensional. En las inalambricas el tier aumenta el alcance, no el grosor lineal: conservan el grosor 1x, buffer interno de 4 items, puertos instalables, flechas, filtros, oxidacion del Cobre fisico sin tocar y reglas de mismo metal/Adaptador. Su blockstate solo guarda conexiones y flechas (4096 estados por bloque, sin oxidation/waxed) para no agotar el heap del servidor con 20 bloques nuevos.
- **Enlace 1:1:** clic derecho con Perla de Ender en el extremo A y luego en el B del mismo metal; agachado + perla desenlaza. Tambien `/linepipes wireless link <posA> <posB> [dimB]`, `unlink <pos>` e `info <pos>`. Cada extremo guarda su pareja en NBT (`WirelessPeer`: dimension, posicion, metal y alcance); reenlazar reemplaza el enlace anterior; el enlace es mutual y los dos chunks deben estar cargados para crearlo. `/linepipes info` anade una linea por tuberia inalambrica con su tier, pareja y estado.
- **Alcance y fuera de alcance:** el alcance efectivo de un enlace es el menor tier de los dos extremos. Si el destino cae fuera de alcance, el enlace se conserva pero queda `out_of_range`, no se extrae nada hacia el y Jade lo muestra; para alcanzar mas hay que usar tiers mayores en ambos extremos (dos T5 para cruzar dimensiones) o reenlazar.
- **Solo con ambos chunks cargados:** `LineNetwork` usa nodos `(dimension, posicion)` y solo atraviesa el enlace si su pareja esta en un chunk cargado (`level.isLoaded`), sin forzar nunca la carga. Si el chunk extremo se descarga el estado pasa a `chunk_unloaded`, no hay transferencia y los items quedan en la fuente/buffers; al recargar, el enlace persistido se reanuda solo. La cache de red es global por nodo y se invalida al cargar/descargar chunks, y el grafo de despacho admite componentes que cruzan dimensiones (T5).
- **Velocidad, filtros y reglas:** la red inalambrica usa la capacidad del metal en 1x (Cobre 1/ciclo 2/s, Hierro 4/ciclo 8/s, Oro 16/ciclo 64/s efectivos, Netherita 32/ciclo 64/s) y respeta prioridad, orden, Round-Robin del Hierro, filtros de puerto, flechas y reglas. Sin puerto instalado no conecta a cofres/maquinas; solo enlaza mismo metal; entre grosores distintos hace falta Adaptador y el caudal queda limitado al grosor minimo (probado con Netherita fisica 2x + Adaptador + inalambrica 1x: 32 items/ciclo, grosor 1x).
- **Aspecto, recetas e idiomas:** marco metalico + ventana de vidrio con acento morado de Perla de Ender y perla interior con 1..5 puntos dorados segun tier; 260 modelos (20 x 13), 16 texturas de bloque inalambricas + 5 perlas + 20 iconos, 20 blockstates, 20 recetas, 20 loot tables, tag de pico y nombres/textos completos en `en_us`, `es_es` y `es_mx`. Recetas: T1 4 vidrios + 4 Perlas alrededor de la tuberia fisica 1x del metal; T2 4 lingotes + 4 Perlas alrededor de T1; T3 8 Perlas alrededor de T2; T4 4 Perlas + 4 Ojos de Ender alrededor de T3; T5 8 Ojos de Ender alrededor de T4.
- **Jade opcional:** `PipeDisplayData` expone `Wireless`, `Range`, `EffectiveRange`, `Peer`, `LinkStatus`, etc.; `PipeJadeProvider` muestra metal, tier de alcance y su medida, capacidad, enlace (dimension y coordenadas o sin pareja), estado del enlace (`enlazado`, `sin pareja`, `fuera de alcance`, `chunk extremo descargado`, `enlace roto`, `metal incompatible`) y buffer interno. Sigue siendo `compileOnly` 11.13.1+forge, sin clases Jade en el jar; sin Jade el mod carga igual. `/linepipes jade <pos>` expone el mismo contrato.
- **Pruebas:** `tools/test_h5f1.py` (10 comprobaciones): contrato estatico y recursos; T1 mismo chunk vs otro chunk (y minimo T1+T5); T2 3x3; T3 5x5; T4 dimension completa vs cruce de dimension bloqueado; T5 Overworld<->Nether con 32 items/ciclo; chunks cargados con descarga, no carga forzada, persistencia NBT y reanudacion; velocidad/filtros/Adaptador; mismo metal y sin puerto sin contenedor; Jade con y sin mod real.

### Supuestos documentados

- **Emparejamiento:** enlace 1:1 mutual por extremo creado con Perla de Ender (A y luego B) o `/linepipes wireless link`; ambos chunks cargados para enlazar, sin forzar carga; reenlazar reemplaza la pareja anterior. El alcance efectivo es el menor tier de los dos extremos.
- **Fuera de alcance:** el enlace no se borra: queda `out_of_range` y no transfiere hasta reenlazar con alcance suficiente; dos T5 son necesarios para cruzar dimensiones. T4 cubre toda la dimension actual (en Overworld, todo el Overworld).
- **Tuberias inalambricas:** 4 metales x 5 tiers, grosor 1x y buffer 4; no oxidan ni se enceran (estado reducido por memoria); el Cobre fisico conserva su oxidacion.
- **Jade:** compilado contra `11.13.1+forge`, `compileOnly`; el HUD muestra tier de alcance + medida, capacidad, enlace (dimension/coordenadas), estado del enlace y buffer. La QA visual en `runClient` con Jade real queda a cargo de mine.

### Pruebas y empaquetado

- `python3 tools/check_models.py`: **29265 comprobaciones OK** (4 tiers fisicos x 4 grosores = 364 modelos + 7 del Adaptador + 260 de tuberias inalambricas; blockstates, texturas, recetas, loot, tags e idiomas).
- Suites: nueva `test_h5f1.py` **10/10**; regresion de las 23 suites previas **218/218** (0 fallidas, 0 omitidas); total **24 suites, 228/228**.
- `gradle clean build --no-daemon --console=plain` BUILD SUCCESSFUL; `linepipes-1.1.0.jar`; `./gradlew build` BUILD SUCCESSFUL.

## [1.0.0] - 2026-12-28

Hito 4 completo de LinePipes: «Grosores exponenciales, buffer interno, Jade y Adaptador». Entrega en tres commits atomicos: H4-F1 (`d8c8303316c90d6f3b374723b1f995e169356afbea5daebaf11a21b35f35391f`), H4-F2 (`560114f62c2b5a7dbdc6c02e2f67d5e23fd2f7ea6c46ed2df626ad3b8f740610`) y H4-F3 (este commit). Los mundos de v0.9.0 cargan sin migracion: los ids originales de tuberia (`line_pipe`, `iron_line_pipe`, `gold_line_pipe`, `netherite_line_pipe`) son el grosor 1x.

### H4-F1 - Grosores exponenciales y buffer interno

- **Cuatro grosores por metal:** `PipeThickness` define `1x` Normal, `2x` Ancha, `4x` Enorme y `8x` Colosal para Cobre, Hierro, Oro y Netherita. Cada combinacion tiene bloque, item, blockstate, loot table, receta, modelo de item e icono propios (`line_pipe_2x`, `iron_line_pipe_8x`, etc.; 16 tuberias en total). El ancho 3D, la caja de colision y los collares/bandas/bocas de `PipePortRenderer` crecen con el grosor (5,45..10,55 → 4,40..11,60 → 3,20..12,80 → 1,70..14,30). `PipeBlock` cachea las 64 formas de conexion por grosor para no recalcularlas en cada consulta de soporte.
- **Modelos y recursos:** `tools/gen_thickness.py` replica los 91 modelos base de 1x (4 tiers y 4 etapas de oxidacion del Cobre) en 2x/4x/8x: **364 modelos de tuberia** (28 nucleos, 336 brazos) y blockstates de 13 entradas por tier/grosor (52 en Cobre por oxidacion). `check_models.py` valida los 4 grosores, texturas, blockstates, recetas, loot, tags y los 3 idiomas.
- **Nombres y recetas:** nombres distintos por grosor en `en_us` («Copper Line Pipe (2x Wide)»...), `es_es` y `es_mx` («Tubería de cobre (2x Ancha)»...). Recetas: 1x usa 4 lingotes/netheritas y rinde 2; 2x usa 8 lingotes alrededor de 1 tuberia 1x y rinde 2; 4x usa 8 lingotes alrededor de 1 tuberia 2x y rinde 1; 8x usa 8 lingotes alrededor de 1 tuberia 4x y rinde 1. Coste equivalente por tuberia: 2 → 5 → 13 → 21 lingotes.
- **Capacidades por grosor:** Cobre 1/4/16/16 items/ciclo (2/8/32/32 items/s, tope 32/s), Hierro 4/8/16/32 (8/16/32/64/s), Oro 16/32/64/128 a 5 ticks (64/128/256/512/s efectivos) y Netherita 32/64/128/256 (64/128/256/512/s). Se conservan las propiedades de cada metal: oxidacion y encerado del Cobre, Round-Robin del Hierro, impulso x2 del Oro y resistencia/velocidad de Netherita. `freeSpaceFor` sigue usando `getSlotLimit(slot)` y `getMaxStackSize()` sin tope fijo de 64 (Bigger Stacks).
- **Buffer interno tipo tolva sin GUI:** `PipeBuffer` en `PipeBlockEntity` retiene **4 / 8 / 16 / 32 items por bloque** en 1x / 2x / 4x / 8x. El despacho extrae del inventario fuente a un lote que cabe en el buffer de la tuberia y lo entrega a destinos validos; si el destino solo tiene hueco para parte, el sobrante queda retenido y sale al inicio de ciclos posteriores antes de extraer nueva carga. Se persiste en NBT (`Buffer`) como lista de stacks respetando `maxStackSize`, sobrevive a guardar/recargar y a descargar/recargar el chunk, no abre GUI y al romper la tuberia en supervivencia suelta exactamente su contenido (en creativo, como puertos y filtros, no suelta nada). `/linepipes info` muestra `grosor` y `buffer ocupado/capacidad`.
- **Pruebas:** `tools/test_h4f1.py` (5 comprobaciones): contrato estatico, tabla de capacidades por comando, existencia/caudal real de los 16 bloques, retencion de 15 items en buffer 32 con salida posterior conservando el total, persistencia tras descarga/recarga de chunk y drops exactos al romper sin duplicar.

### H4-F2 - Integracion opcional con Jade

- **Dependencia opcional:** `build.gradle` anade el repositorio Maven de Modrinth y `compileOnly 'maven.modrinth:jade:11.13.1+forge'`; el jar de Jade no se empaqueta y el nucleo no importa clases `snownee.jade`. `mods.toml` declara Jade como dependencia opcional (`mandatory=false`). Sin Jade, LinePipes carga y funciona igual sin errores ni avisos de clases faltantes.
- **Plugin:** `JadePlugin` lleva `@WailaPlugin(LinePipes.MOD_ID)` e implementa `IWailaPlugin`; registra `PipeJadeProvider.INSTANCE` como `IServerDataProvider<BlockAccessor>` para `PipeBlockEntity` y como `IBlockComponentProvider` para `PipeBlock`. `PipeJadeProvider` envia y pinta en el HUD metal, grosor (`1x`–`8x`), capacidad por ciclo y por segundo efectiva, estado (oxidacion y encerado del Cobre; activa y puertos instalados en el resto) y ocupacion/capacidad del buffer interno (`linepipes.jade.*` en los 3 idiomas). `PipeDisplayData` centraliza el contrato y lo expone tambien `/linepipes jade <pos>` para diagnostico.
- **Pruebas:** `tools/test_h4f2.py` (3 comprobaciones): aislamiento estatico y del jar, contrato de datos en servidor (Cobre 2x expuesto/encerado con buffer 5/8, Netherita 8x 256/ciclo 512/s, Cobre 1x oxidado 0.25/s) y carga sin errores sin Jade y con Jade 11.13.1+forge real instalado en el servidor (registra `com.connie.linepipes.JadePlugin`).

### H4-F3 - Adaptador universal entre grosores

- **Bloque e item Adaptador:** `linepipes:adapter` (`AdapterBlock`) es un bloque sin entidad, sin GUI y sin puertos, con blockstate de 6 caras conectadas, cuerpo central 2.5..13.5, tetones por cara, textura e icono 16x16, 7 modelos, receta (4 lingotes de hierro alrededor de 1 vidrio → 2 adaptadores), loot table, tag `mineable/pickaxe` y nombres en los 3 idiomas.
- **Conexion entre grosores:** el Adaptador conecta tuberias de distinto grosor del mismo metal (1x-2x, 2x-4x, 4x-8x o cualquier combinacion, incluso cadenas de Adaptadores). **Sin Adaptador**, dos tuberias de distinto grosor no conectan directamente (`PipeBlock.computeConnections` exige mismo tier y mismo grosor). Un Adaptador no mezcla metales: `LineNetwork` lo atraviesa solo entre tuberias del mismo tier, de modo que un Adaptador compartido por Cobre e Hierro mantiene ambas redes separadas.
- **Tope del tramo mas lento:** el componente de red calcula `bottleneck` = grosor minimo de sus tuberias; el presupuesto de red y de cada puerto usa `itemsPerCycleAtThickness(bottleneck)`. Ejemplos: Hierro 1x + Adaptador + Hierro 2x forma una red de grosor 1x (4 items/ciclo, 8/s); Netherita 4x + Adaptador + Netherita 8x rinde como 4x (128 items/ciclo, 256/s). `/linepipes info` muestra el grosor efectivo.
- **Regla de puertos intacta:** el Adaptador no tiene block entity ni acepta puertos; no conecta a cofres/barrel/maquinas. Sin puerto en la cara de la tuberia al contenedor no hay flujo aunque haya Adaptador; al instalar el puerto vuelve el flujo. Se mantienen todas las reglas previas (flechas, wrench, desconexion manual, oxidacion/encerado, Round-Robin, impulso Oro, Netherita, Bigger Stacks).
- **Pruebas:** `tools/test_h4f3.py` (6 comprobaciones): contrato estatico y `check_models`, 1x-2x con caudal 4/ciclo, 4x-8x con caudal 128/ciclo, sin Adaptador no conecta, sin mezcla de metales y sin puerto no hay contenedor, y Adaptador compartido con Cobre funcionando mientras el Hierro queda aislado.

### Supuestos documentados

- **Buffer interno por grosor:** 4 items en 1x, 8 en 2x, 16 en 4x y 32 en 8x por bloque/cola (`PipeThickness.bufferCapacity`).
- **Tabla de capacidades por grosor (items/ciclo · items/s):** Cobre 1/4/16/16 · 2/8/32/32 (tope 32 items/s en 4x y 8x); Hierro 4/8/16/32 · 8/16/32/64; Oro 16/32/64/128 · 64/128/256/512 efectivos (5 ticks, impulso x2); Netherita 32/64/128/256 · 64/128/256/512.
- **Jade:** compilado contra `maven.modrinth:jade:11.13.1+forge` (Forge 1.20.1, API 11.x), solo `compileOnly`; el jar de LinePipes no contiene clases de Jade. El HUD se verifico en servidor con Jade real; la QA visual en `runClient` con capturas queda a cargo de mine.
- **Adaptador entre metales distintos:** no conecta ni mezcla metales; solo atraviesa entre tuberias del mismo tier. El Adaptador no crea conexion a inventarios ni tiene puerto/GUI. El caudal de una red con Adaptador es el del tramo de menor grosor.

### Pruebas y empaquetado

- `python3 tools/check_models.py`: **26119 comprobaciones OK** (4 tiers, 4 grosores = 364 modelos de tuberia, 7 del Adaptador, texturas, recetas, loot, tags e idiomas).
- Suites nuevas: `test_h4f1.py` **5/5**, `test_h4f2.py` **3/3**, `test_h4f3.py` **6/6** (14 comprobaciones).
- Regresion (23 suites, 0 fallidas, 0 omitidas): 20 suites previas **204/204** (incluidas H3-F1/F2/F3, v082/v083/v084) + Hito 4 **14/14** = **218/218** comprobaciones.
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle clean build --no-daemon --console=plain`: BUILD SUCCESSFUL. Jar `linepipes-1.0.0.jar` y bundle `linepipe-1.0.0.bundle` (`41bc5cf..HEAD`, ref `main`) generados tras el commit H4-F3.

## [0.9.0] - 2026-12-28

Hito 3 completo de LinePipes: «Metales reales y propiedades especiales». Los cuatro tiers son ahora Cobre, Hierro, Oro y Netherite, cada uno con su propiedad especial. Entrega en tres commits atomicos: H3-F1 (`0bddd5368b34a80b939f17a58c2197d96bd5cf77b7ab452a3132faa6bb6334f8`), H3-F2 (`d590df4cda879b3906448ac688e4ccf6d31cd746b6ee6eade022e0302638992d`) y H3-F3 (este commit).

### H3-F1 - Netherite sustituye a Diamante

- **Tier superior:** `PipeTier.NETHERITE` (`netherite`, `netherite_line_pipe`, `netherite_port`) conserva 32 items/ciclo = 64 items/s en grosor 1x y 15 filtros (cuadricula 3x5). Alias de comando `netherite`/`netherita`; `diamond` deja de ser tier visible.
- **Recursos:** texturas de bloque, collar e iconos 16x16 con paleta de netherita (carbon con brillo violaceo), 13 modelos de bloque, modelos de item, blockstate, loot table, recetas con `minecraft:netherite_ingot` (4 alrededor de tuberia de oro o vidrio) y tag `minecraft:mineable/pickaxe`. Nombres actualizados en `en_us`, `es_es` y `es_mx`.
- **Migracion de mundos:** `LegacyRegistryAliases` escucha `MissingMappingsEvent` y reasigna `linepipes:diamond_line_pipe` (bloque e item) y `linepipes:diamond_port` (item) a los objetos de Netherite; los block entities no necesitan migracion porque el tier del puerto se guarda por ordinal y el ordinal 3 sigue siendo el tier superior (antes Diamante, ahora Netherite).
- **Resistencia a explosiones:** la tuberia de Netherite usa `strength(2.5F, 1200.0F)` (resistencia tipo obsidiana/netherita): una TNT adyacente destruye el Cobre pero no la Netherite; el jugador si puede romperla con pico.
- **Pruebas:** nuevo `tools/test_h3f1.py` (7 comprobaciones: 3 estaticas y 4 en servidor/bot): recursos/recetas/tags/idiomas, `MissingMappingsEvent`, `check_models`, registro y recetas cargadas con 32 items/ciclo, migracion del ordinal 3 de `PortTiers`, explosion de TNT y rotura por jugador.

### H3-F2 - Hierro: reparto Round-Robin

- **Round-Robin de Hierro (`LineNetwork`):** en redes de `PipeTier.IRON`, cada objeto se entrega a la siguiente salida valida en turnos de un objeto. Las salidas validas son las de siempre: pueden insertar, son alcanzables por las flechas, los filtros y reglas lo permiten y tienen espacio real. Si una salida se llena, se desconecta o deja de aceptar el objeto, se omite y el turno sigue; al volver se reincorpora en su posicion del anillo sin acaparar (no recibe turnos extra para "alcanzar" a las demas).
- **Prioridad/Orden:** el anillo se ordena de forma canonica por prioridad descendente, orden ascendente y desempate por posicion de tuberia y cara; todas las salidas validas reciben el mismo numero de turnos (sin pesos). Los demas metales conservan el enrutamiento por puntaje (llenar una estacion antes de pasar a la siguiente).
- **Persistencia:** `PipeBlockEntity` guarda `RoundRobinTurn` en NBT (se lee/guarda con el bloque) y lo marca con `super.setChanged()` sin invalidar la cache de red; `/linepipes info` de una red de Hierro muestra el turno actual.
- **Pruebas:** nuevo `tools/test_h3f2.py` (5 comprobaciones: 1 estatica y 4 en servidor) con cruce de Hierro de 3 salidas: reparto 8/8/8, salida llena omitida y reincorporada sin acaparar (8/8/8), salida desconectada omitida y reincorporada (4/4/4), y persistencia de `RoundRobinTurn` tras descargar/recargar el chunk.

### H3-F3 - Propiedades especiales de Cobre, Oro y Netherite

- **Cobre - oxidacion y encerado:** `CopperOxidation` define `none`, `exposed`, `weathered` y `oxidized`; `PipeBlock` anade las propiedades de blockstate `oxidation` (enum) y `waxed` (boolean). Cada etapa tiene 4 texturas propias (core, arm, cap, frame) y 13 modelos (nucleo + 6 brazos x out/in), 39 modelos nuevos en total; el blockstate de Cobre pasa a 52 entradas multipart (4 etapas x 13). La oxidacion avanza cada 12000 ticks (10 min a 20 ticks/s) en una tuberia cargada y sin encerar (`OxidationTicks` en NBT), y se sincroniza al cliente al cambiar el blockstate. El ciclo de despacho crece 10 -> 20 -> 40 -> 80 ticks (2 -> 1 -> 0.5 -> 0.25 items/s en 1x). Clic derecho con panal de abeja (`minecraft:honeycomb`) pone `waxed=true` (consume 1 panal en supervivencia), suena `HONEYCOMB_WAX_ON` y congela la oxidacion en la etapa actual. La red de Cobre usa la etapa maxima entre sus tubos cargados. Capacidad preparada para H4: 1x=1, 2x=4, 4x=16 y 8x topado a 16 items/ciclo = **32 items/s** en 8x.
- **Oro - impulso de velocidad:** el presupuesto sigue siendo 16 items/ciclo (32 items/s nominales), pero la red de Oro despacha en regimen natural cada **5 ticks** en lugar de 10: impulso x2 = **64 items/s** (4 ciclos/s). Los ciclos forzados con `/linepipes run` siguen moviendo 16 items por ciclo. `/linepipes info` muestra el impulso y `/linepipes capacity gold 1` confirma 64 items/s efectivos.
- **Netherite - indestructible y capacidad dinamica:** resistencia a explosiones 1200 y `strength(2.5F, 1200.0F)`. Capacidad por grosor: `itemsPerCycleAtThickness` da 32, 64, 128 y 256 items/ciclo, equivalentes a **64, 128, 256 y 512 items/s** en 1x, 2x, 4x y 8x (en v0.9.0 todo es 1x = 64 items/s; queda preparado para H4). `LineNetwork.Port.freeSpaceFor` elimina el tope fijo `Math.min(stack.getMaxStackSize(), 64)` y usa `stack.getMaxStackSize()` y `handler.getSlotLimit(slot)` dinamicos, compatible con Bigger Stacks.
- **Comando de diagnostico:** `/linepipes capacity <tier> <grosor>` (1..8, normalizado a 1x/2x/4x/8x) devuelve items/ciclo e items/s efectivos en regimen natural.
- **Pruebas:** nuevo `tools/test_h3f3.py` (7 comprobaciones): contrato estatico y `check_models.py` (4629 OK), 4 etapas de oxidacion y ciclo 10/20/40/80, avance real por ticks y encerado con panal (bot) que congela, ralentizacion natural, impulso del Oro (>=64 en ~1.3 s frente a Hierro), capacidad Netherite 1x/2x/4x/8x y Cobre 8x=32, y prueba con el mod auxiliar `tools/h3f3_testmod` (no entra en el jar): handler de slots con limite 1024 y stack maximo 1024, destino con stack previo de 100 que acepta 32 (el viejo tope 64 lo habria visto lleno) y barril vanilla limitado a 64 aunque el stack maximo sea 1024.

### Supuestos elegidos donde Angel no fijó número

- **Oxidacion del Cobre:** 12000 ticks (10 min) por etapa; mezcla visual de patina 35% expuesto, 65% desgastado y 100% oxidado; ciclo 10/20/40/80 ticks; capacidad de Cobre por grosor `grosor^2` con tope duro de 32 items/s (1x=2, 2x=8, 4x=32, 8x=32 items/s). Todas las cifras son constantes documentadas en `CopperOxidation` y `PipeTier`.
- **Velocidad del Oro:** impulso x2 mediante cadencia natural de 5 ticks (4 ciclos/s) manteniendo 16 items/ciclo; 64 items/s efectivos frente a los 32 items/s nominales de la tabla de tiers. No altera el presupuesto por ciclo ni los tests de velocidad forzada.

### Pruebas y empaquetado

- `python3 tools/check_models.py`: **4629 comprobaciones OK** (4 tiers, 91 modelos de bloque: 52 base + 39 de oxidacion del Cobre).
- Suites nuevas: `test_h3f1.py` **7/7**, `test_h3f2.py` **5/5**, `test_h3f3.py` **7/7** (19 comprobaciones, 0 omitidas con node/mineflayer y h3test en el servidor de pruebas).
- Regresion (20 suites, 0 fallidas, 0 omitidas): `test_linepipes.py` 8, `test_arrows.py` 6, `test_port_filters.py` 10, `test_port_item.py` 7, `test_port_marks.py` 10, `test_wrench.py` 5, `test_v031.py` 8, `test_v040.py` 7, `test_v041.py` 10, `test_v042.py` 13, `test_v050.py` 14, `test_v051.py` 9, `test_v060.py` 13, `test_v070.py` 16, `test_v082.py` 23, `test_v083.py` 18, `test_v084.py` 8; total **185/185** en suites historicas + **19/19** nuevas = **204/204** comprobaciones de servidor/bot.
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL. Jar `linepipes-0.9.0.jar` (225960 bytes, SHA-256 `2936d44297beab17434cc6577ee1b9bc56b148d9986b85c01d6c99f14d0dc0de`); bundle `linepipe-0.9.0.bundle` (rango `3252045..HEAD`, ref `main`) generado tras el commit H3-F3.

## [0.8.4] - 2026-12-28

Regla nueva pedida por Angel: **sin puerto, una tubería no se conecta a un contenedor con inventario**; solo se conecta con otras tuberías del mismo tier y con contenedores a través de un puerto instalado.

### Cambiado

- **Conexiones sin puerto (`PipeBlock.computeConnections`):** una cara hacia un bloque que no es tubería solo queda `CONNECTIONS=true` si el vecino cargado ofrece `ITEM_HANDLER` y `pipeEntity.hasPort(direction)`; si no hay puerto o `pipeEntity` es null, la cara queda en `false` (sin brazo, sin socket oscuro y sin hitbox de brazo). Tubería con tubería del mismo tier sigue conectando, tiers distintos siguen sin conectar y `isDisconnected` manda sobre todo. Al cargar un chunk, `refreshConnectionsAround` recalcula las tuberías guardadas junto a cofres sin puerto y les quita el brazo sin romper la tubería.
- **Instalar y quitar puertos (`PipeBlockEntity.installPort`/`uninstallPort`):** ambos recalculan `CONNECTIONS` por un camino común (`refreshPortConnections`: `computeConnections`, `setBlock` si cambia e invalidación de `LineNetwork`). Instalar el puerto (ítem `PortItem` o `/linepipes port ... install`) pone la cara de inmediato en `CONNECTIONS=true` y limpia la marca `Disconnected` de esa cara; quitar el puerto (llave con Shift, mano vacía agachada o comando) devuelve a `CONNECTIONS=false` si el vecino es un contenedor. `inventoryFaceFor`/`hasInventoryAt` siguen basándose en el inventario vecino, así que el puerto se puede seguir instalando aunque el brazo esté oculto. `Shift + clic derecho` con `pipe_wrench` sobre una cara a contenedor sin puerto nunca la conecta: la reconexión manual solo aplica entre tuberías.
- **Red y colocación:** `LineNetwork.collectPorts` sigue interactuando con inventarios solo por caras con puerto y `CONNECTIONS=true`. `getStateForPlacement` conserva la orientación de 0.8.3: contra una tubería del mismo tier o un inventario sin puerto, la cara opuesta a `clickedFace` nace `IN` (aunque el brazo al inventario esté oculto hasta instalar el puerto); contra piedra, aire u otro tier todo queda `OUT`. Los refrescos posteriores no tocan flechas.
- **Pruebas:** `tools/test_v083.py` actualizado a la regla nueva (18/18 comprobaciones: 9 estáticas y 9 en servidor) y nuevo `tools/test_v084.py` (8/8 comprobaciones: 2 estáticas y 6 en servidor, los 5 casos pedidos más la recarga de un mundo 0.8.3). Suites de servidor anteriores: 136/136 comprobaciones OK en 15 suites (0 omitidas). `tools/check_models.py`: 2732 OK; `tools/test_v082.py`: 23/23 OK.
- **Versión y documentación:** `mod_version=0.8.4`, `mods.toml` (descripción con la regla nueva), log de carga, CHANGELOG, README y docs actualizados; tooltips de puerto y llave en `en_us`, `es_es` y `es_mx` aclaran que sin puerto no hay brazo ni conexión hacia contenedores.

### Pruebas

- `tools/check_models.py`: **2732 comprobaciones OK** (modelos, texturas, recetas, loot tables, idiomas y renderizador sin cambios).
- `tools/test_v082.py`: **23/23 comprobaciones OK**.
- `tools/test_v083.py`: **18/18 comprobaciones OK** (9 estáticas sin servidor y 9 en servidor con bot; actualizadas a la regla de puertos).
- `tools/test_v084.py`: **8/8 comprobaciones OK** (2 estáticas sin servidor y 6 en servidor con bot: los 5 casos de la sección 4 más la carga de chunk de un mundo 0.8.3 con brazo obsoleto).
- Suites de servidor anteriores: **136/136 comprobaciones OK** (15 suites, 0 omitidas).
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.8.4.jar` (180434 bytes, SHA-256 `b0bb01115264b3235cdf93339e76e62e3806c60a7df6d426c90c6f975892003e`).

## [0.8.3] - 2026-12-28

Tres cambios pedidos por Angel sobre 0.8.2: triángulo puro sin palito en bandas y brazos, flujo encadenado al colocar y desconexión manual de caras con `Shift + clic derecho` y la llave.

### Cambiado

- **Texturas de triángulos:** paquete `linepipes-v083-triangle-textures.zip` (2324 bytes, SHA-256 `0c3ec1e0d83b67ac665f43d272b7b3b985f1aa1e39e999d222c68570d7d48c7e`) verificado e instalado byte a byte en `src/main/resources/assets/linepipes/textures/block/`: `port_indicator_extract.png` (SHA-256 `7f5977b20dff6f417a2437c64dc4b37f4ed46151a431bcfc51062477612ee83c`), `port_indicator_insert.png` (`4c17898e42e69fec029304794e624cb4a9705c754152f4b294a791c8bb936914`) y `pipe_arm.png`, `iron_pipe_arm.png`, `gold_pipe_arm.png`, `diamond_pipe_arm.png` (los 4 idénticos, SHA-256 `0f6f0ce5153dd744d6a119295bc287aa1f6a7b4c145104c2fb5b1fb175d8f833`). Las bandas llevan un triángulo puro sin palito (`#4a2c10` sobre ámbar hacia `v0` en extracción; `#0f304c` sobre azul hacia `v1` en inserción) y los brazos de vidrio cutout un triángulo `▲` blanco/gris con contorno `#1b2630` hacia `v0`; los `*_arm.png` mantienen alpha solo 0/255 y los indicadores son 100 % opacos. Sin tocar modelos, UV, blockstates, `PipePortRenderer` ni la tabla `k`.
- **Auto-orientación al colocar:** `PipeBlock.getStateForPlacement(BlockPlaceContext)` parte de `computeConnections(level, context.getClickedPos(), defaultBlockState())`; si la cara opuesta a `context.getClickedFace()` (la que toca el bloque anterior: tubería del mismo tier o inventario con `IItemHandler` cargado) queda conectada en ese cálculo, su flecha nace en `FlowArrow.IN` y el resto en `FlowArrow.OUT`; si el bloque anterior no conecta (piedra, aire, otro tier), las seis nacen en `OUT`. `onPlace`, `neighborChanged`, `refreshConnectionsAround` y el refresco al cargar chunk siguen tocando solo `CONNECTIONS`, así que no reescriben flechas orientadas ni las giradas a mano. El clic derecho normal con la llave sigue alternando `IN` ↔ `OUT`.
- **Desconexión manual con `Shift + clic derecho` y `pipe_wrench`:** `PipeBlockEntity` guarda `boolean[6] disconnected`, persistido en NBT como `ByteArray "Disconnected"` (6 bytes) y sincronizado por `getUpdateTag` (`saveWithoutMetadata()`) / `getUpdatePacket`. `computeConnections` fuerza `CONNECTIONS=false` en una cara desconectada aunque el vecino sea una tubería del mismo tier o un inventario, de modo que `neighborChanged`, `onPlace` y la recarga del chunk no la vuelven a conectar; con `CONNECTIONS=false` el brazo se oculta en modelo y hitbox y `LineNetwork` no atraviesa esa unión. `PipeBlock.toggleManualConnection` alterna la cara y, si el vecino es una tubería del mismo tier, también su cara opuesta al mismo estado; recalcula ambas con `computeConnections`, marca y sincroniza los block entities (`refreshVisualState` con `setChanged` + `sendBlockUpdated`) e invalida la caché de red. La llave agachada conserva la prioridad del puerto: si la cara pulsada o el brazo objetivo tiene un puerto instalado (o, sin brazo objetivo, el puerto instalado más cercano) lo quita y devuelve su ítem como antes; si no hay puerto, alterna la desconexión manual. `targetArm` incluye también las caras marcadas como desconectadas para poder reconectarlas; junto a un inventario o sin vecino conectable solo cambia esa cara. Mensajes nuevos `linepipes.message.face_disconnected` y `linepipes.message.face_reconnected` en `en_us`, `es_es` y `es_mx` en la barra de acción, con clic corto (`SoundEvents.LEVER_CLICK`). `Shift + clic derecho` con la mano vacía sigue quitando el puerto sin cambios.
- **Pruebas:** nuevo `tools/test_v083.py` (18 comprobaciones: 9 estáticas sin servidor y 9 en servidor con bot mineflayer) que valida hashes y alpha de las 6 texturas, el contrato de `getStateForPlacement`/`computeConnections`/`toggleManualConnection`/NBT, el flujo encadenado cofre → tubería → tubería → tubería (flechas y movimiento real de objetos), que un cambio de vecino posterior no reorienta las flechas, la desconexión/reconexión con llave (`CONNECTIONS=false` en ambas caras, sin flujo, solo esa cara junto a inventario), la persistencia NBT tras descargar/recargar el chunk y tras `neighborChanged`, la precedencia del puerto instalado (devuelve su ítem) y el clic derecho normal `in ↔ out`.
- **Versión y documentación:** `mod_version=0.8.3` en `gradle.properties`; log de carga, README, CHANGELOG y documentos actualizados.

### Pruebas

- `tools/check_models.py`: **2732 comprobaciones OK** (las 2726 base con los 6 PNG nuevos más 6 de las 2 claves de mensaje nuevas × 3 idiomas).
- `tools/test_v082.py`: **23/23 comprobaciones OK** (sin cambios).
- `tools/test_v083.py`: **18/18 comprobaciones OK** (9 estáticas + 9 en servidor).
- Suites de servidor: **145/145 pruebas OK** (136 anteriores + 9 nuevas con bot mineflayer, 0 omitidas).
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.8.3.jar` (SHA-256 `c22ef9c704d1067c371a00a0e9fe4dbfc4bf4ba947506607d4d6e66042b6caa5`).

## [0.8.2] - 2026-12-28

Tuberías más delgadas y flechas de la banda del puerto alineadas con el eje del tubo, tras la QA visual de 0.8.1. Los blockstates, texturas, iconos, recetas, loot tables e idiomas no cambian.

### Cambiado

- **Paquete de modelos `linepipes-v082-slim-models.zip`:** SHA-256 `db006966645e5182ab69c24776c815249fec99f229591fb798462520fe16f3da` verificado (37176 bytes, 52 JSON en `reference/models/block/`). Se copiaron tal cual a `src/main/resources/assets/linepipes/models/block/`; frente a 0.8.1 solo cambian `from`/`to` y se conservan `"render_type": "minecraft:cutout"`, texturas, caras, UV, rotaciones de flecha y las 20 texturas.
- **Geometría más delgada (~5 px totales con marco):** el núcleo pasa a postes exteriores 5.45..10.55 (5.1 px, relieve 0.55), vidrio `[6, 6, 6]`..`[10, 10, 10]`, rieles en X exteriores 5.55..10.45 e interiores 6.30/9.70, y rieles en Z exteriores 5.63..10.37 (offset 0.08) e interiores 6.24/9.76. Los brazos llevan vidrio `[6, 6, 0]`..`[10, 10, 6]` en el norte, rieles de esquina exteriores 5.55..10.45, brida de ancho 5.35..10.65 (alto 5.35..6.42 / 9.58..10.65) y lados exteriores 5.43..10.57. 0 caras coplanares solapadas.
- **Colisión y selección proporcionadas (`PipeBlock.java`):** `Block.box` con 5.45..10.55 en el núcleo y en el eje transversal de los 6 brazos; cada brazo llega de 0 a 5.45 (norte, oeste, abajo) o de 10.55 a 16 (sur, este, arriba).
- **Puertos proporcionados (`PipePortRenderer.java`):** nuevas cajas `COLLARS` 5.15..10.85 (fondo 0..2.5 / 13.5..16), `BANDS` 4.85..11.15 (1.1..2.9 / 13.1..14.9) y `SOCKETS` 5.10..10.90 (-0.02..0.8 / 16.02..15.2); el collar envuelve la brida 5.35..10.65, la banda al collar y la boca a la brida, sin planos laterales compartidos.
- **Flechas de la banda:** `drawBandBox(..., Direction port)` se usa solo para `BANDS`. En las 4 caras laterales rota cíclicamente los vértices `k` posiciones (`q[k]`, `q[k+1]`, `q[k+2]`, `q[k+3]`, sin espejar la textura ni cambiar el giro) con `k` elegido por `switch` explícito de `Direction`, sin `ordinal()`, para que v1→v0 = `portDirection.getOpposite()` (extracción del cofre a la tubería; inserción al revés). Las 2 tapas conservan el mapeo de `drawBox`: 24/24 caras laterales correctas en extracción e inserción y 12/12 tapas intactas.
- **Validación:** `tools/check_models.py` exige el vidrio del núcleo `[6.0, 6.0, 6.0]`..`[10.0, 10.0, 10.0]`; nuevo `tools/test_v082.py` (23 comprobaciones estáticas) valida las formas `VoxelShape` 5.45..10.55, las cajas de `COLLARS`/`BANDS`/`SOCKETS`, los modelos delgados y el mapeo UV de `BANDS` simulando `quad`/`drawBandBox`.
- **Versión y documentación:** `mod_version=0.8.2` en `gradle.properties`; log de carga, README, CHANGELOG y documentos actualizados.

### Pruebas

- `tools/check_models.py`: **2726 comprobaciones OK**.
- `tools/test_v082.py`: **23/23 comprobaciones OK** (24/24 caras laterales y 12/12 tapas).
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas.
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.8.2.jar` (SHA-256 `8bc4af3ee8dd57788b97a485783c77c69dc6ffdea197742e2481e97a48e7a352`).

## [0.8.1] - 2026-12-28

Ventanas de vidrio transparente estilo cristal vanilla (`minecraft:cutout`) en las tuberías 3D de los 4 tiers, tras la QA visual de 0.8.0. La geometría, la colisión, los blockstates, los iconos de ítem, los collares y los indicadores no cambian.

### Cambiado

- **Paquete de arte `linepipes-v081-cutout-glass.zip`:** SHA-256 `eed5a16e6e7ddfe2bf40a4de4049b01ed0f2c4fc8d9c555d1f0b27d6d1b269f4` verificado. Se instalaron byte a byte los 8 PNG nuevos `*_core.png` y `*_arm.png` de los 4 tiers: ventana transparente con alpha 0/255, borde fino azul claro, destellos diagonales y flecha legible en blanco/gris con contorno oscuro. `*_cap.png`, `*_frame.png` y `*_socket.png` siguen idénticas a 0.8.0 (100 % opacas).
- **Modelos 3D:** los 52 JSON de `reference/models/block/` se copiaron tal cual a `src/main/resources/assets/linepipes/models/block/`; solo añaden `"render_type": "minecraft:cutout"` justo después de `"parent"`, sin cambios de geometría, UV, rotación ni texturas.
- **Render:** los 4 bloques conservan `.noOcclusion()` en `LinePipes.java`; no se registran capas por código (sin `ItemBlockRenderTypes.setRenderLayer` ni `translucent`). El tipo de render sale de los 52 modelos y los blockstates multipart conservan sus 13 entradas.
- **Validación (`tools/check_models.py`):** exige `"render_type": "minecraft:cutout"` en los 52 modelos de tubería; en `*_core.png` y `*_arm.png` de los 4 tiers acepta solo alpha 0 o 255 y exige píxeles transparentes y opacos; en `*_frame.png`, `*_cap.png` y `*_socket.png` exige alpha 255 en todos los píxeles.
- **Versión y documentación:** `mod_version=0.8.1` en `gradle.properties`; README y documentos actualizados.

### Pruebas

- `tools/check_models.py`: **2726 comprobaciones OK**.
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas.
- `gradle test --no-daemon --console=plain`: BUILD SUCCESSFUL (`:test NO-SOURCE`); `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.8.1.jar` (SHA-256 `f92ee4451606e049175f52469e715f5d1e7f4d987f6094a6aded43e5ea1656a9`).

## [0.8.0] - 2026-12-28

Rediseño 3D de las tuberías de los 4 tiers con estilo Thermal/Pipez: marco metálico del tier con ventana de vidrio al centro, brazos de vidrio con flecha y brida metálica en el extremo. La colisión, la selección y los blockstates no cambian.

### Cambiado

- **Paquete de arte `linepipes-v080-block-textures.zip`:** se instalaron byte a byte sus 20 PNG 16×16 RGBA opacos en `src/main/resources/assets/linepipes/textures/block/` (5 por tier): `*_core`, `*_arm`, `*_cap` y `*_socket` reemplazan a los de 0.7.2, y `*_frame` es nuevo (metal cepillado del tier para postes, rieles y bridas). Sin recolorear ni modificar.
- **Modelos 3D:** los 52 JSON de `reference/models/block/` se copiaron tal cual a `src/main/resources/assets/linepipes/models/block/`. El núcleo `*_core.json` tiene 13 elementos: vidrio central `#glass` = `*_core` y 4 postes de esquina, 4 rieles en X y 4 rieles en Z con `#frame` = `*_frame`; `particle` = `*_frame`. Cada brazo (`*_arm_<cara>.json` y `*_arm_<cara>_in.json`) tiene 9 elementos: vidrio con 4 caras `#side` = `*_arm` (mismas rotaciones UV de flecha que 0.7.2) y tapa `#cap` = `*_cap` en el extremo exterior, 4 rieles de esquina y brida en anillo con `#frame`.
- **Sin cambios en código de juego:** `PipePortRenderer`, `LinePipeBlock` (VoxelShape 5..11 y brazos 6×6), blockstates, render sólido, iconos de ítem de 0.7.2, collares de puerto e indicadores de modo se conservan. La brida queda dentro del collar, la banda y la boca del puerto sin compartir planos con ellos.
- **Validación (`tools/check_models.py`):** exige y decodifica por completo los nuevos `*_frame.png` de los 4 tiers; valida el núcleo de 13 elementos y el brazo de 9 con exactamente 4 caras `#side`, tapa `#cap` en el borde exterior y el resto `#frame`; comprueba que no haya caras coplanares solapadas dentro de un modelo ni entre núcleo y brazos (0 casos).
- **Versión y documentación:** `mod_version=0.8.0` en `gradle.properties`; log de carga, README y documentos actualizados.

### Pruebas

- `tools/check_models.py`: **2638 comprobaciones OK**, con los 4 tiers, los 38 PNG del mod decodificados completos y 0 caras coplanares solapadas.
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas.
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.8.0.jar` (SHA-256 `a7407f1723ecc07469d301e271dcffacf4bfeb7d20071b56a7b01fa982c9ff87`).

## [0.7.2] - 2026-12-28

Actualización visual de los iconos de inventario y mano: las 4 tuberías y los 4 puertos usan ya las texturas 16×16 aprobadas por Angel, sin recolorear ni modificar los PNG originales.

### Cambiado

- **Iconos de ítem:** se instalaron los 8 PNG 16×16 RGBA del paquete aprobado `linepipes-v072-icons-16x16.zip` en `src/main/resources/assets/linepipes/textures/item/`: `line_pipe.png`, `iron_line_pipe.png`, `gold_line_pipe.png`, `diamond_line_pipe.png`, `port.png`, `iron_port.png`, `gold_port.png` y `diamond_port.png`.
- **Modelos de ítem de tubería:** `line_pipe.json`, `iron_line_pipe.json`, `gold_line_pipe.json` y `diamond_line_pipe.json` usan `minecraft:item/generated` con `layer0: linepipes:item/<item>` en lugar de heredar el cubo `linepipes:block/*_core`. Los blockstates y modelos 3D del bloque colocado no cambian.
- **Validación de modelos e iconos:** `tools/check_models.py` comprueba que los 4 modelos de ítem de tubería usan `minecraft:item/generated` y el `layer0` correcto, valida los 4 iconos `textures/item/*_line_pipe.png` y mantiene la decodificación PNG completa (firma, CRC, zlib, filtros y píxeles RGBA) de todos los PNG del mod.
- **Versión y documentación:** `mod_version=0.7.2` en `gradle.properties`; log de carga, README y documentos actualizados.

### Pruebas

- `tools/check_models.py`: **1686 comprobaciones OK**, con los 4 modelos de ítem de tubería en `minecraft:item/generated`, sus 4 iconos `textures/item/*_line_pipe.png` y los 34 PNG del mod decodificados completos.
- Suites de servidor: **136/136 pruebas OK**, con el bot mineflayer disponible y 0 omitidas (`test_linepipes` 8, `test_arrows` 6, `test_port_marks` 10, `test_wrench` 5, `test_port_filters` 10, `test_port_item` 7, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13, `test_v050` 14, `test_v051` 9, `test_v060` 13 y `test_v070` 16).
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.7.2.jar` (SHA-256 `5ef3f5cc4f76d08f6d80e28f64a172e83182fceb2dfca3099180903b819682f6`).

## [0.7.1] - 2026-12-27

Hotfix visual tras la QA en vivo en `runClient`: corrige los 3 iconos de puerto que salían como textura faltante, blinda la validación de texturas y da más aire vertical al encabezado de la GUI.

### Corregido

- **Iconos de puerto corruptos:** `iron_port.png`, `gold_port.png` y `diamond_port.png` se regeneraron como PNG 16×16 RGBA válidos. La causa era `CLEAR = (0, 0, 0, 0, 0)` en `tools/gen_tiers.py`: cada píxel transparente ocupaba 5 bytes en vez de 4 y desalineaba las filas (`Corrupt PNG` / `bad adaptive filter`). Ahora `CLEAR = (0, 0, 0, 0)` y los tres iconos conservan el diseño pixel-art de `port.png` con la paleta de hierro, oro y diamante.
- **Validación real de PNG en `tools/check_models.py`:** todos los `.png` bajo `textures/` se decodifican por completo (firma, CRC de chunks, IHDR 16×16 RGBA de 8 bits, descompresión zlib de IDAT, filtros de fila 0..4 y reconstrucción de píxeles), no solo la cabecera.
- **Aire vertical en `PortScreen`:** el bloque de subtítulos (`Nivel`, `Cara`, `Modo`) baja 3 px respecto al título y el resto del layout se desplaza otros 3 px con el panel ampliado a 319 px; `Prioridad`, `Orden` y la cuadrícula de 15 slots de Diamante siguen sin solaparse.

### Pruebas

- `tools/check_models.py`: **1670 comprobaciones OK** (incluye los 30 PNG de `textures/` decodificados completos).
- `tools/test_v070.py` y demás suites de servidor: **136/136 pruebas OK**.
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.7.1.jar`.

## [0.7.0] - 2026-12-27

Cuatro tiers de tuberías y puertos (cobre, hierro, oro y diamante) con velocidad y capacidad de filtro crecientes, conexión solo entre tuberías del mismo tier y presupuesto compartido por red.

### Añadido

- **Escala de tiers (`PipeTier`):** enum compartido por tuberías y puertos con 4 niveles. Cobre conserva los IDs originales (`linepipes:line_pipe`, `linepipes:port`) para compatibilidad; se añaden `linepipes:iron_line_pipe`, `linepipes:gold_line_pipe`, `linepipes:diamond_line_pipe`, `linepipes:iron_port`, `linepipes:gold_port` y `linepipes:diamond_port`.

| Tier | Tubería | Puerto | Ítems/ciclo (10 ticks) | Ítems/s | Slots de filtro (cuadrícula) |
|---|---|---|---|---:|---:|
| Cobre | `linepipes:line_pipe` | `linepipes:port` | 1 | 2 | 3 (1×3) |
| Hierro | `linepipes:iron_line_pipe` | `linepipes:iron_port` | 4 | 8 | 6 (2×3) |
| Oro | `linepipes:gold_line_pipe` | `linepipes:gold_port` | 16 | 32 | 9 (3×3) |
| Diamante | `linepipes:diamond_line_pipe` | `linepipes:diamond_port` | 32 | 64 | 15 (3×5) |

- **Conexión por tier:** dos bloques `PipeBlock` adyacentes solo se conectan si tienen exactamente el mismo `PipeTier`; las líneas paralelas de distinto tier no se mezclan y cada red conectada tiene un único `networkTier`. Cualquier puerto (cobre, hierro, oro o diamante) puede instalarse en cualquier tubería.
- **Presupuesto de red y límite por puerto:** cada ciclo de 10 ticks (0.5 s) la red reparte en round-robin su presupuesto total (`1/4/16/32` ítems) entre los puertos de extracción activos. Cada transferencia y cada puerto fuente/destino quedan limitados por el tier más bajo entre `networkTier`, `source.portTier` y `sink.portTier`; un fuente de tier menor puede consumir hasta su propio límite y el resto del presupuesto de la red queda disponible para los demás en ese mismo ciclo. Un fuente con capacidad >1 puede mover su lote completo aunque use varios stacks del cofre o lo reparta entre varios destinos.
- **Filtros por tier (`PortFilter`):** capacidad máxima `MAX_SIZE = 15`; `allows()`, los comandos de filtro y la GUI usan solo los primeros `portTier.filterSlots()` slots activos (3, 6, 9 o 15). Los slots ocultos se ignoran.
- **Persistencia y migración NBT:** `PipeBlockEntity` guarda `PortTiers` (un byte por las 6 caras) además de `Ports` y lo sincroniza al cliente. Si un mundo 0.6.0 trae `Ports[i] == 1` sin `PortTiers`, esa cara se carga como `COPPER`. Retirar un puerto (agachado con la mano vacía o con `pipe_wrench` agachado) o romper la tubería en supervivencia suelta exactamente el ítem del `PortTier` instalado, sin duplicar ni perder; en creativo no cae nada.
- **Reemplazo rechazado:** instalar un puerto en una cara que ya tiene puerto se rechaza con un mensaje claro (`linepipes.message.port_already_installed`), sin consumir el ítem nuevo y conservando el tier y los filtros existentes.
- **Visuales 3D y modelos:** 4 juegos de texturas y modelos de tubería (cobre original, hierro plateado, oro dorado, diamante cian/turquesa) con las mismas flechas `in`/`out`; `PipePortRenderer` mantiene las tablas `EnumMap` por `Direction` y dibuja el collar con la textura del `PortTier` instalado y la boca sin puerto con el material de la tubería, conservando la banda de modo (ámbar extracción, azul inserción, gris con aspa pausado). Modelos e íconos propios para los 4 puertos.
- **GUI única por tier (`PortMenu` + `PortScreen`):** conserva la vista única de Extracción/Inserción y prioridad/orden solo en Inserción. Muestra la cuadrícula exacta del tier centrada (cobre 1×3, hierro 2×3, oro 3×3, diamante 3×5), el tier y la velocidad efectiva (`min(tier_tuberia, tier_puerto)`) en el subtítulo con corte `...`, y `quickMoveStack` solo usa los slots visibles del modo actual.
- **Recetas, loot tables, pestaña creativa e idiomas:** recetas balanceadas para las 3 tuberías nuevas (mejora desde la tubería anterior + 4 lingotes/diamantes) y los 3 puertos nuevos (4 materiales + vidrio); loot tables para las 3 tuberías nuevas; todos los bloques e ítems en la pestaña LinePipes y en las pestañas vanilla equivalentes; traducciones completas en `en_us`, `es_es` y `es_mx`.
- **Comandos:** `/linepipes info` reporta tier de red, ítems/ciclo e ítems/s y el tier + slots de cada puerto; `/linepipes port <pos> <cara> install [tier]` acepta `copper/iron/gold/diamond` (cobre por defecto) y `/linepipes recipes` lista las 10 recetas.

### Pruebas

- `tools/check_models.py`: **1639 comprobaciones OK** sobre los 4 tiers (modelos, flechas, blockstates, texturas, recetas, loot tables, idiomas y las 6 direcciones del renderizador).
- `tools/test_v070.py` (**16 pruebas**): contrato estático y textos/layout, no conexión entre tiers y líneas paralelas, velocidad exacta por ciclo (1/4/16/32), cadencia natural de 10 ticks, lote multi-stack y repartido entre 4 destinos, combinaciones mixtas puerto/tubería, presupuesto compartido y round-robin, slots de filtro y slots ocultos, info y recetas, rechazo de reemplazo, drops exactos por tier, rotura supervivencia/creativo con bot, retiro con llave agachado y mano vacía, GUI por tier con velocidad efectiva y migración NBT 0.6.0 con persistencia real.
- Suites anteriores actualizadas a los slots de cobre (3), la GUI dinámica y drops tolerantes a recogida del bot.
- Suite completa de servidor: **136 pruebas OK** (`test_linepipes` 8, `test_arrows` 6, `test_port_marks` 10, `test_wrench` 5, `test_port_filters` 10, `test_port_item` 7, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13, `test_v050` 14, `test_v051` 9, `test_v060` 13 y `test_v070` 16), con el bot mineflayer disponible y 0 omitidas.
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.7.0.jar` (SHA-256 `c2dd1ac21577ab6dce3bb3787c035650c06f5a6f9dcb9e99d57943c73a6233ae`).

## [0.6.0] - 2026-12-27

Corrección crítica del render de caras del puerto, modo por flecha controlado con la llave y pantalla del puerto de una sola vista adaptada al modo activo.

### Corregido

- **Render de puertos en la cara equivocada (`PipePortRenderer`):** las tablas `COLLARS`, `BANDS` y `SOCKETS` estaban en orden `SOUTH, NORTH, EAST, WEST, UP, DOWN`, pero se indexaban con `direction.ordinal()` (`DOWN=0, UP=1, NORTH=2, SOUTH=3, WEST=4, EAST=5`), así que cada puerto se dibujaba en otra cara (un puerto `NORTH` pintaba la banda en `EAST`). Ahora son `EnumMap<Direction, float[][]>` con claves explícitas por `Direction`: `DOWN` en `y=0`, `UP` en `y=16`, `NORTH` en `z=0`, `SOUTH` en `z=16`, `WEST` en `x=0` y `EAST` en `x=16`. `tools/check_models.py` valida las 6 direcciones × 3 tablas contra su cara geométrica y prohíbe `ordinal()` en el renderizador.

### Cambiado

- **Modo por flecha en caras con puerto:** `in` = **Extracción** (saca del inventario al tubo; banda ámbar activa) y `out` = **Inserción** (mete del tubo al inventario; banda azul activa). Pausado (`off`) se ve gris con aspa en ambos casos. `PipeBlockEntity.effectiveMode` deriva el modo de la flecha y `LineNetwork` despacha con él.
- **Llave `linepipes:pipe_wrench`:** al girar la flecha en una cara con puerto activo actualiza al instante `Visuals` y llama a `sendBlockUpdated` (ámbar ↔ azul) mediante `PipeBlock.setArrow` → `PipeBlockEntity.onArrowChanged`, además de invalidar la caché de red. Si el puerto está pausado, la flecha gira pero el visual sigue gris con aspa; al reactivarlo manda la flecha nueva.
- **Comandos coherentes:** `/linepipes arrow` también refresca `Visuals`; `/linepipes mode pull` activa con flecha `in`, `push` activa con flecha `out`, `auto` mantiene activa siguiendo la flecha actual y `off` pausa sin tocar la flecha. Los comandos `port ... extract|insert` siguen disponibles para ambos filtros y `PortMarks` conserva la marca sobre el modo lógico, con la flecha decidiendo el sentido físico.
- **GUI de una sola vista (`PortMenu` / `PortScreen`):** en Extracción se muestra el indicador «Modo: Extracción», botón `Extraer: Sí/No`, `Lista blanca/negra`, `Metadatos` y 9 casillas del filtro de extracción. En Inserción se muestra «Modo: Inserción», `Insertar: Sí/No`, lista, metadatos, controles `-`/`+` de **Prioridad** y **Orden** y 9 casillas del filtro de inserción. Nunca se mezclan columnas; los controles de la otra vista no se dibujan y el servidor rechaza sus identificadores.
- **Shift-clic (`quickMoveStack`):** desde el inventario del jugador mueve 1 objeto real a la primera casilla libre de las 9 visibles del modo activo, sin duplicar ni perder; si están llenas no usa el filtro oculto del otro modo. Desde una casilla de filtro devuelve el objeto al inventario.
- **Filtros conservados y drops:** `PortFilters.Extract` e `Insert` siguen separados en NBT; alternar la flecha conserva objetos, lista blanca/negra y metadatos de ambos. Al quitar el puerto o romper el tubo caen los objetos de ambos filtros (y el puerto) sin pérdida ni duplicación.
- **Layout y elipsis:** la vista única aprovecha el ancho completo del panel (200 px): botones de 176 px, rejilla 3x3 centrada, prioridad/orden solo en Inserción y márgenes de 8 px o más en `en_us`, `es_es` y `es_mx`. El encabezado cara + inventario se trunca con `...` mediante `PortScreen.ellipsize` cuando supera el ancho útil (184 px).
- **Traducciones:** nuevas claves `linepipes.port.mode.extract`, `linepipes.port.mode.insert`, `linepipes.port.filter.extract`, `linepipes.port.filter.insert` y `linepipes.message.arrow_mode`, con tooltips actualizados y exactamente las mismas claves en `en_us.json`, `es_es.json` y `es_mx.json`.
- **Versión y documentación:** `mod_version=0.6.0` en `gradle.properties`; `mods.toml`, `README.md`, `docs/COMPILAR.md`, `docs/CONTEXTO.md`, `docs/LINE PIPES - DISENO.md` y `docs/LINE PIPES - PRUEBA.md` actualizados.

### Pruebas

- `tools/test_v060.py` (**13 pruebas**): renderizador por `Direction` + `check_models.py`; layout de vista única y elipsis en los 3 idiomas; traducciones; versión/documentación; modo por flecha y `Visuals`; conservación de filtros y despacho por modo; llave real con bot mineflayer cambiando `Visuals` al instante; GUI de Extracción; GUI de Inserción; filtro visible lleno; despacho con giro de flechas por llave; puerto pausado entre giros; drops de ambos filtros tras alternar modo.
- `tools/test_v040.py` (**7 pruebas**) y `tools/test_v050.py` (**14 pruebas**) actualizados al modelo de flecha y GUI única; `tools/test_v051.py` (**9 pruebas**) con comprobación de versión vigente.
- `python tools/check_models.py`: **504 comprobaciones OK** (incluye renderizador por `Direction` y claves nuevas de idioma).
- Suite completa de servidor: **120 pruebas OK** (`test_linepipes` 8, `test_arrows` 6, `test_port_marks` 10, `test_wrench` 5, `test_port_filters` 10, `test_port_item` 7, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13, `test_v050` 14, `test_v051` 9 y `test_v060` 13), con el bot mineflayer disponible.
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.6.0.jar` (SHA-256 `936f6536ae515f1a86389e22eefa880e830804b4a114a8a1f6cb8d270b93c463`).

## [0.5.1] - 2026-12-27

Cierre del backlog: traducción al español de México, limpieza de marcas huérfanas, manifiesto actualizado y documentación sin contraseñas en texto plano.

### Añadido

- **Idioma `es_mx.json`:** `src/main/resources/assets/linepipes/lang/es_mx.json` traduce al español de México todas las claves de `en_us.json` (interfaz del puerto, mensajes, herramientas y modos), sin dejar textos en inglés en clientes `es_mx`. `tools/check_models.py` valida que exista y que tenga exactamente el mismo conjunto de claves que `en_us.json` y `es_es.json`, además de comprobar que ningún valor quede vacío.
- **Validación de `mods.toml` en `tools/check_models.py`:** comprueba que la descripción mencione flechas, puerto, GUI, filtros, prioridad, orden y despacho inteligente, que `issueTrackerURL` y `displayURL` apunten al repositorio de GitHub y que no quede ningún `example.local`.

### Cambiado

- **`mods.toml`:** descripción actualizada al diseño actual (tuberías con flechas, puerto de conexión instalable con visual propio y GUI de filtros, prioridad y orden, despachador inteligente) y enlaces del proyecto a `https://github.com/angelaramiz/linepipe` y `https://github.com/angelaramiz/linepipe/issues`.
- **Versión:** `mod_version=0.5.1` en `gradle.properties`; README, `docs/COMPILAR.md` y `docs/CONTEXTO.md` actualizados con la versión y las pruebas nuevas.
- **Documentación sin contraseñas:** `docs/COMPILAR.md` sustituye la contraseña RCON de prueba en texto plano por el placeholder `<RCON_PASSWORD>` (con nota para usar una variable de entorno o el archivo local del servidor); se revisó el resto de `docs/` y no había otra contraseña repetida.

### Corregido

- **Marcas huérfanas (`PortMarks`):** la marca de puerto queda ligada al inventario marcado. Se limpia al romper el bloque (evento de rotura de jugador), al detectar un reemplazo de bloque o que la posición ya no contiene un inventario válido (vecino de tubería, validación al consultar la marca y poda periódica cada 10 ticks), y se olvidan las anclas transitorias al descargar un chunk. Un cofre, barril u otro inventario nuevo colocado después en la misma coordenada empieza sin marca heredada, por lo que vuelve a mandar el modo de la cara y el despacho funciona normal.

### Pruebas

- `tools/test_v051.py` (**9 pruebas**): `es_mx.json` con claves idénticas a `en_us`/`es_es` y sin textos en inglés; `mods.toml` con descripción y enlaces actuales; `<RCON_PASSWORD>` en `docs/COMPILAR.md` y ausencia de contraseñas en texto plano en `docs/`; `mod_version=0.5.1` y `CHANGELOG [0.5.1]`; `check_models.py` en verde; y en servidor Forge con RCON: marca válida que bloquea/despacha, rotura con `/setblock` y cofre nuevo en la misma posición, reemplazo directo de inventario, marca sin tubería vecina y rotura real con bot mineflayer en creativo.
- `python tools/check_models.py`: **456 comprobaciones OK** (incluye `es_mx.json` y `mods.toml`).
- Suite completa de servidor: **107 pruebas OK** (`test_linepipes` 8, `test_arrows` 6, `test_port_marks` 10, `test_wrench` 5, `test_port_filters` 10, `test_port_item` 7, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13, `test_v050` 14 y `test_v051` 9), con el bot mineflayer disponible.
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.5.1.jar` (SHA-256 `21a949aaeb4fb9604e0efb0f41ad1c92fc1f75bae657035823c5e9e157eb7a80`).

## [0.5.0] - 2026-12-27

Mejoras de la pantalla del puerto: contexto de cara e inventario, shift-clic a filtros, prioridad y orden en pantalla y devolución del puerto al inventario.

### Añadido

- **Encabezado con contexto en la pantalla del puerto:** `PortScreen` muestra bajo el título la cara del tubo (Norte/Sur/Este/Oeste/Arriba/Abajo, con las claves `linepipes.face.*`) y el nombre traducido del bloque inventario conectado (Cofre, Horno, Barril, Tolva, etc., vía `linepipes.port.header`), para distinguir varios puertos del mismo tubo. `PortMenu` calcula el nombre en el servidor con `connectedInventoryName` y lo envía en los datos extra de apertura del menú; si no hay bloque, usa `linepipes.port.no_inventory`.
- **Shift-clic del inventario del jugador hacia los filtros (`PortMenu.quickMoveStack`):** al hacer shift-clic en una casilla del inventario se mueve **1 objeto real** como entrada de filtro, sin duplicar ni perder nada. Si el puerto solo tiene activa la inserción (`push`), prioriza el filtro de inserción; en el resto de casos prioriza el de extracción; si el lado preferido está lleno, usa el primer hueco vacío del otro. No repite un objeto que ya esté en el filtro elegido. Shift-clic desde una casilla de filtro sigue devolviendo el objeto al inventario del jugador.
- **Prioridad y orden desde la GUI:** dos filas nuevas con etiqueta, valor y botones `-` / `+` en `PortScreen` ajustan la prioridad y el orden de línea de esa cara entre 0 y 99. Los cambios se envían con botones del menú (`clickMenuButton`), se guardan en `PipeBlockEntity` (`setPriority` / `setOrder`, que invalidan la caché de red vía `setChanged`), se sincronizan al cliente por `ContainerData` (datos 6 y 7) y son los mismos valores que usan `/linepipes priority` y `/linepipes order`.
- **Quitar puerto agachado devuelve el ítem al inventario:** `PipeBlockEntity.uninstallPort(level, direction, player)` intenta meter `linepipes:port` en el inventario del jugador con `Inventory.add` y solo lo tira al suelo si no cabe. El clic agachado con la mano vacía en `PipeBlock.use` pasa el jugador; `/linepipes port ... remove` y las roturas sin jugador mantienen la caída al suelo.
- **Traducciones:** nuevas claves en `en_us.json` y `es_es.json` (`linepipes.port.header`, `linepipes.port.no_inventory`, `linepipes.port.priority`, `linepipes.port.order`, `linepipes.port.minus`, `linepipes.port.plus`), sin texto hardcodeado en pantalla.

### Cambiado

- **Versión:** `mod_version=0.5.0` en `gradle.properties`.
- **Documentación:** `README.md`, `docs/COMPILAR.md`, `docs/CONTEXTO.md`, `docs/LINE PIPES - DISENO.md` y `docs/REFERENCIAS.md` actualizados para reflejar la GUI de prioridad/orden, el encabezado, el shift-clic y el nuevo comportamiento al quitar puertos.

### Pruebas

- `tools/test_v050.py` (**14 pruebas**, servidor Forge con RCON y bot mineflayer `tools/bot/port_gui.mjs`): prioridad y orden por comando (info, NBT, persistencia tras guardar y recargar un chunk lejano, efecto en el despacho e invalidación inmediata de la caché), encabezado con cara e inventario conectado (barril y horno en dos caras del mismo tubo), botones `-`/`+` con sincronización por `ContainerData`, persistencia en el bloque, límites 0..99 y efecto en el despacho, shift-clic del inventario al filtro de extracción y al de inserción priorizado, sin duplicar y de vuelta al inventario, uso del otro filtro cuando el preferido está lleno 9/9, y quitar puerto agachado devolviéndolo al inventario (incluido el último hueco con 35/36 casillas ocupadas; el comando sin jugador sigue tirándolo al suelo).
- `python tools/check_models.py`: **282 comprobaciones OK** (incluye las 6 claves nuevas de idioma).
- Suite completa de servidor: **98 pruebas OK** (`test_linepipes` 8, `test_arrows` 6, `test_port_marks` 10, `test_wrench` 5, `test_port_filters` 10, `test_port_item` 7, `test_v031` 8, `test_v040` 7, `test_v041` 10, `test_v042` 13 y `test_v050` 14), con el bot mineflayer disponible.
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.5.0.jar` (SHA-256 `713eb627737dbbc51018253b211c27443395b73c9eb8da1f7e5bc16857eafd7e`).

## [0.4.2] - 2026-12-27

Pruebas de integración con hornos, tolvas, cofres dobles, creativo y drops; dos correcciones reales en `LineNetwork`.

### Corregido

- **Cofres dobles como un solo inventario (`LineNetwork`):** las dos mitades de un cofre doble son bloques distintos pero exponen el mismo inventario combinado de 54 casillas. `collectPorts` las reduce a una única clave canónica (`inventoryKey`) y `destinations` compara esa clave, así que dos puertos en mitades del mismo cofre doble cuentan como un solo puerto y nunca transfieren objetos de una mitad a la otra (sin auto-transferencia). La extracción, la inserción y `freeSpaceFor` siguen viendo las 54 casillas del cofre doble.
- **Puertos en varias caras del mismo horno:** `collectPorts` ya no descarta puertos solo por compartir la posición del inventario. Ahora deduplica por identidad del handler (cofres, barriles y tolvas comparten el mismo handler entre caras) y por clave canónica solo en cofres dobles. Un horno conserva a la vez su puerto superior (`UP`, entrada de fundibles), su puerto lateral (combustible) y su puerto inferior (`DOWN`, salida del resultado), cada uno con el handler de su cara (`getCapability` con la cara opuesta a la del tubo). Aun así, un puerto no puede devolver objetos al mismo inventario del que salen.

### Pruebas

- `tools/test_v042.py` (13 pruebas, servidor Forge con RCON): cofres dobles (extracción desde una mitad con objetos en la otra, inserción y capacidad/espacio libre de las 54 casillas, y dos puertos en mitades del mismo cofre sin auto-transferencia); hornos (fundible por `UP`, combustible por la cara lateral, resultado por `DOWN`, y un ítem no combustible rechazado por el lado que no se pierde ni bloquea el combustible); tolvas (inserción con backpressure cuando está llena y extracción hacia la tubería); y cobertura de creativo y drops (rotura sin jugador, rotura real con bot mineflayer en supervivencia y creativo con dos puertos y sus filtros, `port ... remove` y `port ... clear` sin duplicar ni perder objetos).
- `python tools/check_models.py`: 276 comprobaciones OK.
- Suite completa de servidor: **84 pruebas OK** (`test_linepipes` 8, `test_arrows` 6, `test_port_marks` 10, `test_wrench` 5, `test_port_filters` 10, `test_port_item` 7, `test_v031` 8, `test_v040` 7, `test_v041` 10 y `test_v042` 13), con el bot mineflayer disponible.
- `gradle build --no-daemon --console=plain`: BUILD SUCCESSFUL; jar `linepipes-0.4.2.jar`.

## [0.4.1] - 2026-12-27

Resiliencia con chunks descargados, caché de red por ciclo y distancia real desde la fuente.

### Añadido

- **Caché de red por dimensión (`LineNetwork`):** cada componente conectada se recorre una vez con BFS y se guarda en caché para todos sus tubos durante un ciclo de despacho (`TRANSFER_INTERVAL`, 10 ticks). Los demás tubos de la misma componente resuelven su controlador con una consulta al mapa, sin repetir el BFS. La caché se invalida al instante al colocar o romper tubos, girar flechas, instalar, quitar o modificar puertos, modos, filtros, reglas, prioridades u órdenes, al cambiar un bloque o inventario vecino, y al cargar o descargar chunks o niveles; además caduca sola al terminar el ciclo.
- **Límite de seguridad de red:** una componente conectada de más de `MAX_NETWORK_PIPES = 4096` tubos cargados no se despacha y `/linepipes info` lo avisa. Evita recorridos descontrolados en redes enormes.

### Corregido

- **Chunks descargados sin detener la red:** el BFS y todas las consultas a bloques, BlockEntities e inventarios vecinos comprueban `level.isLoaded(pos)` antes de leer nada, sin forzar nunca la carga de chunks. El controlador efectivo pasa a ser el tubo de menor coordenada de la componente conectada que está cargada en ese momento; si el controlador original queda en un chunk descargado, la parte cargada sigue despachando con su propio controlador. El ciclo natural lo ejecuta el tubo de menor coordenada de la componente que esté en un chunk con tick de bloques, para que una franja cargada pero sin tick no detenga la red. Al cargar un chunk se refrescan las conexiones de las tuberías vecinas en el tick siguiente (sin tocar el chunk durante su carga) para reconectar ambos lados, y al descargarlo se invalida la caché.
- **Distancia desde la fuente:** el desempate por distancia ya no mide desde el tubo controlador. Para cada fuente se calcula la distancia en tubos desde su tubo hasta cada destino alcanzable siguiendo las flechas válidas, y se puntúa con esa distancia. La distancia a los puertos en `/linepipes info` sigue siendo la del controlador, solo como dato de inspección.
- **Cursor de turno entre fuentes:** `PipeBlockEntity.setCursor` ya no recorta a 1000; el ciclo guarda directamente el índice siguiente dentro de la lista actual de fuentes (`(cursor + 1) % fuentes`). La rotación entre fuentes es continua y no salta cuando el número de fuentes no divide a 1000.

### Pruebas

- `tools/test_v041.py` (servidor con RCON): desempate real por distancia desde la fuente con el controlador lejos de ella; invalidación inmediata de la caché al romper/colocar tubos, girar flechas, quitar/instalar puertos y romper/colocar el inventario vecino; red con bucle, ramas y filtros por destino; y red que sigue funcionando cuando el tubo controlador queda en un chunk descargado y se reconecta al recargarlo.
- `python tools/check_models.py`, la suite completa de servidor y `gradle build --no-daemon --console=plain`.

## [0.4.0] - 2026-12-27

El puerto instalado se dibuja sobre el tubo y el estado visual se sincroniza con el cliente.

### Añadido

- **Render del puerto instalado sobre la tubería:** cada cara con puerto instalado muestra un collar de cobre con brida y tornillos pegado al inventario, más una banda indicadora del modo efectivo: ámbar para extracción (`extract`), azul para inserción (`insert`), verde para ambos (`both`) y gris con aspa para apagado (`off`). Lo dibuja `PipePortRenderer` (renderizador de la entidad del bloque), registrado en `ClientSetup`; las texturas se generan en `tools/gen_port_visual_textures.py`.
- **Cara junto a inventario sin puerto:** se dibuja como un brazo de cobre con boca oscura (`pipe_socket`), sin collar ni banda, para distinguirla a simple vista de una cara con puerto instalado.
- **Estado visual sincronizado sin inflar el blockstate:** `PipeBlockEntity` guarda `Visuals` (none/extract/insert/both/off por cara) calculado con el puerto instalado y el modo efectivo, incluido el marcador de puerto. El blockstate conserva solo sus propiedades originales (conexiones y flechas).
- **Sincronización cliente-servidor:** `PipeBlockEntity.getUpdateTag()` y `getUpdatePacket()` usan `ClientboundBlockEntityDataPacket.create(this)`; cada instalación, retiro o cambio de modo (interfaz, clic con item, agachado con mano vacía, marcador de puerto o comandos) recalcula `Visuals` y llama a `level.sendBlockUpdated(...)`. Al recargar el chunk o reconectar, el cliente recibe el estado del servidor.

### Pruebas

- `tools/check_models.py` valida los modelos existentes, las flechas, las recetas, los idiomas y las 6 texturas nuevas del puerto (PNG 16x16).
- `tools/test_v040.py` (servidor con RCON): comprueba por NBT `Visuals`/`Ports` que instalar, quitar, cambiar modo (`pull`/`push`/`auto`/`off`), marcar Entrada/Salida/limpiar y reinstalar actualizan el estado visual, que la flecha no se pierde y que persiste tras guardar/recargar.
- `python tools/check_models.py`, `gradle build --no-daemon --console=plain` y la suite de servidor.

## [0.3.1] - 2026-12-27

Paquete de correcciones de duplicación y pérdida de objetos, y de resiliencia del despacho.

### Corregido

- **Romper una tubería en creativo ya no duplica puertos ni filtros.** `PipeBlock.playerWillDestroy` marca la tubería cuando la rompe un jugador en creativo y `onRemove` no tira nada en ese caso. En supervivencia siguen cayendo los puertos instalados y los objetos de sus filtros, y las roturas que no hace un jugador (comandos, explosiones) también los siguen tirando.
- **`/linepipes port ... extract|insert clear` ya no destruye los objetos del filtro.** Antes de vaciar la lista, sus objetos caen al suelo en la posición de la tubería. El puerto y el filtro del otro lado quedan intactos.
- **`/linepipes port ... remove` devuelve el ítem `linepipes:port` y los objetos de sus filtros**, igual que quitarlo agachado con la mano vacía. Ambos caminos comparten `PipeBlockEntity.uninstallPort`.
- **El despacho prueba los siguientes destinos válidos si el mejor rechaza el objeto.** `LineNetwork.transferFrom` recorre los destinos candidatos ordenados por puntaje hasta que uno acepta la inserción simulada; un destino bloqueado ya no detiene la línea entera. La puntuación no cambia (prioridad, objeto ya presente, espacio libre, orden y distancia).
- **`freeSpaceFor` cuenta solo espacio realmente usable para ese objeto.** Cada casilla debe pasar `isItemValid` y una inserción simulada; las casillas de salida o restringidas (por ejemplo un puesto de pociones para lingotes de hierro) ya no cuentan como libres.

### Pruebas

- `tools/test_v031.py` (servidor con RCON): rotura sin jugador con drops, rotura real por jugador en supervivencia (drops) y en creativo (sin drops) mediante un bot de pruebas, `port ... remove` y `port ... clear` con objetos devueltos al suelo, y estación de mayor prioridad que no acepta el objeto sin bloquear la línea.
- `python tools/check_models.py` sigue en 264 comprobaciones OK.

## [0.3.0] - 2026-12-27

El puerto de conexión pasa a ser un objeto propio que se instala en la tubería.

### Añadido

- **Item `linepipes:port` (Puerto de conexión).** Se fabrica con 4 lingotes de cobre alrededor de 1 vidrio (salen 4 puertos). Está en la pestaña LinePipes y en Herramientas y utilidades, con icono de brida de cobre.
- **Instalar un puerto:** clic derecho con el Puerto de conexión sobre una tubería que toque un inventario. Se instala en la cara que toca el inventario (si está oculta, en la cara más cercana al punto pulsado), gasta 1 unidad en supervivencia y abre su interfaz.
- **Quitar un puerto:** agachado y clic derecho con la mano vacía sobre una tubería con puerto instalado. Devuelve el item del puerto y los objetos de sus filtros caen al suelo.
- **Al romper la tubería** caen al suelo sus puertos instalados además de los objetos de los filtros.
- **Comandos:** `/linepipes port <pos> <cara> install` y `/linepipes port <pos> <cara> remove`.

### Cambiado

- **El flujo pasa solo por puertos instalados:** una cara de tubo junto a un cofre sin puerto no es fuente ni destino. El inventario no intercambia nada por ahí hasta instalar un Puerto de conexión.
- **Abrir la interfaz:** con la mano vacía, clic derecho en una tubería solo abre la pantalla si hay un puerto instalado; si no, avisa de que hay que instalar uno.
- **Filtros por comando:** `/linepipes port ... extract|insert ...` exige que la cara tenga un puerto instalado.
- `linepipes recipes` y `check_models.py` incluyen ya el puerto.

## [0.2.0] - 2026-12-27

Versión con puerto de conexión configurable y flechas que dirigen el flujo.

### Añadido

- **Interfaz del puerto de conexión.** Con la mano vacía, clic derecho en una tubería que toca un inventario abre una pantalla con dos columnas: Extracción (izquierda) e Inserción (derecha). Cada una tiene botones `Extraer`/`Insertar` (Sí/No), `Lista blanca`/`Lista negra`, `Metadatos` (No/Sí) y 9 casillas de filtro.
- **Filtros de puerto por cara y sentido.** El filtro de extracción decide qué puede salir del inventario y el de inserción qué puede entrar. Lista vacía = sin filtro. Con metadatos desactivados se compara solo el tipo de objeto; con metadatos activados se exige también el mismo NBT. Se guardan en el bloque (`PortFilters`) y sobreviven a reinicios; si se rompe la tubería, las entradas de los filtros caen al suelo.
- **Comandos de filtro de puerto:** `/linepipes port <pos> <cara> extract|insert` con `add <objeto>`, `clear`, `list`, `whitelist`, `blacklist` y `meta on|off`.
- **Flechas que dirigen el flujo.** Cada brazo es entrada (`in`, la flecha apunta a la unión) o salida (`out`, apunta hacia fuera). Un objeto solo pasa de un tubo a otro si las flechas de la unión continúan el mismo sentido; las otras parejas bloquean el paso.
- **Llave de tubería** (`linepipes:pipe_wrench`): clic derecho en un brazo gira su flecha y con ella el sentido del flujo. También está `/linepipes arrow`.
- **Marcador de puerto** (`linepipes:port_marker`) como atajo sobre un inventario: sin marca → Entrada → Salida → sin marca. Entrada fuerza solo extraer y Salida solo insertar. También está `/linepipes mark`.
- **Recetas de crafteo** para la tubería, el marcador y la llave, con pestaña propia `LinePipes` en creativo y soporte de JEI.
- **Aspecto de cobre mate:** texturas con tuercas, modelos de brazo con flecha hacia fuera y hacia dentro, icono de la llave y del marcador.

### Cambiado

- **Ritmo de la red:** 1 objeto por ciclo, un ciclo cada medio segundo (10 ticks); 2 objetos por segundo por red.
- **Las flechas ya no son decorativas:** una unión mal alineada corta el flujo por ahí.
- **Tubería nueva:** nace con las seis flechas en `out`, así que no mueve nada hasta alinear el camino (por ejemplo, en una línea oeste→este, brazos oeste en `in` y brazos este en `out`).
- **Modos de cara:** `Extraer` e `Insertar` de la interfaz equivalen al modo de la cara (`auto` ambos, `pull` solo extraer, `push` solo insertar, `off` ninguno). Cambiar `Extraer` o `Insertar` desde la pantalla quita la marca antigua del marcador de puerto en ese inventario.
- **`auto` ya no nivela entre dos cofres:** el sentido lo marcan las flechas; un puerto con flecha `in` es fuente y con flecha `out` es destino.
- `/linepipes info` muestra por puerto la flecha y su papel (fuente, destino o bloqueada) y los filtros de extracción e inserción.

## [0.1.0] - 2026-12-12

Primera versión jugable del prototipo.

### Añadido

- **Tubería de línea** (`linepipes:line_pipe`): los tubos conectados forman una red y reparten objetos entre inventarios.
- **Modos de cara** `auto`, `pull`, `push` y `off`, configurables por comando.
- **Reparto con criterios:** prioridad, demanda (llenar una estación antes de pasar a la siguiente), espacio libre, orden de línea y distancia. Si ninguna estación acepta el objeto, la fuente no lo suelta.
- **Filtros por cara** por objeto, etiqueta (`#etiqueta`) o mod (`@mod`), con reglas de permitir o negar.
- **Comandos:** `/linepipes info`, `run`, `mode`, `priority`, `order`, `filter` y `recipes`.
- **Persistencia** de la configuración de cada cara en el bloque de la tubería.
