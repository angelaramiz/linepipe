# LinePipes: prototipo de línea multipropósito

Mod de tuberías para **Forge 1.20.1** donde la tubería no solo transporta: **reparte**.
La idea es la de una línea de ensamblaje tipo Create, pero con el reparto en el tubo:
un mismo ramal alimenta varias estaciones y cada item va a la que le toca.

La versión actual es la **1.2.0** (ver `CHANGELOG.md`). Contexto y comparación con otros mods de
tuberías en `CONTEXTO.md` y `REFERENCIAS.md`.

## Qué resuelve

| Situación | Tubería normal | LinePipes |
|---|---|---|
| Varias estaciones en un ramal | se llena la primera y el resto se atasca | reparte por demanda, prioridad y orden |
| Mezcla de items en la fuente | todo va al mismo cofre | filtros por item, tag o mod en cada cara |
| Estación llena | se frena la línea entera | sigue con la siguiente estación |
| Línea con etapas | hace falta un tubo por etapa | una red, varias salidas ordenadas |

## Piezas

- **Bloques de tubería (4 tiers):** `linepipes:line_pipe` (cobre), `linepipes:iron_line_pipe` (hierro), `linepipes:gold_line_pipe` (oro) y `linepipes:netherite_line_pipe` (netherita). Por sí solos no intercambian objetos con cofres ni máquinas. Dos tuberías adyacentes solo se conectan si son del mismo tier.
- **Red:** todos los tubos conectados entre sí (mismo tier obligatorio); cada red comparte el presupuesto de su tier en round-robin entre sus fuentes activas.
- **Puertos de conexión (4 tiers):** items `linepipes:port` (cobre), `iron_port` (hierro), `gold_port` (oro) y `netherite_port` (netherita). Se instalan en una cara del tubo junto a un inventario (cofre, barril, máquina) de cualquier tier de tubería. Sin puerto instalado en esa cara, el inventario no es fuente ni destino. Tiene interfaz propia de una sola vista según el modo de la flecha: extracción (objetos que salen del inventario) o inserción (objetos que entran en él).

| Tier | Velocidad por red y puerto | Filtro (cuadrícula) | Tubería / Puerto |
|---|---:|---:|---|
| Cobre | 1 ítem/ciclo = 2/s | 3 slots (1×3) | `linepipes:line_pipe` / `linepipes:port` |
| Hierro | 4 ítems/ciclo = 8/s | 6 slots (2×3) | `linepipes:iron_line_pipe` / `linepipes:iron_port` |
| Oro | 16 ítems/ciclo = 32/s | 9 slots (3×3) | `linepipes:gold_line_pipe` / `linepipes:gold_port` |
| Netherite | 32 ítems/ciclo = 64/s | 15 slots (3×5) | `linepipes:netherite_line_pipe` / `linepipes:netherite_port` |

- **Regla de velocidad:** cada ciclo de 10 ticks la red dispone de `networkTier.itemsPerCycle()` y cada puerto fuente/destino de `portTier.itemsPerCycle()`. La transferencia nunca supera `min(presupuesto restante de red, tier del fuente, tier del destino, tier de la tubería)`. Un puerto de cobre en tubería de netherita mueve como máximo 1/ciclo; uno de netherita en tubería de cobre, 1/ciclo; uno de hierro en tubería de oro, 4/ciclo. Un fuente con capacidad >1 puede mover todo su lote aunque use varios stacks del cofre o reparta entre varios destinos en el mismo ciclo.
- **Flechas:** cada brazo conectado lleva una flecha que fija el sentido del flujo (entra o sale de la unión) y, en caras con puerto, el modo del puerto.
- **Llave de tubería:** item `linepipes:pipe_wrench` que gira a mano la flecha de cada brazo y cambia el puerto entre extracción e inserción.
- **Marcador de puerto:** atajo opcional `linepipes:port_marker` sobre un inventario para dejarlo solo en extraer (Entrada) o solo en insertar (Salida).
- **Configuración de la cara:** activo/pausado, filtros de extracción e inserción con lista blanca/negra y metadatos, prioridad, orden y reglas de etiqueta/mod. Todo ello solo actúa si la cara tiene un puerto instalado.

### Flechas: el sentido del flujo

Las flechas ya no son decorativas: marcan por dónde van los objetos.

| Flecha del brazo | Significado | Dónde apunta |
|---|---|---|
| `out` | Salida de la unión | Se aleja del centro del tubo |
| `in` | Entrada a la unión | Apunta hacia el centro del tubo |

- Una tubería nueva nace con las seis flechas en `out`: no tiene entradas, así que no mueve nada hasta alinear el camino.
- Entre dos tubos, el objeto pasa solo si la flecha del primero sale hacia el segundo (`out`) y la del segundo entra desde el primero (`in`). Las otras tres parejas (`in`/`out`, `out`/`out`, `in`/`in`) cortan el paso en esa unión.
- En un brazo que toca un inventario y tiene puerto instalado, la flecha fija el modo del puerto: `in` es **Extracción** (saca del inventario hacia el tubo, fuente) y `out` es **Inserción** (mete del tubo al inventario, destino). Si el puerto está activo, su filtro del modo correspondiente debe aceptar el objeto; si está pausado (`off`), no mueve nada aunque la flecha apunte a la cara.
- Con la `Llave de tubería` se gira la flecha del brazo pulsado; en una cara con puerto activo eso cambia al instante entre Extracción (banda ámbar) e Inserción (banda azul) y avisa al cliente. Si se pulsa la unión central, se gira el brazo conectado más cercano al punto pulsado. Pausado, el puerto sigue gris con aspa al girar la flecha; al reactivarlo manda la flecha actual. También vale `/linepipes arrow <pos> <cara> out|in|toggle`.
- **Ejemplo:** línea recta de oeste a este. Todos los brazos oeste en `in` y todos los brazos este en `out`. El brazo oeste del primer tubo (junto a la fuente) es un puerto de Extracción; los brazos oeste de los siguientes tubos reciben del tubo anterior; los brazos este llevan el flujo al siguiente tubo; el brazo que toca la estación es un puerto de Inserción.

### Puerto de conexión: instalar y configurar

El puerto es un **item aparte** de la tubería: `linepipes:port` (Puerto de conexión).
Se fabrican 4 con 4 lingotes de cobre alrededor de 1 vidrio.

- **Instalar:** con el Puerto de conexión en la mano, clic derecho sobre una tubería que toque un inventario. Se instala en la cara que toca el inventario; si esa cara está oculta (por ejemplo, el cofre está pegado al tubo), se elige la cara con inventario más cercana al punto pulsado (la búsqueda se basa en el inventario vecino, no en `CONNECTIONS`). Gasta 1 puerto en supervivencia (no en creativo), suena y abre la pantalla del puerto. Al instalar se recalcula `CONNECTIONS` con `computeConnections` por un único camino (`PipeBlockEntity.installPort` → `refreshPortConnections`: `setBlock` si el estado cambia e invalidación de `LineNetwork`), la cara pasa de inmediato a `CONNECTIONS=true` y se limpia cualquier marca `Disconnected` de esa cara; vale igual para el ítem y para `/linepipes port ... install`.
- **Abrir la interfaz:** con la mano vacía, clic derecho sobre una tubería con puerto instalado. Si el tubo tiene varios, se abre el puerto instalado más cercano al punto pulsado (o el de la cara pulsada si esa cara tiene puerto).
- **Quitar:** agachado y clic derecho con la mano vacía (o con la llave agachada) sobre una tubería con puerto. Devuelve 1 puerto al inventario del jugador o al suelo si está lleno, hace caer los objetos de sus filtros y recalcula `CONNECTIONS`: si el vecino es un contenedor, la cara vuelve a `CONNECTIONS=false` (sin brazo, socket ni puerto).
- **Romper la tubería:** caen al suelo sus puertos instalados y los objetos de todos sus filtros. Si la rompe un jugador en **creativo**, no cae nada (ni puertos ni filtros). Las roturas que no hace un jugador (comandos, explosiones) siguen tirando todo.
- **Guardado y migración:** los puertos instalados se guardan en el NBT `Ports` (un byte por las seis caras) y su tier en `PortTiers`; los filtros, en `PortFilters`. Un mundo 0.6.0 con `Ports[i] == 1` sin `PortTiers` carga esa cara como cobre. Ambos sobreviven a reiniciar el mundo.
- **Si desaparece el inventario** de una cara con puerto, el puerto queda instalado pero inerte: no mueve nada y, al intentar abrirlo, avisa de que ya no toca ningún inventario. Si se coloca otro inventario al lado, vuelve a funcionar.

La pantalla `Puerto de conexión` muestra **una sola vista**, la del modo activo de la cara según su flecha: nunca mezcla columnas de Extracción e Inserción.

| Vista | Controles |
|---|---|
| **Extracción** (flecha `in`) | Subtítulo con tier y velocidad efectiva, indicador «Modo: Extracción», botón `Extraer: Sí/No`, `Lista blanca`/`Lista negra`, `Metadatos: Sí/No` y la cuadrícula del filtro de extracción (1×3, 2×3, 3×3 o 3×5 según el tier) |
| **Inserción** (flecha `out`) | Subtítulo con tier y velocidad efectiva, indicador «Modo: Inserción», botón `Insertar: Sí/No`, `Lista blanca`/`Lista negra`, `Metadatos: Sí/No`, controles `-`/`+` de **Prioridad** y **Orden** y la cuadrícula del filtro de inserción (1×3, 2×3, 3×3 o 3×5) |

