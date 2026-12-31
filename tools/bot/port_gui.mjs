// Bot de pruebas para la pantalla del puerto de LinePipes.
// Habla el protocolo vanilla de Minecraft 1.20.1 con mineflayer, pero
// interpreta los paquetes Forge de apertura de menu (custom_payload fml:play)
// y contesta con window_click / enchant_item igual que lo haria el cliente.
//
// Uso: node port_gui.mjs <host> <puerto_juego> <nombre>
// Luego se le mandan ordenes por stdin, una por linea:
//   OPEN <x> <y> <z> <dir>
//   BUTTON <id>
//   SHIFT <itemName>
//   SHIFT_AT <slotIndex>
//   REMOVE <x> <y> <z> <dir>
//   USE <x> <y> <z> <dir>
//   BLOCK <x> <y> <z>
//   DIG <x> <y> <z> <survival|creative>
//   HAND <0-8>
//   STATE
//   CLOSE
//   QUIT
// Responde una linea JSON por orden en stdout.

import { createRequire } from "module";

const require = createRequire(import.meta.url);
const mineflayer = require("mineflayer");
const { Vec3 } = require("vec3");
const mcData = require("minecraft-data")("1.20.1");

const [host, port, name] = process.argv.slice(2);
const bot = mineflayer.createBot({
  host,
  port: Number(port),
  username: name,
  version: "1.20.1",
  auth: "offline",
});

const itemName = (id) => (mcData.items[id] ? mcData.items[id].name : String(id));
const normalizeName = (name) => String(name || "").replace(/^minecraft:/, "");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const state = {
  windowId: null,
  stateId: 0,
  slots: [],
  data: {},
  openInfo: null,
  openSeq: 0,
  updatedAt: 0,
  beUpdates: 0,
  lastBePos: null,
};

function readVarInt(buf, pos) {
  let value = 0;
  let shift = 0;
  while (pos.i < buf.length) {
    const byte = buf[pos.i++];
    value |= (byte & 0x7f) << shift;
    if ((byte & 0x80) === 0) {
      return value;
    }
    shift += 7;
  }
  return value;
}

function readString(buf, pos) {
  const length = readVarInt(buf, pos);
  const text = buf.slice(pos.i, pos.i + length).toString("utf8");
  pos.i += length;
  return text;
}

function parseComponent(raw) {
  try {
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === "object") {
      return {
        json: parsed,
        translate: parsed.translate || null,
        text: parsed.text || parsed.translate || raw,
      };
    }
    return { json: parsed, translate: null, text: String(parsed) };
  } catch (error) {
    return { json: raw, translate: null, text: raw };
  }
}

function parseOpenContainer(data) {
  const buf = Buffer.from(data);
  const pos = { i: 0 };
  const discriminator = readVarInt(buf, pos);
  if (discriminator !== 1) {
    return null;
  }
  const menuId = readVarInt(buf, pos);
  const windowId = readVarInt(buf, pos);
  const title = parseComponent(readString(buf, pos));
  const extraLength = readVarInt(buf, pos);
  const extra = buf.slice(pos.i, pos.i + extraLength);
  const extraPos = { i: 0 };
  const blockPos = extra.subarray(0, 8);
  extraPos.i = 8;
  let faceOrdinal = null;
  let inventory = null;
  if (extraPos.i < extra.length) {
    faceOrdinal = readVarInt(extra, extraPos);
  }
  if (extraPos.i < extra.length) {
    inventory = parseComponent(readString(extra, extraPos));
  }
  return {
    menuId,
    windowId,
    title,
    faceOrdinal,
    inventory,
    blockPos: Array.from(blockPos),
  };
}

bot._client.on("custom_payload", (packet) => {
  if (process.env.BOT_DEBUG) process.stderr.write(`custom_payload ${packet.channel} ${packet.data && packet.data.length}\n`);
  if (packet.channel === "fml:play" && packet.data) {
    try {
      const parsed = parseOpenContainer(packet.data);
      if (parsed) {
        state.openInfo = parsed;
        state.openSeq += 1;
        state.data = {};
      }
    } catch (error) {
      // Otro mensaje del canal fml:play que no es OpenContainer.
    }
  }
});

