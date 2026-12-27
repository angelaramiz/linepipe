# Referencias y lecturas de contexto

Esta página resume los mods de tuberías que se usaron como referencia para diseñar LinePipes y
explica en qué se diferencia. **No contiene código de terceros**: solo enlaces, resúmenes y notas de
licencia. Las consultas se hicieron el 27 de diciembre de 2026.

## Classic Pipes (J4gm)

- Repo: <https://github.com/J4gm/classicpipes>
- Wiki: <https://github.com/J4gm/classicpipes/wiki>
- Licencia: **CC BY-NC-SA 4.0** (`LICENSE.md` del repo; se puede usar y modificar, no vender, y las
  versiones modificadas deben publicarse con la misma licencia y crédito a J4gm).
- Plataformas: Fabric, NeoForge y Forge. En el espacio de trabajo se clonó la rama del tag
  `1.20.1-1.1.7` y se compiló para Forge 1.20.1 (47.4.10); está en `referencia/classicpipes` fuera
  de este repo y no forma parte de LinePipes.

### Qué hace

Mod de transporte de objetos y fluidos inspirado en versiones antiguas de BuildCraft y en Logistics
Pipes, con estética moderna. Combina dos capas:

- **Tuberías básicas de objetos:** cobre (extrae de contenedores con señal de redstone, 1 objeto
  cada 8 ticks; la avanzada extrae hasta una pila y tiene filtro), cobre avanzada, diamante
  (reparte según filtros por color de lado, con "Match Components", etiquetas y mods; si varios
  lados coinciden reparte en ronda), hierro (fija una dirección en cruces) y madera, entre otras.
- **Tuberías de red:** un sistema de tuberías conectadas a cofres y máquinas para ordenar, buscar y
  fabricar objetos automáticamente (proveedor, almacenamiento, enrutado, emparejamiento,
  almacenamiento con stock, etc.), con filtros que pueden usar objetos, etiquetas o mods y la opción
  de comparar componentes/NBT.

### Relación con LinePipes

Classic Pipes es una referencia de alcance: muestra hasta dónde se puede llegar con familias de
tuberías especializadas y una red de ordenación. LinePipes no copia esa estructura: reduce todo a
una tubería base con puertos por cara y flechas direccionales, y añade el despacho por prioridad,
demanda, espacio libre, orden y distancia con backpressure.

## Pretty Pipes (Ellpeck)

- Repo: <https://github.com/Ellpeck/PrettyPipes>
- Modrinth: <https://modrinth.com/mod/pretty-pipes> (Forge/NeoForge; incluye 1.20.1)
- Licencia: **MIT**.
- No se clonó en el espacio de trabajo; los datos salen de la página oficial de Modrinth, el README
  del repo y las claves de su paquete de idioma publicadas en el proyecto de traducciones
  CFPAOrg/Minecraft-Mod-Language-Package.

### Qué hace

Mod de transporte de objetos "todo incluido": tuberías simples que se mejoran con **módulos de tres
niveles** (bajo, medio, alto):

- **Extracción** (saca de inventarios adyacentes, con filtro y velocidad según nivel; los niveles
  altos evitan enviar de más), **recuperación** (lleva objetos de otros inventarios de la red hacia
  el contenedor adyacente), **artesanía**, **filtro**, **velocidad**, **prioridad** (alta/baja, tres
  niveles cada una), **límite de pila** y **redstone**.
- **Modificadores** para los filtros: daño, datos/NBT, etiqueta y mod; también aumentar el número
  de ranuras, orden aleatorio y ronda.
- **Llave de tubería** para modificar conexiones, colocar bloques como cubiertas y quitarlas o
  quitar la tubería; **terminal de objetos** y **terminal de artesanía** para la red.
- La página de Modrinth destaca que cada módulo tiene tres niveles para servir tanto al inicio como
  al final de la partida y que la llave permite cubrir conexiones.

### Relación con LinePipes

Pretty Pipes inspira la idea de que la **tubería sea simple** y que la pieza que aporta
funcionalidad sea un objeto aparte. LinePipes lo lleva a un único item (`linepipes:port`) que se
instala en la cara del tubo y concentra la interfaz de extracción, inserción y filtros, mientras
que el sentido del flujo lo marcan las flechas del tubo y no un módulo de extracción/recuperación.
El marcador de puerto de LinePipes es un atajo opcional al estilo de las prioridades por lado.

