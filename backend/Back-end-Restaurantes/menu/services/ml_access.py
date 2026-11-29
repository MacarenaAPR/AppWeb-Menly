from menu.models import Plan, Restaurante


FULL_PRO_PLAN_SLUG = "full_pro"


def establecimiento_tiene_acceso_ml(restaurante):
    """Aplica la vigencia comercial existente y la FK real del plan Full Pro."""
    if not restaurante or not restaurante.activo or not restaurante.plan_id:
        return False

    plan_cargado = restaurante._state.fields_cache.get("plan")
    if plan_cargado is not None:
        return bool(
            plan_cargado.id == restaurante.plan_id
            and plan_cargado.slug == FULL_PRO_PLAN_SLUG
            and plan_cargado.activo
        )

    return Plan.objects.filter(
        id=restaurante.plan_id,
        slug=FULL_PRO_PLAN_SLUG,
        activo=True,
    ).exists()


def establecimientos_con_acceso_ml(queryset=None):
    queryset = queryset if queryset is not None else Restaurante.objects.all()
    return queryset.filter(
        activo=True,
        plan__slug=FULL_PRO_PLAN_SLUG,
        plan__activo=True,
    ).select_related("plan")


def invalidar_artefactos_de_establecimientos_sin_acceso():
    """Limpia artefactos legados sin entrenar establecimientos no autorizados."""
    from menu.services.ml_cache import invalidate_ml_artifacts

    autorizados = establecimientos_con_acceso_ml().values("id")
    restaurante_ids = Restaurante.objects.exclude(id__in=autorizados).values_list("id", flat=True)
    for restaurante_id in restaurante_ids.iterator():
        invalidate_ml_artifacts(restaurante_id)
