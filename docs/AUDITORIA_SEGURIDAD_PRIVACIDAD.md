# Auditoría de seguridad, privacidad y cumplimiento de Menly

**Fecha:** 28 de noviembre de 2026  
**Alcance:** Django/DRF, React/Vite, PostgreSQL, Redis, Cloudinary, Render y Vercel según evidencia disponible en el repositorio.  
**Limitación:** este documento es una evaluación técnica. No constituye asesoría jurídica ni declara cumplimiento legal absoluto.

## Resumen ejecutivo

Menly ya contaba con controles relevantes: JWT de acceso corto, refresh en cookie HttpOnly con rotación y lista negra, permisos por rol, filtros multitenant, validación de identificadores, throttling, HSTS, CORS restringido, aislamiento del Admin por red, idempotencia de pedidos y pruebas de seguridad. La auditoría comprobó que esos controles existen en rutas reales y no solo como configuración.

Las brechas principales eran: CSP calculada pero no enviada, ausencia de gestión versionada de políticas/términos, falta de evidencia de información/consentimiento, inexistencia de un flujo seguro para derechos de titulares, falta de throttle específico en pedidos, trazabilidad incompleta de eventos legales, logs sin rotación y dependencias con avisos de seguridad.

Se implementaron modelos, APIs, panel y páginas públicas para documentos legales por comercio; aceptación no premarcada y validada en backend; evidencia minimizada mediante hashes; solicitudes de acceso, rectificación, supresión, oposición, portabilidad, bloqueo y retiro, con verificación por correo; aislamiento multitenant; historial de acciones; CSP efectiva; Redis TLS obligatorio en producción; rotación de logs; Sentry sin PII predeterminada; y actualizaciones de dependencias. No se agregó banner de cookies porque no se detectaron analítica, publicidad ni píxeles de seguimiento. El almacenamiento local observado es técnico (menú/sesión/preferencias); si se incorporan rastreadores deberá reevaluarse.

La Ley N.º 21.719 entra en vigencia el **1 de diciembre de 2026**, tres días después de esta auditoría. La preparación técnica mejoró sustancialmente, pero siguen pendientes la publicación de documentos revisados por abogado, contratos/roles de tratamiento, matriz de conservación, procedimiento de incidentes operativo y configuración real de proveedores.

## Matriz de medidas

