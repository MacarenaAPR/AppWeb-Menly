from collections import defaultdict
from datetime import datetime, timezone as dt_timezone

import numpy as np
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from menu.services.ml_access import establecimiento_tiene_acceso_ml
from menu.services.ml_cache import (
    get_ml_artifact,
    invalidate_ml_artifacts,
    segmentation_artifact_key,
    set_ml_artifact,
)
from menu.services.ml_data import pedidos_validos_rfm


def segmentation_cache_key(restaurante_id):
    return segmentation_artifact_key(restaurante_id)


def _nombre_segmento(centro, medianas):
    recencia, frecuencia, monto = centro
    recency_high = recencia > medianas[0]
    frequency_high = frecuencia >= medianas[1]
    monetary_high = monto >= medianas[2]
    if not recency_high and frequency_high and monetary_high:
        return "Leales de alto valor"
    if recency_high and (frequency_high or monetary_high):
        return "Valiosos en riesgo"
    if not recency_high and frequency_high:
        return "Frecuentes recientes"
    if monetary_high:
        return "Alto gasto ocasional"
    if not recency_high:
        return "Nuevos o recientes"
    return "Ocasionales inactivos"


def entrenar_segmentacion(restaurante):
    if not establecimiento_tiene_acceso_ml(restaurante):
        invalidate_ml_artifacts(restaurante.id)
        raise PermissionDenied("Machine Learning está disponible exclusivamente para el plan Full Pro activo.")
    registros = pedidos_validos_rfm(restaurante)
    por_cliente = defaultdict(lambda: {"fechas": [], "monto": 0.0, "canales": set()})
    for cliente, fecha, monto, canal in registros:
        por_cliente[cliente]["fechas"].append(fecha)
        por_cliente[cliente]["monto"] += monto
        por_cliente[cliente]["canales"].add(canal)
    referencia = timezone.now()
    filas = []
    for cliente, datos in por_cliente.items():
        ultima_fecha = max(datos["fechas"])
        filas.append({
            "cliente": cliente,
            "recencia": max((referencia - ultima_fecha).days, 0),
            "frecuencia": len(datos["fechas"]),
            "monto": round(datos["monto"], 2),
        })
    min_customers = getattr(settings, "ML_SEGMENTATION_MIN_CUSTOMERS", 4)
    base = {
        "version": 1,
        "tenant_id": restaurante.id,
        "trained_at": datetime.now(dt_timezone.utc).isoformat(),
        "status": "insufficient_data",
        "customer_count": len(filas),
        "order_count": len(registros),
        "excluded_without_identifier": max(
            PedidoCount.total_no_cancelados(restaurante) - len(registros), 0
        ),
        "segments": [],
        "evaluation": {"selected_k": None, "candidates": []},
    }
    if len(filas) < min_customers:
        set_ml_artifact(segmentation_cache_key(restaurante.id), base, timeout=getattr(settings, "ML_ARTIFACT_TTL_SECONDS", 172800))
        return base

    X = np.asarray([[f["recencia"], f["frecuencia"], f["monto"]] for f in filas], dtype=float)
    if np.all(np.std(X, axis=0) == 0):
        base["reason"] = "insufficient_variation"
        set_ml_artifact(segmentation_cache_key(restaurante.id), base, timeout=getattr(settings, "ML_ARTIFACT_TTL_SECONDS", 172800))
        return base
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    candidates = []
    max_k = min(8, len(filas) - 1)
    for k in range(2, max_k + 1):
        candidate = KMeans(n_clusters=k, random_state=42, n_init=20)
        labels = candidate.fit_predict(X_scaled)
        label_count = len(set(labels))
        silhouette = float(silhouette_score(X_scaled, labels)) if 1 < label_count < len(filas) else None
        candidates.append({"k": k, "inertia": round(float(candidate.inertia_), 4), "silhouette": round(silhouette, 4) if silhouette is not None else None})
    if not any(item["silhouette"] is not None for item in candidates):
        base["reason"] = "insufficient_variation"
        base["evaluation"]["candidates"] = candidates
        set_ml_artifact(segmentation_cache_key(restaurante.id), base, timeout=getattr(settings, "ML_ARTIFACT_TTL_SECONDS", 172800))
        return base
    selected = max(candidates, key=lambda item: item["silhouette"] if item["silhouette"] is not None else -1)
    model = KMeans(n_clusters=selected["k"], random_state=42, n_init=20)
    labels = model.fit_predict(X_scaled)
    medianas = np.median(X, axis=0)
    segments = []
    used_names = CounterNames()
    for cluster_id in range(selected["k"]):
        mask = labels == cluster_id
        cluster_values = X[mask]
        center = cluster_values.mean(axis=0)
        name = used_names.unique(_nombre_segmento(center, medianas))
        count = int(mask.sum())
        segments.append({
            "cluster": cluster_id,
            "name": name,
            "customer_count": count,
            "percentage": round(count * 100 / len(filas), 2),
            "average_recency_days": round(float(center[0]), 2),
            "average_frequency": round(float(center[1]), 2),
            "average_spend": round(float(center[2]), 2),
        })
    base.update({
        "status": "ready",
        "segments": sorted(segments, key=lambda item: item["average_spend"], reverse=True),
        "evaluation": {"selected_k": selected["k"], "selection": "best_silhouette", "candidates": candidates},
    })
    set_ml_artifact(segmentation_cache_key(restaurante.id), base, timeout=getattr(settings, "ML_ARTIFACT_TTL_SECONDS", 172800))
    return base


class CounterNames:
    def __init__(self):
        self.counts = defaultdict(int)

    def unique(self, value):
        self.counts[value] += 1
        return value if self.counts[value] == 1 else f"{value} {self.counts[value]}"


class PedidoCount:
    @staticmethod
    def total_no_cancelados(restaurante):
        from menu.models import PedidoEspecial, PedidoManual, PedidoWhatsApp
        return (
            PedidoWhatsApp.objects.filter(restaurante=restaurante).exclude(estado=PedidoWhatsApp.ESTADO_CANCELADO).count()
            + PedidoEspecial.objects.filter(restaurante=restaurante).exclude(estado=PedidoEspecial.ESTADO_CANCELADO).count()
            + PedidoManual.objects.filter(restaurante=restaurante).exclude(estado=PedidoManual.ESTADO_CANCELADO).count()
        )


def obtener_segmentacion(restaurante):
    if not establecimiento_tiene_acceso_ml(restaurante):
        invalidate_ml_artifacts(restaurante.id)
        raise PermissionDenied("Machine Learning está disponible exclusivamente para el plan Full Pro activo.")
    artifact = get_ml_artifact(segmentation_cache_key(restaurante.id))
    if not artifact or artifact.get("tenant_id") != restaurante.id:
        return {
            "status": "not_trained",
            "customer_count": 0,
            "order_count": 0,
            "excluded_without_identifier": 0,
            "segments": [],
            "evaluation": {"selected_k": None, "candidates": []},
            "trained_at": None,
        }
    # El identificador interno del tenant se usa solo para validar la caché.
    # El endpoint administrativo devuelve exclusivamente métricas agregadas.
    return {key: value for key, value in artifact.items() if key != "tenant_id"}