| Control | Qué hace |
|---|---|
| `Extraer: Sí/No` / `Insertar: Sí/No` | Activa o pausa el puerto en el modo actual (`off` lo deja gris con aspa). Al pausar se ve «No»; al activar toma la dirección de la flecha de la cara |
| `Lista blanca` / `Lista negra` | Con lista blanca solo pasan los objetos de la lista; con lista negra se bloquean los de la lista |
| `Metadatos: No/Sí` | En No se compara solo el tipo de objeto; en Sí se exige también el mismo NBT (nombre, encantamientos, daño...) |
| `-` / `+` de Prioridad y Orden | Solo en la vista de Inserción; ajustan el valor de esa cara entre 0 y 99, igual que `/linepipes priority` y `/linepipes order` |
| Casillas de filtro (3/6/9/15) | Solo se muestran y usan los primeros `portTier.filterSlots()` slots activos; el objeto que pones en una casilla es una entrada del filtro del modo visible y clic en la casilla lo devuelve |

- Lista vacía = sin filtro: pasa cualquier objeto.
- El filtro de **extracción** decide qué puede salir del inventario; el de **inserción**, qué puede entrar en él. Ambos se guardan por separado en el NBT `PortFilters` (`Extract` e `Insert`) del bloque: al alternar el modo con la llave y volver atrás no se pierde ninguno.
- Las casillas son reales: el objeto que metes queda guardado en el puerto como plantilla de filtro y te lo devuelve al sacarlo. Si rompes el tubo, quitas el puerto (a mano o con `/linepipes port ... remove`) o vacías un filtro con `/linepipes port ... clear`, los objetos de ambos filtros caen al suelo en vez de perderse o duplicarse.
- **Shift-clic:** desde el inventario del jugador mueve **1 objeto real** a la primera casilla libre de la cuadrícula visible del modo activo (3, 6, 9 o 15 según el tier; sin duplicar ni perder nada; si están llenas no usa el filtro oculto del otro modo ni slots fuera del tier). Shift-clic desde una casilla de filtro devuelve el objeto al inventario.
- **Encabezado, tier y elipsis:** el subtítulo muestra el tier del puerto y la velocidad efectiva (`min(tier de la tubería, tier del puerto)` en ítems/s); la línea de contexto muestra la cara del tubo y el inventario conectado. Si superan el ancho útil del panel (184 px), se recortan con `...` en vez de cortar a mitad de palabra, sin solapes en `en_us`, `es_es` ni `es_mx`.
- **Layout:** con una sola vista se aprovecha el ancho completo del panel (200 px): botones de 176 px, cuadrícula del tier centrada (cobre 1×3, hierro 2×3, oro 3×3, netherita 3×5) y controles de prioridad/orden solo en Inserción, con márgenes libres en `en_us`, `es_es` y `es_mx`.
- Cambiar el modo (activar/pausar con la interfaz) quita la marca antigua del marcador de puerto en ese inventario, porque la interfaz manda.
- Los botones y los objetos de las casillas se guardan en el bloque del tubo (NBT `PortFilters`) y se sincronizan con el cliente. Los controles de la otra vista no existen en la pantalla y el servidor rechaza sus identificadores si llegan.

### Modos de cara (compatibilidad con comandos)

El modo efectivo de una cara con puerto activo sale de la flecha del brazo: `in` = `pull` (Extracción) y `out` = `push` (Inserción). `off` pausa el puerto y `auto` lo deja activo según la flecha actual.

| Modo del comando | Efecto |
|---|---|
| `pull` | Activa la cara y deja la flecha en `in` (Extracción, ámbar) |
| `push` | Activa la cara y deja la flecha en `out` (Inserción, azul) |
| `auto` | Activa la cara sin tocar la flecha: el modo activo es el que marque la flecha |
| `off` | Pausa el puerto (gris con aspa) sin tocar la flecha |

`/linepipes mode <pos> <cara> ...` y la interfaz del puerto son coherentes con ese modelo. El modo solo se aplica en caras con puerto instalado; los estados antiguos guardados como `auto` siguen funcionando y pasan a seguir la flecha.

### Marcador de puerto (atajo opcional)

El marcador es un adicional sobre el bloque de inventario (cofre, barril o máquina), no sobre el tubo. Sigue disponible como atajo, aunque la interfaz del puerto es la forma principal de configurar. Solo afecta a las caras que además tienen un puerto instalado.

| Acción | Resultado |
|---|---|
| Clic derecho con el marcador en el inventario | sin marca → **Entrada** → **Salida** → sin marca |
| **Entrada** | Fuerza solo extraer en ese inventario (como `pull`) |
| **Salida** | Fuerza solo insertar en ese inventario (como `push`) |
| `/linepipes mark <pos> input\|output\|clear` | la misma marca desde consola (`entrada`/`salida` también valen) |

- La marca manda sobre el modo lógico de la cara (`pull`/`push`), pero una cara pausada (`off`) sigue apagada. La flecha sigue siendo la que decide si el objeto entra o sale: una marca de Entrada con la flecha en `out` no saca nada y una marca de Salida con la flecha en `in` no mete nada.
- La marca es del bloque completo: afecta a todas las caras con puerto que toquen ese inventario.
- Al quitarla (o al activar/pausar el puerto desde la interfaz), vuelve a mandar la flecha del brazo.

### Aspecto y flechas manuales

