import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from menu.models import (
    DocumentoLegal,
    EventoAuditoria,
    RegistroConsentimiento,
    SolicitudDerechosDatos,
)


def _hash(valor):
    normalized = str(valor or "").strip().lower()
    return hashlib.sha256(f"{settings.SECRET_KEY}:{normalized}".encode()).hexdigest()


def ip_hash(request):
    return _hash(request.META.get("REMOTE_ADDR", "")) if request else ""


def documento_publicado(restaurante, tipo):
    return (
        DocumentoLegal.objects.filter(
            restaurante=restaurante,
            tipo=tipo,
            publicado=True,
            vigente_desde__lte=timezone.now(),
        )
        .order_by("-vigente_desde", "-id")
        .first()
    )


def exigir_aviso_privacidad(*, request, restaurante, finalidad, origen, referencia_id, titular):
    if request.data.get("acepta_privacidad") is not True:
        raise ValueError("Debes confirmar que leíste la política de privacidad.")

    documento = documento_publicado(restaurante, DocumentoLegal.TIPO_PRIVACIDAD)
    if not documento:
        raise ValueError("El comercio aún no tiene una política de privacidad publicada.")

    return RegistroConsentimiento.objects.create(
        restaurante=restaurante,
        finalidad=finalidad,
        base_juridica=RegistroConsentimiento.BASE_EJECUCION,
        otorgado=True,
        documento_privacidad_version=documento.version,
        origen=origen,
        referencia_id=referencia_id,
        titular_hash=_hash(titular),
        ip_hash=ip_hash(request),
        user_agent_resumen=str(request.META.get("HTTP_USER_AGENT", ""))[:200],
    )


def crear_solicitud_derechos(*, request, restaurante, datos):
    token = secrets.token_urlsafe(32)
    solicitud = SolicitudDerechosDatos.objects.create(
        restaurante=restaurante,
        tipo=datos["tipo"],
        nombre=datos["nombre"],
        email=datos["email"],
        identificador_referencia=datos.get("identificador_referencia", ""),
        detalle=datos.get("detalle", ""),
        token_verificacion_hash=_hash(token),
        token_expira_en=timezone.now() + timedelta(hours=24),
    )
    EventoAuditoria.objects.create(
        restaurante=restaurante,
        evento="solicitud_derechos_creada",
        objeto_tipo="SolicitudDerechosDatos",
        objeto_id=str(solicitud.pk),
        ip_hash=ip_hash(request),
        metadatos={"tipo": solicitud.tipo},
    )
    exigir_aviso_privacidad(
        request=request,
        restaurante=restaurante,
        finalidad=RegistroConsentimiento.FINALIDAD_DERECHOS,
        origen="solicitud_derechos_datos",
        referencia_id=solicitud.id,
        titular=solicitud.email,
    )
    verify_url = f"{settings.FRONTEND_PUBLIC_URL.rstrip('/')}/privacidad/verificar/{solicitud.pk}/{token}"
    send_mail(
        "Verifica tu solicitud sobre datos personales",
        f"Para confirmar que controlas este correo, abre este enlace dentro de 24 horas: {verify_url}",
        settings.DEFAULT_FROM_EMAIL,
        [solicitud.email],
        fail_silently=False,
    )
    return solicitud


def verificar_solicitud(solicitud, token):
    if solicitud.estado != "pendiente_verificacion":
        return solicitud.estado == "recibida"
    if solicitud.token_expira_en < timezone.now() or not secrets.compare_digest(
        solicitud.token_verificacion_hash, _hash(token)
    ):
        return False
    solicitud.estado = "recibida"
    solicitud.verificada_en = timezone.now()
    solicitud.plazo_respuesta_en = timezone.now() + timedelta(
        days=getattr(settings, "DATA_RIGHTS_RESPONSE_DAYS", 30)
    )
    solicitud.save(update_fields=["estado", "verificada_en", "plazo_respuesta_en", "fecha_actualizacion"])
    EventoAuditoria.objects.create(
        restaurante=solicitud.restaurante,
        evento="solicitud_derechos_verificada",
        objeto_tipo="SolicitudDerechosDatos",
        objeto_id=str(solicitud.pk),
        metadatos={"tipo": solicitud.tipo},
    )
    return True
