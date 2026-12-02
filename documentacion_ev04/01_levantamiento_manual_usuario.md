# 1. Levantamiento para el manual de usuario

## 1.1 Requisitos de uso

Menly requiere navegador moderno con JavaScript, `fetch`, almacenamiento web y cookies. El panel es responsive; el menú tiene breakpoints para escritorio, tablet y móvil. No existe matriz formal de navegadores, por lo que Chrome/Edge/Firefox/Safari actuales son **PROPUESTA O RECOMENDACIÓN**, no certificación.

- Conexión permanente: obligatoria; no hay caché offline de datos.
- PWA: solo el panel tiene `manifest.json`, iconos y service worker. Es instalable si el navegador/HTTPS lo permite, pero no funciona offline.
- Notificaciones: HTTPS, Service Worker, PushManager, permiso `Notification=granted` y claves VAPID servidor.
- Cookies: necesarias para refresh JWT y KDS; CORS debe admitir credenciales.
- Cámara, micrófono y geolocalización: no requeridos; la política los deshabilita.

Evidencia: `restaurante-front/public/manifest.json`, `public/sw.js`, `src/pushNotifications.js`, ambos `vercel.json`.

## 1.2 Accesos y sesión

### 1.2.1 Menú público

1. Abrir enlace/QR del subdominio del restaurante o `/restaurantes/<slug>`.
2. El frontend resuelve el slug y consulta restaurante y menú.
3. Si no existe, está inactivo o la API cae, se muestra estado específico/reintento.

### 1.2.2 Panel

1. Abrir `/` en el frontend administrativo.
2. Ingresar **Correo** y **Contraseña**; opcional **Recuérdame**.
3. Pulsar **Iniciar Sesión**.
4. El access token queda solo en memoria y el refresh en cookie HttpOnly; se conserva metadata no secreta en almacenamiento local.
5. Cerrar desde **Cerrar sesión**. Inactividad: 2 horas en dashboard (aviso 5 min) y 15 min en otras vistas privadas (aviso 1 min).

Errores: correo vacío/inválido, contraseña vacía, credenciales incorrectas, usuario sin restaurante, cuenta/perfil inactivo. Evidencia: `pages/login.jsx`, `api.js`, `session/*`, `views.CustomLoginView`.

### 1.2.3 Recuperación

**PARCIALMENTE IMPLEMENTADO.** **¿haz olvidado la contraseña?** solicita correo y devuelve respuesta genérica; el backend envía aviso al administrador, quien debe contactar y cambiar la clave en Django Admin. No existe enlace de reset para el usuario. `pages/login.jsx:119`, `views.py:3944`.

### 1.2.4 Incorporación de establecimiento

**NO IMPLEMENTADO como autoservicio.** Un superadministrador debe crear Plan, Restaurante, User y UsuarioRestaurante en Django Admin, completar flags/datos, categorías/horarios/pagos, publicar documentos y entregar acceso. La página de planes solo crea una consulta comercial.

## 1.3 Mapa del panel

| Pantalla visible | Ruta | Roles | Acciones principales | Estado/archivos |
|---|---|---|---|---|
| Inicio | `/dashboard/:slug` | todos | estado abierto, tarjetas, últimos pedidos, notificaciones | IMPLEMENTADO; `Dashboard.jsx` |
| Pedidos | `/dashboard/:slug/pedidos` | todos si flag operativo | filtrar, detalle, crear/editar manual, estados, cancelar, abrir KDS | IMPLEMENTADO; `Pedidos.jsx` |
| Carta/Productos | `/carta-productos/:slug` | todos lectura; dueño/admin CRUD | buscar, paginar, disponibilidad, destacado, editar/eliminar | IMPLEMENTADO con discrepancia empleado; `CartaProductos.jsx`, `card-productos.jsx` |
| Agregar/Editar | `/carta-add/:slug`, `/carta-productos/:slug/editar/:id` | dueño/admin | producto, oferta, variantes y opciones | IMPLEMENTADO; `body-carta-add/upload.jsx` |
| Solicitudes especiales | `/dashboard/:slug/solicitudes-especiales` | todos | crear, editar, estados, convertir a pedido | IMPLEMENTADO; eliminar PARCIAL; `SolicitudesEspeciales.jsx` |
| Reservas | `/dashboard/:slug/reservas` | todos | filtros, crear, estado, mesa, observación | IMPLEMENTADO; `Reserva.jsx` |
| Métricas | `/dashboard/:slug/metricas` | dueño/admin y flag | resumen, gráficos, mensual/anual, guardar/exportar | IMPLEMENTADO; `Metricas.jsx` |
| Bitácora | `/historial` | dueño | productos y pedidos, filtros/paginación | IMPLEMENTADO; `Historial.jsx` |
| Configuraciones | `/dashboard/:slug/configuracion` | dueño/admin | 12 secciones | IMPLEMENTADO; `Configuracion.jsx` |
| Cocina | `/pedidos-cocina` | sesión KDS | comandas y **Marcar listo** | IMPLEMENTADO; `PedidosCocina.jsx` |