- **Marco metálico con ventana de vidrio (0.8.0, vidrio transparente desde 0.8.1):** las tuberías de los 4 tiers usan un marco de metal cepillado del tier (`*_frame.png`, paleta de los iconos aprobados en 0.7.2) con postes en las esquinas, rieles y bridas, y una ventana de cristal al centro. El núcleo (`*_core.json`, 13 elementos) tiene una ventana de vidrio de `[6, 6, 6]` a `[10, 10, 10]` y 12 piezas de marco. Cada brazo (`*_arm_<cara>.json` y `_in.json`, 9 elementos) tiene vidrio con flecha en sus 4 caras laterales, tapa de vidrio con borde metálico en el extremo exterior, 4 rieles de esquina y una brida en anillo. Desde la 0.8.1 la ventana es transparente estilo cristal vanilla: los 52 modelos declaran `"render_type": "minecraft:cutout"`, los 4 bloques conservan `.noOcclusion()` y no se registran capas por código (sin `setRenderLayer` ni `translucent`). Desde la 0.8.2 la tubería es más delgada (~5 px totales con marco): postes exteriores 5.45..10.55 (5.1 px, relieve 0.55), rieles en X 5.55..10.45, rieles en Z 5.63..10.37; en cada brazo, vidrio `[6, 6, 0]`..`[10, 10, 6]` en el norte (6..10 en los ejes perpendiculares, 0..6 o 10..16 en el eje del brazo), rieles 5.55..10.45, brida 5.35..10.65 y lados 5.43..10.57. La colisión y la selección siguen la nueva geometría: `PipeBlock` usa `Block.box` con 5.45..10.55 en el núcleo y en el eje transversal de los 6 brazos, que llegan de 0 a 5.45 o de 10.55 a 16.
- **Texturas de bloque por tier:** `*_core.png` (ventana del núcleo transparente con borde azul claro y destellos diagonales), `*_arm.png` (ventana del brazo transparente con destello sutil y la flecha blanca/gris con contorno oscuro hacia arriba), `*_cap.png` (extremo del brazo con borde metálico), `*_socket.png` (boca abierta hacia inventario sin puerto) y `*_frame.png` (metal cepillado del tier). Son 20 PNG 16×16 RGBA, 5 por tier: `*_core` y `*_arm` usan solo alpha 0 o 255 con píxeles de ambos tipos; `*_cap`, `*_socket` y `*_frame` son 100 % opacas (alpha 255). Desde la 0.8.3 los 4 `*_arm.png` son idénticos (SHA-256 `0f6f0ce5…d8f833`): vidrio cutout con triángulo `▲` blanco/gris claro y contorno `#1b2630` orientado a `v0`, sin palito; los indicadores `port_indicator_extract.png` (triángulo `#4a2c10` sobre ámbar, apunta a `v0`) y `port_indicator_insert.png` (triángulo `#0f304c` sobre azul, apunta a `v1`) son 100 % opacos y tampoco llevan tallo. Como la punta conserva la dirección en la textura, las rotaciones UV, los modelos, los blockstates, `PipePortRenderer` y la tabla `k` de 0.8.2 no cambian.
- **Flechas por brazo:** cada brazo lleva una flecha en sus cuatro caras laterales. Por defecto apunta hacia fuera (se aleja de la unión); con la llave se gira 180° para que apunte hacia dentro (hacia la unión). El modelo tiene las dos versiones (`line_pipe_arm_<cara>.json` y `line_pipe_arm_<cara>_in.json`) y el blockstate elige según la propiedad `<cara>_arrow` (`out` o `in`). Las rotaciones UV de las 4 caras `#side` son las mismas de 0.7.2.
- **Flechas por brazo:** cada brazo lleva una flecha en sus cuatro caras laterales. Por defecto apunta hacia fuera (se aleja de la unión); con la llave se gira 180° para que apunte hacia dentro (hacia la unión). El modelo tiene las dos versiones (`line_pipe_arm_<cara>.json` y `line_pipe_arm_<cara>_in.json`) y el blockstate elige según la propiedad `<cara>_arrow` (`out` o `in`).
- **Llave de tubería (`linepipes:pipe_wrench`):** clic derecho sobre un brazo de la tubería gira su flecha y con ella el sentido del flujo en ese brazo; en una cara con puerto activo también cambia el modo entre Extracción (`in`) e Inserción (`out`) y refresca el estado visual al instante (`Visuals` + `sendBlockUpdated`). El siguiente ciclo ya usa el nuevo sentido. Si pulsas en la unión central, se gira el brazo conectado más cercano al punto pulsado. El estado se guarda en el propio bloque (persiste al recargar). Desde la 0.8.3, `Shift + clic derecho` con la llave primero busca un puerto instalado en la cara pulsada o en el brazo objetivo (`portTarget`: cara pulsada si tiene puerto, si no el puerto del brazo objetivo; solo si no hay brazo objetivo cae al puerto instalado más cercano) y, si lo hay, lo quita y devuelve su ítem igual que antes. Si la cara/brazo objetivo no tiene puerto, alterna la desconexión manual de esa cara; si al otro lado hay una tubería del mismo tier, su cara opuesta cambia al mismo estado (desconexión simétrica). Reconectar a mano solo aplica entre tuberías: una cara hacia un contenedor sin puerto nunca se conecta con la llave (`CONNECTIONS=false`, sin brazo); solo se conecta instalando un puerto. `targetArm` considera brazos conectados (`CONNECTIONS=true`) y caras marcadas como desconectadas a mano, de modo que repetir el `Shift + clic derecho` encuentra la cara apagada y la reconecta. Cada alternancia muestra un mensaje en la barra de acción (`Cara %s: desconectada` / `Cara %s: reconectada`) y suena un clic corto.
- **Puerto de conexión (`linepipes:port`):** icono de brida de cobre con cuatro tornillos y boca oscura. El puerto instalado se dibuja sobre la cara del tubo que toca el inventario como un collar de cobre con brida y banda indicadora: ámbar = extracción activa (`extract`), azul = inserción activa (`insert`), gris con aspa = pausado (`off`). Desde la 0.8.4 una cara junto a inventario sin puerto no muestra brazo, socket ni hitbox (`CONNECTIONS=false`): el brazo, la boca (`pipe_socket`) y el collar aparecen juntos al instalar el puerto en esa cara. Lo dibuja `PipePortRenderer` (renderizador de la entidad del bloque) leyendo el estado visual sincronizado; las tablas de collar, banda y boca están indexadas por `Direction` en un `EnumMap` explícito (sin `ordinal()`), de modo que `DOWN` se dibuja en `y=0`, `UP` en `y=16`, `NORTH` en `z=0`, `SOUTH` en `z=16`, `WEST` en `x=0` y `EAST` en `x=16`. Desde la 0.8.2 las cajas están proporcionadas al tubo delgado: collar 5.15..10.85 (fondo 0..2.5 / 13.5..16), banda 4.85..11.15 (1.1..2.9 / 13.1..14.9) y boca 5.10..10.90 (-0.02..0.8 / 16.02..15.2). Solo la banda usa `drawBandBox(..., Direction port)`: en sus 4 caras laterales rota cíclicamente los vértices `k` posiciones (`q[k]`..`q[k+3]`) con `k` elegido por `switch` explícito de `Direction` (sin `ordinal()`), de modo que v1→v0 = `portDirection.getOpposite()`: la punta de extracción va del cofre a la tubería y la de inserción al revés; las 2 tapas conservan el mapeo de `drawBox`. El BlockEntity expone `getUpdateTag`/`getUpdatePacket` y llama a `sendBlockUpdated` al cambiar (instalar/quitar, girar flecha con llave o comando, activar/pausar, marcar) para que el cliente y el servidor coincidan.
- **Piezas:** `pipe_core.png` es el vidrio tintado de la ventana del núcleo; `pipe_arm.png` es el vidrio del brazo con la flecha; `pipe_cap.png` es el extremo del brazo con borde metálico del tier; `pipe_frame.png` es el metal cepillado de postes, rieles y bridas; `pipe_socket.png` es la boca oscura del brazo junto a un inventario sin puerto; `port_collar.png` es el collar de cobre con tornillos del puerto instalado; `port_indicator_extract/insert/both/off.png` son las bandas indicadoras (la textura `both` se conserva por compatibilidad con mundos antiguos); `pipe_wrench.png` es la llave de cobre; `port.png` es el puerto. Hierro, oro y netherita tienen su versión de cada pieza con prefijo `iron_`, `gold_` o `netherite_`.
- **El flujo sigue la flecha:** un objeto entra a la unión por un brazo en `in` y sale por uno en `out`; si las flechas de una unión no continúan el mismo sentido, el flujo se corta ahí. Las flechas no se giran solas después de colocar: `PipeBlock.getStateForPlacement` calcula las conexiones con `computeConnections(level, pos, defaultBlockState())` y, si la cara opuesta a `clickedFace` (la que toca el bloque anterior) conecta con una tubería del mismo tier o toca un inventario con `IItemHandler` (aunque no tenga puerto y el brazo nazca oculto), la pone en `in` y deja las demás en `out`; si no conecta (piedra, aire, otro tier) las seis quedan en `out`. Así, al colocar cofre → tubería → tubería → tubería cada nueva nace con el brazo hacia la anterior en `in` y el opuesto en `out`. `onPlace`, `neighborChanged`, `refreshConnectionsAround` y el refresco al cargar chunk solo recalculan `CONNECTIONS`, nunca `ARROWS`.
- **Desconexión manual (`PipeBlockEntity.disconnected[6]`):** desde la 0.8.3 cada tubería guarda qué caras se apagaron a mano. `computeConnections` deja `CONNECTIONS=false` en esas caras aunque el vecino sea tubería del mismo tier o inventario, de modo que el brazo desaparece del modelo y de la hitbox y `LineNetwork` no atraviesa esa unión (los recorridos solo siguen caras con `CONNECTIONS=true`). El estado se persiste en NBT como `ByteArray "Disconnected"` (6 bytes, orden `DOWN, UP, NORTH, SOUTH, WEST, EAST`), viaja al cliente en `getUpdateTag`/`getUpdatePacket` y cada alternancia llama a `LineNetwork.invalidate`.
- **Regla de puertos (0.8.4):** `PipeBlock.computeConnections` solo deja `CONNECTIONS=true` hacia un bloque que no es tubería si el vecino cargado ofrece `ITEM_HANDLER` **y** `pipeEntity.hasPort(direction)`; sin puerto (o si `pipeEntity` es null) la cara queda en `false`, sin brazo, sin socket y sin hitbox. Las tuberías siguen conectando solo con el mismo tier, `isDisconnected` manda sobre todo, `LineNetwork.collectPorts` sigue exigiendo puerto instalado y `CONNECTIONS=true`, y `inventoryFaceFor`/`hasInventoryAt` siguen mirando el inventario vecino para poder instalar el puerto aunque el brazo esté oculto. Al cargar un chunk, `refreshConnectionsAround` recalcula las tuberías guardadas junto a cofres sin puerto y les quita el brazo sin romper la tubería.

### Recetas, creativo y JEI

```
Tuberia (x2):        Puerto (x4):         Marcador:            Llave:
  . C .                . C .                . C .                . C C
  C H C                C G C                C R C                . C .
  . C .                . C .                                     S . .
```

`C` = lingote de cobre, `H` = tolva, `G` = vidrio, `R` = redstone, `S` = palo.

| Item | Receta | Dónde aparece en creativo |
|---|---|---|
| `linepipes:line_pipe` (x2) | 4 lingotes de cobre alrededor de una tolva | pestaña LinePipes y Bloque de redstone |
| `linepipes:port` (x4) | 4 lingotes de cobre alrededor de 1 vidrio | pestaña LinePipes y Herramientas y utilidades |
| `linepipes:port_marker` | 3 lingotes de cobre y 1 redstone | pestaña LinePipes y Herramientas y utilidades |
| `linepipes:pipe_wrench` | 3 lingotes de cobre en diagonal y 1 palo | pestaña LinePipes y Herramientas y utilidades |

Al ser recetas de crafteo normales, JEI las muestra automáticamente con su receta y en la lista de ingredientes. `/linepipes recipes` dice si las cuatro están cargadas.

### Cómo elige destino

Para cada item, la red puntúa todos los puertos de salida y gana el de mayor puntaje:

1. **Prioridad** de la cara (0-99). Separa grupos: línea principal, desvío, sobrante.
2. **Demanda:** si la estación ya tiene ese item, gana. Así se llena una estación entera antes de pasar a la siguiente, que es la secuencia de ensamblaje.
3. **Espacio libre:** prefiere la estación más vacía.
4. **Orden de línea** (0-99): desempata entre estaciones equivalentes.
5. **Distancia desde la fuente:** menos tubos primero, contando el camino más corto desde el tubo de la fuente hasta el tubo del destino siguiendo las flechas válidas (no desde el tubo controlador).

Solo son candidatos los destinos que de verdad pueden recibir **ese** objeto: su puerto puede insertar, las flechas lo alcanzan, ni las reglas ni los filtros lo bloquean y tienen espacio útil. El espacio se comprueba casilla a casilla con `isItemValid` y una inserción simulada, así que una casilla de salida o restringida (por ejemplo la salida de un horno o el puesto de pociones para un lingote de hierro) no cuenta como libre. La red prueba los candidatos en orden de puntaje: si el primero rechaza el objeto al simular la inserción, pasa al siguiente válido hasta que uno lo acepte.

### Caché de red y chunks descargados

