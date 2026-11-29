from decimal import Decimal
from datetime import datetime, timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.timezone import localtime, now

from menu.models import (
    HistorialEstadoPedidoManual,
    HistorialEstadoPedidoWhatsApp,
    PedidoEspecial,
    PedidoManual,
    PedidoWhatsApp,
)
from menu.services.turnos_operativos import obtener_turno_operativo_actual
from .estados import (
    ESPECIALES_ACTIVOS,
    ESPECIALES_CANCELADOS,
    ESPECIALES_FINALIZADOS,
    MANUALES_ACTIVOS,
    MANUALES_CANCELADOS,
    MANUALES_FINALIZADOS,
    WHATSAPP_ACTIVOS,
    WHATSAPP_CANCELADOS,
    WHATSAPP_FINALIZADOS,
)


def fecha_hoy():
    return localtime(now()).date()


def inicio_mes(fecha=None):
    fecha = fecha or fecha_hoy()
    return fecha.replace(day=1)


def inicio_semana(fecha=None):
    fecha = fecha or fecha_hoy()
    return fecha - timedelta(days=fecha.weekday())


def _filtrar_rango_creacion(queryset, desde=None, hasta=None):
    if desde:
        queryset = (
            queryset.filter(fecha_creacion__gte=desde)
            if isinstance(desde, datetime)
            else queryset.filter(fecha_creacion__date__gte=desde)
        )
    if hasta:
        queryset = (
            queryset.filter(fecha_creacion__lt=hasta)
            if isinstance(hasta, datetime)
            else queryset.filter(fecha_creacion__date__lte=hasta)
        )
    return queryset


def _filtrar_turno(queryset, turno):
    if not turno or not turno.inicio or not turno.fin:
        return queryset.none()
    return queryset.filter(
        fecha_creacion__gte=turno.inicio,
        fecha_creacion__lt=turno.fin,
    )


def pedidos_whatsapp_creados(restaurante, desde=None, hasta=None):
    return _filtrar_rango_creacion(
        PedidoWhatsApp.objects.filter(restaurante=restaurante),
        desde,
        hasta,
    )


def pedidos_especiales_creados(restaurante, desde=None, hasta=None):
    return _filtrar_rango_creacion(
        PedidoEspecial.objects.filter(restaurante=restaurante),
        desde,
        hasta,
    )


def pedidos_manuales_creados(restaurante, desde=None, hasta=None):
    return _filtrar_rango_creacion(
        PedidoManual.objects.filter(restaurante=restaurante),
        desde,
        hasta,
    )


def pedidos_whatsapp_finalizados(restaurante, desde=None, hasta=None):
    return pedidos_whatsapp_creados(restaurante, desde, hasta).filter(
        estado__in=WHATSAPP_FINALIZADOS
    )


def pedidos_especiales_finalizados(restaurante, desde=None, hasta=None):
    return pedidos_especiales_creados(restaurante, desde, hasta).filter(
        estado__in=ESPECIALES_FINALIZADOS
    )


def pedidos_manuales_finalizados(restaurante, desde=None, hasta=None):
    return pedidos_manuales_creados(restaurante, desde, hasta).filter(
        estado__in=MANUALES_FINALIZADOS
    )


def pedidos_whatsapp_cancelados(restaurante, desde=None, hasta=None):
    return pedidos_whatsapp_creados(restaurante, desde, hasta).filter(
        estado__in=WHATSAPP_CANCELADOS
    )


def pedidos_whatsapp_validos(restaurante, desde=None, hasta=None):
    return pedidos_whatsapp_creados(restaurante, desde, hasta).exclude(
        estado__in=WHATSAPP_CANCELADOS
    )


def pedidos_especiales_cancelados(restaurante, desde=None, hasta=None):
    return pedidos_especiales_creados(restaurante, desde, hasta).filter(
        estado__in=ESPECIALES_CANCELADOS
    )


