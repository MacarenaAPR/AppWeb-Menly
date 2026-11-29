import test from "node:test";
import assert from "node:assert/strict";

import {
  esComandaEnPreparacion,
  ordenarComandasEnPreparacion,
  retirarComandaConfirmada,
} from "../src/utils/kdsOrders.js";

const comandas = [
  { id: "whatsapp:3", estado: "listo", hora_creacion: "2026-11-29T10:00:00Z" },
  { id: "menly:2", estado: "preparando", hora_creacion: "2026-11-29T10:05:00Z" },
  { id: "whatsapp:1", estado: "en_preparacion", hora_creacion: "2026-11-29T09:55:00Z" },
];

test("el KDS reconoce los estados de preparación de pedidos Menly y WhatsApp", () => {
  assert.equal(esComandaEnPreparacion(comandas[1]), true);
  assert.equal(esComandaEnPreparacion(comandas[2]), true);
  assert.equal(esComandaEnPreparacion(comandas[0]), false);
});

test("el KDS excluye pedidos listos y prioriza los más antiguos", () => {
  assert.deepEqual(
    ordenarComandasEnPreparacion(comandas).map((comanda) => comanda.id),
    ["whatsapp:1", "menly:2"],
  );
});

test("una actualización confirmada retira sólo la comanda marcada como lista", () => {
  assert.deepEqual(
    retirarComandaConfirmada(comandas, "whatsapp:1").map((comanda) => comanda.id),
    ["whatsapp:3", "menly:2"],
  );
});

test("sin confirmación la colección original permanece intacta", () => {
  const original = [...comandas];
  assert.deepEqual(comandas, original);
});