| Medida | Estado inicial | Estado final | Evidencia técnica | Riesgo | Referencia normativa | Observaciones |
|---|---|---|---|---|---|---|
| HTTPS/TLS | Implementado parcialmente | Pendiente de configuración | `SECURE_SSL_REDIRECT`, HSTS, proxy SSL, Vercel HSTS | Medio | Ley 21.719, deber de seguridad | TLS externo de Render/Vercel no verificable desde repo |
| JWT | Implementado y verificado | Implementado y verificado | access 10 min; refresh 7 días; cookie HttpOnly; blacklist | Bajo | Deber de seguridad | Access solo en memoria; migración de tokens legacy |
| Roles/permisos | Implementado y verificado | Implementado y verificado | permisos DRF y pruebas negativas | Medio | Ley 19.628/21.719 | Revisión periódica de cuentas sigue siendo operacional |
| Aislamiento multitenant | Implementado parcialmente | Corregido y verificado | filtros por restaurante; nuevos tests impiden leer/modificar otro tenant | Alto | Finalidad, confidencialidad | 6 tests nuevos pasan |
| Validación/sanitización | Implementado parcialmente | Corregido y verificado | serializers, selección server-side de productos, sin HTML dinámico en documentos | Medio | Ley 19.628/21.719 | Mantener revisión al agregar endpoints |
| Throttling | Implementado parcialmente | Corregido y verificado | scopes de login, reservas, contacto, pedidos y derechos | Medio | Deber de seguridad | Rate limiting distribuido requiere Redis operativo |
| CORS/CSRF | Implementado y verificado | Implementado y verificado | lista de orígenes, credenciales, CSRF trusted origins | Medio | Deber de seguridad | Confirmar dominios exactos en producción |
| XSS/cabeceras | Implementado parcialmente | Corregido y verificado | CSP ahora enviada por middleware y Vercel; frame deny; nosniff | Alto | Deber de seguridad | Probar CSP contra dominios reales antes de publicar |
| SQL injection | Implementado y verificado | Implementado y verificado | ORM/serializers; sin SQL dinámico localizado | Bajo | Deber de seguridad | No equivale a prueba de penetración |
| IDOR | Implementado parcialmente | Corregido y verificado | lookups con restaurante; tests de documento y solicitudes ajenas | Alto | Confidencialidad | Seguir usando helpers tenant-scoped |
| PostgreSQL seguro | Implementado parcialmente | Pendiente de configuración | `ssl_require` fuera de DEBUG | Alto | Deber de seguridad | Validar certificado/conexión real en Render |
| Redis seguro | Implementado parcialmente | Corregido y verificado | producción rechaza URL que no sea `rediss://` | Alto | Deber de seguridad | Confirmar soporte TLS del proveedor |
| Secretos | Implementado y verificado | Implementado y verificado | variables de entorno; arranque falla si faltan | Alto | Deber de seguridad | Búsqueda no halló credenciales embebidas fuera de ejemplos/tests |
| Logs/PII | Implementado parcialmente | Corregido y verificado | IP/identificador en hash; rotación; Sentry `send_default_pii=False` | Alto | Minimización, seguridad | Configurar retención de Render/Sentry |
| Bitácora | Implementado parcialmente | Corregido y verificado | `EventoAuditoria`; login; documentos; derechos; admin de solo lectura | Medio | Responsabilidad proactiva | Ampliar gradualmente a toda configuración sensible |
| Política de privacidad | No verificable desde el repositorio | Implementado durante la auditoría | modelo versionado, API, plantilla editable, footer y página pública | Alto | Ley 19.628/21.719 | Publicación requiere identidad completa y revisión legal |
| Términos y condiciones | No verificable desde el repositorio | Implementado durante la auditoría | versión por comercio, plantilla, publicación y footer | Alto | Ley 19.496; DS 6/2021 | Términos SaaS de Menly pendientes por falta de identidad contractual |
| Consentimiento/información | No verificable desde el repositorio | Implementado durante la auditoría | checkbox no premarcado, backend y versión registrada | Alto | Ley 19.628/21.719 | Tratamiento necesario se registra como ejecución, no “consentimiento” artificial |
| Marketing | No aplica | Pendiente de configuración | finalidad separada en modelo | Medio | Ley 21.719 | No se detectó envío publicitario actual; falta UI si se activa |
| Derechos de titulares | No verificable desde el repositorio | Implementado durante la auditoría | formulario, token por email, estados, plazo configurable, panel, auditoría | Alto | Ley 19.628/21.719 | Supresión/anominización material requiere revisión caso a caso |
| Conservación/anonimización | No verificable desde el repositorio | Pendiente de revisión legal | guía operacional; no borrado automático | Alto | Limitación de conservación | Definir matriz y procedimiento aprobados |
| Cookies/rastreadores | No aplica | No aplica | no se detectaron Google Analytics, píxeles ni trackers | Bajo | Información/consentimiento | No se añadió banner innecesario |
| Precios/descuentos | Implementado y verificado | Implementado y verificado | precio/porcentaje con constraints; total recalculado servidor | Medio | Ley 19.496; DS 6/2021 | Delivery pendiente se informa antes del envío |
| Entrega/retiro | Implementado parcialmente | Implementado y verificado | modalidades, dirección condicional, aviso costo delivery | Medio | DS 6/2021 | Comercio debe confirmar costo/tiempo final |
| Identidad del comercio | Implementado parcialmente | Implementado parcialmente | RUT/contacto/domicilio configurables y expuestos en legal | Alto | DS 6/2021 | Comercios deben completar datos reales |
| Dependencias | Implementado parcialmente | Corregido y verificado | npm audit 0/0; OSV Python sin hallazgos tras actualización | Alto | Deber de seguridad | Mantener automatización periódica |
| Backups/recuperación | Implementado parcialmente | Pendiente de configuración | modelo de respaldo y guía operacional | Alto | Deber de seguridad | Restauración real/RPO/RTO no verificables |
| Respuesta a incidentes | No verificable desde el repositorio | Implementado parcialmente | `docs/SECURITY_OPERATIONS.md` | Alto | Ley 21.719 | Requiere responsables, simulacro y canal real |

