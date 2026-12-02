# 7. Fundamentos para defensa técnica

## 7.1 Decisiones defendibles

| Decisión | Fundamento verificable | Límite honesto |
|---|---|---|
| API desacoplada | dos clientes React comparten Django REST | añade CORS, contratos y despliegues separados |
| Multi-tenant por fila/slug | operación simple y reutilización central | riesgo de fuga si se omite filtro; no aislamiento físico |
| PostgreSQL/ORM | relaciones, constraints, transacciones y concurrencia | requiere backups/índices/monitoreo externos |
| JWT + refresh cookie | access corto en memoria y refresh HttpOnly rotado | XSS aún afecta sesión activa; cookies/CORS deben ser correctos |
| KDS separado | pantalla de cocina no necesita credenciales del dueño | polling de 10 s, sin WebSocket ni coordinación avanzada |
| Snapshot de pedido | conserva nombre/precio/opciones históricos | no acredita pago ni factura |
| Idempotencia | reduce duplicación por reintento público | depende de clave cliente y almacenamiento DB |
| Feature flags | activa módulos por restaurante | no equivale por sí solo a matriz contractual de planes |
| Cloudinary/Redis | media gestionada y caché compartida | dependencia externa/costos/disponibilidad |
| React/Vite | UI modular y bundles separados | compatibilidad real requiere matriz de navegadores |

## 7.2 Buenas prácticas/patrones

Arquitectura cliente-servidor, capas vista/serializer/modelo/servicio, Repository implícito vía ORM, Strategy/configuración por theme, DTO/snapshot para pedidos, middleware de seguridad, RBAC, tenant-scoped querysets, transacciones e idempotencia. Servicios separan estados, cocina, métricas, privacidad, Web Push y ML.

## 7.3 Diferenciadores demostrables

Una sola plataforma integra landing multi-theme, menú QR, carrito que persiste antes de abrir WhatsApp, pedidos manuales/especiales, seguimiento, KDS, reservas, métricas, privacidad y tenant SaaS. No afirmar aumento de ventas, ahorro porcentual, alta disponibilidad o cumplimiento legal: no fueron medidos.

## 7.4 Rendimiento y escalabilidad

Hay índices de producción, paginación, `select_related/prefetch_related`, caché Redis, chunks Vite y scripts k6. Gunicorn permite workers y el backend es mayormente stateless. Límites: polling KDS, tareas Push en threads del proceso, generación/reportes y ML sin cola dedicada, health superficial, ausencia de benchmark ejecutado y rate limit LocMem no compartido cuando Redis falta.

## 7.5 Preguntas probables

**¿Cómo se evita que un restaurante lea otro?** El usuario se resuelve a `UsuarioRestaurante`; querysets y búsquedas agregan `restaurante`. Debe mantenerse prueba cruzada en cada CRUD.

**¿WhatsApp crea el pedido?** Sí. Primero se valida/persiste e idempotentiza en Menly; luego se abre una URL con mensaje. WhatsApp no es el sistema de registro ni una API Business integrada.

**¿El total es confiable?** El servidor vuelve a consultar producto/variante/opciones y recalcula. Delivery puede quedar por confirmar y no hay cobro.

**¿Por qué tres modelos de pedido?** Preservan diferencias de origen (público, POS/manual y solicitud especial), pero un servicio común gobierna transiciones e historiales.

**¿Funciona sin internet?** No. El panel es instalable como PWA, pero el service worker no cachea aplicación/datos para offline.

**¿Cumple la ley de datos?** Hay controles técnicos relacionados; el cumplimiento exige documentos, contratos, retención, operación y revisión jurídica externas.

**¿Qué prueba está aprobada hoy?** 44 pruebas Node (29 panel + 15 público). Las 444 Django están presentes, no ejecutadas en esta auditoría.

**¿Cómo se recupera un desastre?** Debe restaurarse PostgreSQL/servicios desde backups probados. El JSON por restaurante no es restore integral.

**¿Cómo se escala KDS?** Hoy con polling cada 10 s. A mayor escala conviene eventos/WebSocket/cola, versionado optimista y observabilidad.

**¿Cuál es la principal deuda?** Confirmación productiva/operacional, CI visible, backup/restore integral, coherencia permisos UI/API y enforcement uniforme de planes.

