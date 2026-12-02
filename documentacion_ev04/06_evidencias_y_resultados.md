# 6. Evidencias y resultados

## 6.1 Evidencia de revisión

| Evidencia | Resultado |
|---|---|
| Commit auditado | `c995c90091809d522ffb93cc91ad1aebca92a235`, 29-11-2026 |
| Rutas backend | 70+ patrones en `core/urls.py` |
| Modelos | 35 clases de negocio en `menu/models.py` |
| Migraciones | 57 migraciones numeradas (`0001`–`0057`) |
| Pruebas Django declaradas | 444 métodos `test_*` en 15 archivos |
| Panel Node | 29/29 aprobadas, 0 fallos, 29-11-2026 |
| Menú Node | 15/15 aprobadas, 0 fallos, 29-11-2026 |
| Backend ejecutado | No: intérprete venv fuera del espacio autorizado; `manage.py check` no inició |
| Pruebas de carga | 2 scripts k6 encontrados, no ejecutados |
| Build/lint | No ejecutados para evitar escribir `dist`; no presentados como aprobados |

## 6.2 Trazabilidad de hallazgos clave

- Multi-tenant: `menu/permissions.py`, filtros `restaurante`, constraints de `models.py`, pruebas en `menu/tests.py`.
- Sesión: `services/auth_sessions.py`, `api.js`, `session/adminSession.js`, `settings.SIMPLE_JWT`.
- Pedidos/KDS: modelos 625–1061, `services/estados_pedidos.py`, `services/cocina.py`, `Pedidos.jsx`, `PedidosCocina.jsx`.
- Privacidad: modelos 1556–1713, `services/privacidad.py`, `legalprivacidad.jsx`, `CumplimientoPage.jsx`.
- Producción: `settings.py`, `vercel.json`; falta blueprint Render.

## 6.3 Hallazgos funcionales

1. **IMPLEMENTADO:** tres familias de pedidos con secuencia, historial y seguimiento.
2. **IMPLEMENTADO:** KDS independiente, activación de un uso, cookie firmada HttpOnly y polling.
3. **IMPLEMENTADO:** ofertas, variantes y extras con recálculo de servidor.
4. **IMPLEMENTADO:** documentos/versiones/consentimiento/derechos y auditoría parcial.
5. **PARCIALMENTE IMPLEMENTADO:** backup JSON sin importación y con cobertura de datos incompleta.
6. **PARCIALMENTE IMPLEMENTADO:** PWA instalable sin offline.
7. **PARCIALMENTE IMPLEMENTADO:** reset de clave por intervención humana.
8. **PARCIALMENTE IMPLEMENTADO:** UI empleado permite disponibilidad, API la niega.
9. **PARCIALMENTE IMPLEMENTADO:** botón de eliminar solicitud especial, API niega DELETE.
10. **REQUIERE VERIFICACIÓN:** tabla comercial de planes frente al enforcement real.

## 6.4 Seguridad de secretos

No se copiaron valores. `.env` y `.env.production` están ignorados por Git. Se detectaron nombres de credenciales Cloudinary en `.env` locales de frontend; deben retirarse del entorno cliente si contienen valores reales. Los ejemplos documentales son ficticios.

## 6.5 Limitaciones de esta auditoría

No hubo acceso autenticado a producción ni a paneles Render/Vercel/PostgreSQL/Redis/Cloudinary/SMTP/Sentry/DNS. No se comprobó contenido real, volumen, latencia, certificados, correo, Push, cron ni restore. La lectura de código demuestra implementación, no disponibilidad productiva. Documentos históricos se trataron como contexto y no como resultado actual.