def pedidos_manuales_cancelados(restaurante, desde=None, hasta=None):
    return pedidos_manuales_creados(restaurante, desde, hasta).filter(
        estado__in=MANUALES_CANCELADOS
    )


def pedidos_whatsapp_activos(restaurante, turno=None):
    queryset = PedidoWhatsApp.objects.filter(
        restaurante=restaurante,
        estado__in=WHATSAPP_ACTIVOS,
    )
    return _filtrar_turno(queryset, turno) if turno else queryset


def pedidos_especiales_activos(restaurante, turno=None):
    queryset = PedidoEspecial.objects.filter(
        restaurante=restaurante,
        estado__in=ESPECIALES_ACTIVOS,
    )
    return _filtrar_turno(queryset, turno) if turno else queryset


def pedidos_manuales_activos(restaurante, turno=None):
    queryset = PedidoManual.objects.filter(
        restaurante=restaurante,
        estado__in=MANUALES_ACTIVOS,
    )
    return _filtrar_turno(queryset, turno) if turno else queryset


def sumar_total(queryset):
    total = queryset.aggregate(total=Sum("total"))["total"] or 0
    return int(total)


def contar(queryset):
    return queryset.aggregate(total=Count("id"))["total"] or 0


def venta_real_whatsapp(restaurante, desde=None, hasta=None):
    """Venta real WhatsApp: solo pedidos entregados."""
    return sumar_total(pedidos_whatsapp_finalizados(restaurante, desde, hasta))


def venta_real_especiales(restaurante, desde=None, hasta=None):
    """Venta real especiales: pedidos entregados o completados."""
    return sumar_total(pedidos_especiales_finalizados(restaurante, desde, hasta))


def venta_real_manuales(restaurante, desde=None, hasta=None):
    """Venta real Menly: solo pedidos entregados."""
    return sumar_total(pedidos_manuales_finalizados(restaurante, desde, hasta))


def venta_real_total(restaurante, desde=None, hasta=None):
    return (
        venta_real_whatsapp(restaurante, desde, hasta)
        + venta_real_especiales(restaurante, desde, hasta)
        + venta_real_manuales(restaurante, desde, hasta)
    )


def pedidos_whatsapp_entregados_en_fecha(restaurante, fecha):
    ids_con_transicion = HistorialEstadoPedidoWhatsApp.objects.filter(
        pedido__restaurante=restaurante,
        estado_nuevo=PedidoWhatsApp.ESTADO_ENTREGADO,
        fecha__date=fecha,
    ).values_list("pedido_id", flat=True)
    return PedidoWhatsApp.objects.filter(
        restaurante=restaurante,
        estado=PedidoWhatsApp.ESTADO_ENTREGADO,
    ).filter(
        Q(id__in=ids_con_transicion)
        | Q(fecha_creacion__date=fecha, historial_estados__isnull=True)
    ).distinct()


def pedidos_manuales_entregados_en_fecha(restaurante, fecha):
    ids_con_transicion = HistorialEstadoPedidoManual.objects.filter(
        pedido__restaurante=restaurante,
        estado_nuevo=PedidoManual.ESTADO_ENTREGADO,
        fecha__date=fecha,
    ).values_list("pedido_id", flat=True)
    return PedidoManual.objects.filter(
        restaurante=restaurante,
        estado=PedidoManual.ESTADO_ENTREGADO,
    ).filter(
        Q(id__in=ids_con_transicion)
        | Q(fecha_creacion__date=fecha, historial_estados__isnull=True)
    ).distinct()