bot._client.on("window_items", (packet) => {
  if (packet.windowId !== 0) {
    state.windowId = packet.windowId;
    state.stateId = packet.stateId;
    state.slots = packet.items;
    state.data = { ...state.data };
    state.updatedAt += 1;
  }
});

bot._client.on("set_slot", (packet) => {
  if (state.windowId !== null && packet.windowId === state.windowId) {
    state.slots[packet.slot] = packet.item;
    state.stateId = packet.stateId;
    state.updatedAt += 1;
  }
});

bot._client.on("craft_progress_bar", (packet) => {
  if (state.windowId !== null && packet.windowId === state.windowId) {
    state.data[packet.property] = packet.value;
  }
});

bot._client.on("block_entity_data", (packet) => {
  if (packet && packet.location) {
    state.beUpdates += 1;
    state.lastBePos = [packet.location.x, packet.location.y, packet.location.z];
  }
});

function slotCount(slot) {
  if (!slot || slot.present === false || !slot.itemCount) {
    return 0;
  }
  return slot.itemCount;
}

function slotName(slot) {
  if (!slot || slot.present === false || !slot.itemCount) {
    return null;
  }
  return itemName(slot.itemId);
}

function summarizeSlots() {
  const result = {};
  state.slots.forEach((slot, index) => {
    const count = slotCount(slot);
    if (count > 0) {
      result[index] = `${slotName(slot)} x${count}`;
    }
  });
  return result;
}

function waitForUpdate(previous, timeoutMs = 1200) {
  return new Promise((resolve) => {
    const started = Date.now();
    const timer = setInterval(() => {
      if (state.updatedAt !== previous || Date.now() - started >= timeoutMs) {
        clearInterval(timer);
        resolve(state.updatedAt !== previous);
      }
    }, 25);
  });
}

let sequence = 0;

// Cursor en el centro de la cara pulsada (coordenadas locales 0..1): reproduce
// el impacto real de un cliente sobre la forma de seleccion (puerto/brazo/nucleo).
function faceCursor(dir) {
  switch (dir) {
    case 0: return [0.5, 0.001, 0.5]; // DOWN
    case 1: return [0.5, 0.999, 0.5]; // UP
    case 2: return [0.5, 0.5, 0.001]; // NORTH
    case 3: return [0.5, 0.5, 0.999]; // SOUTH
    case 4: return [0.001, 0.5, 0.5]; // WEST
    case 5: return [0.999, 0.5, 0.5]; // EAST
    default: return [0.5, 0.5, 0.5];
  }
}

function useBlock(x, y, z, dir, hand = 0) {
  if (process.env.BOT_DEBUG) process.stderr.write(`useBlock ${x} ${y} ${z} dir=${dir} hand=${hand} pos=${bot.entity.position}\n`);
  const [cx, cy, cz] = faceCursor(dir);
  bot._client.write("block_place", {
    hand,
    location: new Vec3(x, y, z),
    direction: dir,
    cursorX: cx,
    cursorY: cy,
    cursorZ: cz,
    insideBlock: false,
    sequence: sequence++,
  });
}

function setSneak(sneaking) {
  bot._client.write("entity_action", {
    entityId: bot.entity.id,
    actionId: sneaking ? 0 : 1,
    jumpBoost: 0,
  });
}

