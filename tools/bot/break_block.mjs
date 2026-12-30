// Bot de pruebas: entra al servidor, se coloca sobre una barrera encima del
// bloque indicado, cambia de modo de juego y rompe ese bloque como un jugador.
//
// Uso: node break_block.mjs <host> <puerto_juego> <nombre> <x> <y> <z> <survival|creative>
// Requiere el servidor en modo offline y el bot con permisos de operador (la
// prueba en Python se los da con `op <nombre>` antes de llamarlo).
//
// Dependencia solo para pruebas:  cd tools/bot && npm install
// Con BOT_DEBUG=1 escribe el detalle de cada paso por la salida de errores.

import { createRequire } from "module";

const require = createRequire(import.meta.url);
const mineflayer = require("mineflayer");
const { Vec3 } = require("vec3");

const [host, port, name, xs, ys, zs, gamemode] = process.argv.slice(2);
const target = new Vec3(Number(xs), Number(ys), Number(zs));
// Se coloca a tres bloques del tubo (no encima) para no recoger con su iman
// los objetos que caen al romperlo, pero dentro del alcance de rotura.
const stand = new Vec3(target.x + 3.5, target.y, target.z + 0.5);
const limit = setTimeout(() => {
  console.error("BOT: tiempo agotado");
  process.exit(1);
}, 60000);

const bot = mineflayer.createBot({
  host,
  port: Number(port),
  username: name,
  version: "1.20.1",
  auth: "offline",
});

let done = false;

function dbg(message) {
  if (process.env.BOT_DEBUG) {
    console.error(`[bot] ${message}`);
  }
}

function finish(code, message) {
  if (done) {
    return;
  }
  done = true;
  clearTimeout(limit);
  if (message) {
    console.log(message);
  }
  try {
    bot.quit("fin");
  } catch (error) {
    // el socket ya puede estar cerrado
  }
  setTimeout(() => process.exit(code), 150);
}

bot.once("spawn", async () => {
  try {
    // Unas decimas sin fisica para que el teletransporte no pelee con el
    // servidor (el bot mandaria paquetes de la posicion vieja y el servidor
    // lo devolveria). Despues se enciende y el bot queda de pie sobre la
    // barrera; en supervivencia el servidor lo expulsaria si sigue flotando.
    const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
    bot.physicsEnabled = false;
    dbg(`spawn en ${bot.entity.position}`);
    bot.chat(`/gamemode ${gamemode} ${name}`);
    bot.chat(`/tp ${name} ${stand.x} ${stand.y} ${stand.z} 0 90`);
    await sleep(400);
    bot.physicsEnabled = true;
    for (let i = 0; i < 60 && bot.entity.position.distanceTo(stand) > 1.2; i++) {
      await bot.waitForTicks(1);
    }
    await bot.waitForTicks(3);
    dbg(`posicion ${bot.entity.position}, suelo ${bot.entity.onGround}`);

    // mineflayer no conoce los estados de bloque del mod (linepipes), asi que
    // se guia por el id de estado. Al romper una tuberia con H8-F6 puede quedar
    // un bloque suelto (loose_attachment) u otro estado: cualquier cambio de
    // stateId respecto al bloque original cuenta como roto.
    const exists = (blk) => Boolean(blk) && blk.stateId !== 0;
    let block = null;
    for (let i = 0; i < 60 && !exists(block); i++) {
      block = bot.blockAt(target);
      if (!exists(block)) {
        await bot.waitForTicks(2);
      }
    }
    dbg(`bloque estado ${block && block.stateId}`);
    if (!exists(block)) {
      finish(1, `BOT: no veo ninguna tuberia en ${target} (pos ${bot.entity.position})`);
      return;
    }
    const initialId = block.stateId;
    const stillPipe = (blk) => exists(blk) && blk.stateId === initialId;
    await bot.lookAt(new Vec3(target.x + 0.5, target.y + 0.5, target.z + 0.5), true);

    // Rotura como jugador: START_DESTROY_BLOCK al empezar. En creativo el
    // servidor rompe al instante; en supervivencia se mantiene y luego se
    // manda STOP_DESTROY_BLOCK cuando ya paso la dureza (1.5 a mano limpia son
    // unos 45 ticks; se esperan 60 por margen).
    const dig = (status, sequence) =>
      bot._client.write("block_dig", { status, location: target, face: 1, sequence });
    dig(0, 0);
    const hold = gamemode === "creative" ? 6 : 60;
    for (let i = 0; i < hold && stillPipe(bot.blockAt(target)); i++) {
      await bot.waitForTicks(1);
    }
    if (gamemode !== "creative" && stillPipe(bot.blockAt(target))) {
      dig(2, 1);
      for (let i = 0; i < 20 && stillPipe(bot.blockAt(target)); i++) {
        await bot.waitForTicks(1);
      }
    }
    await bot.waitForTicks(6);
    if (stillPipe(bot.blockAt(target))) {
      finish(1, "BOT: la tuberia sigue puesta");
    } else {
      finish(0, `BOT: tuberia rota en modo ${gamemode}`);
    }
  } catch (error) {
    finish(1, `BOT: error ${error && error.message ? error.message : error}`);
  }
});

bot.on("kicked", (reason) => finish(1, `BOT: expulsado ${JSON.stringify(reason)}`));
bot.on("error", (error) => finish(1, `BOT: error ${error.message}`));
bot.on("end", (reason) => finish(1, `BOT: desconectado (${reason})`));
