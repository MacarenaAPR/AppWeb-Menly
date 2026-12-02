# 2. Levantamiento para el manual de instalación

## 2.1 Estructura y dependencias

```text
Proyecto Menly/
├─ backend/Back-end-Restaurantes/  Django, API, admin, migraciones y pruebas
├─ Frontend/restaurante-front/     panel, sitio comercial y KDS
├─ Frontend/restaurante-landings/  menú público multi-theme
├─ load-tests/                     pruebas k6 del menú
├─ docs/ y Audit/                  documentación histórica
└─ vercel.json                     configuración Vercel en raíz
```

Backend: Python compatible con Django 6.0.8, PostgreSQL, Redis, Cloudinary, Gunicorn 25.3.0, WhiteNoise, pywebpush, scikit-learn y Sentry. Frontends: Node/npm compatible con Vite 8; versiones exactas en ambos `package-lock.json`.

## 2.2 Instalación local (procedimiento, no ejecutado)

> Estos comandos son documentación. Durante la auditoría no se crearon entornos, bases ni migraciones.

```powershell
git clone <URL-AUTORIZADA-DEL-REPOSITORIO>
cd "Proyecto Menly\backend\Back-end-Restaurantes"
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

1. Crear base PostgreSQL y usuario de mínimo privilegio.
2. Configurar `.env` con valores locales seguros.
3. Iniciar Redis local o usar URL TLS autorizada.
4. Configurar cuenta Cloudinary de desarrollo.
5. Solo en una instalación autorizada: `python manage.py migrate` y `python manage.py createsuperuser`.
6. Verificar: `python manage.py check`; iniciar `python manage.py runserver`.

Panel, desde `Frontend/restaurante-front`:

```powershell
npm ci
Copy-Item .env.example .env
npm run dev
```

Menú público, desde `Frontend/restaurante-landings`:

```powershell
npm ci
npm run dev
```

Para subdominios locales usar dominios admitidos (`<slug>.localhost`, `.menly.localhost`, `.lvh.me` o `.nip.io`) y mantener API/CSRF/CORS alineados. No hay fixture/seeder oficial; el restaurante inicial se crea en Django Admin.

## 2.3 Variables de entorno

Ejemplos ficticios; jamás copiar valores reales.

| Variable | Componente | Obligatoria/uso | Ejemplo seguro |
|---|---|---|---|
| `SECRET_KEY` | backend | sí; firma Django | `cambiar-por-secreto-aleatorio` |
| `ENVIRONMENT`, `DEBUG` | backend | sí prod; modo | `production`, `False` |
| `DATABASE_URL` | backend | sí prod; PostgreSQL TLS | `postgresql://app:xxxxx@db.example:5432/menly` |
| `DB_PASSWORD` | backend local | si no hay DATABASE_URL | `xxxxx` |
| `ALLOWED_HOSTS` | backend | sí prod | `api.example.test` |
| `TENANT_BASE_DOMAINS` | backend | dominio de tenants | `example.test` |
| `CORS_ALLOWED_ORIGINS` | backend | sí prod | `https://admin.example.test` |
| `CORS_ALLOWED_ORIGIN_REGEXES` | backend | subdominios | `^https://[a-z0-9-]+\.example\.test$` |
| `CSRF_TRUSTED_ORIGINS` | backend | sí prod | `https://*.example.test` |
| `FRONTEND_PUBLIC_URL` | backend | enlaces KDS/verificación | `https://admin.example.test` |
| `REDIS_URL` | backend | sí prod; caché/ML/rate limit | `rediss://default:xxxxx@redis.example:6379/0` |
| `REDIS_ALLOW_RENDER_INTERNAL`, `REDIS_RENDER_INTERNAL_HOSTS` | backend | excepción red privada Render | `false`, vacío |
| `CLOUDINARY_CLOUD_NAME/API_KEY/API_SECRET` | backend | sí prod; imágenes | `demo`, `000000`, `xxxxx` |
| `EMAIL_BACKEND/HOST/PORT/HOST_USER/HOST_PASSWORD/USE_TLS` | backend | sí prod; correo | SMTP ficticio, `587`, `True` |
| `DEFAULT_FROM_EMAIL`, `ADMIN_NOTIFICATION_EMAIL` | backend | remitente/avisos | `no-reply@example.test` |
| `WEBPUSH_VAPID_PUBLIC_KEY/PRIVATE_KEY/SUBJECT` | backend | Web Push | claves ficticias; `mailto:ops@example.test` |
| `COCINA_COOKIE_DOMAIN`, `ADMIN_COOKIE_DOMAIN` | backend | alcance cookies | `.example.test` |
| `COCINA_SESSION_DAYS` | backend | duración KDS | `30` |
| `ADMIN_URL_PATH` | backend | ruta admin | `gestion-interna` |
| `ADMIN_ALLOWED_NETWORKS` | backend | sí prod; CIDR admin | `203.0.113.10/32` |
| `ADMIN_CLIENT_IP_HEADER`, `ADMIN_TRUSTED_PROXY_NETWORKS` | backend | proxy confiable | `REMOTE_ADDR`, vacío |
| `ADMIN_IP_DIAGNOSTICS` y `ADMIN_LOGIN_*` | backend | diagnóstico/límites | `false`, enteros positivos |
| `DATA_RIGHTS_RESPONSE_DAYS` | backend | plazo operativo | `30` |
| `ML_FILE_CACHE_LOCATION`, `ML_ARTIFACT_TTL_SECONDS`, `ML_RECOMMENDATION_MIN_ORDERS`, `ML_SEGMENTATION_MIN_CUSTOMERS` | backend | ML | `.ml-cache`, `172800`, `5`, `4` |
| `TEST_ORDER_IMPORT_ENABLED` | backend | import de pruebas | `false` en producción |
| `SENTRY_DSN`, `SENTRY_TRACES_SAMPLE_RATE` | backend | observabilidad opcional | vacío, `0.1` |
| `VITE_API_URL` | ambos frontends | sí; URL API | `https://api.example.test/api` |
| `VITE_PUBLIC_SITE_URL` | frontends | enlaces públicos | `https://example.test` |
| `VITE_CLOUDINARY_BASE` | frontends | optimización de URL | `https://res.cloudinary.com/demo/image/upload` |
| `VITE_PUBLIC_BASE_DOMAINS` | menú | resolución slug | `example.test,localhost` |
| `VITE_DEV_ALLOWED_HOSTS` | menú dev | hosts Vite | `.localhost,.lvh.me` |
| `VITE_GA_MEASUREMENT_ID` | panel | analítica opcional | `G-XXXXXXXXXX` |