La red se calcula solo con chunks cargados: cada lectura de bloque, BlockEntity o inventario vecino comprueba `level.isLoaded(pos)` y nunca fuerza la carga de un chunk. El **controlador efectivo** es el tubo de menor coordenada de la componente conectada que está cargada en ese momento. Si una parte de la red cae en un chunk descargado, la parte cargada sigue despachando con su propio controlador; al recargar el chunk se refrescan las conexiones de las tuberías del borde y la red vuelve a unirse. El ciclo natural lo ejecuta el tubo de menor coordenada de la componente que esté en un chunk con tick de bloques (`shouldTickBlocksAt`); si ninguno lo está, `/linepipes run` usa el controlador. Así una franja de chunks cargados pero sin tick no deja la red parada.

Para no repetir el BFS por cada tubo, el resultado de cada componente se guarda en una caché por dimensión durante un ciclo de despacho (`TRANSFER_INTERVAL`, 10 ticks): los demás tubos de la componente solo consultan el mapa y el controlador ejecuta el despacho. La caché se invalida al instante al colocar o romper tubos, girar flechas, instalar, quitar o modificar puertos, modos, filtros, reglas, prioridades u órdenes, al cambiar un bloque o inventario vecino, y al cargar o descargar chunks o niveles; además caduca sola al terminar el ciclo. Como límite de seguridad, una componente de más de **4096 tubos cargados** (`LineNetwork.MAX_NETWORK_PIPES`) no se despacha; `/linepipes info` lo avisa. El turno entre varias fuentes es rotativo y guarda el índice siguiente dentro de la lista actual de fuentes, sin recortes arbitrarios a 1000.

Si ninguna estación acepta el item, no se saca nada de la fuente. Es el **backpressure**:
la línea no escupe items al piso ni los pierde.

### Filtros

**Filtros del puerto (interfaz o `/linepipes port`).** Cada puerto tiene dos listas de hasta 9 objetos:

- **Filtro de extracción:** qué objetos pueden salir del inventario. Lista blanca = solo esos; lista negra = todos menos esos.
- **Filtro de inserción:** qué objetos pueden entrar en el inventario, con la misma regla.
- Lista vacía = sin filtro.
- **Metadatos No:** se compara solo el tipo de objeto (`minecraft:iron_ingot`); cualquier variante con NBT pasa.
- **Metadatos Sí:** hace falta el mismo objeto y el mismo NBT (nombre, encantamientos, daño...). Un filtro con hierro normal ya no acepta hierro con NBT, y al revés.
- Repetidos no se añaden; máximo 9 entradas por lado.

**Reglas por cara (compatibilidad, `/linepipes filter`).** Se suman a la lista de inserción y se aplican al elegir destino:

- `minecraft:iron_ingot` un item exacto
- `#forge:ingots` una etiqueta de items
- `@create` todo un mod
- Cada regla puede ser permitir (`+`) o negar (`-`). Negar siempre gana.
- Si hay al menos una regla de permitir, la cara se vuelve lista blanca.

Ejemplo: estación de engranajes solo acepta `@create` y rechaza `#minecraft:planks`.

## Comandos

Requieren permiso de operador.

```
/linepipes info <pos>                          estado de la red y sus puertos
/linepipes run <pos>                           fuerza un ciclo y dice cuántos items movió
/linepipes recipes                             dice si las recetas del mod están cargadas
/linepipes mark <pos> input|output|clear     marca el inventario como Entrada, Salida o sin marca
/linepipes arrow <pos> <cara> out|in|toggle  gira la flecha de ese brazo (fuera, dentro o girar)
/linepipes port <pos> <cara> install         instala un puerto en esa cara (debe tocar un inventario)
/linepipes port <pos> <cara> remove          quita el puerto y devuelve al suelo el item linepipes:port y los objetos de sus filtros
/linepipes mode <pos> <cara> auto|pull|push|off   (pull/push giran la flecha; auto sigue la flecha; off pausa)
/linepipes priority <pos> <cara> <0-99>
/linepipes order <pos> <cara> <0-99>
/linepipes filter <pos> <cara> add <patrón> [true]
/linepipes filter <pos> <cara> list
/linepipes filter <pos> <cara> clear
/linepipes port <pos> <cara> extract add <objeto>    añade un objeto al filtro de extracción (admite NBT)
/linepipes port <pos> <cara> extract|insert clear   vacía ese filtro y deja caer sus objetos al suelo junto al tubo
/linepipes port <pos> <cara> extract|insert list    muestra lista, lista blanca/negra y metadatos
/linepipes port <pos> <cara> extract|insert whitelist|blacklist
/linepipes port <pos> <cara> extract|insert meta on|off
```

`<cara>` es `north`, `south`, `east`, `west`, `up` o `down`. La prioridad y el orden de una cara también se ajustan con los botones `-`/`+` de su pantalla.
Los comandos `extract`/`insert` exigen que la cara tenga un puerto instalado; si no, responden con un error
que indica cómo instalarlo.

Ejemplo de filtro con metadatos: `/linepipes port 1 100 0 west extract add minecraft:iron_ingot{LinePipesTest:1b}`.

## Ritmo

Un ciclo de despacho cada 10 ticks (medio segundo, 2 ciclos por segundo) por red.
Cada ciclo mueve como máximo **1 item** (1 movimiento de 1 item), así que la red
entrega 2 items por segundo. Todo está en constantes de `LinePipes.java`:
`TRANSFER_INTERVAL = 10`, `MAX_MOVES_PER_CYCLE = 1` y `MAX_BATCH = 1`.

## Ejemplo de línea de 3 estaciones

```
[barril fuente] --pull--> [tubería] --push--> [estación 1: prioridad 0, orden 0]
                                    \--push--> [estación 2: prioridad 0, orden 1]
                                     \-push--> [estación 3: prioridad 0, orden 2]
```

La fuente entrega, por ejemplo, hierro y cobre mezclados:

- Estación 1 con filtro `+ minecraft:iron_ingot`
- Estación 2 con filtro `+ minecraft:copper_ingot`
- Estación 3 sin filtro, como sobrante

Cada item toma su ramal. Si la estación 2 se llena, el cobre no bloquea al hierro.

## Límites de la versión 0.7.0

- No hay animación del item viajando por el tubo: el movimiento es instantáneo entre puertos.
- Solo items. Sin fluidos ni energía.
- El puerto instalado se dibuja con un renderizador de entidad de bloque: collar e indicador de modo por cara sobre su cara geométrica exacta (tabla por `Direction`); desde la 0.8.4 el inventario sin puerto no muestra brazo ni boca oscura (la cara queda oculta hasta instalar el puerto). Se complementa con `/linepipes info` y los mensajes.
- La interfaz del puerto muestra una sola vista según la flecha: activo/pausado, filtro del modo activo, lista blanca/negra, metadatos y, en Inserción, prioridad y orden de la cara (botones `-`/`+`, mismo valor que `/linepipes priority` y `/linepipes order`). Los filtros del otro modo se conservan en NBT y se gestionan por comando o al girar la flecha. Las reglas por etiqueta/mod siguen por comando.
- Los filtros del puerto comparan por tipo de objeto o por NBT completo; no usan etiquetas (`#forge:ingots`) ni mods (`@create`): para eso están las reglas de `/linepipes filter`.
- Una red se procesa por el tubo de menor coordenada de su componente cargada; sin hilos. El BFS se hace una vez por componente y ciclo gracias a la caché de red, y nunca se leen chunks descargados ni se fuerzan cargas.
- Una componente de más de 4096 tubos cargados no se despacha (límite de seguridad `MAX_NETWORK_PIPES`).
- `auto` mantiene la cara activa y sigue la flecha: con `in` el puerto extrae y con `out` inserta; no nivela entre cofres.
- El marcador no se dibuja pegado al bloque: se consulta con `/linepipes info` y el mensaje al marcarlo (sin holograma ni integración con Jade).
- Las flechas solo se orientan al colocar la tubería (0.8.3); después no se mueven solas: fijan el camino y se giran a mano con la llave o con `/linepipes arrow`; si una unión no las tiene continuas, el flujo se corta ahí.
- El render del puerto se comprobó en cliente real con `runClient` en la 0.5.1 (donde apareció el bug de caras por `ordinal()`); la 0.6.0 corrigió el mapeo por `Direction` y la GUI única. La 0.7.0 añade texturas, modelos y collares por tier, subtítulo de tier/velocidad y cuadrículas 1×3/2×3/3×3/3×5; las pruebas de servidor, layout y bot están en verde. La 0.7.1 corrige los 3 iconos de puerto corrompidos detectados en la QA visual, valida la decodificación PNG completa en `check_models.py` y da 3 px más de aire vertical bajo el título de `PortScreen`. La 0.7.2 instala los 8 iconos 16×16 aprobados por Angel y desacopla los modelos de ítem de tubería del bloque 3D. La 0.8.0 rediseña las tuberías de los 4 tiers con marco metálico, ventana de vidrio y brida por tier, instala los 20 PNG y 52 modelos del paquete aprobado, valida la geometría (13 elementos en el núcleo, 9 por brazo, sin caras coplanares solapadas) y decodifica los `*_frame.png` en `check_models.py`; la colisión, los blockstates y `PipePortRenderer` no cambian. La 0.8.1 cambia solo las ventanas `*_core.png` y `*_arm.png` por cristal transparente estilo vanilla (`minecraft:cutout`) y añade `render_type` a los 52 modelos; `check_models.py` exige `render_type`, alpha 0/255 con ambos tipos de píxel en las ventanas y opacidad total en marco, tapa y boca. La 0.8.2 adelgaza la tubería a ~5 px con marco (postes 5.45..10.55), ajusta `VoxelShape` y puertos en proporción, y corrige las flechas de la banda con `drawBandBox` y rotación cíclica `k` explícita por `Direction` (24/24 caras laterales correctas); `check_models.py` exige el vidrio `[6,6,6]`..`[10,10,10]` y `test_v082.py` valida las formas, las cajas y el mapeo UV. La 0.8.3 sustituye las flechas con palito por triángulos puros en las 6 texturas de banda/brazo, añade la auto-orientación al colocar (`getStateForPlacement`), la desconexión manual con `Shift + clic derecho` y llave (`Disconnected` en NBT, simétrica con la tubería vecina del mismo tier) y `test_v083.py`. La 0.8.4 impide que una tubería se conecte a un contenedor sin puerto (`computeConnections` exige `hasPort`), recalcula `CONNECTIONS` al instalar/quitar puerto por un camino común y deja la orientación `in` contra un inventario aunque el brazo esté oculto; `test_v083.py` actualizado y `test_v084.py` nuevo.
- Los tiers no cambian el transporte instantáneo entre puertos ni añaden animación: solo escalan presupuesto por ciclo, límite por puerto y slots de filtro. Las tuberías de distinto tier colocadas juntas no se conectan ni comparten red.