def metricas_canal_whatsapp(restaurante, desde_mes=None, hoy=None, turno=None):
    hoy = hoy or fecha_hoy()
    desde_mes = desde_mes or inicio_mes(hoy)
    desde_semana = inicio_semana(hoy)

    creados_hoy = (
        _filtrar_turno(PedidoWhatsApp.objects.filter(restaurante=restaurante), turno)
        if turno else pedidos_whatsapp_creados(restaurante, hoy, hoy)
    )
    creados_dia_calendario = pedidos_whatsapp_creados(restaurante, hoy, hoy)
    validos_turno = creados_hoy.exclude(estado__in=WHATSAPP_CANCELADOS)
    creados_mes = pedidos_whatsapp_creados(restaurante, desde_mes, hoy)
    finalizados_hoy = creados_hoy.filter(estado__in=WHATSAPP_FINALIZADOS)
    finalizados_dia_calendario = creados_dia_calendario.filter(
        estado__in=WHATSAPP_FINALIZADOS
    )
    finalizados_mes = pedidos_whatsapp_finalizados(restaurante, desde_mes, hoy)
    finalizados_semana = pedidos_whatsapp_finalizados(restaurante, desde_semana, hoy)
    cancelados_mes = pedidos_whatsapp_cancelados(restaurante, desde_mes, hoy)
    activos = pedidos_whatsapp_activos(restaurante, turno=turno)

    return {
        "venta_real_hoy": sumar_total(finalizados_hoy),
        "monto_entregado_dia_calendario": sumar_total(finalizados_dia_calendario),
        "venta_diaria_whatsapp": sumar_total(validos_turno),
        "venta_real_semana": sumar_total(finalizados_semana),
        "venta_real_mes": sumar_total(finalizados_mes),
        "pedidos_creados_hoy": creados_hoy.count(),
        "pedidos_creados_mes": creados_mes.count(),
        "pedidos_finalizados_hoy": finalizados_hoy.count(),
        "pedidos_finalizados_mes": finalizados_mes.count(),
        "pedidos_cancelados_mes": cancelados_mes.count(),
        "pedidos_activos": activos.count(),
    }


def metricas_canal_especiales(restaurante, desde_mes=None, hoy=None, turno=None):
    hoy = hoy or fecha_hoy()
    desde_mes = desde_mes or inicio_mes(hoy)
    desde_semana = inicio_semana(hoy)

    creados_hoy = (
        _filtrar_turno(PedidoEspecial.objects.filter(restaurante=restaurante), turno)
        if turno else pedidos_especiales_creados(restaurante, hoy, hoy)
    )
    creados_dia_calendario = pedidos_especiales_creados(restaurante, hoy, hoy)
    creados_mes = pedidos_especiales_creados(restaurante, desde_mes, hoy)
    finalizados_hoy = creados_hoy.filter(estado__in=ESPECIALES_FINALIZADOS)
    finalizados_dia_calendario = creados_dia_calendario.filter(
        estado__in=ESPECIALES_FINALIZADOS
    )
    finalizados_mes = pedidos_especiales_finalizados(restaurante, desde_mes, hoy)
    finalizados_semana = pedidos_especiales_finalizados(restaurante, desde_semana, hoy)
    cancelados_mes = pedidos_especiales_cancelados(restaurante, desde_mes, hoy)
    activos = pedidos_especiales_activos(restaurante, turno=turno)

    return {
        "venta_real_hoy": sumar_total(finalizados_hoy),
        "monto_entregado_dia_calendario": sumar_total(finalizados_dia_calendario),
        "venta_real_semana": sumar_total(finalizados_semana),
        "venta_real_mes": sumar_total(finalizados_mes),
        "pedidos_creados_hoy": creados_hoy.count(),
        "pedidos_creados_mes": creados_mes.count(),
        "pedidos_finalizados_hoy": finalizados_hoy.count(),
        "pedidos_finalizados_mes": finalizados_mes.count(),
        "pedidos_cancelados_mes": cancelados_mes.count(),
        "pedidos_activos": activos.count(),
    }


def metricas_canal_especiales_vacio():
    return {
        "venta_real_hoy": 0,
        "monto_entregado_dia_calendario": 0,
        "venta_real_semana": 0,
        "venta_real_mes": 0,
        "pedidos_creados_hoy": 0,
        "pedidos_creados_mes": 0,
        "pedidos_finalizados_hoy": 0,
        "pedidos_finalizados_mes": 0,
        "pedidos_cancelados_mes": 0,
        "pedidos_activos": 0,
    }


