# 4. Levantamiento del plan de capacitación

## 4.1 Enfoque

Capacitación práctica con tenant de prueba, datos ficticios, guía visual y evaluación por desempeño. Conocimientos previos comunes: navegación web, correo y uso básico de computador/teléfono. No usar producción durante ejercicios.

| Perfil | Objetivos y contenidos | Duración | Evaluación (aprobación) |
|---|---|---:|---|
| Dueño/Gerente | sesión, dashboard, catálogo completo, operación, métricas, usuarios, configuración, respaldo, legal | 6 h en 2 sesiones | 85%; completar 10/12 tareas críticas sin ayuda |
| Administrador | catálogo, pedidos, KDS, reservas, solicitudes, métricas y límites de configuración | 4 h | 80%; flujo pedido completo y 8/10 tareas |
| Atención/empleado | pedidos manuales/públicos, estados, reservas, solicitudes y notificaciones | 3 h | 80%; cero error crítico en pedido/entrega |
| Cocina | activar sesión, leer comanda/extras, audio, marcar listo, reconexión/cierre | 1,5 h | 100% de estados correctos en 5 comandas |
| Superadmin Menly | alta tenant, plan/flags, perfiles, seguridad admin, imports/reportes, soporte | 6 h | checklist técnico completo y aislamiento demostrado |
| Cliente final | QR, menú, personalización, carrito, seguimiento/reserva | ayuda de 5–10 min | completar pedido de prueba sin asistencia |

## 4.2 Sesiones sugeridas

### Sesión A: acceso y seguridad

Login/logout, “Recuérdame”, inactividad, roles, datos sensibles, recuperación asistida y notificaciones. Ejercicio: iniciar, identificar rol, activar Push y cerrar sesión. No aprobar si comparte contraseña o ignora tenant.

### Sesión B: catálogo

Categorías, producto, imagen, disponibilidad, destacado, oferta, variantes y extras. Ejercicio: crear “Hamburguesa capacitación” con dos tamaños, un grupo obligatorio y descuento; verificar menú y luego desactivar.

### Sesión C: operación

Pedido público, pedido manual, entrega/mesa, estados, cancelación, seguimiento y KDS. Ejercicio: crear dos pedidos de origen distinto, pasarlos a preparación/listo/entregado y confirmar sincronización.

### Sesión D: reservas y especiales

Reserva pública/manual, filtros, mesa, estados; solicitud especial y conversión. Ejercicio: detectar duplicado/mesa ocupada y resolver una solicitud con tres ítems.

### Sesión E: administración

Dashboard, métricas/reportes, usuarios, horarios, pagos, integraciones, respaldo, documentos y derechos de datos. Ejercicio: crear empleado, restringir tareas, configurar horario/pago, generar JSON y revisar solicitud de datos.

## 4.3 Checklists

### Dueño

- [ ] Publica categoría y producto correctos.
- [ ] Configura disponibilidad, promoción, variante y extra.
- [ ] Crea usuario con rol correcto y conoce límites.
- [ ] Configura horarios/pagos/delivery/notificaciones.
- [ ] Gestiona pedido, reserva y solicitud hasta cierre.
- [ ] Abre KDS y verifica actualización.
- [ ] Interpreta métricas sin llamarlas pagos cobrados.
- [ ] Descarga respaldo y explica su alcance limitado.
- [ ] Publica documento solo tras revisión autorizada.

### Atención/cocina

- [ ] Confirma tenant y número de pedido.
- [ ] Lee variante, extras, observaciones, entrega y pago.
- [ ] Aplica únicamente transición permitida.
- [ ] No duplica pedido al reintentar.
- [ ] Reconoce 401, 409, pérdida de red y escalamiento.

## 4.4 Material y soporte

Manual con capturas del inventario, ficha rápida por rol, ambiente de práctica, videos cortos, FAQ y matriz de escalamiento. Encuesta inmediata y seguimiento a 7/30 días. Registrar asistencia, resultado, errores críticos, retroalimentación y plan de refuerzo. Soporte: canal único con ID de incidencia, horario y SLA acordado; no está implementado como módulo Menly, por lo que es **PROPUESTA O RECOMENDACIÓN**.