## Siguientes pasos

1. Verificación visual en cliente real con `runClient` de la 0.8.4: cara hacia contenedor sin puerto totalmente oculta (sin brazo, socket ni hitbox), aparición del brazo al instalar el puerto y desaparición al quitarlo, y flechas orientadas al colocar.
2. Copiar/pegar filtros entre puertos o guardar plantillas.
3. Reglas por etiqueta/mod también en la pantalla del puerto.
4. Sensor de estación: señal de redstone cuando falta un item concreto.
5. Animación del item viajando y sonido.

## Propiedades especiales por metal (0.9.0)

- **Cobre:** oxidación visual y funcional por etapas (`none`, `exposed`, `weathered`, `oxidized`) con blockstate `oxidation` y 39 modelos/texturas nuevos. El ciclo de despacho crece 10 → 20 → 40 → 80 ticks (2 → 1 → 0.5 → 0.25 ítems/s en 1x). Se encera con panal de abeja (clic derecho con `minecraft:honeycomb`): `waxed=true` congela la oxidación en la etapa actual. Cada etapa tarda 12000 ticks (10 min) en una tubería cargada. La capacidad futura por grosor tiene tope de 32 ítems/s en 8x.
- **Hierro:** Round-Robin de un objeto por turno entre las salidas válidas del cruce. El anillo se ordena por prioridad descendente, orden ascendente y desempate por posición/cara; todas las salidas válidas reciben turnos iguales, sin pesos. Las salidas llenas, desconectadas o filtradas se omiten y se reincorporan sin acaparar. El turno se persiste en NBT (`RoundRobinTurn`) en la tubería despachadora. El resto de tiers conserva el enrutamiento por puntaje.
- **Oro:** impulso de velocidad: presupuesto de 16 ítems/ciclo (32 ítems/s nominales) con cadencia natural de 5 ticks en vez de 10, es decir, 64 ítems/s reales; los ciclos forzados siguen siendo de 16.
- **Netherite:** resistencia a explosiones 1200; capacidad por grosor 1x=64, 2x=128, 4x=256 y 8x=512 ítems/s (32 × grosor ítems por ciclo). `LineNetwork.freeSpaceFor` usa `IItemHandler.getSlotLimit(slot)` e `ItemStack.getMaxStackSize()` sin tope fijo de 64, compatible con Bigger Stacks.


## Grosores exponenciales y buffer interno (H4-F1, 1.0.0)

- **Grosores:** `PipeThickness` define `1x` Normal, `2x` Ancha, `4x` Enorme y `8x` Colosal con bloques e ítems propios por metal (`line_pipe`, `line_pipe_2x`, `line_pipe_4x`, `line_pipe_8x`, y sus equivalentes de hierro, oro y netherita). Los ids originales de v0.9.0 son 1x, así que los mundos existentes cargan sin migración. El ancho 3D y la caja de colisión crecen (5,45..10,55 / 4,40..11,60 / 3,20..12,80 / 1,70..14,30) y `PipePortRenderer` escala collar, banda y boca en los ejes perpendiculares a la cara.
- **Conexión directa:** sin Adaptador solo conectan tuberías del mismo tier **y** el mismo grosor; `LineNetwork` forma componentes uniformes en tier y grosor.
- **Capacidades por ciclo (10 ticks; Oro cada 5 ticks):** Cobre 1/4/16/16 por ciclo (2/8/32/32 ítems/s, tope 32/s), Hierro 4/8/16/32 (8/16/32/64 ítems/s), Oro 16/32/64/128 (64/128/256/512 ítems/s efectivos con impulso x2) y Netherita 32/64/128/256 (64/128/256/512 ítems/s). Los puertos usan la capacidad de su tier escalada por el grosor de la red; sigue mandando el mínimo entre red, puerto fuente y puerto destino.
- **Buffer interno sin GUI:** `PipeBuffer` retiene hasta **4 / 8 / 16 / 32 ítems por bloque** en 1x / 2x / 4x / 8x. El despacho extrae del inventario al buffer de la tubería fuente en lotes que quepan en su hueco libre y los entrega a destinos válidos; si el destino solo admite parte, el resto permanece en el buffer y se vacía al inicio de ciclos posteriores antes de extraer nueva carga. Se serializa en NBT (`Buffer`) como lista de stacks respetando `maxStackSize`, persiste al descargar/recargar chunks, no abre GUI y al romper la tubería (salvo creativo) suelta sus stacks exactos al suelo.
- **Recursos y recetas:** `tools/gen_thickness.py` replica los 91 modelos base en 2x/4x/8x (364 modelos), genera blockstates (13 entradas por tier/grosor y 52 en Cobre con oxidación), modelos e iconos de ítem, loot tables, recetas y traducciones. 1x: 4 materiales → 2; 2x: 8 materiales + tubería 1x → 2; 4x: 8 materiales + tubería 2x → 1; 8x: 8 materiales + tubería 4x → 1; el coste equivalente crece 2 → 5 → 13 → 21.


## Integracion opcional con Jade (H4-F2, 1.0.0)

- **Dependencia:** `compileOnly 'maven.modrinth:jade:11.13.1+forge'` (repositorio `https://api.modrinth.com/maven`) en `build.gradle`; el jar de LinePipes no contiene clases `snownee.jade` y `mods.toml` declara Jade como dependencia opcional (`mandatory=false`). El núcleo (`LinePipes`, `PipeBlock`, `LineNetwork`, `PipeDisplayData`) no importa Jade.
- **Plugin:** `JadePlugin` lleva `@WailaPlugin(LinePipes.MOD_ID)` e implementa `IWailaPlugin`: registra `PipeJadeProvider.INSTANCE` como `IServerDataProvider<BlockAccessor>` para `PipeBlockEntity` en el canal común y como `IBlockComponentProvider` para `PipeBlock` en cliente. Solo Jade carga estas clases, y solo si el mod Jade está presente.
- **Datos del HUD:** `PipeDisplayData.build(pipe, state)` genera el NBT que el servidor sincroniza con metal (`Tier`), grosor (`Thickness`), capacidad por ciclo (`PerCycle`) y por segundo efectiva (`PerSecond`), oxidación (`Oxidation`) y encerado (`Waxed`), ocupación/capacidad del buffer (`BufferCount`/`BufferCapacity`) y puertos instalados (`Ports`). El cliente lo pinta con las claves `linepipes.jade.*` en `en_us`, `es_es` y `es_mx`; el comando `/linepipes jade <pos>` devuelve el mismo resumen sin necesitar Jade.
- **Prueba:** `tools/test_h4f2.py` valida el aislamiento estático y del jar, las traducciones, el contrato de datos en servidor (Cobre 2x expuesto/encerado con buffer 5/8, Netherita 8x 256/ciclo 512/s, Cobre 1x oxidado 0.25/s) y la carga sin errores con y sin Jade real.


## Adaptador universal entre grosores (H4-F3, 1.0.0)

- **Bloque e item:** `linepipes:adapter` (`AdapterBlock`) es un bloque sin entidad, sin GUI y sin puertos, con blockstate de 6 caras conectadas (`north..down`) y modelo de cuerpo central 2.5..13.5 mas tetones por cara (desde el rediseno de carcasas: de 0.06 a 2.56 px, es decir 0.06 px dentro del borde del bloque y 0.06 px dentro del cuerpo central, para no compartir plano con las tapas/labios de las carcasas vecinas ni con la cara del cuerpo; su `VoxelShape` no cambia). Receta: 4 lingotes de hierro alrededor de 1 vidrio -> 2 adaptadores; loot table, tag `mineable/pickaxe`, icono 16x16 y nombres en los 3 idiomas.
- **Conexion directa:** `PipeBlock.computeConnections` une tuberias solo si comparten tier **y** grosor; una cara junto a `AdapterBlock` conecta con el Adaptador (salvo desconexion manual). Sin Adaptador, grosores distintos no conectan.
- **Red y mismo metal:** `LineNetwork` recorre Adaptadores (y cadenas de Adaptadores) mediante `collectAdapterExits`: la red de un tier solo atraviesa el Adaptador hacia tuberias de ese mismo tier, asi que un Adaptador compartido por Cobre e Hierro mantiene ambas redes separadas y nunca mezcla metales. Las flechas siguen mandando: la tuberia origen debe tener `out` hacia el Adaptador y la destino `in` hacia el Adaptador.
- **Tramo más lento:** el componente calcula `bottleneck` = grosor minimo entre sus tuberias; el presupuesto de red y de cada puerto usa `itemsPerCycleAtThickness(bottleneck)`. Ejemplos: Hierro 1x-Adaptador-2x = 4 items/ciclo (8/s); Netherita 4x-Adaptador-8x = 128 items/ciclo (256/s). `/linepipes info` muestra ese grosor efectivo.
- **Regla de puertos:** el Adaptador no tiene block entity ni caras de puerto; no conecta a inventarios. Una tuberia junto a un cofre sigue necesitando su puerto instalado en esa cara (probado con y sin Adaptador entre medias).

