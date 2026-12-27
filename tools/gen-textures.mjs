// Genera las texturas del mod LinePipes: pipe_core, pipe_arm y pipe_cap, 16x16.
// node tools/gen-textures.mjs
// Sin dependencias: escribe PNG RGBA con zlib.

import { deflateSync } from "node:zlib";
import { writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUT = join(HERE, "..", "src", "main", "resources", "assets", "linepipes", "textures", "block");

// Cobre mate: tonos apagados, sin brillos fuertes.
const C = {
  edge: [0x38, 0x24, 0x1a],
  shade: [0x7f, 0x4c, 0x34],
  seam: [0x8e, 0x57, 0x3a],
  base: [0xac, 0x69, 0x43],
  light: [0xc0, 0x7d, 0x55],
  outline: [0x46, 0x2a, 0x1d],
  nut: [0x90, 0x59, 0x3b],
  nutHi: [0xda, 0xa0, 0x70],
  nutLo: [0x5a, 0x37, 0x25],
  arrow: [0xef, 0xc0, 0x96],
};

function blank() {
  return Array.from({ length: 16 }, () => Array.from({ length: 16 }, () => [0, 0, 0, 0]));
}

function put(px, x, y, color) {
  if (x < 0 || y < 0 || x > 15 || y > 15) return;
  px[y][x] = [...color, 255];
}

function fill(px, x0, y0, x1, y1, color) {
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) put(px, x, y, color);
}

function outline(px, x0, y0, x1, y1, color) {
  for (let x = x0; x <= x1; x++) { put(px, x, y0, color); put(px, x, y1, color); }
  for (let y = y0; y <= y1; y++) { put(px, x0, y, color); put(px, x1, y, color); }
}

// Base de toda pieza: relleno, borde oscuro y bisel (luz arriba-izquierda, sombra abajo-derecha).
function plate(px) {
  fill(px, 0, 0, 15, 15, C.base);
  outline(px, 0, 0, 15, 15, C.edge);
  fill(px, 1, 1, 14, 1, C.light);
  fill(px, 1, 1, 1, 14, C.light);
  fill(px, 1, 14, 14, 14, C.shade);
  fill(px, 14, 1, 14, 14, C.shade);
}

// Tuerca de 2x2: luz arriba-izquierda, cuerpo y sombra abajo-derecha.
function nut(px, x, y) {
  put(px, x, y, C.nutHi);
  put(px, x + 1, y, C.nut);
  put(px, x, y + 1, C.nut);
  put(px, x + 1, y + 1, C.nutLo);
}

function cornerNuts(px) {
  for (const [x, y] of [[2, 2], [12, 2], [2, 12], [12, 12]]) {
    nut(px, x, y);
  }
}

// --- nucleo: caja de union de placas de cobre con casquillo central ---
function core() {
  const px = blank();
  plate(px);
  // juntas entre las cuatro placas
  fill(px, 7, 2, 7, 13, C.shade);
  fill(px, 8, 2, 8, 13, C.light);
  fill(px, 2, 7, 13, 7, C.shade);
  fill(px, 2, 8, 13, 8, C.light);
  cornerNuts(px);
  // casquillo central (octogono) con tuerca cuadrada oscura en el centro
  fill(px, 6, 5, 9, 10, C.outline);
  fill(px, 5, 6, 10, 9, C.outline);
  fill(px, 6, 6, 9, 9, C.light);
  fill(px, 6, 6, 9, 6, C.nutHi);
  fill(px, 6, 6, 6, 9, C.nutHi);
  fill(px, 9, 7, 9, 9, C.shade);
  fill(px, 7, 9, 8, 9, C.shade);
  fill(px, 7, 7, 8, 8, C.outline);
  return px;
}

// --- brazo: placas de cobre con tuercas y flecha (apunta hacia arriba en la textura) ---
function arm() {
  const px = blank();
  plate(px);
  // juntas verticales: placa central (con la flecha) y dos placas laterales
  fill(px, 4, 2, 4, 13, C.seam);
  fill(px, 11, 2, 11, 13, C.seam);
  // placas laterales: una tuerca en cada esquina
  for (const x0 of [2, 12]) {
    nut(px, x0, 3);
    nut(px, x0, 11);
  }
  // flecha con contorno oscuro para que se lea a distancia
  fill(px, 7, 2, 8, 2, C.outline);
  put(px, 6, 3, C.outline);
  fill(px, 7, 3, 8, 3, C.arrow);
  put(px, 9, 3, C.outline);
  for (const y of [4, 5]) {
    put(px, 5, y, C.outline);
    fill(px, 6, y, 9, y, C.arrow);
    put(px, 10, y, C.outline);
  }
  put(px, 6, 6, C.outline);
  fill(px, 7, 6, 8, 6, C.arrow);
  put(px, 9, 6, C.outline);
  fill(px, 6, 7, 6, 12, C.outline);
  fill(px, 7, 7, 8, 12, C.arrow);
  fill(px, 9, 7, 9, 12, C.outline);
  fill(px, 6, 13, 9, 13, C.outline);
  return px;
}

// --- extremo: brida redonda de conexion sobre placa con cuatro tuercas ---
function cap() {
  const px = blank();
  plate(px);
  cornerNuts(px);
  for (let y = 0; y < 16; y++) {
    for (let x = 0; x < 16; x++) {
      const dx = x - 7.5;
      const dy = y - 7.5;
      const d2 = dx * dx + dy * dy;
      if (d2 <= 4.5) put(px, x, y, C.outline);
      else if (d2 <= 12.5) put(px, x, y, C.seam);
      else if (d2 <= 20.5) put(px, x, y, dx + dy <= 0 ? C.nutHi : C.light);
      else if (d2 <= 30.5) put(px, x, y, C.outline);
    }
  }
  return px;
}

function png(px) {
  const raw = Buffer.alloc((16 * 4 + 1) * 16);
  let at = 0;
  for (let y = 0; y < 16; y++) {
    raw[at++] = 0;
    for (let x = 0; x < 16; x++) {
      const [r, g, b, a] = px[y][x];
      raw[at++] = r; raw[at++] = g; raw[at++] = b; raw[at++] = a;
    }
  }
  const chunk = (type, data) => {
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(body) >>> 0);
    return Buffer.concat([length, body, crc]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(16, 0);
  header.writeUInt32BE(16, 4);
  header[8] = 8; header[9] = 6; header[10] = 0; header[11] = 0; header[12] = 0;
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", header),
    chunk("IDAT", deflateSync(raw, { level: 9 })),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

let table = null;
function crc32(buffer) {
  if (!table) {
    table = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      table[n] = c >>> 0;
    }
  }
  let crc = 0xffffffff;
  for (const byte of buffer) crc = table[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

mkdirSync(OUT, { recursive: true });
for (const [name, pixels] of [["pipe_core", core()], ["pipe_arm", arm()], ["pipe_cap", cap()]]) {
  const file = join(OUT, `${name}.png`);
  writeFileSync(file, png(pixels));
  console.log("wrote", file);
}
