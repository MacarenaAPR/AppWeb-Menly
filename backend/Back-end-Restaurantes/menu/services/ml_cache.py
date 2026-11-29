import logging

from django.conf import settings
from django.core.cache import caches


logger = logging.getLogger(__name__)
ML_ARTIFACT_VERSION = 1


def recommendation_artifact_key(restaurante_id):
    return f"menu:ml:recommendations:v{ML_ARTIFACT_VERSION}:{restaurante_id}"


def segmentation_artifact_key(restaurante_id):
    return f"menu:ml:customer-segments:v{ML_ARTIFACT_VERSION}:{restaurante_id}"


def _production_redis_only():
    return bool(getattr(settings, "IS_PRODUCTION", False)) and not bool(
        getattr(settings, "IS_TESTING", False)
    )


def get_ml_artifact(key, default=None):
    """Lee Redis primero y usa archivos sólo fuera de producción."""
    if getattr(settings, "ML_REDIS_CACHE_CONFIGURED", False):
        try:
            value = caches["ml_redis"].get(key)
            if value is not None:
                return value
        except Exception:
            if _production_redis_only():
                raise
            logger.warning("Redis ML no disponible; usando FileBasedCache.")

    if _production_redis_only():
        # La configuración de producción exige REDIS_URL. No se permite guardar
        # artefactos potencialmente sensibles en el filesystem del servicio.
        return default
    return caches["ml_file"].get(key, default)


def set_ml_artifact(key, value, timeout):
    """Persiste con el mismo TTL; en desarrollo mantiene respaldo compartido."""
    redis_saved = False
    if getattr(settings, "ML_REDIS_CACHE_CONFIGURED", False):
        try:
            redis_saved = bool(caches["ml_redis"].set(key, value, timeout=timeout))
        except Exception:
            if _production_redis_only():
                raise
            logger.warning("Redis ML no disponible; guardando en FileBasedCache.")

    if _production_redis_only():
        return redis_saved

    # El respaldo permite que un servidor local recupere un entrenamiento hecho
    # por otro proceso incluso si Redis cambia de disponibilidad entre ambos.
    caches["ml_file"].set(key, value, timeout=timeout)
    file_saved = True
    return redis_saved or file_saved


def delete_ml_artifact(key):
    deleted = False
    if getattr(settings, "ML_REDIS_CACHE_CONFIGURED", False):
        try:
            deleted = bool(caches["ml_redis"].delete(key)) or deleted
        except Exception:
            if _production_redis_only():
                raise
            logger.warning("Redis ML no disponible durante eliminación.")
    if not _production_redis_only():
        deleted = bool(caches["ml_file"].delete(key)) or deleted
    return deleted


def invalidate_ml_artifacts(restaurante_id):
    return {
        "recommendations": delete_ml_artifact(recommendation_artifact_key(restaurante_id)),
        "segmentation": delete_ml_artifact(segmentation_artifact_key(restaurante_id)),
    }
