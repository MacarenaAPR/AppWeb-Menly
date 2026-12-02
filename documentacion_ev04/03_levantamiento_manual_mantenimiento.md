# 3. Levantamiento para manual de mantenimiento e implementación

## 3.1 Preventivo

| Frecuencia | Actividad | Herramienta/evidencia | Estado |
|---|---|---|---|
| Diario | salud API/frontends, 5xx, colas de correo/push, cron mensual | Render/Vercel/Sentry/logs | PROPUESTA; Sentry opcional |
| Diario | comprobar backups PostgreSQL del proveedor | consola/ID de backup | REQUIERE VERIFICACIÓN |
| Semanal | revisar errores 401/403/409/429, pedidos fallidos y espacio | logs rotativos/Sentry/DB | PROPUESTA |
| Quincenal | backup JSON por restaurante | Configuración → Respaldo | IMPLEMENTADO manual |
| Mensual | dependencias, certificados, restauración muestral, reportes | `pip/npm audit`, TLS, staging | PROPUESTA |
| Trimestral | prueba completa de restauración/DR, aislamiento y permisos | staging + acta | PROPUESTA |
| Anual | revisión arquitectura, proveedores, retención y capacitación | informe aprobado | PROPUESTA |

Logs: consola + `django.log`, rotación 5×5 MiB. Sentry se activa con DSN y no envía PII por defecto. La persistencia del archivo de log en Render **REQUIERE VERIFICACIÓN**.

## 3.2 Diagnóstico correctivo

| Síntoma | Diagnóstico verificable | Archivos/comandos |
|---|---|---|
| 400 | payload/serializer, campos condicionales, transición | `serializers.py`, respuesta JSON, tests |
| 401 | access vencido, refresh/cookie o KDS inválido | `api.js`, `auth_sessions.py`, `cocina.py` |
| 403 | rol, cuenta inactiva, plan/flag, CSRF/admin red | `permissions.py`, vistas, `admin_security.py` |
| 404 | ruta, slug o ID de otro tenant (ocultado como 404) | `core/urls.py`, filtros tenant |
| 409 | tienda cerrada, idempotencia en curso, transición concurrente | vistas de pedido/estado |
| 429 | throttling global o scope público/login | `REST_FRAMEWORK` en `settings.py` |
| 500 | DB/SMTP/Cloudinary/código | logs, Sentry, stack trace solo fuera de producción |
| Redis | URL/TLS/certificado/conectividad | `redis_security.py`; nunca desactivar verificación TLS |
| CSP/CORS/CSRF | origen/API no listado o cookie mal delimitada | `settings.py`, `vercel.json`, DevTools |
| Métricas | plan, período, estados o falta de datos | `services/metricas/*`, reportes |

Comandos seguros de diagnóstico: `python manage.py check`, `python manage.py check --deploy`, `python manage.py showmigrations --plan`, `npm test`, `npm run lint`. `migrate`, imports, generación/regeneración y comandos de entrenamiento cambian estado y requieren autorización/backup.

## 3.3 Evolutivo

1. Rama y ticket trazable; revisar impacto tenant/roles/privacidad.
2. Actualizar modelo y migración aditiva; respaldar y ensayar con volumen realista.
3. Añadir pruebas unitarias, integración, contrato frontend/API y tenant cruzado.
4. Ejecutar lint/tests/build en CI; revisión de dependencias y secretos.
5. Desplegar staging, prueba de humo, ventana productiva y monitoreo.
6. Rollback: versión de aplicación anterior solo si esquema compatible; para datos usar restauración aprobada.

No se encontraron workflows CI/CD en el inventario ni estrategia de ramas formal: **REQUIERE VERIFICACIÓN** en GitHub/Vercel/Render.

## 3.4 Respaldo y recuperación

`RespaldoRestaurante` guarda JSON en la misma base y permite descarga. Incluye restaurante, categorías, productos, mesas, horarios, pagos, reservas y usuarios; no incluye todos los pedidos, consentimientos, auditoría, documentos, binarios de Cloudinary ni una función de importación/restauración. Es **PARCIALMENTE IMPLEMENTADO** y no reemplaza `pg_dump`/backup administrado.

