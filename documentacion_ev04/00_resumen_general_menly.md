# 0. Resumen general de Menly

## 0.1 Identificación y alcance de la auditoría

Auditoría estática y funcional no destructiva del repositorio en el commit `c995c90091809d522ffb93cc91ad1aebca92a235` (29-11-2026). Se revisaron backend, panel administrativo, menú público, KDS, configuración, dependencias, pruebas, scripts de carga y documentación. No se modificó código, configuración, bases de datos ni infraestructura; tampoco se ejecutaron migraciones o despliegues.

Clasificaciones: **IMPLEMENTADO**, **PARCIALMENTE IMPLEMENTADO**, **NO IMPLEMENTADO**, **DESHABILITADO**, **VERIFICADO MEDIANTE PRUEBA**, **REQUIERE VERIFICACIÓN** y **PROPUESTA O RECOMENDACIÓN**.

## 0.2 Propósito y arquitectura

Menly es una plataforma SaaS web para restaurantes: cada establecimiento administra catálogo, operación y presencia pública desde una API central. La separación tenant se basa en `Restaurante`, su `slug` único y claves foráneas; los endpoints privados resuelven el restaurante desde `UsuarioRestaurante`. No es una base por tenant ni un esquema PostgreSQL por tenant.

| Capa | Tecnología/función | Estado | Evidencia principal |
|---|---|---|---|
| API | Django 6.0.8, DRF 3.18.3, SimpleJWT | IMPLEMENTADO | `backend/Back-end-Restaurantes/core/settings.py`, `core/urls.py`, `menu/views.py` |
| Datos | PostgreSQL; 35 modelos de negocio auditados | IMPLEMENTADO | `menu/models.py`, 57 migraciones numeradas |
| Caché | Redis en producción; LocMem local; caché ML Redis/archivo | IMPLEMENTADO, configuración externa REQUIERE VERIFICACIÓN | `core/settings.py`, `core/redis_security.py` |
| Panel | React 19.2.4 + Vite 8.0.4 | IMPLEMENTADO | `Frontend/restaurante-front/src/App.jsx` |
| Menú público | React 19.2.5 + Vite 8.0.10 | IMPLEMENTADO | `Frontend/restaurante-landings/src/App.jsx`, `pages/home.jsx` |
| KDS | Vista React con cookie de sesión independiente y polling | IMPLEMENTADO | `pages/PedidosCocina.jsx`, `menu/services/cocina.py` |
| Imágenes | Cloudinary | IMPLEMENTADO en código; cuenta REQUIERE VERIFICACIÓN | `core/settings.py`, campos Cloudinary en `models.py` |
| Producción | Render (API) y Vercel (frontends) declarados | REQUIERE VERIFICACIÓN en paneles cloud | README, `vercel.json`; no existe `render.yaml` |

Flujo: navegador → HTTPS → frontend Vercel → API REST `/api/*` → Django/ORM → PostgreSQL; Redis apoya caché/rate limit y Cloudinary almacena imágenes.

## 0.3 Aplicaciones y usuarios

1. Menú público: cliente final, sin cuenta, por `https://<slug>.menly.cl` o `/restaurantes/<slug>`.
2. Panel Menly: dueño, administrador o empleado autenticado.
3. Menly Cocina/KDS: pantalla activada mediante enlace de cinco minutos y sesión HttpOnly independiente.
4. Django Admin: superusuarios/staff de Menly; ruta configurable y restringible por red.
5. Sitio comercial: login, “Saber más”, planes, contacto y documentos Menly.

| Rol | Capacidades reales principales |
|---|---|
| Dueño (`dueno`) | Configuración crítica, usuarios, catálogo, operación, métricas, bitácora, respaldos y documentos legales. |
| Administrador (`admin`) | Catálogo, pedidos/reservas, métricas; configuración visible con mutaciones operativas limitadas. |
| Empleado (`empleado`) | Pedidos, reservas, solicitudes y lectura de catálogo. Hay una discrepancia: la UI declara cambio de disponibilidad, pero la API niega PATCH. |
| Superadministrador Menly | Alta de restaurante/plan/perfiles, imports CSV, reportes y operación global vía Django Admin. |
| Cliente | Consulta, carrito/pedido WhatsApp, seguimiento, reserva, solicitud especial y derechos de datos. |

## 0.4 Módulos identificados (22)

Autenticación/sesión; dashboard; notificaciones; categorías; productos; variantes; extras/personalización; promociones; pedidos públicos/WhatsApp; pedidos manuales; pedidos especiales; KDS; reservas; solicitudes especiales; métricas/reportes; historial/bitácora; configuración del restaurante; usuarios/roles; mesas/horarios/pagos; respaldos; privacidad/documentos/derechos; recomendaciones y segmentación ML.

## 0.5 Funciones y planes

Existen planes `basico`, `pro` y `full_pro`. Reportes mensual/anual se validan para Pro/Full Pro; recomendaciones y segmentación ML se limitan a Full Pro. El resto se habilita principalmente con flags por restaurante (`reservas_activas`, `solicitudes_especiales_activas`, `carrito_whatsapp_activo`, `pedidos_pos`, `delivery_activo`, `metricas_activas`). La tabla comercial de `pages/Planes.jsx` muestra más diferencias, pero no todas tienen enforcement equivalente: **REQUIERE VERIFICACIÓN** contractual y de provisión.

## 0.6 Integraciones

PostgreSQL, Redis, Cloudinary, SMTP, Web Push/VAPID, Sentry opcional, WhatsApp mediante URL `wa.me`, Google Analytics en panel, Render y Vercel. No se encontró pasarela de pago, cobro en línea, integración WhatsApp Business API, facturación electrónica ni cola de tareas dedicada.

## 0.7 Estado global y límites

- **IMPLEMENTADO:** núcleo multi-tenant, catálogo, landing, pedidos de tres orígenes, seguimiento, KDS, reservas, métricas, reportes, privacidad, backups JSON y Web Push.
- **PARCIALMENTE IMPLEMENTADO:** PWA sin caché offline; recuperación de contraseña asistida; respaldo sin restauración; gestión de planes parcialmente aplicada; observabilidad dependiente de configuración externa.
- **NO IMPLEMENTADO:** autoservicio de alta de restaurante, restablecimiento automático por token, restauración desde JSON en UI/API, pagos/cobros, control de stock, facturación, backup integral automatizado visible en repositorio.
- **REQUIERE VERIFICACIÓN:** DNS/certificados, servicios Render/Vercel, PostgreSQL/Redis/Cloudinary/SMTP/Sentry reales, cron mensual, secretos y documentos legales publicados.

