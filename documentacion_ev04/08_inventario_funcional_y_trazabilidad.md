# 8. Inventario funcional y trazabilidad

## 8.1 Matriz maestra (52 funcionalidades)

Abreviaturas: D=dueño, A=admin, E=empleado, C=cliente, S=superadmin, K=sesión KDS.

| ID | Funcionalidad/interfaz | Rol | Endpoint principal | Modelo/dato | Fuente principal | Estado |
|---|---|---|---|---|---|---|
| F01 | Inicio de sesión | D/A/E | POST `/api/login/` | User, UsuarioRestaurante | `login.jsx`, `CustomLoginView` | IMPLEMENTADO |
| F02 | Refresh/logout | D/A/E | POST `/api/token/refresh/`, `/logout/` | Outstanding/BlacklistedToken | `api.js`, `auth_sessions.py` | IMPLEMENTADO |
| F03 | Recuperación asistida | público | POST `/api/password-reset-request/` | User | `login.jsx`, `PasswordResetRequestView` | PARCIALMENTE IMPLEMENTADO |
| F04 | Dashboard | D/A/E | GET `/api/mi-restaurante/`, `/dashboard/ultimos-pedidos/` | Restaurante/pedidos | `Dashboard.jsx`, `MiRestauranteView` | IMPLEMENTADO |
| F05 | Abrir/cerrar operación | D/A | PATCH `/mi-restaurante/estado-apertura/` | Restaurante, TurnoOperativo | `Dashboard.jsx`, `turnos_operativos.py` | IMPLEMENTADO |
| F06 | Notificaciones internas | D/A/E | GET/PATCH `/mi-restaurante/notificaciones/*` | Notificacion | `Dashboard.jsx`, vistas 1960+ | IMPLEMENTADO |
| F07 | Web Push | D | `/push/config/`, `/subscriptions/` | PushSubscription | `pushNotifications.js`, `webpush.py` | IMPLEMENTADO/config externa |
| F08 | Lista de productos | D/A/E | GET `/mi-restaurante/productos/` | Producto/Categoria | `CartaProductos.jsx`, `ProductoListView` | IMPLEMENTADO |
| F09 | Alta producto | D/A | POST `/productos/agregar/` | Producto | `body-carta-add.jsx`, serializer | IMPLEMENTADO |
| F10 | Editar/eliminar producto | D/A | PATCH `/actualizar/`, DELETE `/eliminar/` | Producto, BitacoraProducto | `body-carta-upload.jsx` | IMPLEMENTADO |
| F11 | Disponibilidad/destacado | D/A (UI también E) | PATCH `/productos/:id/` y `/actualizar/` | Producto | `card-productos.jsx`, permissions | PARCIAL: E inconsistente |
| F12 | Promoción/descuento | D/A | producto create/update | Producto | `OfertaProductoControl.jsx`, modelo | IMPLEMENTADO |
| F13 | Variantes | D/A | `/productos/:id/variantes/*` | ProductoVariante | `ProductoVariantesEditor.jsx` | IMPLEMENTADO |
| F14 | Grupos/extras | D/A | `/grupos-opciones/*` | GrupoOpcionesProducto, OpcionProducto | `ProductoOpcionesEditor.jsx` | IMPLEMENTADO |
| F15 | Categorías | D CRUD; A toggle | `/mi-restaurante/categorias/*` | Categoria, Icono | `categoria.jsx` | IMPLEMENTADO |
| F16 | Menú público | C | GET `/api/menu/:slug/` | Categoria/Producto | `home.jsx`, `menu_api` | IMPLEMENTADO |
| F17 | Click de producto | C | POST `/productos/:id/click/` | Producto.clicks | `home.jsx`, `ProductoClickView` | IMPLEMENTADO |
| F18 | Carrito/personalización | C | cliente local + pedido | snapshot | `home.jsx`, `productCustomization.js` | IMPLEMENTADO |
| F19 | Pedido WhatsApp | C | POST `/pedidos-whatsapp/:slug/` | PedidoWhatsApp, Idempotencia | `home.jsx`, serializers | IMPLEMENTADO |
| F20 | Seguimiento público | C | GET `/public/pedidos/seguimiento/:token/` | PedidoWhatsApp | `SeguimientoPedidoPage.jsx` | IMPLEMENTADO |
| F21 | Pedidos unificados | D/A/E | GET `/mi-restaurante/pedidos/unificados/` | tres pedidos | `Pedidos.jsx` | IMPLEMENTADO |
| F22 | Detalle/edición WhatsApp | D/A/E | GET/PATCH `/pedidos/whatsapp/:id/` | PedidoWhatsApp | `Pedidos.jsx` | IMPLEMENTADO |
| F23 | Estado WhatsApp | D/A/E | PATCH `/pedidos/whatsapp/:id/estado/` | PedidoWhatsApp, historial | estados service | IMPLEMENTADO |
| F24 | Pedido manual/POS | D/A/E | GET/POST `/pedidos/manuales/` | PedidoManual/Item | `Pedidos.jsx` | IMPLEMENTADO |
| F25 | Editar/estado manual | D/A/E | PATCH `/manuales/:id/` y `/estado/` | PedidoManual, historial | `Pedidos.jsx` | IMPLEMENTADO |
| F26 | Pedidos especiales | D/A/E | GET/POST/PATCH `/pedidos/especiales/*` | PedidoEspecial | `SolicitudesEspeciales.jsx` | IMPLEMENTADO |
| F27 | Activar KDS | D/A/E | POST `/cocina/activacion/` | ActivacionCocina | `Pedidos.jsx`, `cocina.py` | IMPLEMENTADO |
| F28 | Sesión KDS | K | POST `/cocina/activar/:token/` | SesionCocina | `CocinaActivar.jsx` | IMPLEMENTADO |
| F29 | Comandas KDS | K | GET `/cocina/comandas/` | tres pedidos | `PedidosCocina.jsx`, `cocina.py` | IMPLEMENTADO |
| F30 | Marcar listo/cerrar KDS | K | PATCH `/comandas/:id/estado/`, POST `/cerrar/` | pedido/sesión | mismos | IMPLEMENTADO |
| F31 | Reserva pública | C | POST `/reservas/:slug/` | Reserva, consentimiento | `ReservaForm.jsx` | IMPLEMENTADO |
| F32 | Reservas panel | D/A/E | GET `/mi-restaurante/reservas/` | Reserva | `Reserva.jsx` | IMPLEMENTADO |
| F33 | Crear/gestionar reserva | D/A/E | POST `/reservas/crear/`, PATCH `/:id/` | Reserva/Mesa | `Reserva.jsx` | IMPLEMENTADO |
| F34 | Solicitud especial pública | C | POST `/solicitudes-especiales/:slug/` | SolicitudEspecial | `SolicitudEspecialForm.jsx` | IMPLEMENTADO |
| F35 | Solicitudes panel | D/A/E | GET/POST/PATCH/DELETE `/mi-restaurante/solicitudes-especiales/*` | SolicitudEspecial | `SolicitudesEspeciales.jsx` | PARCIAL: DELETE denegado |
| F36 | Métricas resumen | D/A | GET `/metricas/resumen/` | pedidos/reservas | `Metricas.jsx`, services/metricas | IMPLEMENTADO |
| F37 | Productos más vistos | autenticado | GET `/productos-mas-clickeados/` | Producto | Dashboard/Métricas | IMPLEMENTADO |
| F38 | Reporte mensual/anual | D/A Pro+ | GET `/metricas/reporte-*` | ReporteMetrica | `Metricas.jsx` | IMPLEMENTADO |
| F39 | Guardar/listar/exportar reporte | D/A Pro+ | `/metricas/reportes/*` | ReporteMetrica | `Metricas.jsx`, admin | IMPLEMENTADO |
| F40 | Segmentación ML | D/A Full Pro | GET `/segmentacion-clientes/` | pedidos + caché | `Metricas.jsx`, segmentacion | IMPLEMENTADO; datos mínimos |
| F41 | Recomendación pública | C Full Pro | GET `/recomendaciones/` | productos/artefacto ML | `home.jsx`, recomendaciones | IMPLEMENTADO con fallback |
| F42 | Bitácora producto/pedidos | D | GET `/historial/`, `/historial/pedidos/` | bitácoras/historiales | `Historial.jsx` | IMPLEMENTADO |
| F43 | Configuración datos/logo | D edit; A lee | GET/PATCH `/configuracion/`, POST `/upload-logo/` | Restaurante | `info.jsx` | IMPLEMENTADO |
| F44 | Usuarios/roles | D CRUD; A lee | `/mi-restaurante/usuarios/*` | User, UsuarioRestaurante | `usuario.jsx` | IMPLEMENTADO |
| F45 | Mesas | D CRUD; A toggle | `/mi-restaurante/mesas/*` | Mesa | `mesas.jsx` | IMPLEMENTADO |
| F46 | Horarios | D CRUD; A operativo | `/mi-restaurante/horarios/*` | HorarioAtencion | `horarios.jsx` | IMPLEMENTADO |
| F47 | Métodos de pago | D CRUD; A toggle | `/mi-restaurante/metodos-pago/*` | MetodoPago | `metodos.jsx` | IMPLEMENTADO |
| F48 | Integraciones/redes | D | PATCH `/configuracion/` | Restaurante | `integraciones.jsx` | IMPLEMENTADO |
| F49 | QR/impresión | D/A | cliente (genera QR) | slug | `impresion.jsx` | IMPLEMENTADO |
| F50 | Backup JSON | D/A | GET/POST `/respaldos/`, `/ultimo/` | RespaldoRestaurante | `respaldoyseguridad.jsx` | PARCIAL: sin restore |
| F51 | Documentos legales | C/D/A | público legal; gestión documentos | DocumentoLegal | `legalprivacidad.jsx`, Cumplimiento | IMPLEMENTADO |
| F52 | Derechos/consentimiento | C/D/A | `/derechos-datos/*` | RegistroConsentimiento, SolicitudDerechosDatos, EventoAuditoria | privacidad service | IMPLEMENTADO técnico |

