# LinePipes

Prototipo de tuberías con **despacho de items** para Forge 1.20.1 (47.4.10).
Una red no solo mueve cosas: decide a qué estación de la línea va cada item.
Las flechas de cada brazo marcan el sentido del flujo y cada **puerto de conexión** es un item aparte que se instala en el tubo y tiene interfaz con filtros.

Versión actual: **1.2.0** (historial en [CHANGELOG.md](CHANGELOG.md)).

## Tiers (0.7.0)

| Tier | Tubería | Puerto | Velocidad | Slots de filtro |
|---|---|---|---|---:|
| Cobre | `linepipes:line_pipe` | `linepipes:port` | 2 ítems/s (1 por ciclo) | 3 (1×3) |
| Hierro | `linepipes:iron_line_pipe` | `linepipes:iron_port` | 8 ítems/s (4 por ciclo) | 6 (2×3) |
| Oro | `linepipes:gold_line_pipe` | `linepipes:gold_port` | 32 ítems/s (16 por ciclo) | 9 (3×3) |
| Netherite | `linepipes:netherite_line_pipe` | `linepipes:netherite_port` | 64 ítems/s (32 por ciclo); 512 ítems/s en 8x | 15 (3×5) |

Desde la 1.0.0 cada metal tiene cuatro grosores (`1x` Normal, `2x` Ancha, `4x` Enorme y `8x` Colosal) con bloque e ítem propios (`line_pipe_2x`, `iron_line_pipe_8x`, etc.); la tabla de capacidades por grosor y el buffer interno están en la sección de H4-F1 más abajo.

- Solo se conectan tuberías del **mismo tier**; las líneas paralelas de tiers distintos no se mezclan. Cada red conectada tiene un tier y reparte su presupuesto por ciclo en round-robin entre sus puertos de extracción activos.
- Cualquier puerto se instala en cualquier tubería: la transferencia siempre queda limitada por el **tier más bajo** entre la red (tubería), el puerto fuente y el puerto destino. Un puerto de cobre en tubería de netherita mueve como máximo 1 por ciclo; un puerto de hierro en tubería de oro, 4 por ciclo.
- El puerto instalado en una cara no se reemplaza: si intentas poner otro encima, avisa y conserva el tier y los filtros actuales. Para cambiarlo, retíralo primero (agachado con la mano vacía o con la llave agachada) y se devuelve el ítem de su tier.

## Uso rápido

1. Forge 1.20.1 en el launcher, jar dentro de `mods`.
2. Coloca la tubería del tier que quieras (`Tubería de línea` de cobre, hierro, oro o netherita) pegada a la fuente y a las estaciones. Dos tuberías de distinto tier pegadas no se conectan.
3. **Flechas = sentido del flujo y modo del puerto.** Cada brazo lleva una flecha: `in` apunta hacia la unión (el objeto entra por ese brazo) y `out` apunta hacia fuera (el objeto sale por ese brazo). Un objeto solo pasa de un tubo a otro si las dos flechas de la unión continúan el mismo sentido. Desde la 0.8.3 la tubería nace orientada según se coloca: el brazo que toca el bloque anterior (una tubería del mismo tier o un inventario) arranca en `in` y el resto en `out`; si se coloca contra algo que no conecta (piedra, aire, otro tier), las seis nacen en `out`. En una cara con puerto instalado la flecha también fija el modo: **`in` = Extracción** (saca del inventario al tubo, banda ámbar si está activo) y **`out` = Inserción** (mete del tubo al inventario, banda azul si está activo); pausado se ve gris con aspa. Con la `Llave de tubería` (`linepipes:pipe_wrench`, pestaña LinePipes en creativo) haz clic derecho en un brazo para girar su flecha (`out` → `in` → `out`) y cambiar el modo al instante.
   - Línea recta de oeste a este: brazos **oeste en `in`** y brazos **este en `out`** en todos los tubos. El brazo oeste del primer tubo (junto a la fuente) saca de la fuente y el último brazo que toca la estación mete en ella. Al colocar tuberías una tras otra contra la anterior, cada nueva ya nace con el brazo oeste en `in` y el este en `out`, así que la línea recta queda lista sin girar flechas a mano; los cambios de vecinos posteriores no reorientan esas flechas.
   - Para invertir el sentido, gira las flechas al oeste (`out` en el brazo oeste, `in` en el este).
   - **Desconectar una cara a mano (`Shift + clic derecho` con la llave):** si la cara objetivo tiene un puerto instalado, la llave lo quita como siempre y devuelve su ítem; si no tiene puerto y al otro lado hay otra tubería del mismo tier, desconecta o reconecta esa cara y la opuesta a la vez. La cara desconectada queda con `CONNECTIONS=false`: se oculta su brazo y no pasa flujo por ahí, y sigue desconectada aunque cambien los vecinos, al recargar el chunk o tras recargar el mundo (`Disconnected` en NBT). Repetir `Shift + clic derecho` sobre esa cara la reconecta. La reconexión manual solo aplica entre tuberías: una cara hacia un contenedor sin puerto nunca se conecta con la llave (`CONNECTIONS=false`, sin brazo, sin socket y sin hitbox); para conectarla hay que instalar un puerto.
4. **Puertos de conexión (`linepipes:port`, `iron_port`, `gold_port`, `netherite_port`, item aparte de la tubería).** La regla de la 0.8.4 es directa: **sin puerto, una tubería no se conecta a un contenedor con inventario**; solo se conecta con otras tuberías del mismo tier y con contenedores a través de un puerto instalado. Sin puerto no hay brazo, ni socket oscuro, ni hitbox de brazo hacia el contenedor, y `LineNetwork` no ve esa cara. Con el Puerto de conexión en la mano, haz clic derecho en una tubería que toque un cofre, barril o máquina:
   - Se instala en la cara que toca el inventario (si esa cara está oculta, en la cara con inventario más cercana al punto pulsado), gasta 1 puerto en supervivencia, suena y abre la pantalla del puerto. Al instalarlo, la cara pasa de inmediato a `CONNECTIONS=true` (se ven puerto, brazo y socket), se limpia cualquier marca `Disconnected` de esa cara y se invalida la caché de red; vale igual para el ítem y para `/linepipes port ... install`. Se puede instalar cualquier tier de puerto en cualquier tier de tubería; la velocidad efectiva es el mínimo entre tubería y puerto.
   - Si la cara ya tiene un puerto, la instalación se rechaza con un mensaje claro: no gasta el ítem ni pisa el tier o los filtros existentes.
   - **Quitar el puerto:** agachado y clic derecho con la mano vacía o con la `Llave de tubería` sobre la tubería con puerto. Devuelve 1 puerto de su tier al inventario del jugador (y solo cae al suelo si el inventario está lleno); los objetos de sus filtros caen al suelo. Al quitarlo, si el vecino es un contenedor la cara vuelve sola a `CONNECTIONS=false` (desaparecen brazo, socket y puerto) y se invalida la red. Si la cara/brazo objetivo de la llave agachada no tiene puerto, la llave no quita nada y, entre tuberías, alterna la desconexión manual de esa cara (ver punto 3). Si rompes la tubería en supervivencia caen exactamente los ítems de puerto de cada tier instalado y sus filtros; en creativo no cae nada.
   - **Romper la tubería:** caen sus puertos instalados y los objetos de todos sus filtros.
   - **Abrir la interfaz:** con la **mano vacía**, clic derecho en una tubería con puerto instalado (se abre el puerto más cercano al punto pulsado, o el de la cara pulsada si tiene puerto). Si el tubo no tiene ningún puerto, avisa de que hay que instalar uno.
   - **Una sola pantalla según el modo de la cara:** con la flecha en `in` se abre la vista **Extracción** (indicador «Modo: Extracción», botón `Extraer: Sí/No`, `Lista blanca`/`Lista negra`, `Metadatos: Sí/No` y la cuadrícula del filtro de extracción). Con la flecha en `out` se abre la vista **Inserción** (indicador «Modo: Inserción», botón `Insertar: Sí/No`, lista, metadatos, controles `-`/`+` de **Prioridad** y **Orden** y la cuadrícula del filtro de inserción). Nunca se mezclan las dos columnas.
   - **Cuadrícula del tier:** el puerto de cobre muestra 1×3 (3 slots), hierro 2×3 (6), oro 3×3 (9) y netherita 3×5 (15), siempre centrada y limpia; los slots sobrantes de un puerto de tier menor no se ven ni se usan.
   - **Encabezado, tier y velocidad efectiva:** el subtítulo muestra el tier del puerto y su velocidad efectiva (`min(tier de la tubería, tier del puerto)`, en ítems/s); debajo va la cara del tubo y el inventario conectado (Cofre, Horno, Barril, Tolva, etc.). Los textos largos se recortan con `...` sin solaparse en `en_us`, `es_es` y `es_mx`.
   - **Shift-clic a filtros:** con shift-clic en un objeto de tu inventario se coloca 1 objeto real como entrada en la primera casilla libre de la cuadrícula visible del modo activo, sin duplicar ni perder nada. Si esas casillas están llenas no se usa el filtro oculto del otro modo ni slots fuera del tier. Shift-clic en una casilla de filtro devuelve su objeto al inventario.
   - **Prioridad y orden en pantalla (modo Inserción):** los botones `-` / `+` ajustan la **Prioridad** y el **Orden** de esa cara entre 0 y 99. El valor se ve en pantalla, se guarda en el bloque, invalida la caché de red y es el mismo que usan `/linepipes priority` y `/linepipes order`.
   - `Lista blanca` / `Lista negra`: con lista blanca solo pasan los objetos de la lista; con lista negra se bloquean los de la lista. Lista vacía = sin filtro (pasa todo).
   - `Metadatos: No/Sí`: en No el filtro compara solo el tipo de objeto (cualquier variante vale); en Sí exige también los mismos datos del objeto (nombre, encantamientos, daño, NBT).
   - Casillas de filtro del modo activo (3, 6, 9 o 15 según el tier): arrastra un objeto a una casilla para añadirlo; clic en la casilla lo devuelve. El filtro de extracción decide qué puede salir de ese inventario; el de inserción, qué puede entrar en él. Ambos filtros se guardan por separado en el bloque: al cambiar de modo con la llave y volver atrás no se pierde ninguno.
   - Si cambias el modo (o pausas/activas el puerto) desde la pantalla, se quita cualquier marca antigua del marcador de puerto en ese inventario: la interfaz manda.
