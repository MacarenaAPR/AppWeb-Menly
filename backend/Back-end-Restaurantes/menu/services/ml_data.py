import hashlib
import re
from collections import Counter
from decimal import Decimal

from django.conf import settings

from menu.models import PedidoEspecial, PedidoManual, PedidoWhatsApp, Producto


ESTADOS_WHATSAPP_RECOMENDACION = {
    PedidoWhatsApp.ESTADO_CONFIRMADO,
    PedidoWhatsApp.ESTADO_EN_PREPARACION,
    PedidoWhatsApp.ESTADO_LISTO,
    PedidoWhatsApp.ESTADO_EN_REPARTO,
    PedidoWhatsApp.ESTADO_ENTREGADO,
}
ESTADOS_MANUAL_RECOMENDACION = {PedidoManual.ESTADO_ENTREGADO}


def productos_disponibles(restaurante):
    return Producto.objects.filter(
        restaurante=restaurante,
        disponible=True,
        categoria__activa=True,
    ).select_related("categoria")


def _producto_id(item):
    try:
        return int(item.get("producto_id"))
    except (AttributeError, TypeError, ValueError):
        return None


def pedidos_para_recomendaciones(restaurante):
    """Devuelve canastas con IDs referenciales; nunca mezcla tenants."""
    canastas = []
    whatsapp = PedidoWhatsApp.objects.filter(
        restaurante=restaurante,
        estado__in=ESTADOS_WHATSAPP_RECOMENDACION,
    ).only("id", "productos_snapshot")
    for pedido in whatsapp.iterator():
        productos = []
        for item in pedido.productos_snapshot or []:
            producto_id = _producto_id(item)
            if producto_id:
                productos.append(producto_id)
        if productos:
            canastas.append({"canal": "whatsapp", "pedido_id": pedido.id, "productos": productos})

    manuales = PedidoManual.objects.filter(
        restaurante=restaurante,
        estado__in=ESTADOS_MANUAL_RECOMENDACION,
    ).prefetch_related("items")
    for pedido in manuales.iterator(chunk_size=200):
        productos = [item.producto_id for item in pedido.items.all() if item.producto_id]
        if productos:
            canastas.append({"canal": "manual", "pedido_id": pedido.id, "productos": productos})
    return canastas


def popularidad_productos(restaurante, canastas=None):
    disponibles = {p.id for p in productos_disponibles(restaurante)}
    conteos = Counter()
    for canasta in canastas if canastas is not None else pedidos_para_recomendaciones(restaurante):
        for producto_id in canasta["productos"]:
            if producto_id in disponibles:
                conteos[producto_id] += 1
    if conteos:
        return [producto_id for producto_id, _ in conteos.most_common()]
    return list(
        productos_disponibles(restaurante)
        .order_by("-clicks", "-destacado", "orden", "id")
        .values_list("id", flat=True)
    )


def _normalizar_identidad(telefono="", email=""):
    digitos = re.sub(r"\D", "", str(telefono or ""))
    if len(digitos) >= 8:
        normalizado = f"phone:{digitos}"
    else:
        correo = str(email or "").strip().lower()
        if "@" not in correo or len(correo) > 254:
            return None
        normalizado = f"email:{correo}"
    return hashlib.sha256(f"{settings.SECRET_KEY}:{normalizado}".encode()).hexdigest()


def pedidos_validos_rfm(restaurante):
    """Proyecta pedidos no cancelados con identidad seudonimizada para RFM."""
    registros = []
    whatsapp = PedidoWhatsApp.objects.filter(restaurante=restaurante).exclude(
        estado=PedidoWhatsApp.ESTADO_CANCELADO
    ).only("telefono_cliente", "total", "fecha_creacion")
    for pedido in whatsapp.iterator():
        cliente = _normalizar_identidad(pedido.telefono_cliente)
        if cliente and Decimal(pedido.total or 0) >= 0:
            registros.append((cliente, pedido.fecha_creacion, float(pedido.total or 0), "whatsapp"))

    especiales = PedidoEspecial.objects.filter(restaurante=restaurante).exclude(
        estado=PedidoEspecial.ESTADO_CANCELADO
    ).only("telefono_cliente", "email_cliente", "total", "fecha_creacion")
    for pedido in especiales.iterator():
        cliente = _normalizar_identidad(pedido.telefono_cliente, pedido.email_cliente)
        if cliente and Decimal(pedido.total or 0) >= 0:
            registros.append((cliente, pedido.fecha_creacion, float(pedido.total or 0), "especial"))

    manuales = PedidoManual.objects.filter(restaurante=restaurante).exclude(
        estado=PedidoManual.ESTADO_CANCELADO
    ).only("telefono_cliente", "total", "fecha_creacion")
    for pedido in manuales.iterator():
        cliente = _normalizar_identidad(pedido.telefono_cliente)
        if cliente and Decimal(pedido.total or 0) >= 0:
            registros.append((cliente, pedido.fecha_creacion, float(pedido.total or 0), "manual"))
    return registros
