import test from "node:test";
import assert from "node:assert/strict";

import {
  classifyEssentialResults,
  isBackendUnavailableError,
  loadEssentialResources,
} from "../src/utils/backendAvailability.js";

test("clasifica errores de red, timeout y 5xx como indisponibilidad", () => {
  assert.equal(isBackendUnavailableError(new TypeError("Failed to fetch")), true);
  assert.equal(isBackendUnavailableError({ status: 408 }), true);
  assert.equal(isBackendUnavailableError({ status: 500 }), true);
  assert.equal(isBackendUnavailableError({ status: 502 }), true);
  assert.equal(isBackendUnavailableError({ status: 503 }), true);
  assert.equal(isBackendUnavailableError({ status: 504 }), true);
});

test("no activa mantenimiento por errores esperables del cliente", () => {
  for (const status of [400, 401, 403, 404]) {
    assert.equal(isBackendUnavailableError({ status }), false);
  }
});

test("prioriza una caída real si uno de los endpoints esenciales devuelve 404 y otro 503", () => {
  const result = classifyEssentialResults([
    { status: "rejected", reason: { status: 404 } },
    { status: "rejected", reason: { status: 503 } },
  ]);

  assert.equal(result.type, "maintenance");
  assert.equal(result.error.status, 503);
});

test("deja los 4xx normales fuera de mantenimiento", () => {
  const result = classifyEssentialResults([
    { status: "fulfilled", value: {} },
    { status: "rejected", reason: { status: 404 } },
  ]);

  assert.equal(result.type, "request-error");
});

test("considera disponible la carga cuando ambos endpoints esenciales responden", () => {
  const result = classifyEssentialResults([
    { status: "fulfilled", value: {} },
    { status: "fulfilled", value: [] },
  ]);

  assert.equal(result.type, "available");
});

test("simula una caída y la recuperación posterior de los recursos esenciales", async () => {
  let backendAvailable = false;
  const restaurantRequest = async () => {
    if (!backendAvailable) throw Object.assign(new Error("Service unavailable"), { status: 503 });
    return { id: 1, nombre_empresa: "Restaurante de prueba" };
  };
  const menuRequest = async () => {
    if (!backendAvailable) throw new TypeError("Failed to fetch");
    return { categorias: [] };
  };

  const outage = await loadEssentialResources([restaurantRequest, menuRequest]);
  assert.equal(outage.type, "maintenance");

  backendAvailable = true;
  const recovery = await loadEssentialResources([restaurantRequest, menuRequest]);
  assert.equal(recovery.type, "available");
  assert.equal(recovery.results[0].value.nombre_empresa, "Restaurante de prueba");
});