async function handle(line) {
  const parts = line.trim().split(/\s+/);
  const command = (parts[0] || "").toUpperCase();
  if (command === "OPEN") {
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    const dir = Number(parts[4] || 0);
    const previousOpen = state.openSeq;
    state.windowId = null;
    state.slots = [];
    state.data = {};
    useBlock(x, y, z, dir);
    const deadline = Date.now() + 2500;
    while (Date.now() < deadline) {
      if (state.openSeq > previousOpen && state.openInfo
          && state.windowId === state.openInfo.windowId) {
        break;
      }
      await sleep(30);
    }
    await sleep(150);
    return {
      event: "opened",
      ok: state.openInfo !== null && state.windowId === state.openInfo.windowId,
      windowId: state.windowId,
      title: state.openInfo && state.openInfo.title,
      faceOrdinal: state.openInfo && state.openInfo.faceOrdinal,
      inventory: state.openInfo && state.openInfo.inventory,
      data: state.data,
      slotCount: state.slots.length,
      slots: summarizeSlots(),
    };
  }
  if (command === "BUTTON") {
    const id = Number(parts[1]);
    if (state.windowId === null) {
      return { event: "button", ok: false, error: "no open window" };
    }
    bot._client.write("enchant_item", { windowId: state.windowId, enchantment: id });
    await sleep(350);
    return { event: "button", ok: true, id, data: state.data, slots: summarizeSlots() };
  }
  if (command === "SHIFT" || command === "SHIFT_AT") {
    if (state.windowId === null) {
      return { event: "shift", ok: false, error: "no open window" };
    }
    let index = -1;
    if (command === "SHIFT_AT") {
      index = Number(parts[1]);
    } else {
      const wanted = normalizeName(parts[1]);
      // The first filterSlots slots are the visible tier grid (3/6/9/15);
      // the player inventory always occupies the last 36 menu slots.
      for (let i = Math.max(0, state.slots.length - 36); i < state.slots.length; i++) {
        if (normalizeName(slotName(state.slots[i])) === wanted) {
          index = i;
          break;
        }
      }
    }
    if (index < 0) {
      return { event: "shift", ok: false, error: `slot not found (${parts.join(" ")})` };
    }
    const previous = state.updatedAt;
    bot._client.write("window_click", {
      windowId: state.windowId,
      stateId: state.stateId,
      slot: index,
      mouseButton: 0,
      mode: 1,
      changedSlots: [],
      cursorItem: { present: false },
    });
    const changed = await waitForUpdate(previous);
    await sleep(120);
    return {
      event: "shift",
      ok: true,
      slot: index,
      changed,
      windowId: state.windowId,
      data: state.data,
      slots: summarizeSlots(),
    };
  }
  if (command === "CLICK_AT") {
    if (state.windowId === null) {
      return { event: "click", ok: false, error: "no open window" };
    }
    const index = Number(parts[1]);
    const button = Number(parts[2] || 0);
    const previous = state.updatedAt;
    bot._client.write("window_click", {
      windowId: state.windowId,
      stateId: state.stateId,
      slot: index,
      mouseButton: button,
      mode: 0,
      changedSlots: [],
      cursorItem: { present: false },
    });
    const changed = await waitForUpdate(previous);
    await sleep(120);
    return {
      event: "click",
      ok: true,
      slot: index,
      changed,
      windowId: state.windowId,
      data: state.data,
      slots: summarizeSlots(),
    };
  }
  if (command === "CLICK_MODE") {
    if (state.windowId === null) {
      return { event: "click_mode", ok: false, error: "no open window" };
    }
    const index = Number(parts[1]);
    const button = Number(parts[2] || 0);
    const mode = Number(parts[3] || 0);
    let cursorItem = { present: false };
    if (parts[4]) {
      const wanted = normalizeName(parts[4]);
      const def = mcData.itemsByName[wanted];
      if (!def) {
        return { event: "click_mode", ok: false, error: `unknown item ${parts[4]}` };
      }
      cursorItem = {
        present: true,
        itemId: def.id,
        itemCount: Number(parts[5] || 1),
      };
    }
    const previous = state.updatedAt;
    bot._client.write("window_click", {
      windowId: state.windowId,
      stateId: state.stateId,
      slot: index,
      mouseButton: button,
      mode,
      changedSlots: [],
      cursorItem,
    });
    const changed = await waitForUpdate(previous);
    await sleep(140);
    return {
      event: "click_mode",
      ok: true,
      slot: index,
      button,
      mode,
      changed,
      windowId: state.windowId,
      data: state.data,
      slots: summarizeSlots(),
    };
  }
  if (command === "REMOVE") {
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    const dir = Number(parts[4] || 0);
    const hand = Number(parts[5] || 0);
    setSneak(true);
    await sleep(120);
    useBlock(x, y, z, dir, hand);
    await sleep(450);
    setSneak(false);
    await sleep(150);
    return { event: "removed", ok: true };
  }
  if (command === "USE_AT") {
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    const dir = Number(parts[4] || 0);
    const cx = Number(parts[5]);
    const cy = Number(parts[6]);
    const cz = Number(parts[7]);
    const hand = Number(parts[8] || 0);
    const before = state.beUpdates;
    bot._client.write("block_place", {
      hand,
      location: new Vec3(x, y, z),
      direction: dir,
      cursorX: cx,
      cursorY: cy,
      cursorZ: cz,
      insideBlock: false,
      sequence: sequence++,
    });
    await sleep(500);
    return {
      event: "use",
      ok: true,
      beUpdates: state.beUpdates - before,
      lastBePos: state.lastBePos,
      windowId: state.windowId,
      openSeq: state.openSeq,
    };
  }
  if (command === "DIG_POINT") {
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    const px = Number(parts[4]);
    const py = Number(parts[5]);
    const pz = Number(parts[6]);
    const mode = (parts[7] || "survival").toLowerCase();
    const target = new Vec3(x, y, z);
    const point = new Vec3(x + px / 16, y + py / 16, z + pz / 16);
    await bot.lookAt(point, true);
    await sleep(180);
    const dig = (status) => bot._client.write("block_dig", {
      status,
      location: target,
      face: 1,
      sequence: sequence++,
    });
    dig(0);
    await sleep(mode === "creative" ? 350 : 260);
    if (mode !== "creative") {
      dig(1);
    }
    await sleep(200);
    const after = bot.blockAt(target);
    return {
      event: "dig_point",
      ok: true,
      mode,
      name: after ? after.name : null,
      stateId: after ? after.stateId : null,
    };
  }
  if (command === "WINDOW") {
    return {
      event: "window",
      ok: state.windowId !== null,
      windowId: state.windowId,
      openInfo: state.openInfo,
      data: state.data,
      slotCount: state.slots.length,
    };
  }
  if (command === "USE") {
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    const dir = Number(parts[4] || 0);
    const hand = Number(parts[5] || 0);
    const before = state.beUpdates;
    useBlock(x, y, z, dir, hand);
    await sleep(500);
    return {
      event: "use",
      ok: true,
      beUpdates: state.beUpdates - before,
      lastBePos: state.lastBePos,
    };
  }
  if (command === "BLOCK") {
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    await sleep(50);
    const blk = bot.blockAt(new Vec3(x, y, z));
    return {
      event: "block",
      ok: true,
      stateId: blk ? blk.stateId : null,
      name: blk ? blk.name : null,
      type: blk ? blk.type : null,
      boundingBox: blk ? blk.boundingBox : null,
    };
  }
  if (command === "DIG") {
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    const mode = (parts[4] || "survival").toLowerCase();
    const target = new Vec3(x, y, z);
    const exists = (blk) => Boolean(blk) && blk.stateId !== 0;
    let block = null;
    for (let i = 0; i < 60 && !exists(block); i++) {
      block = bot.blockAt(target);
      if (!exists(block)) {
        await sleep(100);
      }
    }
    if (!exists(block)) {
      return { event: "dig", ok: false, error: `no block at ${x} ${y} ${z}` };
    }
    const initialId = block.stateId;
    const stillSame = (blk) => exists(blk) && blk.stateId === initialId;
    await bot.lookAt(new Vec3(x + 0.5, y + 0.5, z + 0.5), true);
    const dig = (status) => bot._client.write("block_dig", {
      status,
      location: target,
      face: 1,
      sequence: sequence++,
    });
    dig(0);
    const hold = mode === "creative" ? 6 : 60;
    for (let i = 0; i < hold && stillSame(bot.blockAt(target)); i++) {
      await sleep(50);
    }
    if (mode !== "creative" && stillSame(bot.blockAt(target))) {
      dig(2);
      for (let i = 0; i < 20 && stillSame(bot.blockAt(target)); i++) {
        await sleep(50);
      }
    }
    await sleep(300);
    const after = bot.blockAt(target);
    return {
      event: "dig",
      ok: !stillSame(after),
      mode,
      initialId,
      stateId: after ? after.stateId : null,
      name: after ? after.name : null,
      type: after ? after.type : null,
    };
  }
  if (command === "LEFT_AT") {
    // Clic izquierdo real: mira al punto local exacto del bloque y envia
    // block_dig START; el servidor hace su propio pick para decidir puerto/pipe.
    const x = Number(parts[1]);
    const y = Number(parts[2]);
    const z = Number(parts[3]);
    const lx = Number(parts[4]);
    const ly = Number(parts[5]);
    const lz = Number(parts[6]);
    const target = new Vec3(x, y, z);
    await bot.lookAt(new Vec3(x + lx, y + ly, z + lz), true);
    await sleep(150);
    const dig = (status) => bot._client.write("block_dig", {
      status,
      location: target,
      face: 4,
      sequence: sequence++,
    });
    dig(0);
    await sleep(280);
    dig(1);
    await sleep(250);
    return { event: "left_at", ok: true, target: [lx, ly, lz] };
  }
  if (command === "HAND") {
    const slot = Number(parts[1]);
    bot.setQuickBarSlot(slot);
    await sleep(150);
    return { event: "hand", ok: true, slot };
  }
  if (command === "STATE") {
    return {
      event: "state",
      windowId: state.windowId,
      stateId: state.stateId,
      data: state.data,
      slotCount: state.slots.length,
      slots: summarizeSlots(),
    };
  }
  if (command === "CLOSE") {
    if (state.windowId !== null) {
      bot._client.write("close_window", { windowId: state.windowId });
    }
    await sleep(150);
    const old = state.windowId;
    state.windowId = null;
    state.slots = [];
    state.data = {};
    return { event: "closed", ok: true, oldWindowId: old };
  }
  if (command === "QUIT") {
    setTimeout(() => process.exit(0), 100);
    return { event: "quit", ok: true };
  }
  return { event: "unknown", ok: false, error: line };
}

