# Operación de seguridad y privacidad de Menly

## Despliegue previo obligatorio

1. Ejecutar `python manage.py migrate` en un entorno controlado durante una ventana de despliegue. No se ejecutó ninguna migración en producción durante esta auditoría.
2. Configurar `DATABASE_URL` con TLS y `REDIS_URL` con esquema `rediss://`.
3. Restringir `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` y `ADMIN_ALLOWED_NETWORKS` a valores reales. No usar comodines globales.
4. Definir un solo `FRONTEND_PUBLIC_URL`; se utiliza para enlaces de verificación de identidad.
5. Configurar SMTP real, remitente y monitoreo de entregas. Sin correo operativo no puede completarse la verificación de solicitudes de titulares.
6. Publicar, desde **Configuración > Privacidad y documentos legales**, una política y términos revisados por asesoría jurídica. Mientras no exista política publicada se conserva compatibilidad con formularios anteriores; desde su publicación la aceptación informada pasa a ser obligatoria en backend.
7. Confirmar que cada comercio completó nombre o razón social, RUT, domicilio, correo y teléfono. El sistema no inventa estos datos.

## Respuesta ante incidentes

1. Contener: revocar credenciales/tokens afectados, aislar el componente y preservar evidencia.
2. Evaluar: datos, titulares, comercios, periodo, origen, alcance y riesgo de afectación.
3. Registrar: crear un registro interno inmutable con cronología, decisiones, responsables y evidencia sin copiar datos personales innecesarios.
4. Recuperar: restaurar desde un respaldo probado, rotar secretos y verificar integridad antes de reabrir.
5. Notificar: activar el procedimiento y plazos jurídicamente aplicables a titulares, comercios, proveedores y autoridad. La decisión debe revisarse jurídicamente; no está automatizada.
6. Aprender: documentar causa raíz, acciones correctivas y prueba de cierre.

## Conservación y eliminación

- Definir por escrito plazos por categoría: pedidos/contabilidad, reservas, solicitudes, consentimientos, logs, respaldos y documentos legales.
- No eliminar pedidos ni antecedentes contables automáticamente. Ante una supresión procedente, anonimizar datos identificadores conservando importes, fechas y evidencia exigible.
- Los documentos legales se versionan y no tienen borrado por API o administración.
- Los registros de consentimiento y auditoría son de solo lectura en Django Admin.
- Rotar logs (implementado: 5 archivos de 5 MiB) y configurar retención equivalente en Render/Sentry.

## Respaldo y recuperación

- Activar respaldos cifrados de PostgreSQL y verificar restauración periódicamente en un entorno separado.
- Documentar RPO/RTO y responsables. La existencia de `RespaldoRestaurante` no sustituye un respaldo integral de base de datos.
- Redis se considera caché/sesión, no fuente única de datos persistentes.
- Probar al menos trimestralmente restauración, revocación de secretos y continuidad de correo, Cloudinary, Render y Vercel.

## Responsabilidades

- **Menly**: seguridad de la plataforma SaaS, accesos, infraestructura contratada, subencargados propios, trazabilidad técnica, disponibilidad y atención de incidentes del servicio.
- **Comercio**: identidad, oferta, precios, promociones, entrega, reclamos, base jurídica y contenido de sus documentos, respuesta material a titulares y cumplimiento sanitario/tributario/consumo.
- La calificación exacta de responsable, encargado o corresponsable depende del tratamiento concreto y debe validarse jurídicamente y contractualmente.