## BuildCraft Community Edition (BCCE)

- Continuación para 1.20.1: <https://github.com/BCCE-team/BuildCraft> (licencia **MPL-2.0**).
- Repo histórico: <https://github.com/BuildCraft/BuildCraft>. Su rama `8.0.x-1.20.1` quedó como
  copia del código de 1.12.2 (agosto de 2023), sin un 1.20.1 real.
- En el espacio de trabajo se descargó `BuildCraft-Community-Edition-8.0.34+1.20.1+forge.jar` y se
  probó su carga en un servidor Forge 1.20.1: 7 bloques colocados con `setblock`, objetos de
  tubería invocados y apagado limpio. Resumen en `PRUEBA-CARGA.md`; no forma parte de este repo.

### Relación con LinePipes

Es la referencia histórica del transporte por tuberías en Minecraft y la inspiración declarada de
varios mods posteriores, incluido Classic Pipes. LinePipes no reutiliza su código ni sus
texturas; solo toma la idea general de una red de tubos que mueve objetos y quiere añadirle el
reparto por estación.

## Cuadro comparativo

| Aspecto | LinePipes 0.5.0 | Classic Pipes 1.1.7 | Pretty Pipes (1.20.1) | BuildCraft CE 8.0.34 |
|---|---|---|---|---|
| Enfoque | Despacho por estación sobre una tubería base | Familias de tuberías básicas + red de ordenación y fabricación | Tubería simple + módulos de tres niveles + terminales | Transporte clásico por tuberías especializadas |
| Cómo conecta con inventarios | Item `linepipes:port` instalado en una cara del tubo | Cada tubería se conecta según su tipo | Tubería + módulos colocados en ella | Tuberías especializadas (extracción con cobre, etc.) |
| Dirección del flujo | Flechas `in`/`out` por brazo, giran con llave | Según tipo de tubería, redstone y filtros de lado | Módulos de extracción/recuperación + llave para cubrir conexiones | Reglas de cada tubería |
| Filtros | 9 ranuras por lado del puerto (extracción e inserción), lista blanca/negra, metadatos NBT, reglas por etiqueta/mod por comando | Filtros por objeto, etiqueta o mod; "Match Components" en varias tuberías | Módulos de filtro y modificadores (daño, NBT, etiqueta, mod, ranuras, orden) | Filtros/extracción según tubería |
| Ritmo | 1 objeto por ciclo, ciclo cada 0,5 s por red | 1 objeto cada 8 ticks (0,4 s) en cobre básica; avanzada extrae pilas | Depende del nivel de módulo de velocidad/extracción | El de cada tubería |
| Prioridad/orden | Prioridad por cara (0-99) y orden de línea (0-99) por comando o en la pantalla del puerto | Enrutado por filtros y red | Módulos de prioridad alta/baja y velocidad | Lógica de cada tubería |
| Extra * | Marcador de puerto opcional, comandos de administración | Red de tuberías, artesanía automática, fluidos | Terminales, artesanía automática, cubiertas, redstone | Amplio ecosistema de máquinas y energía |
| Licencia | Código del proyecto bajo MIT (ver `mods.toml`) | CC BY-NC-SA 4.0 | MIT | MPL-2.0 |

\* "Extra" solo menciona lo más destacado de cada uno; no es una lista exhaustiva.

## Fuentes consultadas

- Classic Pipes, README, wiki y `LICENSE.md` del clon local `referencia/classicpipes`
  (tag `1.20.1-1.1.7`): <https://github.com/J4gm/classicpipes> y
  <https://github.com/J4gm/classicpipes/wiki>.
- Pretty Pipes, página de Modrinth, README del repo y claves de idioma públicas:
  <https://modrinth.com/mod/pretty-pipes>, <https://github.com/Ellpeck/PrettyPipes> y
  <https://github.com/CFPAOrg/Minecraft-Mod-Language-Package>.
- BuildCraft Community Edition, repo del equipo BCCE, README del proyecto local y prueba de carga
  del 12 de diciembre de 2026: <https://github.com/BCCE-team/BuildCraft> y
  <https://github.com/BuildCraft/BuildCraft>.