5. **Marcador de puerto (atajo opcional).** El `Marcador de puerto` (`linepipes:port_marker`, pestaña LinePipes) sigue funcionando: clic derecho en un cofre, barril o máquina cicla sin marca → Entrada → Salida → sin marca. Entrada deja el puerto solo en modo extraer y Salida solo en modo insertar; la flecha sigue decidiendo si el objeto entra o sale físicamente. Solo afecta a caras que además tengan un puerto instalado.
6. El ritmo de fábrica es **un ciclo cada medio segundo (10 ticks)** por red. El presupuesto por ciclo y la velocidad dependen del tier de la tubería: cobre 1 (2/s), hierro 4 (8/s), oro 16 (32/s) y netherita 32 (64/s), siempre limitado por el tier de los puertos fuente y destino. El presupuesto se comparte en round-robin entre los puertos de extracción activos.
7. Afina con comandos:

```
/linepipes arrow 1 100 0 west in
/linepipes port 1 100 0 west install copper
/linepipes port 2 100 0 south install iron
/linepipes port 1 100 0 west extract blacklist
/linepipes port 1 100 0 west extract meta on
/linepipes port 1 100 0 west extract add minecraft:copper_ingot
/linepipes port 2 100 0 south insert whitelist
/linepipes port 2 100 0 south insert add minecraft:iron_ingot
/linepipes port 2 100 0 south remove
/linepipes info 1 100 0
/linepipes capacity netherite 8
/linepipes run 1 100 0
/linepipes capacityfluid iron 2
/linepipes fluidfilter 41 120 30 east insert add minecraft:water
/linepipes fluidfilter 41 120 30 west extract add minecraft:lava_bucket
/linepipes tank fill 40 120 30 minecraft:water 2000
/linepipes tank info 42 120 30
/linepipes jade 41 120 30
```

También existen `/linepipes mode`, `/linepipes priority`, `/linepipes order` (mismos valores que los botones de la pantalla del puerto), `/linepipes filter` (reglas por etiqueta o mod), `/linepipes mark` y `/linepipes recipes`. En `/linepipes mode`, `pull` deja la cara activa con flecha `in` y `push` la deja activa con flecha `out`; `auto` la deja activa según la flecha actual y `off` la pausa. Los comandos de filtro `port ... extract|insert` exigen que la cara tenga un puerto instalado y siguen funcionando para ambos filtros aunque no sea el modo visible.

## Aspecto

Desde la 0.8.0 la tubería tiene estilo Thermal/Pipez: un marco metálico del tier (cobre, hierro, oro o netherita) con postes, rieles y bridas, y una ventana de vidrio al centro de la unión y en cada brazo. Desde la 0.8.1 esa ventana es de cristal transparente estilo vanilla (`minecraft:cutout` en los 52 modelos): se ve a través de ella, con borde fino azul claro, destellos diagonales y la flecha legible en blanco/gris con contorno oscuro. Desde la 0.8.2 la tubería es más delgada (~5 px totales con marco): postes exteriores en 5.45..10.55, vidrio del núcleo `[6,6,6]`..`[10,10,10]`, brida del brazo 5.35..10.65 y collar, banda y boca del puerto reducidos en proporción (collar 5.15..10.85, banda 4.85..11.15, boca 5.10..10.90). El extremo del brazo lleva tapa de vidrio con borde metálico en la plantilla, pero en la union entre dos tuberias conectadas no se dibuja la tapa interna y las caras laterales recortan 1 texel del borde claro en el extremo exterior (H8-F7): la union queda continua, sin placa blanca/azul palido ni z-fighting; una cara desconectada a mano solo muestra la ventana transparente del nucleo. Cada brazo conserva su flecha en las cuatro caras laterales. En inventario y mano, las 4 tuberías usan sus iconos propios de 16×16 (`textures/item/*_line_pipe.png`) con modelo `minecraft:item/generated`. La colisión y la selección siguen la nueva geometría: desde la 0.8.2 el núcleo y el eje transversal de los brazos usan 5.45..10.55 (antes 5..11). Desde la 0.8.3 las bandas de los puertos y los brazos de vidrio llevan un triángulo puro (sin palito): la banda de extracción dibuja un triángulo oscuro `#4a2c10` sobre ámbar apuntando a `v0` (del cofre a la tubería) y la de inserción otro `#0f304c` sobre azul apuntando a `v1` (de la tubería al cofre); los cuatro brazos usan el mismo triángulo blanco/gris con contorno `#1b2630` sobre el vidrio cutout, con la punta hacia `v0`, igual que en 0.8.1. Los modelos, UV, blockstates, `PipePortRenderer` y la tabla `k` de 0.8.2 no cambian. Las flechas nacen orientadas según se coloca la tubería (o todas en `out` si el bloque anterior no conecta), se giran a mano con la llave de tubería para dirigir el flujo y, en caras con puerto, cambiar entre extracción (`in`) e inserción (`out`); además, `Shift + clic derecho` con la llave desconecta o reconecta una cara sin puerto (y la opuesta de la tubería vecina del mismo tier) guardándola en `Disconnected`. El puerto de conexión es una brida de cobre con cuatro tornillos y boca oscura; cuando está instalado se dibuja sobre la cara del tubo que toca el inventario como un collar de cobre con una banda indicadora: **ámbar** para extracción activa, **azul** para inserción activa y **gris** con aspa cuando está pausado. Cada puerto se dibuja en su cara geométrica exacta (tabla por `Direction`, sin depender del orden de los enum). Desde la 0.8.2 la banda indicadora rota sus cuatro caras laterales con `drawBandBox(..., Direction port)` para que la flecha siga el eje del tubo: extracción del cofre a la tubería e inserción al revés; las tapas conservan su mapeo. Desde la 0.8.4 una cara que toca un inventario sin puerto instalado no se dibuja como brazo: queda oculta (sin brazo, sin socket oscuro y sin hitbox de brazo); el brazo, el socket y el collar aparecen juntos al instalar el puerto en esa cara. El estado visual lo dibuja un renderizador de la entidad del bloque (sin propiedades nuevas en el blockstate) y se sincroniza con el servidor al instalar, quitar, girar la flecha con la llave o cambiar el modo (por interfaz, marcador o comandos) y al recargar el mundo.

## Propiedades especiales por metal (0.9.0)

- **Cobre (T1):** se oxida con el tiempo en cuatro etapas visuales (`none`, `exposed`, `weathered`, `oxidized`). Cada etapa alarga el ciclo de la red: 10, 20, 40 y 80 ticks (2 → 1 → 0.5 → 0.25 ítems/s en 1x). Se puede **encerar con panal de abeja** (clic derecho con `minecraft:honeycomb`) para congelar la oxidación en la etapa actual. Tope de capacidad: 32 ítems/s en grosor 8x (la capacidad por grosor queda preparada para H4).
- **Hierro (T2):** **Round-Robin** entre todas las salidas válidas de un cruce. En cada turno sale un objeto hacia la siguiente salida válida; si una salida se llena, se desconecta o deja de aceptar el objeto, se salta sin perder el turno. Cuando vuelve, se reincorpora en su posición del anillo y recibe lo mismo que las demás, sin acaparar. El turno se guarda en NBT (`RoundRobinTurn`) de la tubería que despacha la red. La **Prioridad** y el **Orden** de los puertos de Inserción deciden el orden del anillo (prioridad mayor primero, orden menor primero, desempate por posición y cara), pero no dan más turnos: todas las salidas válidas reciben la misma cantidad. Los demás metales conservan el enrutamiento por puntaje (llenar una estación antes de pasar a la siguiente).
- **Oro (T3):** **impulso de velocidad** estilo BuildCraft: el presupuesto sigue siendo 16 ítems/ciclo (32 ítems/s nominales), pero la red de Oro despacha cada **5 ticks** en vez de 10, así que su caudal natural es el doble: **64 ítems/s** (4 ciclos por segundo). Se mide contando objetos movidos por tiempo natural en `/linepipes info` (que muestra el impulso x2); los ciclos forzados con `/linepipes run` siguen moviendo 16 por ciclo.
- **Netherite (T4):** **indestructible por explosiones** (resistencia 1200, como obsidiana/netherita; el jugador sí la rompe con pico). Capacidad desde 64 ítems/s en 1x: 1x=64, 2x=128, 4x=256 y 8x=512 ítems/s (32, 64, 128 y 256 ítems/ciclo). No hay tope fijo de 64: `LineNetwork.freeSpaceFor` respeta dinámicamente `IItemHandler.getSlotLimit(slot)` y `ItemStack.getMaxStackSize()`, así que funciona con mods de stacks grandes (Bigger Stacks).

## Grosores exponenciales y buffer interno (H4-F1, 1.0.0)

Cada metal tiene cuatro grosores: **`1x` Normal**, **`2x` Ancha**, **`4x` Enorme** y **`8x` Colosal**, cada uno con su bloque e ítem propios (`<pipe>_2x`, `<pipe>_4x`, `<pipe>_8x`; los ids originales de 1x no cambian y los mundos de v0.9.0 cargan como 1x). El ancho 3D del tubo, su caja de colisión y los collares/bandas/bocas de los puertos crecen con el grosor (5,45..10,55 → 4,40..11,60 → 3,20..12,80 → 1,70..14,30). Sin Adaptador, dos tuberías de distinto grosor **no se conectan** directamente aunque sean del mismo metal.

| Metal | 1x (Normal) | 2x (Ancha) | 4x (Enorme) | 8x (Colosal) |
|---|---|---|---|---|
| Cobre | 1/ciclo · 2 ítems/s | 4/ciclo · 8 ítems/s | 16/ciclo · 32 ítems/s | 16/ciclo · 32 ítems/s (tope 32/s) |
| Hierro | 4/ciclo · 8 ítems/s | 8/ciclo · 16 ítems/s | 16/ciclo · 32 ítems/s | 32/ciclo · 64 ítems/s |
| Oro (impulso x2, ciclo 5 ticks) | 16/ciclo · 64 ítems/s | 32/ciclo · 128 ítems/s | 64/ciclo · 256 ítems/s | 128/ciclo · 512 ítems/s |
| Netherita | 32/ciclo · 64 ítems/s | 64/ciclo · 128 ítems/s | 128/ciclo · 256 ítems/s | 256/ciclo · 512 ítems/s |

Los puertos se escalan con el grosor de la red (el mínimo entre red, puerto fuente y puerto destino sigue mandando). Cada propiedad especial se mantiene: Cobre se oxida y se encera con panal, Hierro conserva el Round-Robin, Oro mantiene el impulso x2 y Netherita su resistencia a explosiones y su tabla 64/128/256/512 ítems/s. `LineNetwork.freeSpaceFor` sigue respetando `IItemHandler.getSlotLimit(slot)` e `ItemStack.getMaxStackSize()` sin tope fijo de 64 (Bigger Stacks).

