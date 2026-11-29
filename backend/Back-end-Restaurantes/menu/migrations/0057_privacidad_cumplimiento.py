from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [("menu", "0056_ejecucionreportesmensuales")]

    operations = [
        migrations.CreateModel(
            name="DocumentoLegal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tipo", models.CharField(choices=[("privacidad", "Política de privacidad"), ("terminos", "Términos y condiciones")], max_length=20)),
                ("version", models.CharField(max_length=30)),
                ("titulo", models.CharField(max_length=180)),
                ("contenido", models.TextField()),
                ("publicado", models.BooleanField(default=False)),
                ("vigente_desde", models.DateTimeField(default=django.utils.timezone.now)),
                ("fecha_creacion", models.DateTimeField(auto_now_add=True)),
                ("fecha_actualizacion", models.DateTimeField(auto_now=True)),
                ("creado_por", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="documentos_legales_creados", to=settings.AUTH_USER_MODEL)),
                ("restaurante", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="documentos_legales", to="menu.restaurante")),
            ],
            options={"ordering": ["-vigente_desde", "-id"]},
        ),
        migrations.CreateModel(
            name="RegistroConsentimiento",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("finalidad", models.CharField(choices=[("reserva", "Gestionar reserva"), ("pedido", "Gestionar pedido"), ("solicitud_especial", "Gestionar solicitud especial"), ("marketing", "Comunicaciones comerciales"), ("derechos_datos", "Gestionar derechos sobre datos")], max_length=40)),
                ("base_juridica", models.CharField(choices=[("ejecucion_solicitud", "Ejecución de solicitud o contrato"), ("consentimiento", "Consentimiento")], max_length=30)),
                ("otorgado", models.BooleanField(default=True)),
                ("retirado_en", models.DateTimeField(blank=True, null=True)),
                ("documento_privacidad_version", models.CharField(max_length=30)),
                ("origen", models.CharField(max_length=40)),
                ("referencia_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("titular_hash", models.CharField(db_index=True, max_length=64)),
                ("ip_hash", models.CharField(blank=True, max_length=64)),
                ("user_agent_resumen", models.CharField(blank=True, max_length=200)),
                ("fecha", models.DateTimeField(auto_now_add=True)),
                ("restaurante", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="registros_consentimiento", to="menu.restaurante")),
            ],
            options={"ordering": ["-fecha"]},
        ),
        migrations.CreateModel(
            name="SolicitudDerechosDatos",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tipo", models.CharField(choices=[("acceso", "Acceso"), ("rectificacion", "Rectificación"), ("supresion", "Supresión"), ("oposicion", "Oposición"), ("portabilidad", "Portabilidad"), ("bloqueo", "Bloqueo"), ("retiro_consentimiento", "Retiro del consentimiento")], max_length=30)),
                ("nombre", models.CharField(max_length=160)),
                ("email", models.EmailField(max_length=254)),
                ("identificador_referencia", models.CharField(blank=True, max_length=120)),
                ("detalle", models.TextField(blank=True)),
                ("estado", models.CharField(choices=[("pendiente_verificacion", "Pendiente de verificación"), ("recibida", "Recibida"), ("en_revision", "En revisión"), ("resuelta", "Resuelta"), ("rechazada", "Rechazada")], default="pendiente_verificacion", max_length=30)),
                ("token_verificacion_hash", models.CharField(editable=False, max_length=64)),
                ("token_expira_en", models.DateTimeField()),
                ("verificada_en", models.DateTimeField(blank=True, null=True)),
                ("plazo_respuesta_en", models.DateTimeField(blank=True, null=True)),
                ("respuesta", models.TextField(blank=True)),
                ("fecha_creacion", models.DateTimeField(auto_now_add=True)),
                ("fecha_actualizacion", models.DateTimeField(auto_now=True)),
                ("gestionada_por", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="solicitudes_datos_gestionadas", to=settings.AUTH_USER_MODEL)),
                ("restaurante", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="solicitudes_derechos_datos", to="menu.restaurante")),
            ],
            options={"ordering": ["-fecha_creacion"]},
        ),
        migrations.CreateModel(
            name="EventoAuditoria",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("evento", models.CharField(max_length=80)),
                ("objeto_tipo", models.CharField(blank=True, max_length=80)),
                ("objeto_id", models.CharField(blank=True, max_length=80)),
                ("metadatos", models.JSONField(blank=True, default=dict)),
                ("ip_hash", models.CharField(blank=True, max_length=64)),
                ("fecha", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("restaurante", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="eventos_auditoria", to="menu.restaurante")),
            ],
            options={"ordering": ["-fecha"]},
        ),
        migrations.AddConstraint(model_name="documentolegal", constraint=models.UniqueConstraint(fields=("restaurante", "tipo", "version"), name="unique_doc_legal_version_rest")),
        migrations.AddIndex(model_name="documentolegal", index=models.Index(fields=["restaurante", "tipo", "publicado", "-vigente_desde"], name="doclegal_publicado_idx")),
        migrations.AddIndex(model_name="registroconsentimiento", index=models.Index(fields=["restaurante", "-fecha"], name="consent_rest_fecha_idx")),
        migrations.AddIndex(model_name="solicitudderechosdatos", index=models.Index(fields=["restaurante", "estado", "-fecha_creacion"], name="derechos_rest_estado_idx")),
        migrations.AddIndex(model_name="eventoauditoria", index=models.Index(fields=["restaurante", "-fecha"], name="audit_rest_fecha_idx")),
    ]