let chain = Promise.resolve();
const readline = require("readline");
const rl = readline.createInterface({ input: process.stdin, terminal: false });
rl.on("line", (line) => {
  if (!line.trim()) {
    return;
  }
  chain = chain.then(async () => {
    try {
      const reply = await handle(line);
      process.stdout.write(`${JSON.stringify(reply)}\n`);
    } catch (error) {
      process.stdout.write(`${JSON.stringify({ event: "error", ok: false, error: error.message })}\n`);
    }
  });
});
rl.on("close", () => {
  chain.then(() => setTimeout(() => process.exit(0), 200));
});

bot.once("spawn", () => {
  bot.physicsEnabled = false;
  process.stdout.write(`${JSON.stringify({ event: "ready", ok: true, username: bot.username })}\n`);
});
bot.on("kicked", (reason) => {
  process.stdout.write(`${JSON.stringify({ event: "kicked", ok: false, reason })}\n`);
  process.exit(1);
});
bot.on("error", (error) => {
  process.stdout.write(`${JSON.stringify({ event: "error", ok: false, error: error.message })}\n`);
  process.exit(1);
});
setTimeout(() => {
  process.stdout.write(`${JSON.stringify({ event: "timeout", ok: false })}\n`);
  process.exit(1);
}, 120000);