**Buffer interno tipo tolva, sin GUI:** cada bloque/cola de tubería retiene ítems en un buffer interno cuya capacidad crece con el grosor: **4 / 8 / 16 / 32 ítems por bloque** en 1x / 2x / 4x / 8x. El despacho extrae primero del inventario fuente al buffer de la tubería y entrega al destino; si el destino solo tiene hueco para parte del lote, el sobrante queda retenido en el buffer y sale en los siguientes ciclos antes de extraer carga nueva. El buffer se guarda en NBT (`Buffer`), sobrevive a guardar/recargar y a descargar/recargar el chunk, **no abre ninguna GUI** y al romper la tubería en supervivencia suelta exactamente su contenido al suelo sin duplicar ni perder ítems (en creativo, como los puertos y filtros, no suelta nada).

**Recetas por grosor (más material al subir):** 1x usa 4 lingotes (o 4 netheritas) y rinde 2; 2x usa 8 lingotes alrededor de 1 tubería 1x del mismo metal y rinde 2; 4x usa 8 lingotes alrededor de 1 tubería 2x y rinde 1; 8x usa 8 lingotes alrededor de 1 tubería 4x y rinde 1. El coste equivalente por tubería crece 2 → 5 → 13 → 21 lingotes. Nombres distinguibles por grosor en `en_us`, `es_es` y `es_mx`; iconos de ítem propios y 28 plantillas de bloque `item_*` compartidas (antes 364 modelos; ver «Modelos compartidos»).

## Integración opcional con Jade (H4-F2, 1.0.0)

Jade es **opcional**: LinePipes compila contra Jade **11.13.1+forge** para Forge 1.20.1 solo con `compileOnly` (repositorio Maven de Modrinth), el jar de Jade **no se empaqueta** y ninguna clase del núcleo lo referencia. Sin Jade el mod carga y funciona exactamente igual, sin errores ni avisos de clases faltantes. Con Jade instalado, su escaneo descubre el plugin `@WailaPlugin` de LinePipes (proveedor de datos en servidor + componente de bloque en cliente) y al mirar una tubería el HUD muestra:

- **Metal y grosor:** por ejemplo «Metal: Cobre · Grosor: 2x (Ancha)».
- **Capacidad:** ítems por ciclo e ítems/s efectivos en régimen natural (con el impulso x2 del Oro y la ralentización por oxidación del Cobre).
- **Estado:** en Cobre la etapa de oxidación (`ninguna`, `expuesta`, `desgastada`, `oxidada`) y si está encerada con panal; en Hierro, Oro y Netherita, estado activa y puertos instalados.
- **Buffer interno:** ocupación y capacidad, por ejemplo «Buffer interno: 5/8 ítems».

`/linepipes jade <pos>` muestra ese mismo contrato de datos (y si Jade está cargado) para diagnóstico y pruebas. La verificación visual con el mod real de Jade en `runClient` la hace mine en la QA.

## Adaptador universal entre grosores (H4-F3, 1.0.0)

El **Adaptador de tubería** (`linepipes:adapter`, bloque e ítem) conecta tuberías de **distinto grosor del mismo metal**: 1x con 2x, 2x con 4x, 4x con 8x o cualquier combinación, incluso encadenando Adaptadores. Se coloca entre ambos tramos; sus tetones se dibujan en las caras que tocan una tubería o otro Adaptador. **Sin Adaptador, dos tuberías de distinto grosor no se conectan directamente** aunque sean del mismo metal y estén pegadas.

- **Caudal del tramo más lento:** la red que atraviesa un Adaptador usa el **grosor mínimo** de todas sus tuberías como tope. Por ejemplo, Hierro 1x + Adaptador + Hierro 2x forma una red de grosor 1x (4 ítems/ciclo, 8 ítems/s), no de 8/ciclo; Netherita 4x + Adaptador + Netherita 8x rinde como 4x (128 ítems/ciclo, 256 ítems/s). `/linepipes info` muestra el grosor efectivo de la red.
- **Solo el mismo metal:** el Adaptador **no mezcla metales**. Si un Cobre y un Hierro tocan el mismo Adaptador, cada red solo lo atraviesa entre tuberías de su propio metal y nunca hay transferencia entre ellos.
- **Sin puerto no hay contenedor:** el Adaptador no tiene entidad de bloque, ni puerto, ni GUI; no se conecta a cofres, barriles o máquinas. La regla de v0.8.4 sigue igual: una tubería solo conecta a un inventario a través de un puerto instalado en esa cara.
- **Receta:** 4 lingotes de hierro alrededor de 1 vidrio rinde 2 Adaptadores. Tiene modelo, icono, loot table propio, tag de pico y nombres en `en_us`, `es_es` y `es_mx`.

## Tuberías Ender con Perla de Ender (H5-F1, unificadas en H7-F1)

Las **tuberías Ender** (`linepipes:wireless_line_pipe_t1`..`t5`) son una sola familia sin metal que transporta ítems sin tubería física entre dos extremos enlazados. Conservan el **grosor 1x**, el buffer interno de 4 ítems, los puertos instalables, las flechas y los filtros. Su tier **T1..T5 aumenta el alcance de la señal, no el grosor lineal** (5 bloques e ítems).

| Tier | Alcance | Medida |
|---|---|---|
| T1 | mismo chunk | 1×1 chunks |
| T2 | 3×3 chunks | ±1 chunk respecto al extremo |
| T3 | 5×5 chunks | ±2 chunks respecto al extremo |
| T4 | toda la dimensión | sin límite de distancia en la misma dimensión |
| T5 | interdimensional | cualquier dimensión (Overworld, Nether, End…) |

- **Emparejamiento del enlace (1:1):** con una **Perla de Ender** (`minecraft:ender_pearl`), clic derecho en el extremo A y luego clic derecho en el extremo B (cualquier par T1..T5). Agachado + clic derecho con perla desenlaza. También `/linepipes wireless link <posA> <posB> [dimB]`, `/linepipes wireless unlink <pos>` e `/linepipes wireless info <pos>`. Un extremo solo tiene una pareja; ambos chunks deben estar cargados para crear el enlace.
- **Alcance efectivo y chunks:** el menor tier de los dos extremos. Si el destino queda fuera de alcance el enlace queda `out_of_range`; si un chunk extremo está descargado queda `chunk_unloaded`, no hay transferencia y nunca se fuerza la carga. Al recargar, el NBT `WirelessPeer` (`Dimension`, `Pos`, `Tier`, `Range`) se reanuda solo.
- **Velocidad, filtros y conexiones físicas:** una red solo Ender usa la velocidad Ender documentada (`PipeTier.NETHERITE`: 32 ítems/ciclo, 64/s) con los mismos filtros, prioridad, orden y flechas de `LineNetwork`; los puertos conservan su tier y límite. La tubería Ender conserva las conexiones físicas con tuberías 1x de cualquier metal: la red mantiene la velocidad y reglas de ese metal (Cobre, Hierro, Oro o Netherita) y nunca mezcla metales distintos en una misma red. `LegacyRegistryAliases` migra los antiguos ids con metal al mismo tier sin metales.
- **Aspecto, recetas e idiomas:** marco Ender violáceo + ventana de vidrio con perla interior de 1..5 puntos dorados según tier; 1 plantilla `wireless_core` + brazos `item_1x` compartidos, 5 enlaces de bloque, iconos 16×16, blockstates proxy, loot, tag y nombres en `en_us`, `es_es` y `es_mx`. Cadena de 5 recetas: T1 = 4 cristales + 4 Perlas alrededor de `linepipes:line_pipe`; T2 = 8 Perlas alrededor de T1; T3 = 4 Ojos + 4 Perlas alrededor de T2; T4 = 8 Ojos alrededor de T3; T5 = 4 Obsidianas + 4 Ojos alrededor de T4.
- **Jade opcional:** `compileOnly` 11.13.1+forge sin clases Jade en el jar; muestra `Ender · Range tier`, capacidad, enlace, estado y buffer. `/linepipes jade <pos>` expone el mismo contrato y `/linepipes wireless info <pos>` el estado del enlace.

## Modelos compartidos y cliente dinámico (parche menor 1.2.0)

Las tuberías y el Adaptador ya no guardan un JSON por bloque, metal, etapa, dirección y sentido: hay **98 plantillas** en `assets/linepipes/models/block/geo/` (1.214 elements, 4.982 caras, 329,9 KB) con texturas centinela y **57 bloques dinámicos** enlazados en `assets/linepipes/model_bindings.json`. Cada bloque usa un blockstate proxy de una sola variante (**58 blockstates, 58 referencias**; antes 1.020 modelos y 1.516 referencias). El cliente hornea una vez las plantillas (96 referenciadas, 4.940 quads) mediante `ModelEvent.RegisterAdditional` y, en `ModelEvent.ModifyBakingResult`, instala un `DynamicPipeBakedModel` por bloque (`IDynamicBakedModel`, `minecraft:cutout`) que compone núcleo, brazos, tapas y overlays de flujo según el `BlockState` —igual que el antiguo multipart— retexturizando por paleta y girando la UV de la flecha `in` y los overlays de flujo; así se evita crear un `MultiPartBakedModel` con predicados por cada uno de los 620.852 estados posibles, que causaba el OOM del cliente con `-Xmx4G`. La geometría, aspecto, iconos, propiedades de blockstate, IDs, recetas, `VoxelShape`, NBT y redes no cambian. Verificado con el cliente real Forge 1.20.1-47.4.10 + Jade 11.13.1 en `-Xmx4G` y `-Xmx3G` (sin OOM, sin texturas faltantes; detalle en `CHANGELOG.md` y `docs/LINE PIPES - PRUEBA.md`).

## Tuberías de líquidos multi-canal (H6-F1, 1.2.0)

Las **tuberías de líquidos** (`linepipes:liquid_line_pipe`, `iron_liquid_line_pipe`, `gold_liquid_line_pipe`, `netherite_liquid_line_pipe` y sus grosores `_2x`, `_4x`, `_8x` y `_16x`) suman **20 bloques/ítems: 4 metales × 5 grosores (Tier 1–5)**; el **16x es exclusivo de líquidos** (las tuberías de ítems conservan sus 4 grosores y nombres). Transportan **varios fluidos distintos a la vez por la misma línea sin mezclarlos**. El número de **canales independientes depende del grosor**: **Tier 1 (1x) = 1**, **Tier 2 (2x) = 2**, **Tier 3 (4x) = 4**, **Tier 4 (8x) = 6** y **Tier 5 (16x) = 9**. Cada canal guarda un solo fluido con su cantidad en mB (`Channels` en NBT); el mismo fluido siempre usa un único canal mientras tenga hueco, y un canal nunca mezcla dos fluidos. Una tubería 1x no acepta un segundo fluido simultáneo hasta vaciar su único canal o usar un grosor mayor.

