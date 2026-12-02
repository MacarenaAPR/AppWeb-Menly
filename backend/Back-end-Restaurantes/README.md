# 🍽 Restaurant Menu API

Backend API para gestión dinámica de menús de restaurantes.

Este proyecto proporciona una **API REST construida con Django** que permite administrar y exponer el menú de restaurantes para ser consumido por aplicaciones web o móviles.

El objetivo del sistema es permitir que los sitios web de restaurantes muestren su menú **de forma dinámica**, sin necesidad de modificar el frontend cada vez que cambian los productos.

---

# 🚀 Características

* API REST para obtener menús de restaurantes
* Soporte para **múltiples restaurantes**
* Organización por **categorías**
* Gestión de **productos disponibles**
* Integración con **Cloudinary** para almacenamiento de imágenes
* Base de datos PostgreSQL
* Backend desplegado en producción en Render

---

# 🧠 Arquitectura del sistema

El sistema utiliza una arquitectura **frontend desacoplada del backend**.

```text
Frontend (sitio web restaurante)
        │
        │ fetch API
        ▼
Backend API (Django)
        │
        │ ORM
        ▼
PostgreSQL
```

Esto permite:

* reutilizar el backend para múltiples sitios web
* actualizar menús sin modificar el frontend
* escalar fácilmente la plataforma

---

# ⚙ Tecnologías utilizadas

| Tecnología | Uso                        |
| ---------- | -------------------------- |
| Python     | lenguaje backend           |
| Django     | framework web              |
| PostgreSQL | base de datos              |
| Cloudinary | almacenamiento de imágenes |
| Render     | despliegue del backend     |

---

# 📦 Estructura del proyecto

```text
backend-restaurantes
│
├── core
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── menu
│   ├── models.py
│   ├── views.py
│   ├── admin.py
│   └── migrations
│
├── manage.py
└── requirements.txt
```

---

# 📡 Endpoint principal

## Obtener menú de restaurante

```http
GET /api/menu/<slug_restaurante>/
```

Ejemplo:

```http
GET /api/menu/la-mechada-real/
```

Respuesta:

```json
[
  {
    "categoria": "Promociones",
    "productos": [
      {
        "nombre": "Promo Mechada",
        "descripcion": "Sandwich mechada + bebida",
        "precio": "5990",
        "imagen": "https://res.cloudinary.com/.../promo.jpg"
      }
    ]
  },
  {
    "categoria": "Mechadas",
    "productos": [
      {
        "nombre": "Mechada Italiana",
        "descripcion": "Carne mechada con palta, tomate y mayo",
        "precio": "6990",
        "imagen": null
      }
    ]
  }
]
```

Este endpoint es consumido por el frontend mediante `fetch`.

---

# 🔌 Ejemplo de consumo desde frontend

```javascript
const slug = "la-mechada-real";

fetch(`https://back-end-restaurantes.onrender.com/api/menu/${slug}/`)
  .then(response => response.json())
  .then(data => {
    console.log(data);
  });