## Tuberias inalambricas con Perla de Ender (H5-F1, 1.1.0)

- **20 bloques e items:** `WirelessPipeBlock extends PipeBlock` con `WirelessRange` T1..T5 y `PipeThickness.NORMAL` (1x): Cobre `wireless_line_pipe_t1..t5`, Hierro `iron_wireless_line_pipe_t1..t5`, Oro `gold_wireless_line_pipe_t1..t5` y Netherita `netherite_wireless_line_pipe_t1..t5`. Su `createBlockStateDefinition` solo registra CONNECTIONS y ARROWS (4096 estados por bloque) para evitar la explosion de 32768 estados de `PipeBlock` con 20 bloques extra; no oxidan ni se enceran y el Cobre fisico conserva su oxidacion intacta. `PipeBlock` guarda `OXIDATION`/`WAXED` solo si el estado los declara.
- **Alcance (`WirelessRange`):** T1 mismo chunk (1x1), T2 3x3 chunks (+-1), T3 5x5 chunks (+-2), T4 toda la dimension (misma dimension sin limite de distancia) y T5 interdimensional (cualquier dimension). `within(fromDim, from, toDim, to)` solo compara coordenadas/chunks y nunca consulta ni carga chunks. `effective(other)` devuelve el menor tier de los dos extremos.
- **Enlace (`WirelessLinks`):** cada `PipeBlockEntity` guarda su pareja en NBT (`WirelessPeer`: `Dimension`, `Pos`, `Tier`, `Range`). `pair` valida mismo metal, extremos distintos y ambos chunks cargados (`isLoaded` sin forzar carga), limpia enlaces anteriores y escribe el enlace mutual; `unlink` y `onRemoved` (al romper) limpian ambos extremos cargados. Estados `LinkStatus`: `linked`, `no_peer`, `out_of_range`, `chunk_unloaded`, `broken`, `wrong_metal`; `status` comprueba primero alcance con el rango guardado, luego carga del chunk destino, luego bloque/entidad/mutualidad/metal/alcance real, sin cargar chunks. Emparejamiento en juego: Perla de Ender clic derecho A y luego B; agachado + perla desenlaza; comandos `/linepipes wireless link <posA> <posB> [dimB]`, `unlink`, `info`.
- **Red multidimension (`LineNetwork`):** los componentes se indexan por `Node(ServerLevel, BlockPos)` y la cache global `Map<Node, Component>` se invalida entera en cambios y eventos de chunk. `undirectedPipeNeighbors` y `directedEdges` anaden una arista bidireccional entre extremos con `WirelessLinks.activePeer` (solo `linked`, es decir, chunk destino cargado, metal igual, enlace mutual y dentro de alcance). El resto del motor (puertos, filtros, prioridad, orden, Round-Robin, buffers, oxidacion, impulso, bottleneck del Adaptador) trabaja sin cambios sobre esos nodos, de modo que la transferencia respeta velocidad y filtros de la red y un T5 puede unir redes de Overworld y Nether en un mismo ciclo. Si el chunk destino no esta cargado no hay arista y no se mueve nada hacia el.
- **Reglas conservadas:** sin puerto en la cara que toca cofre/maquina no hay conexion; solo mismo metal; entre grosores distintos sigue haciendo falta el Adaptador y el caudal es el del grosor minimo (la inalambrica es 1x).
- **Recursos:** `tools/gen_wireless.py` genera 260 modelos (20 x 13: nucleo de 14 elementos con perla interior + 12 brazos de 9), texturas de bloque con acento morado de Perla de Ender, 5 texturas de perla con 1..5 puntos, 20 iconos, blockstates de 13 entradas, recetas encadenadas con Perla/Ojo de Ender, loot, tag y textos en `en_us`/`es_es`/`es_mx`. `check_models.py` valida los 20 bloques, sus 260 modelos, texturas, recetas, loot y traducciones.
- **Jade opcional:** `PipeDisplayData` anade `Wireless`, `Range`, `EffectiveRange`, `Peer`, `PeerDim`, `PeerX/Y/Z` y `LinkStatus`; `PipeJadeProvider` pinta metal + tier de alcance, capacidad, enlace (dimension/coordenadas o sin pareja), estado del enlace y buffer. Sigue siendo `compileOnly` 11.13.1+forge; `JadePlugin` no cambia porque `HierarchyLookup` ya cubre subclases de `PipeBlock` y `PipeBlockEntity`, y el jar no contiene clases Jade. `/linepipes jade <pos>` expone el mismo contrato.


## Tuberias de liquidos multi-canal (H6-F1, 1.2.0)

