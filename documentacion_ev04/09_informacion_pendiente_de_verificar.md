# 9. Información pendiente de verificar

## 9.1 Confirmación manual priorizada

| Prioridad | Pregunta/evidencia requerida | Responsable sugerido |
|---|---|---|
| Crítica | ¿Qué commit está desplegado en cada servicio y qué ramas/autodeploy existen? | DevOps |
| Crítica | ¿Backups PostgreSQL están activos, cifrados, retenidos y restaurados en prueba? RPO/RTO | DevOps/DBA |
| Crítica | ¿Variables obligatorias están configuradas sin secretos cliente y rotadas? | Seguridad/DevOps |
| Crítica | ¿DNS wildcard, certificados, cookies y dominios admin/público/API funcionan? | DevOps |
| Alta | Ejecutar `manage.py check --deploy` y las 444 pruebas Django en entorno autorizado | Desarrollo/QA |
| Alta | Confirmar Redis compartido/TLS y comportamiento de throttle multiworker | DevOps |
| Alta | Probar Cloudinary, SMTP, VAPID y Sentry reales con datos ficticios | QA/DevOps |
| Alta | Confirmar cron de reportes mensual y última ejecución | Operaciones |
| Alta | Resolver incoherencias empleado-disponibilidad y DELETE solicitud | Producto/Desarrollo |
| Alta | Validar matriz comercial Básico/Pro/Full Pro contra enforcement | Producto/Comercial |
| Alta | Revisar/publicar documentos legales y roles de tratamiento | Asesoría jurídica |
| Media | Matriz de navegadores/dispositivos y accesibilidad WCAG | QA/UX |
| Media | Ejecutar k6 y definir SLO de latencia/error/capacidad | Performance/DevOps |
| Media | Cobertura de tests, CI/CD, protección de ramas y escaneo dependencias | Desarrollo |
| Media | Política de retención/eliminación y respuesta de incidentes ensayada | Seguridad/Jurídica |
| Media | Verificar restauración de versión y compatibilidad de migraciones | DevOps/DBA |
| Baja | Confirmar responsables, canales/SLA de soporte y capacitación | Operaciones |

## 9.2 Datos necesarios para cerrar los manuales definitivos

URL oficial de repositorio; requisitos de Python/Node soportados; instrucciones reales de Render/Vercel; nombres de servicios/bases sin credenciales; dominios finales; política de backup; capturas sanitizadas; cuentas demo por rol; catálogo de planes aprobado; nombre legal/soporte; procedimiento de alta; navegadores certificados; resultados backend/build/lint/k6; versión jurídica de privacidad/términos.

## 9.3 Pruebas manuales pendientes

Login/refresh/logout en navegador; permisos por cada rol; aislamiento con dos tenants; carga/borrado Cloudinary; pedido público idempotente; transición concurrente panel/KDS; reserva/mesa duplicada; email/push; tienda cerrada; reportes por plan; ML con/sin artefacto; consentimiento/documentos; backup y restore PostgreSQL; headers HTTPS/CSP/CORS/CSRF; móvil/iOS PWA.

## 9.4 Advertencia de interpretación

“Implementado” significa que existe flujo coherente y trazable en el código actual; no certifica que el servicio externo esté configurado ni que producción esté disponible. “Verificado mediante prueba” se usa solo para las 44 pruebas Node ejecutadas en esta auditoría. Ningún mecanismo técnico aislado acredita cumplimiento legal.