## 1.4 Operaciones detalladas

### 1.4.1 Registrar producto

1. Ir a **Carta/Productos** → **Agregar producto**.
2. Seleccionar categoría (obligatoria), escribir nombre (obligatorio), precio CLP (obligatorio, no negativo), descripción/condiciones opcionales.
3. Definir **Disponible**, **Destacado**, **En oferta**, porcentaje (1–100 cuando aplica), orden e imagen.
4. Opcionalmente agregar variantes: nombre/precio/orden obligatorios, descripción y activo.
5. Opcionalmente crear grupos de personalización con mínimo/máximo/obligatorio y opciones con nombre/precio adicional/disponibilidad.
6. Pulsar **Agregar producto**. Resultado: producto tenant-scoped y bitácora.

Dependencias: categoría activa, permisos dueño/admin, Cloudinary para imagen. Archivos: `body-carta-add.jsx`, `ProductoVariantesEditor.jsx`, `ProductoOpcionesEditor.jsx`, `ProductoCreateView`, serializers de producto.

### 1.4.2 Disponibilidad, descuento y edición

En lista, usar interruptor **Disponible**; editar abre formulario completo. **En oferta** exige porcentaje válido y el servidor recalcula precio efectivo. Empleado ve control según frontend, pero PATCH se rechaza por `CanManageProductos`: **PARCIALMENTE IMPLEMENTADO** para ese rol.

### 1.4.3 Pedido público

1. Elegir categoría/producto; seleccionar variante y extras respetando mínimos/máximos.
2. Ajustar cantidad (máximo definido en `constants/carrito.js`) y **Agregar**.
3. Abrir **Tu carrito**, revisar/eliminar/ajustar.
4. Completar Nombre, Teléfono, Tipo de entrega; dirección si Delivery; método de pago si está configurado; aceptar privacidad.
5. Pulsar **Enviar pedido por WhatsApp**. Backend valida tienda abierta, flag, disponibilidad, precios, opciones, tenant e idempotencia; persiste pedido y abre WhatsApp.
6. Usar el enlace de seguimiento para ver estados.

No cobra dinero. Delivery se muestra “por confirmar”. Errores: tienda cerrada (409), ítems no disponibles, extras inválidos, método ajeno/inactivo, política no aceptada, rate limit 429.

### 1.4.4 Pedido manual

En **Pedidos**, pulsar la acción de nuevo pedido; completar cliente/teléfono opcionales, entrega (Mesa/Retiro/Delivery/Para llevar), mesa o dirección condicional, observaciones y al menos un producto con cantidad ≥1. Variantes/extras se validan en servidor. Guardar; después avanzar por la máquina de estados y, si corresponde, enviar enlace por WhatsApp.

### 1.4.5 Reservas

Cliente: **Reserva tu mesa** → Nombre, Teléfono, Email opcional, Fecha, Hora, Personas ≥1, Mensaje opcional, privacidad → **Reservar**. Debe estar habilitada, ser futura, caer en horario y no duplicar cliente/fecha.

Personal: **Reservas** → filtrar/buscar → crear o abrir registro → cambiar Pendiente/Confirmada/Rechazada/Cancelada, asignar mesa y observación. Se impiden solapes de mesa. `Reserva.jsx`, `ReservaPublicaSerializer`, vistas 1343 y 3008.

### 1.4.6 Solicitud especial

