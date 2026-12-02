# 5. Inventario de capturas

Usar tenant ficticio, ocultar correos/teléfonos/direcciones/tokens y no capturar `.env`, consola con secretos ni URLs KDS activas.

| ID | Documento | Módulo/pantalla | Ruta/rol | Acción y elementos | Pie sugerido |
|---|---|---|---|---|---|
| CAP-01 | Usuario | Login | `/`; todos | correo, clave, Recuérdame, reset | Acceso al panel Menly |
| CAP-02 | Usuario | Dashboard | `/dashboard/:slug`; todos | tarjetas, apertura, últimos pedidos | Panel principal del restaurante |
| CAP-03 | Usuario | Navegación | privada; todos | menú según rol | Opciones disponibles por perfil |
| CAP-04 | Usuario | Productos | `/carta-productos/:slug`; todos | búsqueda, filtros, disponibilidad | Gestión de carta y productos |
| CAP-05 | Usuario | Alta producto | `/carta-add/:slug`; dueño/admin | campos base y oferta | Registro de un producto |
| CAP-06 | Usuario | Variantes | edición; dueño/admin | tamaño/precio/activo | Variantes del producto |
| CAP-07 | Usuario | Personalización | edición; dueño/admin | grupos, mínimos, máximos y extras | Opciones y extras configurables |
| CAP-08 | Usuario | Pedidos | `/dashboard/:slug/pedidos`; todos | pestañas, filtros, métricas | Bandeja unificada de pedidos |
| CAP-09 | Usuario | Pedido manual | misma; todos | entrega, ítems, total | Creación de pedido manual |
| CAP-10 | Usuario | Estado pedido | misma; todos | transición y confirmación cancelación | Gestión del ciclo del pedido |
| CAP-11 | Usuario | Apertura KDS | Pedidos; todos | botón abrir cocina, sin mostrar token | Activación de pantalla de cocina |
| CAP-12 | Usuario | KDS | `/pedidos-cocina`; sesión KDS | comanda, extras, Marcar listo | Comandas activas de cocina |
| CAP-13 | Usuario | Reservas | `/dashboard/:slug/reservas`; todos | filtros, estados, mesa | Administración de reservas |
| CAP-14 | Usuario | Solicitudes | `/dashboard/:slug/solicitudes-especiales`; todos | lista y estados | Solicitudes especiales recibidas |
| CAP-15 | Usuario | Conversión | modal solicitud; todos | ítems, fecha, total | Conversión a pedido especial |
| CAP-16 | Usuario | Métricas | `/dashboard/:slug/metricas`; dueño/admin | KPI, gráficos, períodos | Indicadores del restaurante |
| CAP-17 | Usuario | Reportes | Métricas; dueño/admin | mensual/anual/guardados/exportación | Reportes de métricas |
| CAP-18 | Usuario | Bitácora | `/historial`; dueño | filtros y eventos | Trazabilidad de cambios |
| CAP-19 | Usuario | Información | Configuración; dueño/admin | logo/datos/delivery | Datos del establecimiento |
| CAP-20 | Usuario | Usuarios | Configuración; dueño | alta y lista de roles | Gestión de usuarios y permisos |
| CAP-21 | Usuario | Categorías | Configuración; dueño/admin | icono/orden/estado | Categorías de la carta |
| CAP-22 | Usuario | Mesas | Configuración; dueño/admin | número/nombre/estado | Configuración de mesas |
| CAP-23 | Usuario | Horarios | Configuración; dueño/admin | día/apertura/cierre | Horarios de atención |
| CAP-24 | Usuario | Pagos | Configuración; dueño/admin | métodos y activos | Métodos de pago informados |
| CAP-25 | Usuario | Notificaciones | Configuración; dueño | email y Push | Preferencias de notificación |
| CAP-26 | Usuario | Impresión | Configuración; dueño/admin | QR y enlace | Código QR del menú público |
| CAP-27 | Usuario/Mant. | Respaldo | Configuración; dueño/admin | último y crear JSON | Respaldo manual por restaurante |
| CAP-28 | Usuario | Legal | Configuración; dueño/admin | versión/publicación/derechos | Documentos y privacidad |
| CAP-29 | Usuario | Integraciones | Configuración; dueño | redes/WhatsApp/delivery | Canales externos del restaurante |
| CAP-30 | Usuario | Sistema | Configuración; dueño | slug/plan/enlace | Datos técnicos visibles |
| CAP-31 | Usuario | Menú público | `/restaurantes/:slug`; cliente | hero, categorías, productos | Página pública del restaurante |
| CAP-32 | Usuario | Producto público | modal; cliente | variante, extras, cantidad | Personalización antes del carrito |
| CAP-33 | Usuario | Carrito | modal; cliente | entrega, dirección, pago, privacidad | Envío de pedido por WhatsApp |
| CAP-34 | Usuario | Tienda cerrada | menú; cliente | aviso y próxima apertura | Restricción por horario |
| CAP-35 | Usuario | Seguimiento | `/seguimiento/pedido/:token`; cliente | progreso e ítems, token oculto | Seguimiento público del pedido |
| CAP-36 | Usuario | Reserva pública | menú; cliente | formulario y consentimiento | Solicitud de reserva en línea |
| CAP-37 | Usuario | Solicitud pública | menú; cliente | formulario completo | Solicitud especial del cliente |
| CAP-38 | Usuario | Documento legal | `/restaurantes/:slug/legal/:tipo`; cliente | versión/responsable/derechos | Política publicada del comercio |
| CAP-39 | Instalación | Health | `/healthz/`; técnico | 200 sin secretos | Verificación básica de API |
| CAP-40 | Instalación | Vercel/Render | panel proveedor; técnico | dominio/build verde, ocultar env | Estado del despliegue |
| CAP-41 | Mantención | Logs/Sentry | proveedor; técnico | evento sanitizado | Diagnóstico de incidente |
| CAP-42 | Capacitación | Ejercicio integral | staging; perfil | producto→pedido→KDS | Flujo práctico de capacitación |