## Vulnerabilidades detectadas y correcciones

1. **CSP inactiva (alto):** la política existía, pero la línea que enviaba el header estaba comentada. Se activó en Django y Vercel.
2. **Sin evidencia legal (alto):** se añadieron `DocumentoLegal`, `RegistroConsentimiento`, `SolicitudDerechosDatos` y `EventoAuditoria`, con migración 0057.
3. **IDOR potencial en nuevas funciones (alto):** todas las consultas administrativas nuevas incluyen restaurante autenticado; pruebas cruzadas devuelven 404.
4. **Identidad insuficiente en solicitudes de derechos (alto):** la solicitud permanece oculta al comercio hasta que el titular verifica el enlace enviado a su correo, válido por 24 horas.
5. **Datos innecesarios en evidencia (alto):** titular e IP se guardan como SHA-256 con secreto de aplicación; no se almacena IP en claro.
6. **Pedido público sin throttle específico (medio):** agregado `public_pedidos=30/hour`; solicitudes de derechos `5/hour`.
7. **Logs sin rotación (medio):** `RotatingFileHandler`, 5 × 5 MiB; Sentry no envía PII por defecto.
8. **Redis sin exigencia TLS (alto):** producción falla de forma segura si `REDIS_URL` no usa `rediss://`.
9. **Dependencias vulnerables (alto):** npm actualizó React Router, Axios y transitivas; Python actualizó certifi, Django 6.0.8, DRF 3.18.3, Pillow 13.0.0, PyJWT 2.15.1, sqlparse 0.6.1 y urllib3 2.8.0.

## Funcionalidades implementadas

- Gestión de políticas y términos versionados, borrador/publicación, conservación y auditoría.
- Plantillas editables que usan datos configurados del comercio y no inventan identidad.
- Páginas legales responsivas y enlaces en todos los footers de themes.
- Información previa y aceptación explícita en reservas, solicitudes especiales y pedidos WhatsApp.
- Evidencia vinculada a finalidad, base jurídica, versión, fecha, origen y referencia.
- Formulario público de derechos, verificación de correo, plazos configurables, gestión aislada y notificación de resolución.
- Panel autorizado en Configuración y registro adicional en Django Admin.
- CSP, rotación de logs, minimización y TLS de Redis.

## Migraciones necesarias

- `menu/migrations/0057_privacidad_cumplimiento.py` crea cuatro tablas e índices/constraints.
- Ejecutar primero en staging, respaldar, aplicar `python manage.py migrate`, probar rollback aplicativo y recién después desplegar producción.
- No se ejecutaron migraciones ni se alteraron datos de producción.

## Pruebas y resultados

| Comprobación | Resultado |
|---|---|
| `manage.py check` | 0 problemas |
| `makemigrations --check --dry-run` | Sin cambios pendientes |
| Nuevas pruebas privacidad/tenant | 6/6 pasan |
| Suite frontend landings | 15/15 pasan |
| Suite frontend panel | 22/22 pasan |
| Build landings | Correcto, Vite 8.4.0 |
| Build panel | Correcto; advertencia no bloqueante por chunks >500 kB |
| `npm audit --omit=dev` landings | 0 vulnerabilidades |
| `npm audit --omit=dev` panel | 0 vulnerabilidades |
| OSV requirements Python | 0 avisos tras actualización |
| Suite Django completa | 415/420 pasan; 5 fallas heredadas reproducibles aisladamente |
| ESLint landings | 15 errores heredados (claves duplicadas, código no usado y reglas hooks); ninguno señalado en los archivos nuevos |
| ESLint panel | 3 errores heredados (claves duplicadas y variable no usada); ninguno señalado en el componente nuevo |