- **Bloques e items (20):** `linepipes:liquid_line_pipe`, `iron_liquid_line_pipe`, `gold_liquid_line_pipe` y `netherite_liquid_line_pipe` con grosores `1x` (sin sufijo), `_2x`, `_4x`, `_8x` y `_16x` (Tier 1-5; el 16x es exclusivo de liquidos, las tuberias de items conservan sus 4 grosores). `LiquidPipeBlock` reutiliza `PipeThickness` y `PipeTier`; `LiquidPipeItem` muestra tooltip de canales y capacidad. `PipeThickness` anade `TITANIC("16x", 16, 64, 1.00F, 15.00F, 9)` con `ITEM_VALUES` (1x-8x) y `LIQUID_VALUES` (1x-16x); `tierNumber()` da 1..5 y `liquidChannels()` da 1/2/4/6/9. `tools/liquid_geometry.py` define las medidas de las carcasas que usan `tools/gen_liquid.py` y `tools/check_models.py`; `tools/gen_liquid.py` genera 388 modelos de liquidos (1x: 13/9; 2x-16x: nucleo de 30 elementos = 6 vidrios grandes + 24 barras de marco perimetrales, 6 tapas de punta de 3/5/7/10 elementos, 12 brazos de 29/33/37 elementos con vidrio o collar corto de 7/9/11/14 y 2 overlays de flujo de 4+N elementos), 16 texturas originales (`frame/core/arm/cap` por metal, sin cambios) + 12 nuevas (`mouth.png`, `window.png` y `channel.png` por metal), 20 iconos, 20 blockstates (13 entradas en 1x; 52 en 2x-16x, sin cambios respecto a cb2f115), 20 recetas (1x: tuberia fisica 1x + 4 cristales + 1 bola de slime; 2x/4x/8x/16x: 8 lingotes alrededor del grosor anterior; 2x rinde 2 y 4x/8x/16x rinden 1), loot, tag `mineable/pickaxe` y textos en `en_us`/`es_es`/`es_mx` con nombres `Tubería de líquidos de <metal> — Tier N (grosor)` / `<Metal> Liquid Pipe — Tier N (grosor)`.
- **Aspecto 3D: una ventana grande de vidrio con marco por costado:** el 1x conserva el tubo legado (marco, cristal, sello verde y flechas; 13/9 elementos). De 2x a 16x cada tramo es una carcasa continua con el envolvente anterior: 2x 9,4x4,2 px, 4x 9,4x9,4, 8x 14,6x9,4 y 16x 14,6x14,6 (14-15 px). Cada cara lateral (las 4 paralelas al eje) es **una sola ventana de vidrio transparente `minecraft:cutout`** con marco metalico perimetral del tier bien visible (`frame.png`: 4 barras por cara, sin travesanos ni subdivisiones por canal) y sello verde de slime perimetral (`window.png`: banda slime de 2 px de textura, centro transparente y 3 px de brillo de cristal); sin cristal liso sin marco, sin oxidacion ni encerado. A traves del vidrio se ven tubos internos opacos azulados (`channel.png`: borde oscuro y relleno de fluido) dispuestos en la rejilla real 2x1/2x2/3x2/3x3: los dibuja el overlay de flujo en tramos rectos y bloque aislado (en Z, X girado o Y) y los lleva cada brazo largo en su interior; en codos/T/cruces el nucleo muestra el vidrio grande con marco y sello sin overlay de canales. Las flechas de flujo son **una por cara lateral**, recortadas de `arm.png` (UV 3..13, sin slime) y centradas en el vidrio grande con tamano adaptado a la abertura; en los brazos se rotan segun `out`/`in` y en el nucleo se derivan de los estados out/in en rectos/aislados (sin flechas en el nucleo de codos/T/cruces; los brazos conservan las suyas). Puntas: igual que en cb2f115 (placa metalica de tapa con 2/4/6/9 bocas oscuras `mouth.png` con anillo verde; tapas del nucleo de 3/5/7/10 elementos activadas por multipart solo en puntas libres: bloque aislado norte/sur o tramo recto con un unico brazo en la punta opuesta; en codos/T/cruces las caras sin brazo muestran vidrio grande, sin bocas). Brazos: 4 barras de labio, placa de bocas rehundida 0,55 px (bocas a 0,53 px) y, si ce >= 1,2 px (2x/4x y 8x vertical), 4 caras laterales con 3 barras de marco perimetral (sin el borde del lado del nucleo, para continuidad del vidrio hasta el plano del nucleo), 1 vidrio grande, 1 flecha y N tubos internos (29/33/37 elementos); los cortos de 0,7 px (16x y 8x horizontal) son collares macizos con placa de bocas (7/9/11/14 elementos). Al unir dos tramos del mismo grosor los labios se tocan (holgura subpixel 0,02 px, sin planos coplanares) y las bocas quedan ocultas dentro de la union: carcasa continua sin z-fighting; en punta libre, puerto o Adaptador se ven las bocas. Overlays `flow_z` (flechas en E/O/arriba/abajo + tubos en Z) y `flow_y` (flechas en N/S/E/O + tubos en Y): 6/8/10/13 elementos (4 flechas + N tubos), 25 entradas de flujo en el multipart de 52 de 2x-16x (13 en 1x, sin cambios). Cero caras coplanares dentro de cada modelo, entre nucleo y tapa/brazo/flujo, entre brazos de ejes distintos y entre tapa y brazos de otro eje. Los iconos 16x16 de 2x-16x son un cubo oblicuo con la rejilla frontal de bocas y, en las caras visibles, una ventana de vidrio azul con marco y sello slime; 1x conserva su icono. `LiquidPipeBlock` mantiene sus `VoxelShape` (`BUNDLE_TUBE=4.2F`, `BUNDLE_GAP=1.0F`, `BUNDLE_BULGE=0.02F`, `bundleParts`) sin cambios; no cambian `PipeThickness.low()/high()` ni `PipeBlock`.
- **Estado reducido (`ArmState`):** cada brazo es un `EnumProperty<ArmState>` con `none`/`out`/`in`, 3^6 = 729 estados por bloque (11 664 en total). `LiquidPipeBlock.computeConnections` mantiene el brazo `out`/`in` si sigue conectado y lo pasa a `none` al desconectarse; colocar contra una tuberia del mismo metal/grosor deja el brazo en `in`, e instalar el primer puerto junto a un tanque crea el brazo `in`. No cambian los blockstates de items, Adaptador ni inalambricas.
- **Canales y NBT (`LiquidPipeBlockEntity`):** canales activos segun el grosor: 1 (1x/Tier 1), 2 (2x/Tier 2), 4 (4x/Tier 3), 6 (8x/Tier 4) y 9 (16x/Tier 5); cada uno con un `FluidStack` de un solo fluido. La entidad reserva siempre 9 huecos internos (`PipeTier.MAX_LIQUID_CHANNELS`): `channelCount()` devuelve los activos del grosor y `insertFluid`/`roomForFluid`/`containsFluid`/`extractFluid`/`channel`/`channelSnapshot` solo operan sobre los activos; `insertFluid` usa el canal del mismo fluido o el primer canal activo vacio y nunca mezcla, de modo que un 1x rechaza un segundo fluido mientras su unico canal este ocupado. `Channels` se guarda como lista de `{Channel, Fluid, Amount}` para los 9 huecos; al cargar, los canales activos se limitan a la capacidad y los indices que superan el grosor actual (NBT antiguo de H6-F1 con 4 canales en 1x/2x) se conservan como **canales dormidos**: `dormantChannelCount()` los cuenta, no se borran, no se mezclan, no los ve la red/Jade/info como activos y se vuelven a guardar intactos (si la tuberia pasa a un grosor con mas canales, reaparecen en su indice). `FluidPortFilters` guarda filtros de extraccion/insercion por cara, `Ports`, `PortTiers`, `Modes`, `Disconnected`, `Priorities` y `Orders` como en las tuberias de items. La capacidad por canal es `PipeTier.fluidBufferAtThickness` (4 lotes de ciclo) con `normalizeThickness` que reconoce 1/2/4/8/16 sin aplastar el 16x a 8x: Cobre 1000/2000/4000/8000/16000, Hierro 2000/4000/8000/16000/32000, Oro 4000/8000/16000/32000/64000 y Netherita 8000/16000/32000/64000/128000 mB en 1x/2x/4x/8x/16x. El escalado de items usa `normalizeItemThickness` (1/2/4/8) y no cambia.
- **Red (`LiquidNetwork`):** misma arquitectura que `LineNetwork`: nodos `(ServerLevel, BlockPos)`, componentes con controlador/despachador, cache invalidada por cambios y eventos de chunk, mismo orden de nodos y tope de 4096 tubos. `undirectedNeighbors` une tuberias de liquidos del mismo tier **y** grosor, o a traves de `AdapterBlock` del mismo tier (nunca `PipeBlock` de items). `directedEdges` exige flecha `out` en la tuberia origen y `in` en la siguiente (o en la salida del Adaptador). `distances`/`directedDistances` miden en tubos; el grosor de red es el minimo del componente (incluido 8x-16x con Adaptador) y tambien fija los canales efectivos (`component.thickness.liquidChannels()`: 6 en 8x-16x, 1 en 1x-2x).
- **Caudal y presupuesto:** `PipeTier.fluidPerCycle()` base por canal (Cobre 250, Hierro 500, Oro 1000, Netherita 2000 mB/ciclo) x grosor normalizado (1/2/4/8/16; el 16x da Cobre 4000, Hierro 8000, Oro 16000 y Netherita 32000 mB/ciclo por canal); Oro mantiene ciclo natural de 5 ticks (mB/s = ciclo x4, resto x2). `FluidBudget` lleva un mapa por fluido: red y cada puerto tienen su propio tope `fluidPerCycleAtThickness(grosor de red)` y un conjunto `admittedFluids` con tope `maxFluids = grosor_red.liquidChannels()` que limita cuantos fluidos distintos pueden circular por ciclo (`admits(fluido)`), de modo que un Adaptador 1x-2x o 8x-16x limita caudal y canales efectivos al minimo sin mezclar. Cada fluido tiene su canal y presupuesto independiente, de modo que agua y lava salen a la vez cuando hay canales suficientes. `pumpSources` extrae de cada tanque fuente (enumerando fluidos distintos de `IFluidHandler.getFluidInTank`) respetando filtro de extraccion, `drain(...,SIMULATE/EXECUTE)` y hueco del canal; `flushPipe` entrega desde los canales a destinos validos (alcanzables por flechas, no el mismo tanque, filtro de insercion permite, `fill` simulado positivo) por prioridad/orden/distancia/hueco. En ciclo natural, primero vacia canales y luego bombea a los canales (el lote queda visible en Jade hasta el siguiente ciclo); `/linepipes run` en modo forzado hace un segundo vaciado con presupuesto nuevo para entregar en el acto.
- **Puertos, llave y filtros:** `PortItem` sobre `LiquidPipeBlock` instala el mismo item de puerto (`port`, `iron_port`, `gold_port`, `netherite_port`) solo si la cara toca un `IFluidHandler` (`LiquidPipeBlock.fluidFaceFor`/`hasFluidHandlerAt`); `PipeWrenchItem` gira flechas (`LiquidPipeBlock.setArrow`), quita puertos con Shift o alterna `Disconnected` (`LiquidPipeBlock.toggleManualConnection`). `LiquidPipeBlock.computeConnections` conecta a tanque solo con `hasPort(cara)` y capability `FLUID_HANDLER`, nunca a un cofre sin fluido. `FluidFilter` guarda ids de fluido (hasta 15, slots activos 3/6/9/15 segun tier), lista blanca/negra; `FluidUtil.getFluidContained` resuelve cubetas/contenedores. Clic derecho con contenedor sobre cara con puerto anade al filtro de extraccion (`in`) o insercion (`out`); `/linepipes fluidfilter`, `/linepipes mode`, `/linepipes arrow`, `/linepipes priority`, `/linepipes order` y `/linepipes port` funcionan sobre liquidos. `/linepipes capacityfluid <tier> <grosor>` y `/linepipes info` (red de liquidos, puertos, filtros y canales) diagnostican.
- **Tanque de prueba (`TestTankBlock`/`TestTankBlockEntity`):** `linepipes:test_tank`, 4 tanques independientes de 16 000 mB, `IFluidHandler` via `ForgeCapabilities.FLUID_HANDLER`, sin mezcla entre tanques, NBT `Tanks`, clic derecho con cubos con `FluidUtil.interactWithFluidHandler` y comandos `/linepipes tank fill|empty|info|get`. Modelo de marco y cristal azulados + icono, receta (4 hierro + 4 cristales + cubo), loot y tag.
- **Jade opcional:** `PipeDisplayData.build(LiquidPipeBlockEntity, state)` expone `Liquid`, `Tier`, `Thickness`, `ChannelCount`, `UsedChannels`, `ChannelCapacity`, `FluidPerCycle`, `FluidPerSecond`, `Channels` (indice, fluido, mB solo de canales activos 1..max) y `Ports`; `PipeJadeProvider` pinta metal, Tier y grosor, flujo y capacidad por canal, los canales del grosor con nombre de fluido y mB o «vacio», y estado `Canales en uso: X/max` y puertos. En 8x (6) y 16x (9) lista los canales ocupados y resume los vacios en una linea compacta (`linepipes.jade.liquid_empty_summary`, p. ej. `Canales vacíos: 3, 4, 5 (0/4000 mB)`) para no desbordar el HUD. `JadePlugin` registra el proveedor para `LiquidPipeBlockEntity`/`LiquidPipeBlock` ademas de los de items; el jar sigue sin clases `snownee.jade` y sin Jade el mod carga igual. `/linepipes jade <pos>` devuelve el mismo resumen con `Canales en uso: X/max`; `/linepipes info <pos>` muestra la red, filtros, `canales` efectivos, `Canales en uso: X/max` por tubo y, si los hay, cuantos dormidos conserva.
- **Supuestos:** los tanques deben exponer `IFluidHandler`; los filtros trabajan por id de fluido; el tanque de prueba es una utilidad de prueba incluida en el mod; los fluidos no se renderizan dentro del tubo (la ventana es azulada con gota), solo se muestran en Jade/comandos. NBT antiguo con 4 canales en 1x/2x: los canales sobrantes quedan dormidos y conservados en su indice, sin exponerse ni transferirse hasta que el grosor vuelva a tener esos canales. Los puertos de liquidos no tienen renderizador 3D propio en 1.2.0 (`PipePortRenderer` solo esta registrado para `PIPE_ENTITY` de items); no se anade uno nuevo en el ajuste de vidrio grande, la cara con puerto solo muestra el brazo de la carcasa con sus bocas rehundidas y no hay solape con el. Los canales internos se representan con tubos de textura azulada estatica y no con el fluido real (que sigue en Jade/comandos); no se anade BER ni se toca la red/NBT.