Cliente completa nombre, apellido, fecha futura, teléfono, email, descripción y privacidad. Personal busca/edita estado (`pendiente`, `en_revision`, `aceptada`, `rechazada`, `completada`) y puede convertir a pedido especial indicando ítems, cantidades, valores, fecha y datos del cliente. La UI ofrece eliminar, pero `CanManageReservas` niega DELETE: **PARCIALMENTE IMPLEMENTADO**.

### 1.4.7 Cocina KDS

1. Desde **Pedidos**, pulsar abrir cocina; se genera enlace válido 5 minutos.
2. Abrirlo en la pantalla de cocina; crea cookie firmada HttpOnly.
3. KDS consulta cada 10 s, reproduce audio ante nueva comanda y muestra origen, número, minutos, entrega/pago/mesa/cliente, ítems/extras y observaciones.
4. Solo comandas en preparación/listas se incorporan; la acción visible es **Marcar listo**.
5. Un 409 fuerza recarga; 401 muestra sesión expirada. Si el local cierra, se vacían comandas y solo se consulta estado.
6. **Cerrar cocina** invalida sesión local.

No usa WebSocket ni ofrece reintento offline/multiestación coordinada.

### 1.4.8 Configuración

| Sección exacta | Campos/acciones | Permisos efectivos |
|---|---|---|
| Información del restaurante | logo JPG/PNG ≤2 MB, nombre, descripción, teléfono, correo, dirección, sitio, Delivery | dueño edita; admin lectura |
| Usuarios y permisos | usuario, email, contraseña, rol; activar/editar/eliminar | dueño; límites: 1 admin, 2 empleados, máximo 4 activos incluido dueño |
| Categorías | icono, nombre, orden, activa | dueño CRUD; admin solo activa/desactiva |
| Mesas | número, nombre, activa | dueño CRUD; admin PATCH operativo |
| Horarios de atención | día, apertura, cierre, cerrado | dueño CRUD; admin abre/cierra |
| Métodos de pago | nombre, orden, activo | dueño CRUD; admin activa/desactiva |
| Notificaciones | notificar reservas, email, Web Push del equipo | dueño |
| Impresión | QR y enlace del menú/impresión | visible dueño/admin |
| Respaldo y seguridad | crear/descargar JSON, último respaldo, cerrar sesión | dueño/admin |
| Privacidad y documentos legales | nueva versión, publicar, solicitudes de datos | dueño edita; admin lectura/gestión según API |
| Integraciones | WhatsApp, Instagram, Facebook, Maps, web, delivery | dueño |
| Sistema | slug, plan y enlace de menú | dueño |

No hay selector de theme en el panel; `theme_color` se provisiona externamente. Hay nueve códigos (`theme_1`…`theme_9`); cambian composición/estilos, no la lógica central.

## 1.5 Preguntas frecuentes

| Problema | Causas verificables | Solución |
|---|---|---|
| No inicia sesión | credenciales/perfil/restaurante inactivo; cookies bloqueadas | validar correo; habilitar cookies; dueño/superadmin revisa perfil |
| Producto no aparece | no disponible, categoría inactiva, tenant equivocado | activar ambos y confirmar restaurante |
| Pedido no entra | tienda cerrada, flag apagado, horario, ítem cambió, API caída | revisar estado/horario/flags; reintentar conservando carrito |
| Sin notificaciones | permiso denegado, VAPID no configurado, navegador sin Push | habilitar en Configuración y permisos del sitio; revisar VAPID |
| Reserva rechazada | fecha pasada/fuera de horario/duplicada/mesa ocupada | escoger fecha/hora válida o mesa distinta |
| Imagen falla | tipo no imagen, >2 MB para logo, Cloudinary no configurado | usar JPG/PNG menor y revisar servicio |
| Métricas vacías | flag, rol, período sin datos o plan | dueño/admin; revisar filtros/plan y pedidos entregados/no cancelados |
| Móvil no actualiza | red/caché/sesión | recargar, comprobar conexión y volver a iniciar sesión |

## 1.6 Capturas sugeridas

Login; dashboard por rol; menú lateral; lista/alta/edición de producto; variantes/extras/oferta; pedidos y formulario manual; transición/cancelación; KDS; reservas; solicitudes y conversión; métricas; historial; cada sección de Configuración; carrito público; seguimiento; reserva pública; solicitud especial; documentos/derechos. El detalle identificable está en `05_inventario_capturas.md`.