- **Integración Forge nativa:** los puertos usan `ForgeCapabilities.FLUID_HANDLER` (`IFluidHandler` / `FluidStack`); sirven tanques de otros mods, bloques de fluidos y el **tanque de prueba** incluido (`linepipes:test_tank`), que expone 4 tanques independientes de 16 000 mB cada uno, admite cubos con clic derecho (estilo Forge) y se llena/vacía con `/linepipes tank fill|empty|info|get`. El tanque de prueba tiene modelo, icono, receta (4 lingotes de hierro + 4 cristales + 1 cubo), loot, tag y textos en los 3 idiomas.
- **Misma red y grosores que los ítems, con 16x para líquidos:** solo conectan tuberías de líquidos del **mismo metal** y grosor; el **Adaptador universal** (`linepipes:adapter`) une grosores distintos del mismo metal, incluido **8x ↔ 16x**, y tanto el caudal como el **número efectivo de canales transferibles** quedan limitados al **grosor mínimo** de la red (cuello de botella), sin mezclar fluidos. Los puertos son los mismos ítems de puerto de siempre (Cobre/Hierro/Oro/Netherita, con sus 3/6/9/15 slots de filtro) y el límite efectivo es el mínimo entre red y puertos. La regla de siempre se mantiene: **sin puerto instalado en la cara que toca un tanque, la tubería de líquidos no se conecta ni tiene brazo hacia él**.
- **Puertos y filtros de fluido:** la llave (`linepipes:pipe_wrench`) gira la flecha (`in` extrae, `out` inserta), con `Shift` quita el puerto o desconecta la cara; los modos `auto/pull/push/off` funcionan con `/linepipes mode` y la lógica de flechas/prioridad/orden/distancia es la de la red de ítems. Cada puerto tiene filtro de fluido de extracción e inserción (lista blanca/negra, 15 entradas máx., slots activos según tier) que se configura con **clic derecho con una cubeta o contenedor de fluido** sobre la cara con puerto (añade ese fluido al filtro de extracción si la flecha es `in`, o al de inserción si es `out`) o con `/linepipes fluidfilter <pos> <cara> extract|insert add|clear|list|whitelist|blacklist ...` (acepta id de fluido o cubeta/contenedor, p. ej. `minecraft:water` o `minecraft:lava_bucket`).
- **Caudal y capacidad de líquido por metal y grosor:** cada canal tiene su propio presupuesto por ciclo (10 ticks; Oro cada 5 ticks). Caudal en mB/ciclo por canal: Cobre 250/500/1000/2000/4000, Hierro 500/1000/2000/4000/8000, Oro 1000/2000/4000/8000/16000, Netherita 2000/4000/8000/16000/32000 para **1x/2x/4x/8x/16x** (el 16x duplica el 8x por canal). La capacidad de buffer de cada canal es 4 veces ese caudal (Cobre 1000/2000/4000/8000/16000, Hierro 2000/4000/8000/16000/32000, Oro 4000/8000/16000/32000/64000, Netherita 8000/16000/32000/64000/128000 mB). `/linepipes capacityfluid <tier> <grosor>` (grosor 1..16) imprime la tabla exacta con el número de canales; el caudal efectivo en mB/s es ×2 (×4 en Oro por su impulso de 5 ticks).
- **Aspecto (una ventana grande de vidrio con marco por costado), recetas e idiomas:** el **1x** no cambia (tubo con marco, cristal y sello verde, 13/9 elementos, icono y blockstate legados). De **2x a 16x** cada tramo es una **carcasa continua** del metal del tier con el envolvente anterior: 2x 9,4×4,2 px, 4x 9,4×9,4, 8x 14,6×9,4 y 16x 14,6×14,6 (dentro de 14–15 px). Cada una de las 4 **caras laterales** paralelas al eje es **una sola ventana grande de vidrio transparente `minecraft:cutout`** que ocupa casi toda la cara (textura nueva `window.png`: sello verde de slime perimetral de 2 px de textura y centro transparente con un pequeño brillo de cristal), con **marco metálico perimetral del tier bien visible** (`frame.png`: 4 barras por cara, sin travesaños ni subdivisiones por canal). Los **brazos** conservan el vidrio grande + marco en sus laterales y llevan **una flecha de flujo por cara** (recorte de `arm.png`, UV 3..13) girada según `out`/`in`; en tramos rectos y bloque aislado las flechas del núcleo van **una por cara lateral** (no una por canal) con sentido derivado de los estados `out`/`in`, y en codos/T/cruces el núcleo muestra el mismo vidrio grande con marco y sello sin flechas. A través del cristal se ven los **tubos/canales internos** (`channel.png`, textura nueva opaca por metal: borde oscuro y relleno de fluido azulado) colocados en su rejilla real **2×1, 2×2, 3×2 o 3×3** (en tramos rectos/aislados y brazos largos), para que se distinga cuántos canales tiene la tubería; el fluido real de cada canal sigue mostrándose en Jade y comandos (no se añade renderizador dinámico de fluidos). Las **puntas** (extremo libre, puerto o Adaptador) no cambian respecto a la versión anterior: placa metálica con rejilla de **bocas de canal** 2×1 / 2×2 / 3×2 / 3×3 (`mouth.png`: marco, anillo fino de sello verde de slime y hueco oscuro) en un receso. El núcleo tiene **30 elementos** (6 ventanas grandes + 24 barras de marco perimetrales); las tapas de punta 3/5/7/10; los brazos cortos (16x y 8x horizontal, 0,7 px) son collares macizos con placa de bocas (7/9/11/14 elementos, como antes) y los largos (2x/4x y 8x vertical) llevan 3 barras de marco + 1 vidrio grande + 1 flecha por lateral más placa, labio y tubos internos (29/33/37 elementos). Al unir dos tramos del mismo grosor los labios se tocan y las bocas quedan ocultas dentro de la unión (carcasa continua, sin costuras ni z-fighting). El cliente compone cada estado desde las plantillas compartidas (`model_bindings.json` y una variante proxy única por bloque; antes eran 13/52 entradas multipart): núcleo base, 12 brazos, 14 tapas de punta y 25 overlays de flujo (`flow_z`/`flow_y`: 4 flechas recortadas de `arm.png`, una por cara lateral, + N tubos de canal internos `#channel`). Las 16 texturas originales (`frame/core/arm/cap`) no cambian (las usa 1x) y se añaden `mouth.png`, `window.png` y `channel.png` por metal (12 texturas nuevas en total). **98 plantillas de geometría en `models/block/geo/`** (1.214 elements, 329,9 KB; 58 blockstates proxy con 58 referencias), 20 iconos 16×16 (2x–16x: cubo oblicuo con la rejilla de bocas al frente y, en las caras visibles, una ventana de vidrio con marco metálico y sello slime; 1x legado), `ArmState` de 3^6 = 729 estados por bloque y textos en `en_us`, `es_es` y `es_mx`. `LiquidPipeBlock` mantiene sin cambios sus formas de colisión propias del envolvente (`BUNDLE_BULGE = 0.02F`), sin tocar `PipeThickness`/`PipeBlock` de los ítems. El **Adaptador** conserva sus tetones de 0,06 a 2,56 px y los puertos de líquidos siguen sin renderizador 3D propio (`PipePortRenderer` solo cubre ítems). **Nombres con Tier** en los 3 idiomas para bloque e ítem: `Tubería de líquidos de cobre — Tier 1 (1x)` … `Tier 5 (16x)` y `Copper Liquid Pipe — Tier 1 (1x)` … `Tier 5 (16x)`; los nombres de las tuberías de ítems no cambian. Recetas: 1x = 1 tubería física 1x del metal + 4 cristales + 1 bola de slime; 2x/4x/8x/16x = 8 lingotes del metal alrededor de la tubería de líquidos del grosor anterior (2x rinde 2; 4x, 8x y **16x rinden 1**).
- **Multi-canal en la práctica:** agua y lava en el mismo tanque fuente viajan a la vez por la misma línea cuando hay canales suficientes (p. ej. Hierro 2x: 1000 mB/ciclo por canal = 2000 mB/ciclo en total), se entregan en tanques separados o según los filtros de cada tanque destino y nunca se mezclan. En 1x solo hay 1 canal y solo pasa un fluido a la vez. Si el destino está casi lleno, el sobrante queda retenido en el canal de la tubería y se persiste en NBT al guardar/descargar/recargar el chunk sin perder mB. NBT antiguo de 4 canales en un 1x/2x: los canales que ya no existen se conservan **dormidos** (ni se borran ni se mezclan), no se exponen como activos en Jade/info y solo los canales del grosor se transfieren; si la tubería pasa a un grosor con más canales, vuelven en su mismo índice. `/linepipes info` (red de líquidos) y `/linepipes jade <pos>` muestran metal, grosor, **`Canales en uso: X/max`**, capacidad y flujo por canal, filtros y contenido de cada canal del grosor.
- **Jade opcional:** sigue siendo `compileOnly` 11.13.1+forge y el jar no contiene clases `snownee.jade`; el HUD muestra metal, Tier, grosor, mB/ciclo y mB/s por canal, capacidad por canal, canales del grosor con `Canales en uso: X/max`, **cada canal con nombre de fluido y mB** (`Canal 1: Agua 500/2000 mB` o «vacío») y el estado (canales usados y puertos instalados). En 8x (6 canales) y 16x (9) se listan los canales ocupados y los vacíos se resumen en una línea compacta (`Canales vacíos: 3, 4, 5 (0/4000 mB)`) para que el HUD no desborde. Sin Jade el mod arranca y funciona igual.

## Recetas para creativo y JEI