## Parche menor 1.2.0: modelos compartidos y modelo dinamico del cliente

Para evitar el OOM del cliente Forge con `-Xmx4G` durante el horneado inicial (`ModelBakery.bake -> MultiPart`), las 57 tuberias/Adaptador ya no tienen un modelo JSON por bloque, metal, etapa, direccion y sentido. Hay **98 plantillas** en `src/main/resources/assets/linepipes/models/block/geo/` (28 `item_{1x,2x,4x,8x}_core/arm_*`, 60 `liq_{2x,4x,8x,16x}_{core,arm_*,tip_*,flow_*}`, `wireless_core`, 7 `adapter_*`, `test_tank` y `proxy`): **1.214 elements, 4.982 caras, 329,9 KB**. Cada plantilla conserva exactamente los elements aprobados y usa texturas centinela (texturas reales existentes del mod); `assets/linepipes/model_bindings.json` enlaza cada bloque con su tipo (`pipe`, `wireless`, `liquid1`, `liquid_bundle`, `adapter`), geometria, ranuras y paletas (metal, etapa de oxidacion o tier inalambrico).

Los 57 bloques dinamicos usan un blockstate proxy de una sola variante (`{"variants":{"":{"model":"linepipes:block/geo/proxy"}}}`); el tanque apunta a `geo/test_tank`. Son **58 blockstates y 58 referencias** (antes 1.516). Las propiedades de blockstate, IDs, estados posibles, recetas, loot, textos, `VoxelShape` (`LiquidPipeBlock.bundleParts()`, `BUNDLE_BULGE = 0.02F`) y logica de servidor/NBT/red no cambian.

**Cliente:** `ClientSetup` registra `ModelEvent.RegisterAdditional` (hornea una vez las 96 plantillas referenciadas: 4.940 quads) y `ModelEvent.ModifyBakingResult` (`DynamicPipeModels.install`): sustituye el modelo de cada estado por un `DynamicPipeBakedModel` por bloque (un `IDynamicBakedModel` con `RenderType.cutout()`) y asigna un grupo de modelo unico a los 620.852 estados enlazados. `DynamicPipeBakedModel` compone nucleo + brazos + tapas + overlay de flujo segun el `BlockState` con la misma semantica que el antiguo multipart, retexturiza los quads de las plantillas por paleta (UV remapeada de la textura centinela a la real), gira 180 grados la UV de la ranura `side` para el sentido `in` y rota los quads de flujo (`y=90/180/270`, `x=180`) segun eje y sentido, con cache perezosa por componente/variante. `PipeModelBindings` lee `model_bindings.json` del jar. No se crea ningun `MultiPartBakedModel` por estado.

**Generadores:** `tools/onex_geometry.json` guarda la geometria canonica 1x; `gen_assets.py` (7 plantillas 1x), `gen_thickness.py` (21 escaladas), `gen_wireless.py` (`wireless_core`), `gen_adapter.py` (7), `gen_liquid.py` (60 carcasas + tanque + proxy) escriben plantillas, blockstates proxy y enlaces usando `tools/model_templates.py`; `gen_tiers.py`, `gen_netherite.py` y `gen_copper_oxidation.py` solo aportan texturas/paletas/recetas/idiomas. Los 1.020 JSON obsoletos se eliminaron. `check_models.py` impone <150 JSON en `models/block`, <3.073 elements, <4.000 KB y <=1.516 referencias, ademas de comprobar plantillas, centinelas, enlaces, blockstates proxy, geometria, iconos, texturas e idiomas. Ver `CHANGELOG.md` para la tabla antes/despues y las mediciones de cliente.


## Hito 7 – Fixes H7-F1..F5 (mismo 1.2.0)

- **F1 – Ender unificada:** `LinePipes` registra solo `wireless_line_pipe_t1..t5` (sin prefijo de metal); `WirelessPipeBlock.ENDER_TIER = PipeTier.NETHERITE` documenta la velocidad de una red solo Ender (32 items/ciclo, 64/s). `LineNetwork` usa `belongsToTier` para tratar las tuberías Ender como miembros de la red del metal físico al que están unidas (velocidad y reglas del metal: Cobre con oxidación, Hierro Round-Robin, Oro impulso 5 ticks, Netherita) y `computeEnderTier` impide mezclar metales: si una red Ender toca a la vez metales distintos no despacha red propia y cada metal la ve por separado. `PipeBlock.physicallyCompatible` (mismo grosor y metal, o Ender con cualquier metal) gobierna conexiones y desconexión manual. `LegacyRegistryAliases` remapea los 15 ids de bloque/item con metal al tier equivalente; `WirelessLinks` enlaza cualquier par T1..T5 con alcance efectivo mínimo y conserva NBT `WirelessPeer` (`Dimension`, `Pos`, `Tier`, `Range`). `gen_wireless.py` genera 5 bloques, plantilla `wireless_core` + brazos `item_1x`, texturas Ender genéricas, iconos, cadena de 5 recetas (T1 `line_pipe` + cristal/Perla; T2 Perlas; T3 Ojos+Perlas; T4 Ojos; T5 Obsidiana+Ojos), loot, tag y textos. `PipeDisplayData`/`PipeJadeProvider` muestran Ender sin metal.
- **F2 – Puerto con forma y hit-test:** `PipePortShapes` replica `COLLARS`/`BANDS` escaladas perpendicularmente por grosor, con cache LRU de 512 entradas por familia; `PipeBlock`/`LiquidPipeBlock` unen esa máscara a `getShape` y `getCollisionShape`, y `LinePipes.pipeProperties` usa `.dynamicShape()` para que Minecraft no cachee la forma base sin puertos. `PipeBlockEntity`/`LiquidPipeBlockEntity` exponen `portMask()` y sincronizan (`refreshVisualState`, `getUpdateTag`/`getUpdatePacket`). `PipeHitTest` convierte el punto de `BlockHitResult`/`UseOnContext` a píxeles locales 0..16 y devuelve `CORE`, `ARM` o `PORT` con dirección (puerto > brazo conectado > núcleo) usando las mismas cajas que las formas. Comandos de diagnóstico `/linepipes shape` y `/linepipes hit`.
- **F3 – Puerto contra cofre/tanque:** `PortItem.useOn` deriva bloques no-tubería a `useOnAdjacentInventory`: exige Shift, valida `ITEM_HANDLER` (tubería de items/Ender) o `FLUID_HANDLER` (tubería de líquidos) en la cara pulsada e instala en `clickedPos.relative(clickedFace)` con cara `clickedFace.getOpposite()`, reutilizando `installOnPipe`/`installOnLiquidPipe` (installPort, consumo, sonido, mensajes, pantalla). Sin tubería compatible, handler o con puerto ya instalado no consume. La regla v0.8.4 (`hasPort` para conectar contenedores) y la instalación directa no cambian.
- **F4 – Llave por parte apuntada:** `PipeWrenchItem` usa `PipeHitTest`. En puerto: clic normal alterna modo efectivo Extracción(in) ↔ Inserción(out) con `setArrow`, limpiando antes `PortMarks` (prioridad en `effectiveMode`); un puerto pausado `off` conserva el giro de flecha sin reactivarse; Shift quita el puerto y devuelve su item. En brazo: clic normal gira flecha, Shift desconecta/reconecta con `toggleManualConnection`. En núcleo: Shift sobre la cara de una cara desconectada sin brazo la reconecta; el resto conserva `targetArm`/`portTarget`/`nearestPort` como respaldo. Igual en líquidos con `LiquidPipeBlockEntity.effectiveMode`/`setArrow`/`toggleManualConnection`.
- **F5 – Formas en direcciones reales:** `PipeBlock` indexa `parts[1 + Direction.X.ordinal()]` (antes `parts[1..6]` secuenciales desalineados con los bits de `Direction.ordinal()`); `LiquidPipeBlock.bundleParts` ya lo hacía. Las formas de selección y colisión son núcleo + un brazo por cara conectada + puertos en su dirección real para items 1x-8x, Ender y líquidos 1x-16x; `PipeHitTest.coreBox/armBox` reproducen esas cajas (incluidas carcasas de líquidos con labio 0.02 px) y `installedPortFor`, `inventoryFaceFor`, `LiquidPipeBlock.fluidFaceFor` y los `use()` consultan el hit-test antes de las heurísticas de respaldo.