def metricas_canal_manuales(restaurante, desde_mes=None, hoy=None, turno=None):
    hoy = hoy or fecha_hoy()
    desde_mes = desde_mes or inicio_mes(hoy)
    desde_semana = inicio_semana(hoy)

    creados_hoy = (
        _filtrar_turno(PedidoManual.objects.filter(restaurante=restaurante), turno)
        if turno else pedidos_manuales_creados(restaurante, hoy, hoy)
    )
    creados_dia_calendario = pedidos_manuales_creados(restaurante, hoy, hoy)
    vendidos_hoy = creados_hoy.filter(
        origen=PedidoManual.ORIGEN_MENLY
    ).exclude(
        estado=PedidoManual.ESTADO_CANCELADO
    )
    creados_mes = pedidos_manuales_creados(restaurante, desde_mes, hoy)
    finalizados_hoy = creados_hoy.filter(estado__in=MANUALES_FINALIZADOS)
    finalizados_dia_calendario = creados_dia_calendario.filter(
        estado__in=MANUALES_FINALIZADOS
    )
    finalizados_mes = pedidos_manuales_finalizados(restaurante, desde_mes, hoy)
    finalizados_semana = pedidos_manuales_finalizados(restaurante, desde_semana, hoy)
    cancelados_mes = pedidos_manuales_cancelados(restaurante, desde_mes, hoy)
    activos = pedidos_manuales_activos(restaurante, turno=turno)

    return {
        "venta_real_hoy": sumar_total(finalizados_hoy),
        "monto_entregado_dia_calendario": sumar_total(finalizados_dia_calendario),
        "venta_diaria_menly": sumar_total(vendidos_hoy),
        "venta_real_semana": sumar_total(finalizados_semana),
        "venta_real_mes": sumar_total(finalizados_mes),
        "cantidad_pedidos_menly_hoy": vendidos_hoy.count(),
        "pedidos_creados_hoy": creados_hoy.count(),
        "pedidos_creados_mes": creados_mes.count(),
        "pedidos_finalizados_hoy": finalizados_hoy.count(),
        "pedidos_finalizados_mes": finalizados_mes.count(),
        "pedidos_cancelados_mes": cancelados_mes.count(),
        "pedidos_activos": activos.count(),
    }