- **Tubería de línea de cobre 1x (x2):** 4 lingotes de cobre alrededor de una tolva.
- **Tubería de hierro 1x (x2):** 4 lingotes de hierro alrededor de 1 tubería de cobre.
- **Tubería de oro 1x (x2):** 4 lingotes de oro alrededor de 1 tubería de hierro.
- **Tubería de netherita 1x (x2):** 4 netheritas alrededor de 1 tubería de oro.
- **Grosores 2x/4x/8x:** 8 lingotes (u 8 netheritas) alrededor de la tubería del grosor anterior del mismo metal; 2x rinde 2 y 4x/8x rinden 1 (ver H4-F1).
- **Adaptador de tubería (x2):** 4 lingotes de hierro alrededor de 1 vidrio.
- **Tuberías inalámbricas T1..T5 (por metal):** T1 = 4 vidrios + 4 Perlas de Ender alrededor de la tubería física 1x del metal; T2 = 4 lingotes + 4 Perlas alrededor de T1; T3 = 8 Perlas alrededor de T2; T4 = 4 Perlas + 4 Ojos de Ender alrededor de T3; T5 = 8 Ojos de Ender alrededor de T4 (ver H5-F1).
- **Tuberías de líquidos (por metal):** 1x = tubería física 1x del metal + 4 cristales + 1 bola de slime; 2x/4x/8x/16x = 8 lingotes del metal alrededor de la tubería de líquidos del grosor anterior (2x rinde 2; 4x, 8x y 16x rinden 1).
- **Tanque de prueba:** 4 lingotes de hierro + 4 cristales + 1 cubo.
- **Puerto de conexión (x4):** 4 lingotes de cobre alrededor de 1 vidrio.
- **Puerto de hierro (x4):** 4 lingotes de hierro alrededor de 1 vidrio.
- **Puerto de oro (x4):** 4 lingotes de oro alrededor de 1 vidrio.
- **Puerto de netherita (x4):** 4 netheritas alrededor de 1 vidrio.
- **Marcador de puerto:** 3 lingotes de cobre y 1 redstone.
- **Llave de tubería:** 3 lingotes de cobre en diagonal y 1 palo.
- Todos los bloques e ítems (16 tuberías físicas: 4 metales × 4 grosores; 20 tuberías inalámbricas: 4 metales × 5 alcances; 20 tuberías de líquidos: 4 metales × 5 grosores 1x–16x; 4 puertos; marcador; llave; adaptador; tanque de prueba) están en la pestaña **LinePipes** de creativo; las tuberías y el adaptador aparecen además en **Bloque de redstone** y los puertos, el marcador, la llave y el tanque de prueba en **Herramientas y utilidades**.
- JEI muestra las 64 recetas y los items automáticamente.

## Qué hace el despacho

Para que un objeto salga de la fuente y llegue a una estación:

1. La cara de la fuente debe tener un puerto instalado y activo, la flecha del brazo debe apuntar hacia dentro (`in` = modo Extracción) y el filtro de extracción debe dejar pasar el objeto.
2. Debe existir un camino de tubos con las flechas alineadas en el mismo sentido desde el tubo de la fuente hasta el tubo de la estación.
3. La cara de la estación debe tener un puerto instalado y activo, la flecha del brazo debe apuntar hacia fuera (`out` = modo Inserción) y tanto el filtro de inserción como las reglas antiguas de la cara deben aceptar el objeto.
4. Entre las estaciones que cumplen lo anterior, el orden de decisión es: prioridad de la cara, si la estación ya tiene ese objeto, estación más vacía, orden de línea y distancia en tubos contada desde el tubo de la fuente siguiendo las flechas que forman el camino.

Si ninguna estación acepta, el objeto no sale de la fuente. Nada al piso, nada perdido.

### Cofres dobles, hornos y tolvas

- **Cofres dobles:** las dos mitades forman un solo inventario de 54 casillas. Si hay puertos en ambas mitades del mismo cofre, cuentan como un solo puerto y el despacho nunca se auto-transfiere objetos de una mitad a la otra.
- **Hornos:** cada cara del horno se lee con su propia vista del inventario. Se puede tener a la vez un puerto arriba (entrada de fundibles), otro en un lado (combustible) y otro abajo (salida del resultado); el despacho valida cada objeto contra la cara concreta y, si esa cara lo rechaza, prueba el siguiente destino válido sin perderlo.
- **Tolvas:** se pueden usar como fuente y como destino como cualquier inventario; si la tolva está llena, el objeto se queda en la fuente hasta que haya hueco.

### Redes grandes y chunks descargados

La red solo mira los chunks cargados: nunca fuerza la carga de un chunk para alcanzar una tubería. El controlador es el tubo de menor coordenada de la parte conectada que está cargada; si un tubo queda en un chunk descargado, la parte cargada sigue trabajando con su controlador y al recargar el chunk se reconecta. El recorrido de la red se cachea durante un ciclo (10 ticks) y se invalida al instante con cualquier cambio de tubos, flechas, puertos, filtros o inventarios vecinos, y al cargar o descargar chunks. Como límite de seguridad, una red de más de 4096 tubos cargados en una misma componente no se despacha y `/linepipes info` lo avisa.

## Compilar

```powershell
$p = "C:\Users\angel\Documents\Proyectos OpenBot\01_Activos\Mod Pipes"
$env:JAVA_HOME = "$p\tools\jdk-17.0.21.1+2"
$env:Path = "$env:JAVA_HOME\bin;$p\tools\gradle-8.14.3\bin;$env:Path"
cd "$p\prototipo-linepipes"
gradle build --no-daemon --console=plain
```

Salen `build\libs\linepipes-<versión>.jar` y `build\libs\linepipes-<versión>-sources.jar`. La versión se lee de `gradle.properties` (ahora `mod_version=1.2.0`), así que el nombre del jar, el manifiesto y `mods.toml` llevan siempre el mismo número.

## Probar

```powershell
cd "$p\prototipo-linepipes"
python tools\check_models.py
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

`check_models.py` no necesita servidor: revisa modelos, flechas, texturas de los 4 tiers de tubería y puerto, recetas, loot tables e idiomas, valida el núcleo de 13 elementos y cada brazo de 9 (vidrio `#glass`, marco `#frame`, 4 caras `#side` y tapa `#cap` exterior), que no haya caras coplanares solapadas dentro de un modelo ni entre núcleo y brazos, que los 4 modelos de ítem de tubería usen `minecraft:item/generated` con su `layer0`; exige `"render_type": "minecraft:cutout"` en las 98 plantillas de `models/block/geo/` (28 `item_*`, 60 `liq_*`, `wireless_core`, 7 `adapter_*`, `proxy` y `test_tank`) con presupuesto <150 JSON, <3.073 elements, <4.000 KB y <=1.516 referencias de blockstate, y valida los enlaces de `model_bindings.json`, alpha 0/255 con píxeles de ambos tipos en `*_core.png` y `*_arm.png`, alpha 255 completo en `*_frame.png`, `*_cap.png` y `*_socket.png`, y que todos los PNG decodifiquen completos; también valida que `PipePortRenderer` asocie las 6 direcciones a su cara geométrica correcta sin usar `ordinal()` y elija el collar por tier. Desde la 0.8.2 exige el vidrio del núcleo `[6.0, 6.0, 6.0]`..`[10.0, 10.0, 10.0]`; `test_v082.py` (23 comprobaciones, sin servidor) valida la `VoxelShape` 5.45..10.55, las cajas de collar, banda y boca, los modelos delgados y que las flechas de la banda sigan el eje del puerto en las 24 caras laterales. `test_v070.py` (16 pruebas) cubre los 4 tiers: no conexión entre tiers distintos, velocidad exacta por ciclo (1/4/16/32), cadencia de 10 ticks, combinaciones mixtas puerto/tubería, presupuesto compartido y round-robin, slots de filtro 3/6/9/15, GUI por tier con velocidad efectiva, rechazo de reemplazo, drops exactos por tier, retiro con llave agachado, rotura supervivencia/creativo y migración NBT 0.6.0. `test_v083.py` (18 comprobaciones, actualizado en 0.8.4 a la regla de puertos) valida las texturas de triángulos 0.8.3, la auto-orientación al colocar (cofre → tubería → tubería → tubería y cambios de vecino; junto al cofre sin puerto `west=false,east=true` y `west_arrow=in`), la desconexión/reconexión manual con llave entre tuberías, la persistencia NBT y tras `neighborChanged`, la precedencia del puerto (con puerto solo al oeste `west=true,east=false`; sin puerto `west=false,east=false`) y el clic normal `in ↔ out`. `test_v084.py` valida la regla nueva: sin puerto no hay brazo ni conexión hacia el cofre, instalar con ítem o comando conecta y transfiere, quitar con `Shift + llave` desconecta, tubería-tubería y desconexión manual siguen funcionando, y colocar contra un cofre deja la cara `IN` con brazo oculto hasta instalar el puerto. Los demás necesitan el servidor de `..\prueba_servidor` encendido y RCON activo. `test_port_item.py` prueba el item Puerto de conexión: sin puerto no hay flujo, instalación/quitado por comando, NBT `Ports`, filtros que exigen puerto y recarga. `test_v031.py` cubre las correcciones de drops y destinos alternativos (las pruebas de rotura por jugador usan el bot de `tools/bot/` si hay `node` y `mineflayer`). `test_v040.py` comprueba el estado visual sincronizado (`Visuals`) al instalar, quitar, cambiar modo, marcar puertos y girar la flecha. `test_v041.py` prueba la distancia desde la fuente, la invalidación de la caché de red, una red con bucle y ramas, y la resiliencia con un chunk descargado. `test_v042.py` (13 pruebas) cubre cofres dobles (extracción, inserción, capacidad de 54 casillas y dos puertos sin auto-transferencia), hornos (fundible por `UP`, combustible por el lado, resultado por `DOWN` y rechazo de ítems inválidos sin pérdida), tolvas (inserción con backpressure y extracción) y drops al romper/quitar/limpiar puertos en supervivencia y creativo con el bot mineflayer. `test_v050.py` (14 pruebas) cubre prioridad y orden desde la GUI y por comando (persistencia, invalidación de caché y efecto en el despacho), shift-clic del inventario a las casillas visibles del modo activo y de vuelta, encabezado con cara e inventario, devolución del puerto al inventario al quitarlo agachado (y al último hueco si casi está lleno; el comando sin jugador lo tira al suelo). `test_v060.py` (13 pruebas) cubre el mapeo de caras del renderizador, el layout de la GUI única en los tres idiomas con elipsis, las traducciones y versión, el modo por flecha, el giro con la llave actualizando `Visuals`, la GUI de Extracción y la de Inserción, el shift-clic al filtro visible, el despacho al girar flechas, el estado pausado y los drops de ambos filtros tras alternar modos.

### Pruebas del Hito 3 (0.9.0)

- `tools/test_h3f1.py` (7): Netherite en tuberías/puertos, texturas, modelos, loot, recetas con `netherite_ingot`, tags, nombres en 3 idiomas, alias `netherite`/`netherita`, migración de registros `MissingMappingsEvent`, migración del ordinal 3 de `PortTiers`, resistencia a TNT y rotura por jugador.
- `tools/test_h3f2.py` (5): Round-Robin del Hierro en un cruce de 3 salidas (8/8/8), salida llena omitida y reincorporada sin acaparar, salida desconectada omitida y reincorporada, y persistencia de `RoundRobinTurn` al descargar/recargar el chunk.
- `tools/test_h3f3.py` (7): oxidación del Cobre por 4 etapas con ciclo 10/20/40/80 ticks, avance por `OxidationTicks`, encerado con panal que congela, ralentización natural, impulso del Oro x2 (5 ticks, 64 ítems/s), capacidad de Netherite 64/128/256/512 ítems/s y prueba con handler de slots de límite 1024 (mod auxiliar `tools/h3f3_testmod`, fuera del jar) sin tope fijo de 64.
- Resultado final: `check_models.py` 4629 OK; 20 suites de servidor/bot con 204/204 comprobaciones en verde y 0 omitidas. El detalle está en `CHANGELOG.md` [0.9.0] y `docs/LINE PIPES - PRUEBA.md`.

