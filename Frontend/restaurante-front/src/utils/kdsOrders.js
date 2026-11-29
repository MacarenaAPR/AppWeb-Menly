const ESTADOS_EN_PREPARACION = new Set(["en_preparacion", "preparando"]);

export function esComandaEnPreparacion(comanda) {
  return ESTADOS_EN_PREPARACION.has(comanda?.estado);
}

export function ordenarComandasEnPreparacion(comandas = []) {
  return comandas
    .filter(esComandaEnPreparacion)
    .slice()
    .sort((a, b) => {
      const fechaA = new Date(a.hora_creacion || 0).getTime();
      const fechaB = new Date(b.hora_creacion || 0).getTime();

      if (fechaA !== fechaB) return fechaA - fechaB;
      return String(a.id || "").localeCompare(String(b.id || ""));
    });
}

export function retirarComandaConfirmada(comandas = [], comandaId) {
  return comandas.filter((comanda) => comanda.id !== comandaId);
}