Hallazgo: archivos `.env` ignorados contienen nombres de credenciales Cloudinary también en directorios frontend. Aunque no están versionados, los secretos nunca deben tener prefijo `VITE_` ni exponerse al bundle; mantener secretos solo en backend.

## 2.4 Producción

### Backend Render

No hay `render.yaml`: servicio, build, start, variables, base, Redis y cron **REQUIEREN VERIFICACIÓN** en Render. Configuración esperada:

```text
Root: backend/Back-end-Restaurantes
Build: pip install -r requirements.txt && python manage.py collectstatic --noinput
Start: gunicorn core.wsgi:application
Health: /healthz/
```

Las migraciones deben ser un paso controlado y respaldado, no ejecutarse simultáneamente desde cada worker. El cron mensual propuesto es `python manage.py generar_reportes_mensuales --scheduled --include-inactive` a `10 4 * * *` UTC; el repositorio no confirma su existencia externa.

### Frontends Vercel

Configurar root y `VITE_*` por proyecto, build `npm ci && npm run build`, output `dist`. Los `vercel.json` contienen rewrite SPA, HSTS, CSP, anti-frame, MIME y caché de assets. Confirmar dominios `menly.cl`, `www`, `api` y wildcard tenant, DNS y certificados en proveedor.

### Datos/servicios

- PostgreSQL: TLS, backups del proveedor, conexión por `DATABASE_URL`.
- Redis: `rediss://` externo con certificado o host interno Render expresamente permitido.
- Cloudinary/SMTP/VAPID/Sentry: paneles externos; **REQUIERE VERIFICACIÓN**.
- CORS/CSRF/CSP: mantener orígenes exactos. CSP de frontend debe incluir la API real y solo terceros usados.

## 2.5 Verificación posterior

1. `GET /healthz/` → 200 `{"status":"ok"}` (solo proceso web; no prueba DB/Redis).
2. Abrir ambos frontends por HTTPS y revisar CSP/consola.
3. Login, refresh tras 10 minutos y logout/blacklist.
4. Crear dos restaurantes de prueba y demostrar que IDs cruzados devuelven 404/403.
5. Cargar imagen y confirmar URL Cloudinary.
6. Crear pedido público con `Idempotency-Key`, verlo en panel, KDS y seguimiento.
7. Probar correo y Web Push en dispositivo autorizado.
8. Revisar certificado, HSTS, CORS, CSRF y headers.
9. Ejecutar suites en staging y registrar commit/fecha/resultados.

## 2.6 Desinstalación y recuperación

Local: detener procesos; respaldar; retirar `node_modules`, `dist` y `venv` solo tras verificar rutas. No borrar `.env` sin copia segura. Producción: exportar PostgreSQL/Cloudinary/configuración, detener tráfico, conservar backups, luego desactivar Vercel/Render/Redis/Cloudinary/SMTP. El rollback debe desplegar un commit/tag anterior compatible con el esquema; migraciones reversas requieren ensayo. **No existe automatización de desinstalación/restauración en el repositorio.** Los planes de proveedores pueden seguir generando costos hasta eliminar recursos.