def metricas_pedidos_combinadas(restaurante, hoy=None):
    usar_turno_actual = hoy is None
    hoy = hoy or fecha_hoy()
    desde_mes = inicio_mes(hoy)
    turno = obtener_turno_operativo_actual(restaurante) if usar_turno_actual else None
    whatsapp = metricas_canal_whatsapp(restaurante, desde_mes, hoy, turno=turno)
    especiales = (
        metricas_canal_especiales(restaurante, desde_mes, hoy, turno=turno)
        if restaurante.solicitudes_especiales_activas
        else metricas_canal_especiales_vacio()
    )
    manuales = metricas_canal_manuales(restaurante, desde_mes, hoy, turno=turno)

    whatsapp_hoy = pedidos_whatsapp_creados(restaurante, hoy, hoy)
    manuales_hoy = pedidos_manuales_creados(restaurante, hoy, hoy)
    whatsapp_entregados_hoy = pedidos_whatsapp_entregados_en_fecha(restaurante, hoy)
    manuales_entregados_hoy = pedidos_manuales_entregados_en_fecha(restaurante, hoy)
    whatsapp_cancelados_hoy = whatsapp_hoy.filter(estado__in=WHATSAPP_CANCELADOS)
    manuales_cancelados_hoy = manuales_hoy.filter(estado__in=MANUALES_CANCELADOS)

    pedidos_creados_mes = (
        whatsapp["pedidos_creados_mes"] + especiales["pedidos_creados_mes"]
        + manuales["pedidos_creados_mes"]
    )
    pedidos_finalizados_mes = (
        whatsapp["pedidos_finalizados_mes"] + especiales["pedidos_finalizados_mes"]
        + manuales["pedidos_finalizados_mes"]
    )
    pedidos_cancelados_mes = (
        whatsapp["pedidos_cancelados_mes"] + especiales["pedidos_cancelados_mes"]
        + manuales["pedidos_cancelados_mes"]
    )
    pedidos_activos = whatsapp["pedidos_activos"] + especiales["pedidos_activos"] + manuales["pedidos_activos"]
    venta_real_mes = whatsapp["venta_real_mes"] + especiales["venta_real_mes"] + manuales["venta_real_mes"]
    ticket_promedio_mes = (
        int(Decimal(venta_real_mes) / pedidos_finalizados_mes)
        if pedidos_finalizados_mes
        else 0
    )
    tasa_cancelacion_mes = (
        round((pedidos_cancelados_mes / pedidos_creados_mes) * 100, 2)
        if pedidos_creados_mes
        else 0
    )

    return {
        "ventas": {
            "venta_real_hoy": whatsapp["venta_real_hoy"] + especiales["venta_real_hoy"] + manuales["venta_real_hoy"],
            "monto_entregado_dia_calendario": (
                whatsapp["monto_entregado_dia_calendario"]
                + especiales["monto_entregado_dia_calendario"]
                + manuales["monto_entregado_dia_calendario"]
            ),
            "venta_real_semana": (
                whatsapp.get("venta_real_semana", 0)
                + especiales.get("venta_real_semana", 0)
                + manuales.get("venta_real_semana", 0)
            ),
            "venta_real_mes": venta_real_mes,
            "venta_whatsapp_mes": whatsapp["venta_real_mes"],
            "venta_especiales_mes": especiales["venta_real_mes"],
            "venta_menly_mes": manuales["venta_real_mes"],
            "ticket_promedio_mes": ticket_promedio_mes,
        },
        "pedidos": {
            "pedidos_creados_hoy": (
                whatsapp["pedidos_creados_hoy"] + especiales["pedidos_creados_hoy"]
                + manuales["pedidos_creados_hoy"]
            ),
            "pedidos_creados_mes": pedidos_creados_mes,
            "pedidos_finalizados_mes": pedidos_finalizados_mes,
            "pedidos_cancelados_mes": pedidos_cancelados_mes,
            "pedidos_activos": pedidos_activos,
            "tasa_cancelacion_mes": tasa_cancelacion_mes,
        },
        "canales": {
            "whatsapp": whatsapp,
            "especiales": especiales,
            "menly": manuales,
        },
        "venta_diaria_menly": manuales["venta_diaria_menly"],
        "venta_total_diaria_operativa": (
            manuales["venta_diaria_menly"] + whatsapp["venta_diaria_whatsapp"]
        ),
        "cantidad_pedidos_menly_hoy": manuales["cantidad_pedidos_menly_hoy"],
        "resumen_diario_pedidos": {
            "venta_diaria_total": (
                sumar_total(whatsapp_entregados_hoy)
                + sumar_total(manuales_entregados_hoy)
            ),
            "venta_diaria_whatsapp": sumar_total(whatsapp_entregados_hoy),
            "venta_diaria_menly": sumar_total(manuales_entregados_hoy),
            "monto_es_ingreso_verificado": False,
            "zona_horaria": timezone.get_current_timezone_name(),
            "ordenes_total": whatsapp_hoy.count() + manuales_hoy.count(),
            "ordenes_menly": manuales_hoy.count(),
            "ordenes_whatsapp": whatsapp_hoy.count(),
            "canceladas_total": (
                whatsapp_cancelados_hoy.count() + manuales_cancelados_hoy.count()
            ),
            "canceladas_menly": manuales_cancelados_hoy.count(),
            "canceladas_whatsapp": whatsapp_cancelados_hoy.count(),
        },
    }