```

---

# 🔐 Seguridad

El proyecto utiliza **variables de entorno** para manejar información sensible.

Variables requeridas:

```env
SECRET_KEY
DATABASE_URL
CLOUDINARY_CLOUD_NAME
CLOUDINARY_API_KEY
CLOUDINARY_API_SECRET
REDIS_URL
ADMIN_ALLOWED_NETWORKS
```

Estas variables **no se almacenan en el repositorio**, sino en el entorno del servidor (Render).

El acceso a Django Admin se limita en produccion mediante
`ADMIN_ALLOWED_NETWORKS` (IPs o redes CIDR separadas por coma). La ruta puede
cambiarse con `ADMIN_URL_PATH`. En Render, configure
`ADMIN_CLIENT_IP_HEADER=HTTP_X_FORWARDED_FOR` y declare separadamente las redes
de los proxies inmediatos en `ADMIN_TRUSTED_PROXY_NETWORKS`. Estas redes solo
habilitan la lectura segura del encabezado y nunca conceden acceso al Admin.
Mantenga `REMOTE_ADDR` cuando no exista un proxy confiable. El diagnostico
enmascarado puede habilitarse temporalmente con `ADMIN_IP_DIAGNOSTICS=true` y
esta desactivado por defecto.

`ADMIN_IP_RESTRICTION_ENABLED` controla exclusivamente la comprobacion de la
allowlist del Django Admin y su valor predeterminado es `True`. Una excepcion
temporal en produccion requiere establecerlo en `False` junto con
`ADMIN_IP_RESTRICTION_DISABLED_UNTIL` en formato ISO 8601 con zona horaria. La
fecha debe ser futura y no puede superar 24 horas desde el arranque. Al vencer,
la allowlist vuelve a aplicarse automaticamente aunque el flag siga en `False`.
Si el servicio reinicia despues del vencimiento, arranca con la allowlist activa
en lugar de afectar la disponibilidad de la API publica.
`ADMIN_ALLOWED_NETWORKS` debe conservarse para que la reactivacion sea segura.
La excepcion no desactiva sesiones, autenticacion, permisos, CSRF ni los limites
de intentos del login, y genera una advertencia de seguridad en los logs.

El login usa limites independientes para la combinacion IP+usuario, la cuenta
y la IP. Los valores predeterminados son 5 fallos por combinacion, 15 por
cuenta y 50 por IP. Las ventanas y duraciones se configuran con las variables
`ADMIN_LOGIN_PAIR_*`, `ADMIN_LOGIN_ACCOUNT_*` y `ADMIN_LOGIN_IP_*`.

Esto permite mantener el repositorio público sin exponer credenciales.

---

# 🌍 Deploy

El backend está desplegado en **Render**.

Base URL:

```
https://back-end-restaurantes.onrender.com
```

---

# 🧩 Modelo de datos (simplificado)

### Restaurante

* nombre
* slug

### Categoría

* nombre
* activa
* restaurante

### Producto

* nombre
* descripción
* precio
* disponible
* imagen
* categoría

---

# 📈 Roadmap

Próximas mejoras planificadas:

* panel de administración para restaurantes
* autenticación de usuarios
* sistema de reservas
* dashboard de gestión de menú
* soporte multi-restaurante completo

---

# 👩‍💻 Autor

**Makarena Pérez**

Desarrolladora Web
Frontend · Backend · UI/UX

Proyecto desarrollado como base para una **plataforma de gestión de menús digitales para restaurantes**.
# Reportes mensuales automáticos

Menly conserva un snapshot mensual por restaurante en `ReporteMetrica`. La
generación normal incluye solamente restaurantes activos y nunca sobrescribe
un período existente:

```bash
python manage.py generar_reportes_mensuales
```

Sin argumentos genera el mes calendario cerrado anterior usando la zona
horaria de Django (`America/Santiago`). Para Render se recomienda un Cron Job
**diario** a las `04:10 UTC` con el modo programado:

```bash
python manage.py generar_reportes_mensuales --scheduled --include-inactive
```

En Chile esa hora corresponde a las `00:10` o `01:10`, según el horario de
verano. La ejecución diaria evita depender de un desfase UTC fijo, no
sobrescribe snapshots y reintenta automáticamente cualquier cierre faltante.
La configuración detallada está en `docs/render_cron_reportes_mensuales.md`.

Opciones operativas:

```bash
python manage.py generar_reportes_mensuales --periodo 2026-10
python manage.py generar_reportes_mensuales --scheduled --include-inactive
python manage.py generar_reportes_mensuales --backfill
python manage.py generar_reportes_mensuales --backfill --include-inactive
python manage.py generar_reportes_mensuales --periodo 2026-10 --include-inactive
python manage.py generar_reportes_mensuales --periodo 2026-10 --regenerate
```

`--include-inactive` incluye explícitamente restaurantes inactivos.
`--regenerate` es la única forma de reemplazar un snapshot ya guardado. Un
error se aísla por restaurante para que los demás reportes continúen.

Las cifras monetarias se rotulan como montos de pedidos no cancelados, no como
ingresos cobrados, porque los pedidos no poseen un estado verificable de pago.
Los CSV se descargan desde el listado de Reportes y Métricas en Django Admin.

`--backfill` detecta todos los meses calendario cerrados que aún no tienen
reporte, desde la creación de cada restaurante o desde su primer dato válido si
es anterior. Nunca reemplaza snapshots existentes. En Django Admin las mismas
operaciones están disponibles en **Reportes mensuales**.

Para auditar qué pedidos componen la cifra semanal de un restaurante sin
modificar datos:

```bash
python manage.py auditar_venta_semanal --restaurante mi-slug --fecha 2026-11-05
```

El comando muestra tanto la antigua ventana móvil de siete días como la semana
calendario corregida, con IDs, fechas, estados e importes por canal.
