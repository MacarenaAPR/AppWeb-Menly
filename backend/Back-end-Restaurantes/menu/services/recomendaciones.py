from collections import Counter
from datetime import datetime, timezone as dt_timezone

import numpy as np
from django.conf import settings
from django.core.exceptions import PermissionDenied
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neighbors import KNeighborsClassifier

from menu.services.ml_access import establecimiento_tiene_acceso_ml
from menu.services.ml_cache import (
    get_ml_artifact,
    invalidate_ml_artifacts,
    recommendation_artifact_key,
    set_ml_artifact,
)
from menu.services.ml_data import pedidos_para_recomendaciones, popularidad_productos, productos_disponibles


def recommendation_cache_key(restaurante_id):
    return recommendation_artifact_key(restaurante_id)


def _vector(productos_seleccionados, product_ids, category_ids, category_by_product):
    product_index = {product_id: idx for idx, product_id in enumerate(product_ids)}
    category_index = {category_id: idx for idx, category_id in enumerate(category_ids)}
    vector = np.zeros(len(product_ids) + len(category_ids), dtype=float)
    for product_id in set(productos_seleccionados):
        if product_id in product_index:
            vector[product_index[product_id]] = 1.0
            category_id = category_by_product.get(product_id)
            if category_id in category_index:
                vector[len(product_ids) + category_index[category_id]] += 1.0
    return vector


def _evaluar_knn(X, y, groups):
    if len(X) < 10 or len(set(y)) < 2 or len(set(groups)) < 4:
        return {"evaluated": False, "reason": "insufficient_holdout_data"}
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train_index, test_index = next(splitter.split(X, y, groups=groups))
    X_train, X_test = X[train_index], X[test_index]
    y_train, y_test = y[train_index], y[test_index]
    neighbors = min(5, len(X_train))
    model = KNeighborsClassifier(n_neighbors=neighbors, weights="distance")
    model.fit(X_train, y_train)
    return {
        "evaluated": True,
        "test_examples": len(X_test),
        "train_examples": len(X_train),
        "test_orders": len(set(np.asarray(groups)[test_index])),
        "train_orders": len(set(np.asarray(groups)[train_index])),
        "top1_accuracy": round(float(model.score(X_test, y_test)), 4),
    }


def entrenar_recomendaciones(restaurante):
    if not establecimiento_tiene_acceso_ml(restaurante):
        invalidate_ml_artifacts(restaurante.id)
        raise PermissionDenied("Machine Learning está disponible exclusivamente para el plan Full Pro activo.")
    catalogo = list(productos_disponibles(restaurante).order_by("id"))
    product_ids = [producto.id for producto in catalogo]
    category_ids = sorted({producto.categoria_id for producto in catalogo})
    category_by_product = {producto.id: producto.categoria_id for producto in catalogo}
    valid_ids = set(product_ids)
    canastas_originales = pedidos_para_recomendaciones(restaurante)
    canastas = []
    for canasta in canastas_originales:
        productos = sorted({pid for pid in canasta["productos"] if pid in valid_ids})
        if productos:
            canastas.append(productos)
    popular_ids = popularidad_productos(restaurante, canastas_originales)
    X, y, groups = [], [], []
    for order_group, productos in enumerate(canastas):
        if len(productos) < 2:
            continue
        for etiqueta in productos:
            seleccionados = [pid for pid in productos if pid != etiqueta]
            X.append(_vector(seleccionados, product_ids, category_ids, category_by_product))
            y.append(etiqueta)
            groups.append(order_group)

    min_orders = getattr(settings, "ML_RECOMMENDATION_MIN_ORDERS", 5)
    artifact = {
        "version": 1,
        "tenant_id": restaurante.id,
        "trained_at": datetime.now(dt_timezone.utc).isoformat(),
        "valid_orders": len(canastas),
        "training_examples": len(X),
        "product_ids": product_ids,
        "category_ids": category_ids,
        "category_by_product": category_by_product,
        "popular_ids": popular_ids,
        "mode": "popular",
        "evaluation": {"evaluated": False, "reason": "insufficient_history"},
    }
    if len(canastas) >= min_orders and len(X) >= 4 and len(set(y)) >= 2:
        evaluation = _evaluar_knn(np.asarray(X), np.asarray(y), np.asarray(groups))
        model = KNeighborsClassifier(n_neighbors=min(5, len(X)), weights="distance")
        model.fit(np.asarray(X), np.asarray(y))
        artifact.update({"mode": "knn", "model": model, "evaluation": evaluation})
    set_ml_artifact(
        recommendation_cache_key(restaurante.id),
        artifact,
        timeout=getattr(settings, "ML_ARTIFACT_TTL_SECONDS", 172800),
    )
    return {key: value for key, value in artifact.items() if key not in {"model", "category_by_product"}}


def recomendar_ids(restaurante, seleccionados, limit=4):
    if not establecimiento_tiene_acceso_ml(restaurante):
        invalidate_ml_artifacts(restaurante.id)
        raise PermissionDenied("Machine Learning está disponible exclusivamente para el plan Full Pro activo.")
    current_valid_ids = set(
        productos_disponibles(restaurante).values_list("id", flat=True)
    )
    artifact = get_ml_artifact(recommendation_cache_key(restaurante.id))
    if not artifact or artifact.get("tenant_id") != restaurante.id:
        return {
            # Fallback liviano: no recorre el historial durante la solicitud HTTP.
            "ids": popularidad_productos(restaurante, [])[:limit],
            "source": "popular",
            "is_ml": False,
            "reason": "model_not_trained",
            "trained_at": None,
        }
    selected_set = {int(value) for value in seleccionados}
    ranked = []
    if artifact.get("mode") == "knn" and selected_set:
        vector = _vector(
            selected_set,
            artifact["product_ids"],
            artifact["category_ids"],
            artifact["category_by_product"],
        ).reshape(1, -1)
        probabilities = artifact["model"].predict_proba(vector)[0]
        ranked = [
            int(product_id)
            for product_id, _ in sorted(
                zip(artifact["model"].classes_, probabilities),
                key=lambda pair: pair[1],
                reverse=True,
            )
            if int(product_id) not in selected_set and int(product_id) in current_valid_ids
        ]
    source = "knn" if ranked else "popular"
    if not ranked:
        ranked = [
            pid for pid in artifact.get("popular_ids", [])
            if pid not in selected_set and pid in current_valid_ids
        ]
    if len(ranked) < limit:
        existing = set(ranked) | selected_set
        ranked.extend(
            pid for pid in popularidad_productos(restaurante, [])
            if pid not in existing
        )
    return {
        "ids": ranked[:limit],
        "source": source,
        "is_ml": source == "knn",
        "reason": None if source == "knn" else "insufficient_history_or_context",
        "trained_at": artifact.get("trained_at"),
    }