Propuesta: backup PostgreSQL cifrado diario, retención 30 diarios/12 mensuales, copia separada; catálogo Cloudinary; export de configuración; prueba trimestral; RPO/RTO aprobados. Antes de borrar/desplegar: snapshot, hash/fecha/tamaño, restauración en entorno aislado y validación de conteos/relaciones.

## 3.5 Seguridad implementada

| Control | Implementación/ubicación | Verificación |
|---|---|---|
| JWT | access 10 min; refresh 7 días, rotación/blacklist; cookie HttpOnly | `settings.py`, `auth_sessions.py`, login/refresh/logout |
| Roles | dueño/admin/empleado en API y rutas React | `permissions.py`, `RequireRole.jsx` |
| Multi-tenant | perfiles y querysets filtrados; IDs cruzados 404 | `TenantScopedQuerysetMixin`, vistas/tests |
| Validación/inyección | serializers + ORM; no SQL crudo hallado en flujos principales | `serializers.py`, modelos |
| XSS/CSP | React escapa texto; CSP/headers | `vercel.json`, `security_middleware.py` |
| CSRF/CORS | middleware, trusted origins, credenciales | `settings.py`; JWT Authorization reduce CSRF del access, cookies siguen restringidas |
| TLS/HSTS | redirect/cookies secure/HSTS cuando no DEBUG | `settings.py`, Vercel; infraestructura REQUIERE VERIFICACIÓN |
| Rate limit | scopes login/reset/públicos/click/contacto y globales | `settings.py`, clases throttle |
| Idempotencia | `Idempotency-Key`, hash y modelo por restaurante | `PedidoIdempotencia`, vista pública |
| Duplicados | constraints + reservas/mesas/secuencia | modelos, vistas y serializers |
| Auditoría | bitácora de productos, historiales de estado, EventoAuditoria | modelos/servicios; no cubre toda mutación |
| Admin | ruta variable, allowlist CIDR, rate limits por IP/cuenta/par | `admin_security.py`, `settings.py` |
| Privacidad | documento versionado, consentimiento hasheado, derechos con verificación | modelos 1556–1713, `services/privacidad.py` |

No se declara cumplimiento legal. Faltan confirmación jurídica, retención, contratos, proveedor/ubicación y proceso operativo de incidentes.

Riesgos/limitaciones: desajustes UI/API de permisos; secretos Cloudinary presentes por nombre en `.env` frontend local; ausencia de CI visible; health check superficial; rate limiting con LocMem no es coordinado multiworker si Redis falta; recuperación asistida; backup incompleto; KDS por polling.

## 3.6 Calidad y pruebas

- 444 métodos Django declarados: seguridad, tenant, pedidos, KDS, métricas, privacidad, Web Push, contraseñas, ML, CSV y admin.
- Panel: **29/29 VERIFICADO MEDIANTE PRUEBA** el 29-11-2026.
- Menú: **15/15 VERIFICADO MEDIANTE PRUEBA** el 29-11-2026.
- Django: **REQUIERE VERIFICACIÓN**; el venv apuntó a Python fuera del sandbox y ni `check` ni tests iniciaron.
- k6: `load-tests/menu-test.js` y `stress-menu.js`; no ejecutados.
- No se encontró reporte de cobertura actual ni pruebas E2E de navegador completas.

## 3.7 Incidencias y soporte propuesto

Registrar ID, tenant, fecha Chile, entorno, versión, usuario/rol, pasos, resultado, código HTTP y evidencia sanitizada. Severidad: S1 indisponibilidad/pérdida/seguridad; S2 operación crítica degradada; S3 función secundaria; S4 consulta/mejora. Contener, reproducir en staging, asignar, corregir con pruebas, validar con usuario, comunicar, cerrar y actualizar documentación. Nunca copiar tokens, passwords ni datos completos a tickets.

## 3.8 Plan de implementación

1. Inventario y responsables; confirmar contratos/proveedores.
2. Staging equivalente y datos sintéticos.
3. Configurar secretos, DB, Redis, Cloudinary, SMTP, VAPID, Sentry y dominios.
4. Backup inicial; migración controlada; superusuario y tenant piloto.
5. Desplegar API y frontends; smoke/seguridad/tenant/pedidos/KDS.
6. Capacitar piloto; operación paralela acotada; criterios go/no-go.
7. Publicar, monitoreo intensivo 48 h y retrospectiva.