### Pruebas del Hito 4 (1.0.0)

- `tools/test_h4f1.py` (5): los 16 bloques (4 metales × 4 grosores), 364 modelos de tubería, recetas con más material (coste equivalente 2 → 5 → 13 → 21), nombres distintos por grosor en `en_us`/`es_es`/`es_mx`, tabla de capacidades, caudal real de los 16 bloques, buffer interno 4/8/16/32 que retiene el sobrante y lo entrega después, persistencia NBT tras descargar/recargar chunk y drops exactos al romper sin GUI.
- `tools/test_h4f2.py` (3): Jade 11.13.1+forge solo `compileOnly` y sin clases Jade en el jar; plugin `@WailaPlugin` con proveedor servidor/cliente y núcleo aislado; contrato de datos de HUD (metal, grosor, capacidad, oxidación/encerado y buffer) y carga sin errores con y sin Jade real (probado también con Jade instalado en servidor: registra `com.connie.linepipes.JadePlugin`).
- `tools/test_h4f3.py` (6): Adaptador universal bloque/ítem, 7 modelos, receta, loot y traducciones; conecta 1x-2x y 4x-8x del mismo metal, caudal limitado por el tramo más lento (Hierro 1x-2x = 4/ciclo; Netherita 4x-8x = 128/ciclo), sin Adaptador grosores distintos no conectan, no mezcla metales, no acepta puertos ni conecta contenedores sin puerto, y un Adaptador compartido mantiene separadas las redes de Cobre y Hierro.

### Pruebas del Hito 5 (1.1.0)

- `tools/test_h5f1.py` (10): H5-F1 tuberías inalámbricas: contrato estático de los 20 bloques/ítems, 260 modelos, recetas con Perla/Ojo de Ender, textos en 3 idiomas, estado reducido y Jade opcional aislado; alcances T1 (mismo chunk), T2 (3×3 chunks), T3 (5×5), T4 (toda la dimensión) y T5 (interdimensional Overworld↔Nether) con sus casos fuera de alcance y alcance efectivo mínimo; regla de ambos chunks cargados (descarga sin transferencia, sin forzar carga y reanudación con el enlace NBT persistente); velocidad 4/ciclo (8/s) y filtros whitelist; Adaptador obligatorio con física 2x y tope 1x; mismo metal y sin puerto sin contenedor; Jade con/sin mod real.

### Pruebas del Hito 6 (1.2.0)

- `tools/test_h6f1.py` (9): H6-F1 tuberías multi-canal para líquidos: contrato estático (20 bloques/ítems, 388 modelos de líquidos: 1x legado y 2x–16x como carcasas continuas con un vidrio grande y marco perimetral por cara (núcleo de 30 elementos, sin travesaños), tapas de punta de 2/4/6/9 bocas sin cambios, brazos con un vidrio grande + una flecha por lateral o collar corto y overlays de flujo con una flecha por cara + tubos de canal; blockstates de 13/52 entradas; iconos de carcasa con rejilla frontal y vidrio lateral con marco; 16x de 14–15 px, `ArmState` de 729 estados, texturas/iconos con sello verde de slime, receta 1x con bola de slime, recetas 2x/4x/8x/16x con rinde 2/1/1/1, loot/tag, tanque de prueba 4×16 000 mB, nombres Tier 1–5 en los 3 idiomas, tuberías de ítems sin cambios, tabla de caudal/buffer/canales 1/2/4/6/9, contrato Java/NBT/`IFluidHandler`/puertos/llave/comandos/canales dinámicos, Jade opcional aislado, versión/docs 1.2.0 y `check_models`); agua y lava simultáneas en los 2 canales de Hierro 2x sin mezcla; 1x con un solo canal rechaza el segundo fluido simultáneo y luego lo acepta al vaciar el canal; filtros de inserción y extracción (incluida cubeta resuelta a fluido) y comandos de filtro; regla sin puerto no conexión a tanque y rechazo en cofre; mismo metal, grosores, Adaptador con caudal y canales efectivos al mínimo (1x–2x y 2x–1x con agua/lava), Hierro 4x/8x/16x con sus canales, Adaptador 8x↔16x a 4000 mB/ciclo y 6 canales, 16x a 8000 mB/ciclo y 9 canales, puerto de Cobre y tabla de capacidad de 20 combinaciones; persistencia NBT de 400 mB de agua + 400 mB de lava en 2x al descargar/recargar chunk, entrega separada y NBT antiguo de 4 canales en 1x/2x con dormidos preservados sin exponer ni mezclar; Jade/diagnóstico con los canales exactos de 1/2/4/6/9 y `Canales en uso: X/max`; e interacción real con bot mineflayer (llave, puerto y cubeta sobre la tubería).

## Versión e historial

- La versión oficial está en un solo sitio: `mod_version` en `gradle.properties`, con formato SemVer (`MAYOR.MENOR.PARCHE`, por ejemplo `0.3.0`). `build.gradle` comprueba el formato y la pasa al nombre del jar, al manifiesto y a `mods.toml`.
- Los cambios de cada versión se anotan en `CHANGELOG.md`, de la más reciente a la más antigua. Lo que aún no tiene número se apunta en su sección `[Sin publicar]`.

Para sacar una versión nueva:

1. Anota los cambios en `CHANGELOG.md` bajo `[Sin publicar]`.
2. Cambia `mod_version` en `gradle.properties`.
3. En `CHANGELOG.md`, sustituye `[Sin publicar]` por `[nueva versión] - AAAA-MM-DD` y deja arriba una sección `[Sin publicar]` vacía.
4. Compila con `gradle build` y prueba el jar nuevo.
5. Guarda el jar anterior en `..\salidas\versiones\`, deja el nuevo en `..\salidas\` y cópialo a los `mods` de las instancias de prueba. Quita el jar viejo de cada carpeta `mods` para que no queden dos versiones cargadas a la vez.

Qué número subir (SemVer):

| Cambio | Número | Ejemplo |
|---|---|---|
| Función nueva o cambio de comportamiento | MENOR | `0.2.0` → `0.3.0` |
| Corrección que no cambia cómo se usa el mod | PARCHE | `0.3.0` → `0.3.1` |
| Cambio grande o hito estable | MAYOR | `0.9.0` → `1.0.0` |

## Regenerar texturas y modelos

```powershell
node tools\gen-textures.mjs
python tools\gen_pipe_wrench.py
python tools\gen_port.py
python tools\gen_port_visual_textures.py
python tools\gen_assets.py
python tools\gen_port_marker.py
python tools\gen_netherite.py
python tools\gen_copper_oxidation.py
python tools\gen_thickness.py
python tools\gen_adapter.py
python tools\gen_wireless.py
python tools\gen_liquid.py
```

`gen-textures.mjs` dibuja las texturas de 16x16 (`pipe_core`, `pipe_arm` con la flecha y `pipe_cap`), `gen_pipe_wrench.py` el icono de la llave, `gen_port.py` el del puerto y `gen_port_visual_textures.py` las texturas del puerto instalado (`port_collar`, `pipe_socket` y los indicadores `port_indicator_extract/insert/both/off`). `tools/onex_geometry.json` guarda la geometría canónica 1x; `gen_assets.py` escribe las 7 plantillas `geo/item_1x_*` (núcleo y 6 brazos), `gen_thickness.py` las 21 escaladas `geo/item_{2x,4x,8x}_*`, `gen_wireless.py` `geo/wireless_core`, `gen_adapter.py` las 7 `geo/adapter_*` y `gen_liquid.py` las 34 plantillas H8-F9 `geo/liq_*` (core/tapa por grosor y 6 brazos en 1x..8x; 16x cubo completo) más `geo/test_tank` y `geo/proxy` (usando `liquid_geometry.py`), además de placas/bocas, iconos, recetas, loot, tag, textos y el tanque. Todos actualizan `assets/linepipes/model_bindings.json` (57 bloques, paletas por metal/oxidación/tier) y los blockstates proxy; `gen_tiers.py`, `gen_netherite.py` y `gen_copper_oxidation.py` aportan texturas/paletas/recetas/idiomas sin duplicar JSON por bloque. `tools/model_templates.py` centraliza plantillas, centinelas y enlaces. Los antiguos 1.020 JSON por bloque se eliminaron y no se regeneran.

## Documentación

- [docs/LINE PIPES - DISENO.md](docs/LINE%20PIPES%20-%20DISENO.md): cómo funciona el despacho, las flechas, el puerto, los filtros y los comandos.
- [docs/LINE PIPES - PRUEBA.md](docs/LINE%20PIPES%20-%20PRUEBA.md): pruebas hechas en el servidor y lo que falta por comprobar en cliente.
- [docs/COMPILAR.md](docs/COMPILAR.md): compilar y probar el proyecto.
- [docs/CONTEXTO.md](docs/CONTEXTO.md): de dónde viene LinePipes y por qué existe.
- [docs/REFERENCIAS.md](docs/REFERENCIAS.md): Classic Pipes, Pretty Pipes y BuildCraft como referencia.
- [CHANGELOG.md](CHANGELOG.md): historial de versiones.


## Hito 7 – Fixes de jugabilidad y formas (H7-F1..F5, mismo 1.2.0)

- **H7-F1 – Familia Ender única:** 5 bloques/items sin metal `wireless_line_pipe_t1..t5` (T1 mismo chunk, T2 3×3, T3 5×5, T4 toda la dimensión, T5 interdimensional), una cadena de 5 recetas sin lingotes, nombres en 3 idiomas, migración automática de los 15 ids con metal a su tier equivalente y velocidad Ender documentada (`PipeTier.NETHERITE`, 32 items/ciclo, 64/s). Conserva conexiones físicas con tuberías de cualquier metal (cada red mantiene la velocidad del metal; nunca mezcla metales) y el NBT `WirelessPeer` (`Dimension`, `Pos`, `Tier`, `Range`).
- **H7-F2 – Puerto con forma y colisión:** `getShape` y `getCollisionShape` de items/Ender/líquidos unen la forma base con las cajas visibles de cada puerto (`PipePortShapes`, equivalente a `PipePortRenderer.COLLARS`/`BANDS` con `scalePerpendicular`); `dynamicShape` en las propiedades de tubería, `portMask` y sincronización en ambas BlockEntity, cache LRU acotada (512). Hit-test común `PipeHitTest` desde `BlockHitResult`/`UseOnContext`.
- **H7-F3 – Puerto contra cofre/tanque:** Shift + clic derecho con el item Puerto sobre un cofre/barril (`ITEM_HANDLER`) o tanque (`FLUID_HANDLER` junto a tubería de líquidos) lo instala en la tubería adyacente, en la cara opuesta a la clicada; reutiliza `installPort`, consumo, sonido y mensajes; si no hay tubería compatible o ya hay puerto, no consume. v0.8.4 intacta (sin puerto no hay conexión) y la instalación directa sobre la tubería se conserva.
- **H7-F4 – Llave por parte apuntada:** clic derecho con `linepipes:pipe_wrench` sobre un puerto alterna Extracción (in) ↔ Inserción (out) por `setArrow`, limpiando antes `PortMarks` (que tiene prioridad en `effectiveMode`); Shift + llave sobre el puerto lo quita; sobre un brazo gira/desconecta/reconecta como antes; sobre la cara del núcleo de una cara sin brazo reconecta esa dirección (y conserva el respaldo de brazo más cercano sobre el cuerpo). Mismas reglas en líquidos.
- **H7-F5 – Formas en direcciones reales:** corregido el índice de brazos de `PipeBlock` (`parts[1 + Direction.ordinal()]`); selección y colisión compuestas núcleo + un brazo por cara conectada + puertos en su dirección real para items 1x–8x, Ender y líquidos 1x–16x; hit-test completo en `use()`, `installedPortFor`, `inventoryFaceFor` y `fluidFaceFor`.
- **Diagnóstico y pruebas:** `/linepipes shape <pos>` muestra forma, colisión, máscara de puertos y `dynamicShape`; `/linepipes hit <pos> <x> <y> <z> <cara>` muestra la parte apuntada. Pruebas nuevas: `test_h7f1.py` (4), `test_h7f2.py` (5), `test_h7f3.py` (5), `test_h7f4.py` (5), `test_h7f5.py` (4); total 30 suites, 260/260 comprobaciones en verde (ver `CHANGELOG.md`).


## Hito 8 – Módulos de acople de ítems y líquidos (H8-F1..F4)

Los **acoples** son ítems instalables en la cara de una tubería (no ocupan bloque propio) que unen dos tuberías vecinas de la misma familia con **distinto metal y/o distinto grosor**. Un solo módulo por unión; se instalan con clic derecho apuntando a la cara/brazo desde cualquiera de los dos lados y se quitan con `Shift + llave` recuperando el mismo tier. Rechazan sin consumir familia equivocada, tier insuficiente, duplicado o cara con puerto (y el puerto rechaza una cara con acople). Se conservan `linepipes:adapter`, las conexiones directas, Ender y los mundos guardados.

| Familia | Ítems | Tiers y grosor máximo | Recetas (cadena) |
|---|---|---|---|
| Ítems | `item_coupling_t1..t3` | T1 1x–2x · T2 hasta 4x · T3 hasta 8x | T1: 4 hierro + 4 redstone + cristal · T2: 8 oro alrededor de T1 · T3: 8 diamante alrededor de T2 |
| Líquidos | `liquid_coupling_t1..t4` | T1 1x–2x · T2 hasta 4x · T3 hasta 8x · T4 hasta 16x | T1: 4 hierro + 4 redstone + slime ball · T2/T3/T4: 4 oro/diamante/netherita + 4 slime ball alrededor del tier anterior |

- **Red de ítems:** `LineNetwork` atraviesa uniones acopladas (`COUPLED_CACHE`, una entrada por nodo para no duplicar despachos) sin colar metales no acoplados. El caudal efectivo se limita por el lado menor comparando **unidades reales por segundo**: cada tubería aporta `itemsPerCycleAtThickness * 20 / intervalo` (Cobre según su oxidación 10/20/40/80 ticks, Oro 5 ticks, resto 10); el ciclo de la red es el máximo de sus intervalos y el presupuesto por ciclo es `round(min(items/s) * intervalo / 20)`. La oxidación del Cobre más avanzado limita su lado; el impulso del Oro mantiene 5 ticks si toda la red es Oro; Round-Robin de Hierro se activa si la red contiene algún tubo de Hierro. El puerto y el grosor mínimo siguen limitando como antes.
- **Red de líquidos:** `LiquidNetwork` permite uniones acopladas y calcula el caudal por lado menor (`fluidPerSecondAtThickness`, Oro 5 ticks), aplicado en `runCycle`, `pumpSources` y `flushPipe`. Los canales efectivos son los del grosor menor (1/2/4/6/9): el canal i del menor corresponde al i del mayor; los canales sobrantes de los lados mayores quedan cerrados en esa unión y conservan su contenido en NBT `Channels`, sin mezclar fluidos.
- **Aspecto:** el reductor escalonado se dibuja por código con `PipeCouplingRenderer` y las mismas cajas que selección/colisión (`PipeCouplingShapes`): en ítems, un escalón por cada grosor intermedio 1x/2x/4x/8x y collar en el lado mayor; en líquidos (H8-F9, ver sección final) usa la **placa metálica del tier** y el reductor escalonado sobre la sección cuadrada real de la carcasa, sin placeholder. La textura de placa distingue el tier desde `model_bindings.json` (`couplings`). No hay modelos JSON nuevos por combinación: presupuesto vigente H8-F9 **72 JSON y 352 elements** (≤98/≤1,214) y `models/item` 56.
- **Jade y textos:** nombres, tooltips y mensajes en `en_us`, `es_es` y `es_mx`; Jade muestra por acople los dos lados (metal y grosor), el tier, el límite efectivo y, en líquidos, los canales abiertos (`Acople T2: Cobre 1x <-> Oro 4x · límite 2 ítems/s`; `canales abiertos 1/2`).
- **Pruebas:** `test_h8f1.py` (6), `test_h8f2.py` (5), `test_h8f3.py` (3) y `test_h8f4.py` (3), con bot mineflayer real para instalar, quitar y transferir.


## Hito 8 – H8-F8: conexión directa entre metales y redes mixtas (mismo 1.2.0)

- **Regla de conexión:** las tuberías de ítems conectan directamente cuando tienen el **mismo grosor**, aunque sean de metales distintos (Cobre, Hierro, Oro, Netherita o Ender). Los líquidos conectan directamente con el **mismo grosor y canales**, aunque cambien de metal. Cambiar de grosor sigue exigiendo un **acople** (ítems T1–T3 o líquidos T1–T4) o el **Adaptador** universal del mismo metal; un acople o Adaptador no se sustituye por la conexión directa.
- **Cuello de botella:** toda red (homogénea, mixta o acoplada) usa el tramo más lento: mínimo de `items/s` o `mB/s` reales entre sus tubos, con su intervalo natural (oxidación del Cobre, impulso de 5 ticks del Oro, grosor mínimo y puertos). El presupuesto por ciclo se calcula como `minRate × maxInterval / 20`; la línea Cobre–Hierro–Oro 1x mueve 1 ítem/ciclo (2/s), y con Cobre expuesto baja a 1 ítem/ciclo en ciclo de 20 ticks (1/s). El Cobre conserva su oxidación y el encerado; la Netherita conserva su resistencia a explosiones (`strength(2.5, 1200)`); los líquidos conservan el mínimo de canales del grosor más estrecho y su caudal efectivo por canal.
- **Round-Robin con Hierro (regla local desde v1.2.9):** el round-robin es **local y solo ocurre en los cruces de Hierro**. Cada cruce de Hierro lleva su propio turno (`RoundRobinTurn` en su `PipeBlockEntity`; nunca se comparte con el controlador de la red) y reparte **1 ítem por turno** entre sus salidas candidatas ordenadas por prioridad descendente, orden ascendente, posición y cara; una rama cuenta como **una** salida. Se saltan las salidas llenas o con filtro en contra y el turno solo avanza cuando de verdad se asigna un ítem. Los cruces que no son de Hierro (Cobre, Oro, Netherita o Ender) **nunca reparten**: cada paquete entero va a la salida con mejor puntaje (prioridad, ya tiene el ítem, whitelist, distancia), aunque en la red haya Hierro. Si un paquete que viene de un cruce de Hierro llega a otro cruce de Hierro, se vuelve a repartir allí con el turno de ese cruce. Los mundos con el cursor viejo en el controlador cargan sin crash y lo ignoran.
- **Jade y comandos:** Jade y `/linepipes info` muestran la red mixta y su cuello de botella (`Red mixta: limite efectivo ...`) además de la capacidad local; `linepipes filter <pos> <cara> add <patrón>` acepta el id sin comillas (`minecraft:iron_ingot`), `#etiquetas` y `@mods`, y para un id exacto llena también `PortFilters.Extract` e `Insert` (además de `Rules`) para que la GUI y la red usen el mismo filtro. `tools/test_h8f8.py` cubre línea mixta de ítems/líquidos, oxidación, bifurcación con round-robin, grosor con Adaptador y filtro.


## Hito 8 – H8-F9: líquidos con placas metálicas industriales (mismo 1.2.0)

- **Solo placas metálicas cerradas:** se elimina por completo el cristal, las ventanas, los canales visibles, las franjas verdes de slime, la variante con ventana y la alternancia con llave. Todos los grosores (1x, 2x, 4x, 8x y 16x) son carcasas metálicas opacas: el **16x es un cubo completo 0..16** y los demás proporcionales (1x 5.45..10.55, 2x 4.40..11.60, 4x 3.20..12.80, 8x 1.70..14.30). La 2x recta ya no alterna carcasa grande y tramos delgados: núcleo y brazos comparten exactamente la misma sección cuadrada y las placas enlazan borde contra borde.
- **Texturas 16x16 planas (2-3 tonos):** placa con **borde perimetral en bajorrelieve más oscuro**, **placa central lisa** y **4 remaches pequeños más claros**; bocas con **marco grueso metálico** y **hueco oscuro profundo** por canal (1/2/4/6/9). El Cobre tiene 4 etapas de oxidación (`none`, `exposed`, `weathered`, `oxidized`, de cobre a verde pátina) y se puede **encerar con panal** para detener la oxidación en la etapa actual; el resto de metales conserva su paleta de 3 tonos (Cobre, Hierro, Oro y Netherita).
- **UV continua y tapas:** el cliente (`DynamicPipeBakedModel`) proyecta las placas sobre la cara completa del bloque para que núcleo+brazos no repitan bordes en cada tramo; las tapas de punta (una plantilla por grosor rotada a las 6 caras) muestran la rejilla de bocas 1/2/4/6/9 en bloque aislado o en la cara opuesta al único brazo. Las uniones entre bloques son continuas y sin caras internas.
- **Acople de líquidos:** deja de ser placeholder; usa la misma placa metálica del metal de su tier (`liquid_<metal>_pipe_frame`) y conserva el **reductor escalonado** en la cara de unión. Los ítems no cambian. Presupuesto de modelos: **72 JSON / 352 elements** (≤98/≤1,214); plantillas de líquido: 34 (núcleo+tapa por grosor y 6 brazos en 1x..8x; el 16x llena el bloque). Pruebas `tools/test_h8f9.py` y capturas de cliente real `-Xmx4G` de los 4 metales en 1x, 2x y 16x, puntas y oxidación.

