import re
from urllib.parse import parse_qs, urlsplit


RENDER_INTERNAL_REDIS_HOST = re.compile(r"^red-[a-z0-9][a-z0-9-]*$")


def validate_production_redis_url(
    redis_url,
    *,
    running_on_render,
    allow_render_internal,
    allowed_internal_hosts,
):
    """Valida Redis de producción sin confundir la red privada con Internet."""
    if not redis_url:
        raise ValueError("REDIS_URL es obligatorio en produccion.")

    try:
        parsed = urlsplit(redis_url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("REDIS_URL no es una URL valida.") from exc

    if not parsed.hostname:
        raise ValueError("REDIS_URL debe incluir un hostname.")

    if parsed.scheme == "rediss":
        cert_reqs = parse_qs(parsed.query).get("ssl_cert_reqs", [])
        if any(value.lower() not in {"required", "cert_required"} for value in cert_reqs):
            raise ValueError(
                "REDIS_URL externa no puede desactivar la validacion del certificado TLS."
            )
        return "external_tls"

    if parsed.scheme != "redis":
        raise ValueError("REDIS_URL debe usar redis:// interno o rediss:// externo.")

    hostname = parsed.hostname.lower()
    allowed_hosts = {
        str(host).strip().lower()
        for host in allowed_internal_hosts
        if str(host).strip()
    }
    internal_authorized = (
        running_on_render
        and allow_render_internal
        and hostname in allowed_hosts
        and RENDER_INTERNAL_REDIS_HOST.fullmatch(hostname)
        and port == 6379
    )
    if not internal_authorized:
        raise ValueError(
            "REDIS_URL sin TLS solo se permite para un host interno de Render "
            "red-* :6379 expresamente autorizado."
        )

    return "render_internal"