Las cinco fallas no están en archivos modificados por esta auditoría: dos transiciones de delivery devuelven 409 donde los tests esperan 200/400; dos cálculos de métricas no incluyen todos los pedidos esperados; y un pedido especial entregado permanece en el listado activo. Se reproducen ejecutándolas aisladas, por lo que no se declaran aprobadas y deben corregirse en una tarea de negocio/estados separada. ESLint tampoco se declara aprobado: mantiene 18 errores previos en archivos no creados por esta auditoría.

## Archivos creados

- `backend/Back-end-Restaurantes/menu/migrations/0057_privacidad_cumplimiento.py`
- `backend/Back-end-Restaurantes/menu/services/privacidad.py`
- `backend/Back-end-Restaurantes/menu/test_privacidad_cumplimiento.py`
- `Frontend/restaurante-front/src/componentes/configuraciones/legalprivacidad.jsx`
- `Frontend/restaurante-landings/src/pages/CumplimientoPage.jsx`
- `Frontend/restaurante-landings/src/pages/VerificarSolicitudPage.jsx`
- `Frontend/restaurante-landings/src/styles/cumplimiento.css`
- `docs/SECURITY_OPERATIONS.md`
- `docs/AUDITORIA_SEGURIDAD_PRIVACIDAD.md`

## Archivos principales modificados

Modelos, serializers, views, URLs, Admin, settings/middleware de seguridad, requirements; rutas/formularios/footer de landings; configuración del panel; package manifests/locks; ejemplos de entorno y configuración Vercel.

## Referencias normativas oficiales

- [Ley N.º 19.628, versión vigente y versión diferida](https://www.bcn.cl/leychile/Navegar/?idNorma=141599&idParte=0)
- [Ley N.º 21.719](https://www.bcn.cl/leychile/Navegar?idNorma=1209272&idVersion=2026-08-27)
- [Ley N.º 19.496](https://www.bcn.cl/leychile/Navegar?idLey=19496)
- [Decreto N.º 6 de 2021, Reglamento de Comercio Electrónico](https://www.bcn.cl/leychile/Navegar?idNorma=1165504)

## Configuración externa pendiente

- Render: TLS real, variables obligatorias, redes del Admin, rotación/retención de logs, alertas, backups y restauración.
- Vercel: validar CSP en despliegue y ajustar `connect-src` si existe un host API legítimo distinto.
- PostgreSQL: backups cifrados, retención, restauración y acceso mínimo.
- Redis: endpoint `rediss://`, credenciales y política de failover.
- Cloudinary/Sentry/email: contratos, región/transferencias, retención, acceso, incidentes y subencargados.
- Cada comercio: identidad, términos, política, atención/reclamos, entrega, cancelación, retracto y retención.

## Revisión jurídica obligatoria

Validar roles Menly/comercio (responsable, encargado o corresponsable); contrato SaaS y encargo de tratamiento; transferencias internacionales; bases jurídicas; plazos legales; tratamiento de menores; retracto y excepciones para alimentos; conservación tributaria/contable; procedimiento de incidentes/notificación; texto final de políticas/términos; y operación de derechos bajo la Ley 21.719.

## Recomendaciones adicionales

1. Corregir las cinco pruebas backend heredadas antes del siguiente release.
2. Automatizar tests, `npm audit` y OSV en CI con bloqueo por riesgo alto/crítico.
3. Añadir pruebas de navegador para CSP, móviles y todos los themes.
4. Ejecutar pentest autenticado/externo y una restauración real de respaldo.
5. Aprobar matriz de conservación y un proceso de anonimización supervisada; no borrar automáticamente evidencia contable.
6. Completar términos SaaS de Menly cuando se disponga de identidad legal y condiciones comerciales verificadas.