## 8.2 Estados y dependencias

- Pedido WhatsApp: recibido/pendiente_confirmación → confirmado/en_preparación → listo → en_reparto (delivery) → entregado; cancelación según transiciones.
- Manual: pendiente → preparando → listo → en_reparto (delivery) → entregado; cancelado.
- Especial: pendiente → confirmado → en_preparación → listo → entregado/cancelado.
- Reserva: pendiente, confirmada, rechazada, cancelada.
- Solicitud: pendiente, en revisión, aceptada, rechazada, completada.

Los estados exactos y transiciones se centralizan en `menu/services/estados_pedidos.py`; no deben documentarse desde etiquetas UI solamente.

## 8.3 Componentes deshabilitados/no implementados

| Elemento | Clasificación | Evidencia |
|---|---|---|
| Autoservicio signup/alta tenant | NO IMPLEMENTADO | no hay ruta/formulario; Django Admin |
| Reset por enlace/token | NO IMPLEMENTADO | solo aviso administrador |
| Cobro/pasarela/estado pago | NO IMPLEMENTADO | pago es método informado |
| Restore de backup JSON | NO IMPLEMENTADO | solo POST/list/download |
| Offline PWA | NO IMPLEMENTADO | service worker sin fetch/cache |
| WebSocket KDS | NO IMPLEMENTADO | polling 10 s |
| Selector theme en panel | NO IMPLEMENTADO | campo se provisiona fuera de UI |
| Import CSV pedidos de prueba prod | DESHABILITADO por defecto | `TEST_ORDER_IMPORT_ENABLED` |

