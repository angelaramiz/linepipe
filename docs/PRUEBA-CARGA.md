# Prueba de carga de BuildCraft Community Edition 1.20.1

Fecha: 12 de diciembre de 2026.

## Entorno

- Servidor Forge 1.20.1 (47.4.10) instalado aparte en `prueba_servidor\`
- Java 17.0.21.1 (Adoptium), 2 GB de RAM
- Mod: `BuildCraft-Community-Edition-8.0.34+1.20.1+forge.jar`
- Sin otros mods (JEI y Jade son opcionales)

## Resultado

| Comprobación | Resultado |
|---|---|
| Arranque del servidor | ✓ `Done (2.255s)` |
| Errores o crash | ninguno |
| Registro de bloques | ✓ 7 bloques colocados con `setblock` |
| Registro de objetos | ✓ tuberías, motor, mesa de redstone y guía |
| Recetas | ✓ 76 recetas JSON cargadas |
| Apagado | ✓ limpio, mundos guardados |

## Bloques colocados

- `buildcraftbuilders:quarry`
- `buildcraftbuilders:builder`
- `buildcraftcore:engine`
- `buildcraftfactory:tank`
- `buildcraftfactory:distiller`
- `buildcraftsilicon:assembly_table`
- `buildcrafttransport:pipe_holder`

## Objetos dados

- `buildcrafttransport:wood_item` (tubería de madera)
- `buildcrafttransport:diamond_item` (tubería de diamante)
- `buildcraftcore:engine_redstone`
- `buildcraftbuilders:quarry`
- `buildcraftrobotics:redstone_board`
- `buildcraftlib:guide`

## Notas

- Las tuberías son objetos que colocan el bloque `pipe_holder`; por eso `setblock` con el nombre de la tubería no funciona.
- Los avisos de "Duplicate recipe ID" y "No key layers" son cosméticos, no impiden jugar.
- Falta la comprobación visual en cliente: no hay perfil 1.20.1 instalado y el cliente pide cuenta de Microsoft.