## Hito 9 – Boca 3D de puertos/acoples y uniones sin hueco (v1.2.8, diseño aprobado)

Desde la v1.2.8 final, los puertos instalados y sueltos y los acoples de ítems y líquidos usan las plantillas 3D aprobadas por Angel (25 JSON en `models/block/geo/` y 41 texturas 16×16): collar con boca rehundida real de 2.6 px de profundidad, piso `#floor` con UV completa 0..16, paredes internas `#inner`, flechas de modo/flujo `#band` en las cuatro caras laterales y borde `#rim`; reductores escalonados T1–T3 en ítems y T1–T4 en líquidos. `PipeGeoModels` lee esos JSON vanilla en el cliente y `PipePortRenderer`, `LooseAttachmentRenderer` y `PipeCouplingRenderer` los dibujan con reemplazo de texturas por tier/modo/oxidación (`model_bindings.json`: `couplings.*.tiers` con `texture/inner/band/rim` y `attachment_models`). Presupuesto final: 97 JSON y 511 elements; se retiran los antiguos `port_indicator_*` planos.

Las uniones entre brazos de tuberías vecinas no dejan espacio de aire: los aros exteriores de los brazos de ítems 1x/2x/4x/8x llegan a 0/16 en la cara conectada (los brazos de líquidos 1x..8x ya llegaban a ras y el 16x llena el bloque). Aplica a todos los grosores, metales mezclados y tuberías Ender. Se mantiene H8-F7 (sin tapa interna en la unión y recorte UV de 1 texel) para evitar la junta blanca. Capturas reales Forge 1.20.1 `-Xmx4G` y pruebas `tools/test_v128_parte3.py` acompañan la entrega.

## Hito 10 – Transporte local estilo BuildCraft CE (v1.2.8, pasos 5-13)

Reimplementación propia desde la especificación R1-R13 (sin código, nombres, comentarios ni arte de BuildCraft; licencia MIT). Cada `PipeBlockEntity` mantiene una tabla `FaceLink` por cara y una lista de `TransitCargo` (NBT `TransitVersion`/`Transit`, migración única de `Buffer`); `PipeTransit` mueve cargas borde→centro→borde por ticks, decide localmente respetando flechas OUT→IN, cruces con rama, filtros, prioridades y round-robin de Hierro en unidades de 1 ítem con `RoundRobinTurn` persistente, y atraviesa acoples, Adaptadores y enlaces Ender (incluido interdimensional T5) sin forzar chunks. Sin salida, la carga queda retenida en el centro (reintento cada 20 ticks) y a los 256 saltos se bloquea hasta que cambie la topología; nunca se expulsa al suelo ni se pierde al romper la tubería (se sueltan exactamente las cargas reales). La extracción es por pulsos independientes por puerto con presupuesto de red/tier/grosor y comprobación previa de destino; `/linepipes run` provoca un pulso manual y `/linepipes links` muestra la tabla local. Los ítems en tránsito se sincronizan y se dibujan interpolados dentro del vidrio (`TransitItemRenderer`).

Los líquidos conservan sus canales: cada `LiquidPipeBlockEntity` guarda centro + 6 brazos por canal en `LiquidFlowVersion/LiquidFlow` con migración única de `Channels`, retraso de sección, bloqueo de sentido 60 ticks, reparto equitativo y un solo fluido por canal (sin mezcla); `LiquidTransit` activa el flujo local y `LiquidNetwork` queda para presupuesto manual/diagnóstico. Se mantienen puertos obligatorios, Ender, llave, filtros fantasma, arte 3D y todas las reglas propias de LinePipes; los conflictos con BuildCraft se resuelven a favor de LinePipes (sin motores, sin conexión directa a inventarios, sin expulsión de ítems y con canales líquidos múltiples).

## Parche v1.2.9 – GUI shift-clic, líneas largas configurables y paquete a tubo delgado

- **Shift-clic (QUICK_MOVE) en el GUI del puerto:** `PortMenu.quickMoveStack()` mueve stacks únicamente entre el inventario principal (27 casillas) y la hotbar (9 casillas) del jugador; nunca mete ítems en un filtro de referencia ni los saca de ahí. Shift-clic sobre un filtro sigue borrando su entrada sin tocar el inventario; el resto de `ClickType` sobre filtros (`PICKUP`, `SWAP`, `CLONE`, `THROW`, `PICKUP_ALL`, `QUICK_CRAFT`) conserva la regla v1.2.8. Sin pérdida ni duplicado incluso con fusión parcial de stacks.
- **Líneas rectas largas:** `maxTransitHops` y `maxSinkScanHops` suben a **1024** por defecto (antes 256 y 512) y se configuran en `<mundo>/serverconfig/linepipes-server.toml` (config `SERVER` de Forge; `LinePipesConfig`). `maxSinkScanHops` efectivo es al menos `maxTransitHops` para que el rastreo de sumideros y el tránsito sean coherentes. `maxSinkScanNodes` (16384 por defecto) pone el tope de nodos visitados por rastreo para evitar lag en redes densas. El rastreo de sumideros (`reachableSinkCapacity`, `bestDownstreamSink`, comprobación previa y `scanBranch`) es iterativo y soporta rectas de 300 y 600 tuberías.
- **Paquete grande que entra a una tubería más delgada (acople o Adaptador):** al cruzar hacia un grosor menor, el paquete se **parte según la capacidad interna del tubo destino** (`PipeThickness.bufferCapacity`: 4/8/16/32 ítems en 1x/2x/4x/8x). El trozo que cabe continúa y el resto queda retenido (`HELD`) en la tubería origen y se reintenta en el tick siguiente, partiendo otro trozo. **Sin perder ni duplicar nada**: la suma de los trozos es exactamente la del paquete original (p. ej. 32 en 8x -> 1x se entrega como 8 trozos de 4; un pulso entrega 4 y retiene 28). Cada pulso manual respeta el presupuesto de la red: si al reenviar restos retenidos se alcanza el límite del ciclo, lo que no cabe queda `HELD` para el ciclo siguiente (nunca se entrega más de N/ciclo ni se pierde nada).
- **Round-Robin de Hierro local (v1.2.9):** solo reparten los cruces de Hierro, cada uno con su propio turno (`RoundRobinTurn` de su bloque; el cursor viejo del controlador se ignora al cargar). Una rama cuenta como una salida del cruce de Hierro (`N+1` salidas → 1 de cada `N+1`); el cruce de Cobre/Oro/Netherita nunca reparte y manda cada paquete al mejor destino por puntaje; si la rama es de Hierro, se vuelve a repartir parejo con su turno. Se actualizan H8-F8 y `test_h8f8` (Hierro→Oro con 2 puertos da 6/0, no 3/3; espejo Hierro→Hierro da 3/3). Pruebas en vivo con capturas para 4 salidas/32 (8/8/8/8), 5 salidas/20 y 23 (4/4/4/4/4 y 5/5/5/4/4), 4c/4d (12 → 4/4/4; rama Cobre 4/0/0, rama Hierro 2/1/1), salida llena saltada (30 → 10/10/10), prioridades distintas (solo cambia el orden; total 4/4/4) y salida de tier bajo (baja de 4 a 1 ítem/pulso con reparto 4/4/4).

### Agregado v1.2.9 – herrumbre del Hierro, raspado con hacha y desgaste abrasivo del Oro

- **Herrumbre del Hierro (solo tier Hierro):** 3 etapas `new` → `oxidized` → `corroded` (`IronOxidation`), 24000 ticks de juego cargados por etapa (20 min; configurable en `serverconfig/linepipes-server.toml` con `ironOxidationTicksPerStage`). Alarga el ciclo x1 → x1.5 → x2 (10/15/20 ticks; en 1x: 8 → ~5.33 → 4 ítems/s) y **no cambia el round-robin local**. Se encera con panal como el Cobre (congela la etapa) y el hacha lo raspa. Oro y Netherite nunca tienen herrumbre.
- **Raspado con hacha (Cobre y Hierro):** clic derecho con un hacha sobre una tubería oxidada baja **una etapa** (`previous()`) gastando 1 de durabilidad, con sonido y partículas vanilla de raspado (`AXE_SCRAPE`/`SCRAPE`). Si la tubería está encerada, el hacha **quita la cera primero** sin bajar etapa (`AXE_WAX_OFF`/`WAX_OFF`). En etapa nueva no hace nada. Nunca rompe la tubería ni el puerto ni abre el GUI. Comando de prueba `/linepipes oxidation <pos> <ticks>` para acelerar el contador.
- **Desgaste abrasivo del Oro (ítems y líquidos, solo tier Oro):** 3 etapas `polished` (pulida) → `scratched` (rayada) → `worn` (gastada) por **uso real**, nunca por tiempo. Umbral configurable: **100000 ítems × grosor (1/2/4/8)** y **1000000 mB × grosor (1/2/4/8/16)**; la lava y fluidos calientes (≥ 1000 K en Forge) cuentan **×4** (erosión térmica). Penalización suave del ciclo x1 → x1.25 → x1.5: el impulso x2 del Oro pasa de 5 a 6.25 y 7.5 ticks (en 1x: 64 → 51.2 → 42.67 ítems/s; en líquidos ~4000 → 3200 → 2667 mB/s por canal). Se repara con **1 pepita de oro** por etapa (clic derecho; gastada → rayada → pulida); el hacha y el panal **no** aplican al Oro. Contador en NBT `GoldWear` del block entity y progreso en Jade/info. La **Netherite no se degrada nunca** (ni ítems ni líquidos, tampoco con lava).
- **Texturas 16×16 nuevas:** herrumbre del Hierro (`iron_oxidized_pipe_*`, `iron_corroded_pipe_*`) y collar/boca de su puerto (`iron_port_collar_*`, `port_inner_iron_*`); desgaste del Oro (`gold_scratched_pipe_*`, `gold_worn_pipe_*`, collar/boca) y placas/bocas de líquidos de Oro (`liquid_gold_scratched_*`, `liquid_gold_worn_*`). `model_bindings.json` usa `palette_property: "rust"` para Hierro y `"wear"` para Oro; los estados de bloque se mantienen ligeros con subclases por metal.
- **NBT compatible:** bloques viejos de Hierro/Oro cargan como `new`/`polished` sin encerar y con contador 0; la Netherite conserva su resistencia a explosiones.

