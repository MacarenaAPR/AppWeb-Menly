from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.views.decorators.cache import cache_control
import logging
from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from .serializers import CustomTokenObtainPairSerializer, ContactoPlanesSerializer, ReservaManualSerializer, ProductoCreateSerializer, ProductoVarianteSerializer, GrupoOpcionesProductoSerializer, OpcionProductoSerializer, ReservaPublicaSerializer, ReservaDashboardSerializer, SolicitudEspecialPublicaSerializer, SolicitudEspecialDashboardSerializer, validar_viabilidad_grupo_opciones
from .serializers import NotificacionSerializer, NotificacionDetalleSerializer
from .serializers import PedidoWhatsAppCreateSerializer, PedidoWhatsAppDashboardSerializer, PedidoWhatsAppEstadoUpdateSerializer, PedidoWhatsAppSeguimientoPublicoSerializer, PedidoEspecialSerializer, PedidoManualSerializer, PedidoManualSeguimientoPublicoSerializer
from .serializers import ReporteMetricaSerializer
from .serializers import PushSubscriptionEndpointSerializer, PushSubscriptionSerializer
from .serializers import DocumentoLegalSerializer, SolicitudDerechosDatosPublicaSerializer, SolicitudDerechosDatosGestionSerializer
from .serializers import UsuarioRestauranteCreateSerializer, UsuarioRestauranteUpdateSerializer
from .serializers import IconoSerializer, RestauranteConfigSerializer, RestaurantePublicoDetalleSerializer, HorarioSerializer, MetodoPagoSerializer, MetodoPagoPublicoSerializer, MesaSerializer, CategoriaSerializer, RespaldoRestauranteSerializer
from .serializers import serializar_plan_restaurante
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status
from .models import UsuarioRestaurante,Icono, Categoria, Restaurante,Producto, ProductoVariante, GrupoOpcionesProducto, OpcionProducto, BitacoraProducto, Reserva, SolicitudEspecial, Notificacion, PedidoWhatsApp, PedidoIdempotencia, PedidoEspecial, PedidoManual, ReporteMetrica, PushSubscription, DocumentoLegal, RegistroConsentimiento, SolicitudDerechosDatos, EventoAuditoria
from .models import HorarioAtencion, MetodoPago, Mesa, RespaldoRestaurante
from django.db.models import Count, F, Max, Q, Prefetch
from django.utils import timezone
from django.utils.text import slugify
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework.generics import CreateAPIView, UpdateAPIView
from django.db import IntegrityError, transaction
from django.utils.timezone import localtime, now
from datetime import date, datetime, timedelta
from calendar import monthrange
from rest_framework.throttling import AnonRateThrottle
from rest_framework.pagination import PageNumberPagination
from menu.permissions import CanManageConfiguracion, CanManageUsuarios,CanViewBitacora,CanManageProductos,CanManageReservas,CanManageMesas,CanManageHorarios,CanManageMetodosPago,CanManageRespaldos,IsDuenoOrAdmin
from menu.permissions import MENSAJE_CUENTA_INACTIVA
from menu.permissions import CanManageCategorias, TenantScopedQuerysetMixin
from menu.permissions import get_object_for_restaurante_or_404
from menu.permissions import get_perfil_activo as get_perfil_activo_tenant
from menu.permissions import get_restaurante_actual
from menu.utils import validar_horario_reserva, notificar_nueva_reserva, notificar_nueva_solicitud_especial
from menu.utils import crear_notificacion_reserva, crear_notificacion_solicitud_especial
from menu.cache_utils import get_cached_menu, invalidate_menu_cache, set_cached_menu
from menu.services.metricas.productos import productos_mas_clickeados
from menu.services.metricas.reportes import (
    construir_reporte_anual,
    construir_reporte_mensual,
)
from menu.services.metricas.resumen import (
    construir_payload_pedidos_compat,
    construir_resumen_metricas,
)
from menu.services.estado_restaurante import calcular_estado_restaurante
from menu.services.turnos_operativos import (
    filtrar_queryset_turno_actual,
    obtener_turno_operativo_actual,
    registrar_apertura_excepcional,
)
from menu.services.pedidos_whatsapp import calcular_hash_pedido_publico
from menu.services.webpush import programar_push_nuevo_pedido
from menu.services.estados_pedidos import (
    EstadoPedidoInvalido,
    TransicionEstadoInvalida,
    cambiar_estado_pedido,
)
from menu.services.cocina import (
    cambiar_estado_comanda,
    consumir_activacion_cocina,
    crear_activacion_cocina,
    limpiar_cookie_cocina,
    obtener_comandas_activas,
    obtener_sesion_cocina,
    renovar_sesion_cocina,
    set_cookie_cocina,
)
from menu.services.auth_sessions import (
    clear_admin_refresh_cookie,
    get_admin_remember_me,
    get_admin_refresh_token,
    parse_remember_me,
    set_admin_refresh_cookie,
)
from menu.services.privacidad import crear_solicitud_derechos, documento_publicado, exigir_aviso_privacidad, verificar_solicitud, ip_hash
from menu.services.ml_access import establecimiento_tiene_acceso_ml
from menu.services.recomendaciones import recomendar_ids
from menu.services.segmentacion_clientes import obtener_segmentacion


logger = logging.getLogger(__name__)


class IconosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        iconos = Icono.objects.filter(activo=True).order_by("orden")
        serializer = IconoSerializer(iconos, many=True)
        return Response(serializer.data)

class LoginRateThrottle(AnonRateThrottle):
    scope = "login"


class PasswordResetRateThrottle(AnonRateThrottle):
    scope = "password_reset"


class PublicReservaRateThrottle(AnonRateThrottle):
    scope = "public_reservas"


class PublicSolicitudEspecialRateThrottle(AnonRateThrottle):
    scope = "public_solicitudes_especiales"


class ProductoClickRateThrottle(AnonRateThrottle):
    scope = "producto_click"


class ContactoRateThrottle(AnonRateThrottle):
    scope = "contacto"


class PublicPedidoRateThrottle(AnonRateThrottle):
    scope = "public_pedidos"


class PublicDerechosDatosRateThrottle(AnonRateThrottle):
    scope = "public_derechos_datos"


class PublicRecommendationsRateThrottle(AnonRateThrottle):
    scope = "public_recommendations"


class ReservasPagination(PageNumberPagination):
    page_size = 10


class HistorialPagination(PageNumberPagination):
    page_size = 20


class ProductosPagination(PageNumberPagination):
    page_size = 8


class DefaultListPagination(PageNumberPagination):
    page_size = 10


def respuesta_duplicado(mensaje):
    return Response({"error": mensaje}, status=status.HTTP_400_BAD_REQUEST)


def respuesta_cuenta_inactiva():
    return Response({"error": MENSAJE_CUENTA_INACTIVA}, status=status.HTTP_403_FORBIDDEN)


def respuesta_metricas_vacia(error=None, status_code=status.HTTP_200_OK):
    payload = {
        "ventas": {
            "venta_real_hoy": 0,
            "monto_entregado_dia_calendario": 0,
            "venta_real_semana": 0,
            "venta_real_mes": 0,
            "venta_whatsapp_mes": 0,
            "venta_especiales_mes": 0,
            "venta_menly_mes": 0,
            "ticket_promedio_mes": 0,
        },
        "pedidos": {
            "pedidos_creados_hoy": 0,
            "pedidos_creados_mes": 0,
            "pedidos_finalizados_mes": 0,
            "pedidos_cancelados_mes": 0,
            "pedidos_activos": 0,
            "tasa_cancelacion_mes": 0,
        },
        "canales": {
            "whatsapp": {
                "venta_real_hoy": 0,
                "venta_diaria_whatsapp": 0,
                "venta_real_semana": 0,
                "venta_real_mes": 0,
                "pedidos_creados_hoy": 0,
                "pedidos_creados_mes": 0,
                "pedidos_finalizados_hoy": 0,
                "pedidos_finalizados_mes": 0,
                "pedidos_cancelados_mes": 0,
                "pedidos_activos": 0,
            },
            "especiales": {
                "venta_real_hoy": 0,
                "venta_real_semana": 0,
                "venta_real_mes": 0,
                "pedidos_creados_hoy": 0,
                "pedidos_creados_mes": 0,
                "pedidos_finalizados_hoy": 0,
                "pedidos_finalizados_mes": 0,
                "pedidos_cancelados_mes": 0,
                "pedidos_activos": 0,
            },
            "menly": {
                "venta_real_hoy": 0,
                "venta_diaria_menly": 0,
                "venta_real_semana": 0,
                "venta_real_mes": 0,
                "cantidad_pedidos_menly_hoy": 0,
                "pedidos_creados_hoy": 0,
                "pedidos_creados_mes": 0,
                "pedidos_finalizados_hoy": 0,
                "pedidos_finalizados_mes": 0,
                "pedidos_cancelados_mes": 0,
                "pedidos_activos": 0,
            },
        },
        "venta_diaria_menly": 0,
        "venta_total_diaria_operativa": 0,
        "cantidad_pedidos_menly_hoy": 0,
        "reservas": {
            "reservas_hoy": 0,
            "reservas_creadas_mes": 0,
            "reservas_programadas_mes": 0,
            "reservas_pendientes_futuras": 0,
            "reservas_canceladas_mes": 0,
        },
        "productos": {
            "mas_vendido_hoy": None,
            "mas_vendido_mes": None,
            "top_por_cantidad": [],
            "top_por_ingresos": [],
            "mas_clickeados": [],
            "clicks_total": 0,
        },
    }

    if error:
        payload["error"] = error

    return Response(payload, status=status_code)


def bloquear_si_cuenta_inactiva(perfil):
    if not perfil.restaurante.activo:
        return respuesta_cuenta_inactiva()

    return None


def respuesta_publica_restaurante_inactivo():
    return {
        "error": "El restaurante se encuentra inactivo.",
        "detalle": "El propietario no ha regularizado la suscripción. Contacta al soporte de Menly para reactivar la cuenta.",
        "estado": "inactivo",
    }


def contiene_solo_campos(request, campos_permitidos):
    return set(request.data.keys()).issubset(set(campos_permitidos))


def paginated_response(request, queryset, serialize_page, pagination_class=DefaultListPagination):
    paginator = pagination_class()
    requested_page_size = request.query_params.get("page_size")
    if requested_page_size:
        try:
            paginator.page_size = min(max(int(requested_page_size), 1), 50)
        except (TypeError, ValueError):
            paginator.page_size = paginator.page_size
    page = paginator.paginate_queryset(queryset, request)

    if page is not None:
        return paginator.get_paginated_response(serialize_page(page))

    return Response(serialize_page(queryset))


def filtrar_scope_pedidos(request, queryset, restaurante):
    scope = (request.query_params.get("scope") or "turno_actual").strip().lower()
    if scope == "historico":
        return queryset
    if scope == "turno_actual":
        return filtrar_queryset_turno_actual(queryset, restaurante)
    raise APIValidationError(
        {"scope": "Use 'turno_actual' o 'historico'."}
    )


def fecha_iso(valor):
    return valor.isoformat() if valor else None


def sumar_meses(fecha, meses):
    mes = fecha.month - 1 + meses
    anio = fecha.year + mes // 12
    mes = mes % 12 + 1
    dia = min(fecha.day, monthrange(anio, mes)[1])

    return fecha.replace(year=anio, month=mes, day=dia)


def calcular_estado_suscripcion(restaurante):
    fecha_base = restaurante.fecha_creacion.date()
    fecha_vencimiento = sumar_meses(fecha_base, 1)
    hoy = now().date()
    dias_restantes = (fecha_vencimiento - hoy).days

    return {
        "fecha_vencimiento": fecha_vencimiento.isoformat(),
        "dias_restantes": dias_restantes,
        "por_vencer": 0 <= dias_restantes <= 3,
        "vencida": dias_restantes < 0,
    }


def construir_datos_respaldo(restaurante):
    productos = Producto.objects.filter(
        restaurante=restaurante
    ).select_related("categoria").order_by("categoria__orden", "orden", "id")

    reservas = restaurante.reservas.select_related(
        "creada_por__user",
        "gestionada_por__user"
    ).order_by("-fecha_creacion")

    usuarios = restaurante.usuarios.select_related("user").all()

    return {
        "restaurante": RestauranteConfigSerializer(restaurante).data,
        "categorias": CategoriaSerializer(
            Categoria.objects.filter(restaurante=restaurante).order_by("orden", "id"),
            many=True
        ).data,
        "productos": [
            {
                "id": p.id,
                "categoria": p.categoria.nombre,
                "nombre": p.nombre,
                "descripcion": p.descripcion,
                "condiciones": p.condiciones,
                "precio": str(p.precio),
                "en_oferta": p.en_oferta,
                "porcentaje_descuento": p.porcentaje_descuento,
                "precio_oferta": str(p.precio_oferta) if p.precio_oferta is not None else None,
                "precio_efectivo": str(p.precio_efectivo),
                "imagen": p.imagen.url if p.imagen else None,
                "disponible": p.disponible,
                "destacado": p.destacado,
                "orden": p.orden,
                "fecha_creacion": fecha_iso(p.fecha_creacion),
            }
            for p in productos
        ],
        "mesas": MesaSerializer(restaurante.mesas.all(), many=True).data,
        "horarios": HorarioSerializer(restaurante.horarios.all(), many=True).data,
        "metodos_pago": MetodoPagoSerializer(restaurante.metodos_pago.all(), many=True).data,
        "reservas": ReservaDashboardSerializer(reservas, many=True).data,
        "usuarios": [
            {
                "id": u.id,
                "username": u.user.username,
                "email": u.user.email,
                "rol": u.rol,
                "activo": u.activo,
                "fecha_creacion": fecha_iso(u.fecha_creacion),
            }
            for u in usuarios
        ],
    }


def normalizar_email(email):
    return (email or "").strip().lower()


ESTADOS_RESERVA_ACTIVA = ["pendiente", "confirmada"]
RESTAURANTE_FEATURE_FLAGS = [
    "reservas_activas",
    "solicitudes_especiales_activas",
    "carrito_whatsapp_activo",
    "pedidos_pos",
    "delivery_activo",
    "metricas_activas",
]


def serializar_flags_restaurante(restaurante):
    return {
        campo: getattr(restaurante, campo)
        for campo in RESTAURANTE_FEATURE_FLAGS
    }


def serializar_estado_apertura(restaurante):
    estado = calcular_estado_restaurante(restaurante)
    return {
        "abierto_ahora": estado["abierto_ahora"],
        "motivo_estado": estado["motivo"],
        "dentro_de_horario": estado["dentro_de_horario"],
        "puede_abrirse_excepcionalmente": estado["puede_abrirse_excepcionalmente"],
        "apertura_excepcional_activa": estado["apertura_excepcional_activa"],
        "apertura_excepcional_hasta": estado["apertura_excepcional_hasta"],
    }


def existe_reserva_duplicada(restaurante, fecha, hora, email, telefono, reserva_id=None):
    reservas_activas = Reserva.objects.filter(
        restaurante=restaurante,
        fecha=fecha,
        hora=hora,
        estado__in=ESTADOS_RESERVA_ACTIVA,
    )

    if reserva_id:
        reservas_activas = reservas_activas.exclude(id=reserva_id)

    condiciones = Q()
    email = normalizar_email(email)
    telefono = (telefono or "").strip()

    if email:
        condiciones |= Q(email__iexact=email)

    if telefono:
        condiciones |= Q(telefono=telefono)

    if not condiciones:
        return False

    return reservas_activas.filter(condiciones).exists()


def existe_reserva_publica_para_cliente_en_fecha(restaurante, fecha, email, telefono):
    reservas_activas = Reserva.objects.filter(
        restaurante=restaurante,
        fecha=fecha,
        estado__in=ESTADOS_RESERVA_ACTIVA,
    )

    condiciones = Q()
    email = normalizar_email(email)
    telefono = (telefono or "").strip()

    if email:
        condiciones |= Q(email__iexact=email)

    if telefono:
        condiciones |= Q(telefono=telefono)

    if not condiciones:
        return False

    return reservas_activas.filter(condiciones).exists()


def valores_mesa_asignada(mesa):
    valores = {
        str(mesa.id),
        str(mesa.numero),
        str(mesa).strip(),
    }

    if mesa.nombre:
        valores.add(mesa.nombre.strip())

    return [valor for valor in valores if valor]


def existe_mesa_ocupada(restaurante, mesa, fecha, hora, reserva_id=None):
    reservas = Reserva.objects.filter(
        restaurante=restaurante,
        fecha=fecha,
        hora=hora,
        estado__in=ESTADOS_RESERVA_ACTIVA,
        mesa_asignada__in=valores_mesa_asignada(mesa),
    )

    if reserva_id:
        reservas = reservas.exclude(id=reserva_id)

    return reservas.exists()


def buscar_mesa_asignada(restaurante, valor):
    valor = str(valor).strip()
    mesa_filtro = Q(nombre__iexact=valor)

    if valor.isdigit():
        numero = int(valor)
        mesa_filtro |= Q(id=numero) | Q(numero=numero)

    return Mesa.objects.filter(
        mesa_filtro,
        restaurante=restaurante,
        activa=True
    ).first()


def valor_booleano(valor):
    if isinstance(valor, bool):
        return valor

    if isinstance(valor, str):
        return valor.lower() in ["true", "1", "si", "sí", "on"]

    return bool(valor)


@transaction.atomic
def reordenar_producto(producto, categoria, nuevo_orden):
    restaurante = producto.restaurante
    categoria_anterior_id = producto.categoria_id

    productos_destino = list(
        Producto.objects.select_for_update()
        .filter(restaurante=restaurante, categoria=categoria)
        .exclude(id=producto.id)
        .order_by("orden", "id")
    )

    if nuevo_orden < 1:
        nuevo_orden = 1

    if nuevo_orden > len(productos_destino) + 1:
        nuevo_orden = len(productos_destino) + 1

    if producto.id:
        producto.orden = -100000 - producto.id
        producto.categoria = categoria
        producto.save(update_fields=["orden", "categoria"])
    else:
        orden_temporal = -100000 - Producto.objects.filter(restaurante=restaurante).count() - 1

        while Producto.objects.filter(
            restaurante=restaurante,
            categoria=categoria,
            orden=orden_temporal
        ).exists():
            orden_temporal -= 1

        producto.orden = orden_temporal
        producto.categoria = categoria
        producto.save()

    productos_destino.insert(nuevo_orden - 1, producto)

    for item in productos_destino:
        item.orden = -100000 - item.id
        item.save(update_fields=["orden"])

    for indice, item in enumerate(productos_destino, start=1):
        if item.orden != indice:
            item.orden = indice
            item.save(update_fields=["orden"])

    if categoria_anterior_id and categoria_anterior_id != categoria.id:
        productos_origen = Producto.objects.select_for_update().filter(
            restaurante=restaurante,
            categoria_id=categoria_anterior_id,
        ).order_by("orden", "id")

        for indice, item in enumerate(productos_origen, start=1):
            if item.orden != indice:
                item.orden = indice
                item.save(update_fields=["orden"])

    return producto

#METODOS DE PAGO
def generar_codigo_metodo_pago(restaurante, nombre):
    base = slugify(nombre)[:40] or "metodo-pago"
    codigo = base
    sufijo = 2
    while MetodoPago.objects.filter(restaurante=restaurante, codigo=codigo).exists():
        codigo = f"{base[:45]}-{sufijo}"
        sufijo += 1
    return codigo


class MetodosPagoView(APIView):
    permission_classes = [IsAuthenticated, CanManageMetodosPago]

    def get(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        metodos = MetodoPago.objects.filter(restaurante=restaurante)
        serializer = MetodoPagoSerializer(metodos, many=True)

        return Response(serializer.data)

    def post(self, request):
        perfil = get_perfil_activo(request)

        if perfil.rol == "admin" and not contiene_solo_campos(request, ["activo"]):
            return Response(
                {"error": "Admin solo puede activar o desactivar metodos de pago"},
                status=status.HTTP_403_FORBIDDEN
            )

        if perfil.rol not in ["dueno", "admin"]:
            return Response(
                {"error": "No tienes permiso para crear métodos de pago"},
                status=status.HTTP_403_FORBIDDEN
            )

        restaurante = perfil.restaurante

        serializer = MetodoPagoSerializer(data=request.data)

        if serializer.is_valid():
            nombre = serializer.validated_data.get("nombre")
            activo = serializer.validated_data.get("activo", True)

            if MetodoPago.objects.filter(
                restaurante=restaurante,
                nombre__iexact=nombre
            ).exists():
                return Response(
                    {"error": "Ya existe un metodo de pago con ese nombre en este restaurante."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if not activo and not MetodoPago.objects.filter(
                restaurante=restaurante,
                activo=True,
            ).exists():
                return Response(
                    {"error": "Debes mantener al menos un metodo de pago activo para recibir pedidos."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            orden = serializer.validated_data.get("orden")
            if orden is None:
                orden = (
                    MetodoPago.objects.filter(restaurante=restaurante)
                    .aggregate(maximo=Max("orden"))["maximo"] or 0
                ) + 1

            try:
                serializer.save(
                    restaurante=restaurante,
                    codigo=generar_codigo_metodo_pago(restaurante, nombre),
                    orden=orden,
                )
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe un metodo de pago con ese nombre en este restaurante."
                )
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class MetodoPagoDetalleView(APIView):
    permission_classes = [IsAuthenticated, CanManageMetodosPago]

    def patch(self, request, pk):
        perfil = get_perfil_activo(request)

        if perfil.rol == "admin" and not contiene_solo_campos(request, ["activo"]):
            return Response(
                {"error": "Admin solo puede activar o desactivar metodos de pago"},
                status=status.HTTP_403_FORBIDDEN
            )

        if perfil.rol not in ["dueno", "admin"]:
            return Response(
                {"error": "No tienes permiso para editar metodos de pago"},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            metodo = MetodoPago.objects.get(
                id=pk,
                restaurante=perfil.restaurante
            )
        except MetodoPago.DoesNotExist:
            return Response(
                {"error": "Método de pago no encontrado"},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = MetodoPagoSerializer(
            metodo,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            nombre = serializer.validated_data.get("nombre")
            activo = serializer.validated_data.get("activo", metodo.activo)

            if metodo.activo and not activo and not MetodoPago.objects.filter(
                restaurante=perfil.restaurante,
                activo=True,
            ).exclude(id=metodo.id).exists():
                return Response(
                    {"error": "Debes mantener al menos un metodo de pago activo para recibir pedidos."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if nombre and MetodoPago.objects.filter(
                restaurante=perfil.restaurante,
                nombre__iexact=nombre
            ).exclude(id=metodo.id).exists():
                return Response(
                    {"error": "Ya existe un metodo de pago con ese nombre en este restaurante."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                serializer.save()
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe un metodo de pago con ese nombre en este restaurante."
                )
            return Response(serializer.data)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        perfil = get_perfil_activo(request)

        if perfil.rol != "dueno":
            return Response(
                {"error": "No tienes permiso para eliminar métodos de pago"},
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            metodo = MetodoPago.objects.get(
                id=pk,
                restaurante=perfil.restaurante
            )
        except MetodoPago.DoesNotExist:
            return Response(
                {"error": "Método de pago no encontrado"},
                status=status.HTTP_404_NOT_FOUND
            )

        if metodo.activo and not MetodoPago.objects.filter(
            restaurante=perfil.restaurante,
            activo=True,
        ).exclude(id=metodo.id).exists():
            return Response(
                {"error": "Debes mantener al menos un metodo de pago activo para recibir pedidos."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        metodo.delete()
        return Response(
            {"mensaje": "Método de pago eliminado correctamente"}
        )


class MetodosPagoPublicosView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug):
        restaurante = get_object_or_404(Restaurante, slug=slug, activo=True)
        metodos = MetodoPago.objects.filter(
            restaurante=restaurante,
            activo=True,
        ).order_by("orden", "id")
        return Response(MetodoPagoPublicoSerializer(metodos, many=True).data)


#PERFIL ACTIVO PARA LOGIN
def get_perfil_activo(request):
    return get_perfil_activo_tenant(request)

def es_dueno(perfil):
    return perfil.rol == "dueno"

# PERMISOS DE LOS USUARIOS
class UsuariosView(APIView):
    permission_classes = [IsAuthenticated, CanManageUsuarios]

    @staticmethod
    def serializer_error_response(serializer):
        errors = serializer.errors

        def first_message(value):
            if isinstance(value, dict):
                return first_message(next(iter(value.values())))
            if isinstance(value, (list, tuple)):
                return first_message(value[0])
            return str(value)

        return Response({"error": first_message(errors)}, status=400)

    def get(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        usuarios = UsuarioRestaurante.objects.filter(
            restaurante=restaurante
        ).select_related("user").order_by("id")

        def serialize_usuarios(items):
            return [
                {
                    "id": u.id,
                    "email": u.user.email,
                    "username": u.user.username,
                    "rol": u.rol,
                    "activo": u.activo,
                }
                for u in items
            ]

        return paginated_response(request, usuarios, serialize_usuarios)

    def post(self, request):
        perfil = get_perfil_activo(request)

        if perfil.rol != "dueno":
            return Response({"error": "No autorizado"}, status=403)

        serializer = UsuarioRestauranteCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        if not serializer.is_valid():
            return self.serializer_error_response(serializer)
        serializer.save()

        return Response({"message": "Usuario creado"}, status=201)

    def patch(self, request, user_id):
        perfil = get_perfil_activo(request)

        if perfil.rol != "dueno":
            return Response({"error": "No autorizado"}, status=403)

        usuario = get_object_or_404(
            UsuarioRestaurante,
            id=user_id,
            restaurante=perfil.restaurante
        )

        if "rol" in request.data:
            return Response(
                {"error": "Este endpoint no permite cambiar roles."},
                status=400
            )

        campos_edicion = ["username", "email", "password"]
        if any(campo in request.data for campo in campos_edicion):
            serializer = UsuarioRestauranteUpdateSerializer(
                usuario,
                data=request.data,
                partial=True,
                context={"request": request},
            )
            if not serializer.is_valid():
                return self.serializer_error_response(serializer)
            password_changed = "password" in serializer.validated_data
            serializer.save()

            response = Response({"message": "Usuario actualizado"})
            if password_changed and usuario.user_id == request.user.id:
                clear_admin_refresh_cookie(response)
            return response

        if usuario.id == perfil.id:
            return Response(
                {"error": "No puedes desactivar tu propio usuario."},
                status=400
            )

        if not usuario.activo:
            from .permissions import validate_user_limits

            try:
                validate_user_limits(
                    perfil.restaurante,
                    rol=usuario.rol,
                    exclude_usuario_id=usuario.id
                )
            except ValueError as e:
                return Response({"error": str(e)}, status=400)

        usuario.activo = not usuario.activo
        usuario.save()

        usuario.user.is_active = usuario.activo
        usuario.user.save(update_fields=["is_active"])

        return Response({
            "message": "Estado actualizado",
            "activo": usuario.activo
        })

    def delete(self, request, user_id):
        perfil = get_perfil_activo(request)

        if perfil.rol != "dueno":
            return Response({"error": "No autorizado"}, status=403)

        usuario = get_object_or_404(
            UsuarioRestaurante,
            id=user_id,
            restaurante=perfil.restaurante
        )

        if usuario.id == perfil.id:
            return Response(
                {"error": "No puedes eliminar tu propio usuario."},
                status=400
            )

        usuario.user.delete()

        return Response({"message": "Usuario eliminado"})
#SUBIR FOTO
from rest_framework.parsers import MultiPartParser, FormParser

class UploadLogoView(APIView):
    permission_classes = [IsAuthenticated, CanManageConfiguracion]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        file = request.FILES.get("logo")

        if not file:
            return Response({"error": "No file"}, status=400)

        restaurante.logo = file
        restaurante.save()

        return Response({"logo": restaurante.logo.url})

# CONFIGURACION DE RESTAURANTE
class ConfiguracionRestauranteView(APIView):
    permission_classes = [IsAuthenticated, CanManageConfiguracion]

    def get_restaurante(self, request):
        perfil = get_perfil_activo(request)
        return perfil.restaurante

    def get(self, request):
        restaurante = self.get_restaurante(request)

        data = {
            "restaurante": RestauranteConfigSerializer(restaurante).data,
            "horarios": HorarioSerializer(restaurante.horarios.all(), many=True).data,
            "metodos_pago": MetodoPagoSerializer(restaurante.metodos_pago.all(), many=True).data,
            "mesas": MesaSerializer(restaurante.mesas.all(), many=True).data,
        }

        return Response(data)

    def patch(self, request):
        restaurante = self.get_restaurante(request)

        serializer = RestauranteConfigSerializer(
            restaurante,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            serializer.save()
            if any(campo in request.data for campo in ["delivery_activo", "abierto"]):
                invalidate_menu_cache(restaurante)
            return Response(serializer.data)

        return Response(serializer.errors, status=400)


class RestauranteEstadoAperturaView(APIView):
    permission_classes = [IsAuthenticated, CanManageConfiguracion]

    def patch(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante
        abierto = request.data.get("abierto")
        forzar_fuera_de_horario = request.data.get("forzar_fuera_de_horario", False)

        if not isinstance(abierto, bool):
            return Response(
                {"abierto": "Debe enviar true o false."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not isinstance(forzar_fuera_de_horario, bool):
            return Response(
                {"forzar_fuera_de_horario": "Debe enviar true o false."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        estado_actual = calcular_estado_restaurante(restaurante)
        update_fields = ["abierto", "apertura_excepcional_hasta"]

        if abierto and not estado_actual["dentro_de_horario"]:
            if not forzar_fuera_de_horario:
                return Response(
                    {
                        "error": "La tienda está fuera de su horario de atención.",
                        "requiere_confirmacion": True,
                        "abierto": restaurante.abierto,
                        **serializar_estado_apertura(restaurante),
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            apertura_excepcional_hasta = localtime(now()) + timedelta(hours=2)
            registrar_apertura_excepcional(
                restaurante,
                hasta=apertura_excepcional_hasta,
            )
            restaurante.apertura_excepcional_hasta = apertura_excepcional_hasta
        else:
            restaurante.apertura_excepcional_hasta = None

        restaurante.abierto = abierto
        restaurante.save(update_fields=update_fields)
        invalidate_menu_cache(restaurante)

        return Response({
            "abierto": restaurante.abierto,
            **serializar_estado_apertura(restaurante),
        })

class CategoriasView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageCategorias]

    def get(self, request):
        restaurante = get_restaurante_actual(request)

        categorias = Categoria.objects.filter(
            restaurante=restaurante
        ).order_by("orden", "id")

        serializer = CategoriaSerializer(categorias, many=True)
        return Response(serializer.data)

    def post(self, request):
        perfil = get_perfil_activo(request)
        bloqueo = bloquear_si_cuenta_inactiva(perfil)
        if bloqueo:
            return bloqueo

        if not es_dueno(perfil):
            return Response({"error": "No autorizado"}, status=403)

        serializer = CategoriaSerializer(data=request.data)

        if serializer.is_valid():
            nombre = serializer.validated_data.get("nombre")

            if Categoria.objects.filter(
                restaurante=perfil.restaurante,
                nombre__iexact=nombre
            ).exists():
                return Response(
                    {"error": "Ya existe una categoria con ese nombre en este restaurante."},
                    status=400
                )

            try:
                serializer.save(restaurante=perfil.restaurante)
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe una categoria con ese nombre en este restaurante."
                )
            invalidate_menu_cache(perfil.restaurante)
            return Response(serializer.data, status=201)

        return Response(serializer.errors, status=400)

class CategoriaDetalleView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageCategorias]

    def get_categoria(self, perfil, categoria_id):
        return get_object_for_restaurante_or_404(
            Categoria,
            perfil.restaurante,
            id=categoria_id,
        )

    def patch(self, request, categoria_id):
        perfil = get_perfil_activo(request)
        bloqueo = bloquear_si_cuenta_inactiva(perfil)
        if bloqueo:
            return bloqueo

        if perfil.rol == "admin" and not contiene_solo_campos(request, ["activa"]):
            return Response(
                {"error": "Admin solo puede activar o desactivar categorias."},
                status=403
            )

        if perfil.rol not in ["dueno", "admin"]:
            return Response({"error": "No autorizado"}, status=403)

        categoria = self.get_categoria(perfil, categoria_id)
        serializer = CategoriaSerializer(categoria, data=request.data, partial=True)

        if serializer.is_valid():
            nombre = serializer.validated_data.get("nombre")

            if nombre and Categoria.objects.filter(
                restaurante=perfil.restaurante,
                nombre__iexact=nombre
            ).exclude(id=categoria.id).exists():
                return Response(
                    {"error": "Ya existe una categoria con ese nombre en este restaurante."},
                    status=400
                )

            try:
                serializer.save()
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe una categoria con ese nombre en este restaurante."
                )
            invalidate_menu_cache(perfil.restaurante)
            return Response(serializer.data)

        return Response(serializer.errors, status=400)

    def delete(self, request, categoria_id):
        perfil = get_perfil_activo(request)
        bloqueo = bloquear_si_cuenta_inactiva(perfil)
        if bloqueo:
            return bloqueo

        if not es_dueno(perfil):
            return Response({"error": "No autorizado"}, status=403)

        categoria = self.get_categoria(perfil, categoria_id)

        if categoria.productos.exists():
            return Response(
                {"error": "No puedes eliminar una categoria con productos asociados."},
                status=400
            )

        restaurante = categoria.restaurante
        categoria.delete()
        invalidate_menu_cache(restaurante)
        return Response({"message": "Categoria eliminada correctamente"})

class MesasView(APIView):
    permission_classes = [IsAuthenticated, CanManageMesas]

    def get(self, request):
        perfil = get_perfil_activo(request)

        mesas = Mesa.objects.filter(
            restaurante=perfil.restaurante
        ).order_by("numero", "id")

        serializer = MesaSerializer(mesas, many=True)
        return Response(serializer.data)

    def post(self, request):
        perfil = get_perfil_activo(request)

        serializer = MesaSerializer(data=request.data)

        if serializer.is_valid():
            numero = serializer.validated_data.get("numero")

            if Mesa.objects.filter(
                restaurante=perfil.restaurante,
                numero=numero
            ).exists():
                return Response(
                    {"error": "Ya existe una mesa con ese numero en este restaurante."},
                    status=400
                )

            try:
                serializer.save(restaurante=perfil.restaurante)
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe una mesa con ese numero en este restaurante."
                )
            return Response(serializer.data, status=201)

        return Response(serializer.errors, status=400)

class MesaDetalleView(APIView):
    permission_classes = [IsAuthenticated, CanManageMesas]

    def get_mesa(self, perfil, mesa_id):
        return get_object_or_404(
            Mesa,
            id=mesa_id,
            restaurante=perfil.restaurante
        )

    def patch(self, request, mesa_id):
        perfil = get_perfil_activo(request)
        mesa = self.get_mesa(perfil, mesa_id)

        if perfil.rol == "admin" and not contiene_solo_campos(request, ["activa"]):
            return Response(
                {"error": "Admin solo puede activar o desactivar mesas."},
                status=403
            )

        serializer = MesaSerializer(mesa, data=request.data, partial=True)

        if serializer.is_valid():
            numero = serializer.validated_data.get("numero")

            if numero is not None and Mesa.objects.filter(
                restaurante=perfil.restaurante,
                numero=numero
            ).exclude(id=mesa.id).exists():
                return Response(
                    {"error": "Ya existe una mesa con ese numero en este restaurante."},
                    status=400
                )

            try:
                serializer.save()
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe una mesa con ese numero en este restaurante."
                )
            return Response(serializer.data)

        return Response(serializer.errors, status=400)

    def delete(self, request, mesa_id):
        perfil = get_perfil_activo(request)
        mesa = self.get_mesa(perfil, mesa_id)

        # No existe FK entre Reserva y Mesa; Reserva usa mesa_asignada como texto.
        # Por seguridad se aplica eliminacion logica por defecto.
        mesa.delete()
        return Response({"message": "Mesa eliminada correctamente."})

class HorariosView(APIView):
    permission_classes = [IsAuthenticated, CanManageHorarios]

    def get(self, request):
        perfil = get_perfil_activo(request)

        horarios = HorarioAtencion.objects.filter(
            restaurante=perfil.restaurante
        ).order_by("dia", "id")

        serializer = HorarioSerializer(horarios, many=True)
        return Response(serializer.data)

    def post(self, request):
        perfil = get_perfil_activo(request)

        serializer = HorarioSerializer(data=request.data)

        if serializer.is_valid():
            dia = serializer.validated_data.get("dia")

            if HorarioAtencion.objects.filter(
                restaurante=perfil.restaurante,
                dia=dia
            ).exists():
                return Response(
                    {"error": "Ya existe un horario para ese dia en este restaurante."},
                    status=400
                )

            try:
                serializer.save(restaurante=perfil.restaurante)
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe un horario para ese dia en este restaurante."
                )
            return Response(serializer.data, status=201)

        return Response(serializer.errors, status=400)

class HorarioDetalleView(APIView):
    permission_classes = [IsAuthenticated, CanManageHorarios]

    def get_horario(self, perfil, horario_id):
        return get_object_or_404(
            HorarioAtencion,
            id=horario_id,
            restaurante=perfil.restaurante
        )

    def patch(self, request, horario_id):
        perfil = get_perfil_activo(request)
        horario = self.get_horario(perfil, horario_id)

        if perfil.rol == "admin" and not contiene_solo_campos(request, ["cerrado"]):
            return Response(
                {"error": "Admin solo puede abrir o cerrar horarios."},
                status=403
            )

        serializer = HorarioSerializer(horario, data=request.data, partial=True)

        if serializer.is_valid():
            dia = serializer.validated_data.get("dia")

            if dia is not None and HorarioAtencion.objects.filter(
                restaurante=perfil.restaurante,
                dia=dia
            ).exclude(id=horario.id).exists():
                return Response(
                    {"error": "Ya existe un horario para ese dia en este restaurante."},
                    status=400
                )

            try:
                serializer.save()
            except IntegrityError:
                return respuesta_duplicado(
                    "Ya existe un horario para ese dia en este restaurante."
                )
            return Response(serializer.data)

        return Response(serializer.errors, status=400)

    def delete(self, request, horario_id):
        perfil = get_perfil_activo(request)
        horario = self.get_horario(perfil, horario_id)

        horario.activo = False
        horario.save(update_fields=["activo"])

        return Response({"message": "Horario desactivado correctamente."})

# RESERVAS
class CrearReservaPublicaView(APIView):

    permission_classes = [AllowAny]
    throttle_classes = [PublicReservaRateThrottle]

    def post(self, request, slug):
        restaurante = get_object_or_404(Restaurante, slug=slug)

        politica_privacidad = documento_publicado(restaurante, DocumentoLegal.TIPO_PRIVACIDAD)
        if politica_privacidad and request.data.get("acepta_privacidad") is not True:
            return Response({"acepta_privacidad": ["Debes confirmar que leíste la política de privacidad."]}, status=status.HTTP_400_BAD_REQUEST)

        if not restaurante.activo:
            logger.info("Reserva publica rechazada por restaurante inactivo", extra={"slug": slug})
            return Response(
                respuesta_publica_restaurante_inactivo(),
                status=status.HTTP_403_FORBIDDEN
            )

        if not restaurante.reservas_activas:
            logger.info("Reserva publica rechazada por modulo inactivo", extra={"slug": slug})
            return Response(
                {"error": "Las reservas no están disponibles para este restaurante."},
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = ReservaPublicaSerializer(data=request.data)

        if serializer.is_valid():
            fecha = serializer.validated_data.get("fecha")
            hoy = now().date()
            hora = serializer.validated_data.get("hora")

            if not validar_horario_reserva(
                restaurante,
                fecha,
                hora
            ):
                return Response(
        {"error": "La hora seleccionada está fuera del horario de atención."},
        status=status.HTTP_400_BAD_REQUEST
    )

            if fecha <= hoy:
                return Response(
                    {"error": "Solo se pueden crear reservas desde mañana en adelante."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Futuro: validar captcha aqui antes de crear la reserva publica.
            if existe_reserva_publica_para_cliente_en_fecha(
                restaurante,
                fecha,
                serializer.validated_data.get("email"),
                serializer.validated_data.get("telefono"),
            ):
                return Response(
                    {"error": "Ya existe una reserva registrada para este cliente en esa fecha."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            reserva = serializer.save(
                restaurante=restaurante,
                estado="pendiente"
            )
            if politica_privacidad:
                exigir_aviso_privacidad(
                    request=request,
                    restaurante=restaurante,
                    finalidad=RegistroConsentimiento.FINALIDAD_RESERVA,
                    origen="reserva_publica",
                    referencia_id=reserva.id,
                    titular=serializer.validated_data.get("email") or serializer.validated_data.get("telefono"),
                )

            logger.info("Reserva publica creada", extra={"slug": slug, "reserva_id": reserva.id})
            try:
                crear_notificacion_reserva(reserva)
            except Exception:
                logger.error(
                    "Error creando notificacion persistente de reserva publica",
                    extra={"slug": slug, "reserva_id": reserva.id},
                    exc_info=True
                )

            try:
                notificar_nueva_reserva(reserva)
            except Exception:
                logger.error("Error en notificacion de reserva publica", extra={"slug": slug}, exc_info=True)
                raise

            return Response(
                {
                    "message": "Solicitud de reserva enviada correctamente.",
                    "reserva": ReservaDashboardSerializer(reserva).data
                },
                status=status.HTTP_201_CREATED
            )

        logger.info("Reserva publica invalida", extra={"slug": slug})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CrearSolicitudEspecialPublicaView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PublicSolicitudEspecialRateThrottle]

    def post(self, request, slug):
        restaurante = get_object_or_404(Restaurante, slug=slug)

        politica_privacidad = documento_publicado(restaurante, DocumentoLegal.TIPO_PRIVACIDAD)
        if politica_privacidad and request.data.get("acepta_privacidad") is not True:
            return Response({"acepta_privacidad": ["Debes confirmar que leíste la política de privacidad."]}, status=status.HTTP_400_BAD_REQUEST)

        if not restaurante.activo:
            logger.info("Solicitud especial rechazada por restaurante inactivo", extra={"slug": slug})
            return Response(
                respuesta_publica_restaurante_inactivo(),
                status=status.HTTP_403_FORBIDDEN
            )

        if not restaurante.solicitudes_especiales_activas:
            logger.info("Solicitud especial rechazada por modulo inactivo", extra={"slug": slug})
            return Response(
                {"error": "Las solicitudes especiales no están disponibles para este restaurante."},
                status=status.HTTP_403_FORBIDDEN
            )

        restaurante_id = request.data.get("restaurante_id")
        if restaurante_id not in (None, "") and str(restaurante_id) != str(restaurante.id):
            logger.warning(
                "Solicitud especial rechazada por restaurante_id inconsistente",
                extra={"slug": slug, "restaurante_id": restaurante_id}
            )
            return Response(
                {"error": "El restaurante de la solicitud no coincide con la landing actual."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = SolicitudEspecialPublicaSerializer(data=request.data)

        if serializer.is_valid():
            solicitud = serializer.save(restaurante=restaurante, estado="pendiente")
            if politica_privacidad:
                exigir_aviso_privacidad(
                    request=request,
                    restaurante=restaurante,
                    finalidad=RegistroConsentimiento.FINALIDAD_SOLICITUD,
                    origen="solicitud_especial_publica",
                    referencia_id=solicitud.id,
                    titular=serializer.validated_data.get("email_contacto"),
                )
            logger.info(
                "Solicitud especial publica creada",
                extra={"slug": slug, "solicitud_id": solicitud.id}
            )
            try:
                crear_notificacion_solicitud_especial(solicitud)
            except Exception:
                logger.error(
                    "Error creando notificacion persistente de solicitud especial publica",
                    extra={"slug": slug, "solicitud_id": solicitud.id},
                    exc_info=True
                )

            try:
                notificar_nueva_solicitud_especial(solicitud)
            except Exception:
                logger.error(
                    "Error en notificacion de solicitud especial publica",
                    extra={"slug": slug},
                    exc_info=True
                )
                raise

            return Response(
                {
                    "message": "Solicitud enviada. El restaurante se pondrá en contacto contigo.",
                    "solicitud": SolicitudEspecialPublicaSerializer(solicitud).data,
                },
                status=status.HTTP_201_CREATED
            )

        logger.info("Solicitud especial publica invalida", extra={"slug": slug})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CrearPedidoWhatsAppPublicoView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PublicPedidoRateThrottle]

    @transaction.atomic
    def post(self, request, slug):
        restaurante = get_object_or_404(
            Restaurante.objects.select_for_update(),
            slug=slug,
        )

        politica_privacidad = documento_publicado(restaurante, DocumentoLegal.TIPO_PRIVACIDAD)
        if politica_privacidad and request.data.get("acepta_privacidad") is not True:
            return Response({"acepta_privacidad": ["Debes confirmar que leíste la política de privacidad."]}, status=status.HTTP_400_BAD_REQUEST)

        clave_idempotencia = (request.headers.get("Idempotency-Key") or "").strip()
        if len(clave_idempotencia) > 255:
            return Response(
                {"error": "La clave de idempotencia no puede superar 255 caracteres."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        request_hash = (
            calcular_hash_pedido_publico(restaurante, request.data)
            if clave_idempotencia
            else ""
        )
        if clave_idempotencia:
            idempotencia_existente = (
                PedidoIdempotencia.objects
                .select_for_update()
                .filter(restaurante=restaurante, clave=clave_idempotencia)
                .first()
            )
            if idempotencia_existente:
                if idempotencia_existente.request_hash != request_hash:
                    return Response(
                        {
                            "error": "idempotency_key_reused",
                            "message": "La clave de idempotencia ya fue utilizada con un pedido diferente.",
                        },
                        status=status.HTTP_409_CONFLICT,
                    )
                if (
                    idempotencia_existente.estado == PedidoIdempotencia.ESTADO_COMPLETADO
                    and idempotencia_existente.respuesta is not None
                ):
                    respuesta = dict(idempotencia_existente.respuesta)
                    respuesta["idempotent_replay"] = True
                    return Response(respuesta, status=status.HTTP_200_OK)
                return Response(
                    {
                        "error": "idempotency_request_in_progress",
                        "message": "Ya existe una solicitud en proceso con esta clave de idempotencia.",
                    },
                    status=status.HTTP_409_CONFLICT,
                )

        if not restaurante.activo:
            return Response(
                respuesta_publica_restaurante_inactivo(),
                status=status.HTTP_403_FORBIDDEN
            )

        estado_restaurante = calcular_estado_restaurante(restaurante)
        if not estado_restaurante["abierto_ahora"]:
            return Response(
                {
                    "error": "restaurante_cerrado",
                    "message": "Este restaurante no está aceptando pedidos en este momento.",
                    "abierto": False,
                },
                status=status.HTTP_409_CONFLICT,
            )

        serializer = PedidoWhatsAppCreateSerializer(
            data=request.data,
            context={"restaurante": restaurante, "request": request}
        )

        if serializer.is_valid():
            idempotencia = None
            if clave_idempotencia:
                idempotencia = PedidoIdempotencia.objects.create(
                    restaurante=restaurante,
                    clave=clave_idempotencia,
                    request_hash=request_hash,
                )
            pedido = serializer.save()
            if politica_privacidad:
                exigir_aviso_privacidad(
                    request=request,
                    restaurante=restaurante,
                    finalidad=RegistroConsentimiento.FINALIDAD_PEDIDO,
                    origen="pedido_whatsapp",
                    referencia_id=pedido.id,
                    titular=serializer.validated_data.get("telefono_cliente"),
                )
            logger.info(
                "Pedido WhatsApp publico creado",
                extra={"slug": slug, "pedido_id": pedido.id}
            )
            respuesta = serializer.to_representation(pedido)
            if idempotencia:
                idempotencia.pedido_whatsapp = pedido
                idempotencia.estado = PedidoIdempotencia.ESTADO_COMPLETADO
                idempotencia.status_code = status.HTTP_201_CREATED
                idempotencia.respuesta = respuesta
                idempotencia.save(update_fields=[
                    "pedido_whatsapp",
                    "estado",
                    "status_code",
                    "respuesta",
                    "fecha_actualizacion",
                ])
            transaction.on_commit(
                lambda pedido_id=pedido.id: programar_push_nuevo_pedido(pedido_id)
            )
            return Response(respuesta, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SeguimientoPedidoWhatsAppPublicoView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, tracking_token):
        pedido_whatsapp = (
            PedidoWhatsApp.objects
            .select_related("restaurante")
            .filter(tracking_token=tracking_token)
            .first()
        )
        if pedido_whatsapp:
            return Response(PedidoWhatsAppSeguimientoPublicoSerializer(pedido_whatsapp).data)

        pedido_manual = get_object_or_404(
            PedidoManual.objects.select_related("restaurante").prefetch_related("items"),
            tracking_token=tracking_token
        )
        return Response(PedidoManualSeguimientoPublicoSerializer(pedido_manual).data)


class DocumentoLegalPublicoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug, tipo):
        if tipo not in {DocumentoLegal.TIPO_PRIVACIDAD, DocumentoLegal.TIPO_TERMINOS}:
            return Response({"error": "Tipo de documento no válido."}, status=status.HTTP_404_NOT_FOUND)
        restaurante = get_object_or_404(Restaurante, slug=slug, activo=True)
        documento = documento_publicado(restaurante, tipo)
        if not documento:
            return Response({"error": "Documento no publicado."}, status=status.HTTP_404_NOT_FOUND)
        data = DocumentoLegalSerializer(documento).data
        data["responsable"] = {
            "nombre": restaurante.nombre_empresa,
            "rut": restaurante.rut,
            "email": restaurante.email_contacto,
            "direccion": restaurante.direccion,
            "ciudad": restaurante.ciudad,
        }
        return Response(data)


class RecomendacionesProductosPublicasView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicRecommendationsRateThrottle]

    def get(self, request, slug):
        restaurante = get_object_or_404(
            Restaurante.objects.select_related("plan"), slug=slug, activo=True
        )
        if not establecimiento_tiene_acceso_ml(restaurante):
            return Response(
                {"error": "Funcionalidad disponible exclusivamente para el plan Full Pro."},
                status=status.HTTP_403_FORBIDDEN,
            )
        raw_ids = (request.query_params.get("products") or "").strip()
        try:
            seleccionados = list(dict.fromkeys(
                int(value) for value in raw_ids.split(",") if value.strip()
            ))
        except ValueError:
            return Response({"error": "Identificadores de producto no válidos."}, status=status.HTTP_400_BAD_REQUEST)
        if len(seleccionados) > 20:
            return Response({"error": "Demasiados productos en la consulta."}, status=status.HTTP_400_BAD_REQUEST)
        if seleccionados:
            propios = Producto.objects.filter(restaurante=restaurante, id__in=seleccionados).count()
            if propios != len(seleccionados):
                return Response({"error": "Productos no válidos para este comercio."}, status=status.HTTP_400_BAD_REQUEST)
        resultado = recomendar_ids(restaurante, seleccionados, limit=4)
        productos = Producto.objects.filter(
            restaurante=restaurante,
            id__in=resultado["ids"],
            disponible=True,
            categoria__activa=True,
        ).select_related("categoria")
        por_id = {producto.id: producto for producto in productos}
        payload = []
        for producto_id in resultado["ids"]:
            producto = por_id.get(producto_id)
            if not producto:
                continue
            try:
                imagen_url = producto.imagen.url if producto.imagen else None
            except Exception:
                imagen_url = None
            payload.append({
                "id": producto.id,
                "nombre": producto.nombre,
                "categoria": producto.categoria.nombre,
                "precio_efectivo": str(producto.precio_efectivo),
                "imagen_url": imagen_url,
            })
        return Response({
            "source": resultado["source"],
            "is_ml": resultado["is_ml"],
            "label": "Recomendación KNN" if resultado["is_ml"] else "Productos populares",
            "reason": resultado["reason"],
            "trained_at": resultado["trained_at"],
            "products": payload,
        })


class SolicitudDerechosDatosPublicaView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicDerechosDatosRateThrottle]

    def post(self, request, slug):
        restaurante = get_object_or_404(Restaurante, slug=slug, activo=True)
        if not documento_publicado(restaurante, DocumentoLegal.TIPO_PRIVACIDAD):
            return Response({"error": "Documento de privacidad no publicado."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        serializer = SolicitudDerechosDatosPublicaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = dict(serializer.validated_data)
        datos.pop("acepta_privacidad", None)
        solicitud = crear_solicitud_derechos(request=request, restaurante=restaurante, datos=datos)
        return Response(
            {"id": solicitud.id, "message": "Revisa tu correo para verificar la solicitud."},
            status=status.HTTP_201_CREATED,
        )


class VerificarSolicitudDerechosDatosView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicDerechosDatosRateThrottle]

    def post(self, request, solicitud_id, token):
        solicitud = get_object_or_404(SolicitudDerechosDatos, pk=solicitud_id)
        if not verificar_solicitud(solicitud, token):
            return Response({"error": "Enlace inválido o expirado."}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"message": "Solicitud verificada y recibida correctamente."})


class DocumentosLegalesGestionView(APIView):
    permission_classes = [IsAuthenticated, CanManageConfiguracion]

    def get(self, request):
        restaurante = get_restaurante_actual(request)
        return Response(DocumentoLegalSerializer(restaurante.documentos_legales.all(), many=True).data)

    def post(self, request):
        restaurante = get_restaurante_actual(request)
        serializer = DocumentoLegalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        documento = serializer.save(restaurante=restaurante, creado_por=request.user)
        EventoAuditoria.objects.create(
            restaurante=restaurante,
            actor=request.user,
            evento="documento_legal_creado",
            objeto_tipo="DocumentoLegal",
            objeto_id=str(documento.id),
            metadatos={"tipo": documento.tipo, "version": documento.version, "publicado": documento.publicado},
            ip_hash=ip_hash(request),
        )
        return Response(DocumentoLegalSerializer(documento).data, status=status.HTTP_201_CREATED)


class DocumentoLegalGestionDetalleView(APIView):
    permission_classes = [IsAuthenticated, CanManageConfiguracion]

    def patch(self, request, documento_id):
        restaurante = get_restaurante_actual(request)
        documento = get_object_or_404(DocumentoLegal, pk=documento_id, restaurante=restaurante)
        if documento.publicado:
            return Response(
                {"error": "Una versión publicada es inmutable. Crea una nueva versión."},
                status=status.HTTP_409_CONFLICT,
            )
        serializer = DocumentoLegalSerializer(documento, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        documento = serializer.save()
        EventoAuditoria.objects.create(
            restaurante=restaurante, actor=request.user, evento="documento_legal_actualizado",
            objeto_tipo="DocumentoLegal", objeto_id=str(documento.id),
            metadatos={"tipo": documento.tipo, "version": documento.version, "publicado": documento.publicado},
            ip_hash=ip_hash(request),
        )
        return Response(DocumentoLegalSerializer(documento).data)


class SolicitudesDerechosDatosGestionView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request):
        restaurante = get_restaurante_actual(request)
        solicitudes = SolicitudDerechosDatos.objects.filter(restaurante=restaurante).exclude(estado="pendiente_verificacion")
        return Response(SolicitudDerechosDatosGestionSerializer(solicitudes, many=True).data)


class SolicitudDerechosDatosGestionDetalleView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def patch(self, request, solicitud_id):
        restaurante = get_restaurante_actual(request)
        solicitud = get_object_or_404(SolicitudDerechosDatos, pk=solicitud_id, restaurante=restaurante)
        serializer = SolicitudDerechosDatosGestionSerializer(solicitud, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        solicitud = serializer.save(gestionada_por=request.user)
        EventoAuditoria.objects.create(
            restaurante=restaurante, actor=request.user, evento="solicitud_derechos_actualizada",
            objeto_tipo="SolicitudDerechosDatos", objeto_id=str(solicitud.id),
            metadatos={"estado": solicitud.estado, "tipo": solicitud.tipo}, ip_hash=ip_hash(request),
        )
        if solicitud.estado in {"resuelta", "rechazada"}:
            send_mail(
                "Resolución de tu solicitud sobre datos personales",
                solicitud.respuesta or "Tu solicitud fue procesada. Contacta al comercio para más información.",
                settings.DEFAULT_FROM_EMAIL,
                [solicitud.email],
                fail_silently=False,
            )
        return Response(SolicitudDerechosDatosGestionSerializer(solicitud).data)


def get_perfil_solicitudes_especiales(request):
    perfil = get_object_or_404(
        UsuarioRestaurante,
        user=request.user,
        activo=True
    )

    if not perfil.restaurante.solicitudes_especiales_activas:
        raise PermissionDenied("El módulo de solicitudes especiales no está activo para este restaurante.")

    return perfil


class SolicitudesEspecialesDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        perfil = get_perfil_solicitudes_especiales(request)
        solicitudes = SolicitudEspecial.objects.filter(
            restaurante=perfil.restaurante
        ).order_by("-fecha_creacion")

        return paginated_response(
            request,
            solicitudes,
            lambda page: SolicitudEspecialDashboardSerializer(page, many=True).data,
            DefaultListPagination
        )

    def post(self, request):
        perfil = get_perfil_solicitudes_especiales(request)
        serializer = SolicitudEspecialDashboardSerializer(data=request.data)

        if serializer.is_valid():
            solicitud = serializer.save(
                restaurante=perfil.restaurante,
                estado=request.data.get("estado") or "pendiente"
            )
            return Response(
                {
                    "message": "Solicitud especial creada correctamente.",
                    "solicitud": SolicitudEspecialDashboardSerializer(solicitud).data,
                },
                status=status.HTTP_201_CREATED
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SolicitudEspecialDetalleDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get_solicitud(self, request, solicitud_id):
        perfil = get_perfil_solicitudes_especiales(request)
        return get_object_or_404(
            SolicitudEspecial,
            id=solicitud_id,
            restaurante=perfil.restaurante
        )

    def get(self, request, solicitud_id):
        solicitud = self.get_solicitud(request, solicitud_id)
        return Response(SolicitudEspecialDashboardSerializer(solicitud).data)

    def patch(self, request, solicitud_id):
        solicitud = self.get_solicitud(request, solicitud_id)
        serializer = SolicitudEspecialDashboardSerializer(
            solicitud,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            solicitud = serializer.save()
            return Response({
                "message": "Solicitud especial actualizada correctamente.",
                "solicitud": SolicitudEspecialDashboardSerializer(solicitud).data,
            })

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, solicitud_id):
        solicitud = self.get_solicitud(request, solicitud_id)
        solicitud.estado = "rechazada"
        solicitud.save(update_fields=["estado", "fecha_actualizacion"])
        return Response({
            "message": "Solicitud especial rechazada correctamente.",
            "solicitud": SolicitudEspecialDashboardSerializer(solicitud).data,
        })


class NotificacionesDashboardView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        restaurante = self.get_restaurante_actual()
        notificaciones = self.get_tenant_queryset(
            Notificacion.objects.all()
        ).order_by("-fecha_creacion")

        leida = request.query_params.get("leida")
        if leida is not None:
            notificaciones = notificaciones.filter(
                leida=str(leida).lower() in ["1", "true", "si", "sÃ­"]
            )

        data = NotificacionSerializer(notificaciones, many=True).data
        pendientes = Notificacion.objects.filter(
            restaurante=restaurante,
            leida=False
        ).count()

        return Response({
            "pendientes": pendientes,
            "results": data,
        })


class NotificacionesContadorView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        pendientes = self.get_tenant_queryset(
            Notificacion.objects.filter(leida=False)
        ).count()

        return Response({"pendientes": pendientes})


class NotificacionDetalleView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get_notificacion(self, request, notificacion_id):
        return get_object_for_restaurante_or_404(
            Notificacion,
            get_restaurante_actual(request),
            id=notificacion_id,
        )

    def get(self, request, notificacion_id):
        notificacion = self.get_notificacion(request, notificacion_id)
        return Response(NotificacionDetalleSerializer(notificacion).data)


class NotificacionMarcarLeidaView(NotificacionDetalleView):
    def patch(self, request, notificacion_id):
        notificacion = self.get_notificacion(request, notificacion_id)

        if not notificacion.leida:
            notificacion.leida = True
            notificacion.fecha_lectura = now()
            notificacion.save(update_fields=["leida", "fecha_lectura"])

        pendientes = Notificacion.objects.filter(
            restaurante=notificacion.restaurante,
            leida=False
        ).count()

        return Response({
            "message": "Notificacion marcada como leida.",
            "pendientes": pendientes,
            "notificacion": NotificacionDetalleSerializer(notificacion).data,
        })


def metricas_pedidos_whatsapp(restaurante):
    return construir_payload_pedidos_compat(restaurante)["whatsapp"]


def metricas_pedidos_especiales(restaurante):
    return construir_payload_pedidos_compat(restaurante)["especiales"]


def plan_slug_restaurante(restaurante):
    plan = getattr(restaurante, "plan", None)
    return plan.slug if plan else "basico"


def validar_plan_reportes(restaurante, nombre_reporte):
    if plan_slug_restaurante(restaurante) in ["pro", "full_pro"]:
        return None

    return Response(
        {"error": f"El {nombre_reporte} estÃ¡ disponible solo para planes Pro y Full Pro."},
        status=status.HTTP_403_FORBIDDEN
    )


def calcular_reporte_mensual(restaurante, **periodo):
    return construir_reporte_mensual(restaurante, **periodo)


def calcular_reporte_anual(restaurante, **periodo):
    return construir_reporte_anual(restaurante, **periodo)


def cambiar_estado_desde_panel(request, pedido, tipo, serializer_class):
    entrada = PedidoWhatsAppEstadoUpdateSerializer(data=request.data)
    if not entrada.is_valid():
        return Response(
            {
                "error": "estado_invalido",
                "message": "El estado solicitado no es válido.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        pedido, sin_cambios = cambiar_estado_pedido(
            pedido=pedido,
            tipo=tipo,
            nuevo_estado=entrada.validated_data["estado"],
            actor=request.user,
            origen="panel",
        )
    except EstadoPedidoInvalido:
        return Response(
            {
                "error": "estado_invalido",
                "message": "El estado solicitado no es válido.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    except TransicionEstadoInvalida as error:
        return Response(
            {
                "error": "transicion_estado_invalida",
                "message": str(error),
                "estado_actual": error.estado_actual,
                "estado_solicitado": error.estado_solicitado,
                "estados_permitidos": error.estados_permitidos,
            },
            status=status.HTTP_409_CONFLICT,
        )

    respuesta = {
        "message": "Estado del pedido actualizado correctamente.",
        "pedido": serializer_class(pedido, context={"request": request}).data,
    }
    if sin_cambios:
        respuesta["estado_sin_cambios"] = True
    return Response(respuesta)


class PedidosWhatsAppDashboardView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        restaurante = self.get_restaurante_actual()
        pedidos = PedidoWhatsApp.objects.filter(
            restaurante=restaurante,
        ).order_by("-fecha_creacion", "-id")
        pedidos = filtrar_scope_pedidos(request, pedidos, restaurante)

        return paginated_response(
            request,
            pedidos,
            lambda page: PedidoWhatsAppDashboardSerializer(page, many=True).data
        )


class PedidosUnificadosDashboardView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        restaurante = self.get_restaurante_actual()
        pedidos = []

        if restaurante.carrito_whatsapp_activo:
            whatsapp = filtrar_scope_pedidos(
                request,
                PedidoWhatsApp.objects.filter(restaurante=restaurante),
                restaurante,
            )
            pedidos.extend(("whatsapp", pedido) for pedido in whatsapp)

        if restaurante.pedidos_pos:
            manuales = filtrar_scope_pedidos(
                request,
                PedidoManual.objects.filter(restaurante=restaurante).prefetch_related("items"),
                restaurante,
            )
            pedidos.extend(("manual", pedido) for pedido in manuales)

        pedidos.sort(
            key=lambda item: (item[1].fecha_creacion, item[1].id),
            reverse=True,
        )

        def serializar(items):
            resultado = []
            for tipo, pedido in items:
                serializer_class = (
                    PedidoWhatsAppDashboardSerializer
                    if tipo == "whatsapp"
                    else PedidoManualSerializer
                )
                data = dict(serializer_class(pedido, context={"request": request}).data)
                data["tipo_origen"] = tipo
                resultado.append(data)
            return resultado

        return paginated_response(request, pedidos, serializar)


class PedidoWhatsAppDetalleDashboardView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get_pedido(self, request, pedido_id):
        return get_object_for_restaurante_or_404(
            PedidoWhatsApp,
            get_restaurante_actual(request),
            id=pedido_id,
        )

    def get(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        return Response(PedidoWhatsAppDashboardSerializer(pedido).data)

    def patch(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        serializer = PedidoWhatsAppDashboardSerializer(
            pedido,
            data=request.data,
            partial=True,
            context={"restaurante": pedido.restaurante, "request": request}
        )

        if serializer.is_valid():
            pedido = serializer.save()
            return Response({
                "message": "Pedido WhatsApp actualizado correctamente.",
                "pedido": PedidoWhatsAppDashboardSerializer(pedido).data,
            })

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PedidoWhatsAppEstadoDashboardView(PedidoWhatsAppDetalleDashboardView):
    def patch(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        return cambiar_estado_desde_panel(
            request,
            pedido,
            "whatsapp",
            PedidoWhatsAppDashboardSerializer,
        )


class PedidosEspecialesDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        perfil = get_perfil_activo(request)
        pedidos = PedidoEspecial.objects.filter(
            restaurante=perfil.restaurante
        ).select_related("solicitud_especial").order_by("-fecha_creacion", "-id")
        pedidos = filtrar_scope_pedidos(request, pedidos, perfil.restaurante)

        return paginated_response(
            request,
            pedidos,
            lambda page: PedidoEspecialSerializer(page, many=True).data
        )

    def post(self, request):
        perfil = get_perfil_activo(request)
        serializer = PedidoEspecialSerializer(
            data=request.data,
            context={"restaurante": perfil.restaurante}
        )

        if serializer.is_valid():
            pedido = serializer.save()
            return Response({
                "message": "Pedido especial creado correctamente.",
                "pedido": PedidoEspecialSerializer(pedido).data,
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PedidoEspecialDetalleDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get_pedido(self, request, pedido_id):
        perfil = get_perfil_activo(request)
        return get_object_or_404(PedidoEspecial, id=pedido_id, restaurante=perfil.restaurante)

    def get(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        return Response(PedidoEspecialSerializer(pedido).data)

    def patch(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        serializer = PedidoEspecialSerializer(
            pedido,
            data=request.data,
            partial=True,
            context={"restaurante": pedido.restaurante}
        )

        if serializer.is_valid():
            pedido = serializer.save()
            return Response({
                "message": "Pedido especial actualizado correctamente.",
                "pedido": PedidoEspecialSerializer(pedido).data,
            })

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PushConfigView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        get_restaurante_actual(request)
        return Response({
            "vapid_public_key": settings.WEBPUSH_VAPID_PUBLIC_KEY,
            "configured": bool(
                settings.WEBPUSH_VAPID_PUBLIC_KEY
                and settings.WEBPUSH_VAPID_PRIVATE_KEY
                and settings.WEBPUSH_VAPID_SUBJECT
            ),
        })


class PushSubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PushSubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        perfil = get_perfil_activo_tenant(request)
        restaurante = perfil.restaurante
        endpoint = serializer.validated_data["endpoint"]
        keys = serializer.validated_data["keys"]
        tipo_dispositivo = serializer.validated_data["tipo_dispositivo"]

        existente = PushSubscription.objects.filter(endpoint=endpoint).first()
        if existente and existente.restaurante_id != restaurante.id:
            return Response(
                {"error": "No se pudo registrar esta suscripcion."},
                status=status.HTTP_409_CONFLICT,
            )

        suscripcion, creada = PushSubscription.objects.update_or_create(
            endpoint=endpoint,
            restaurante=restaurante,
            defaults={
                "usuario": request.user,
                "p256dh": keys["p256dh"],
                "auth": keys["auth"],
                "tipo_dispositivo": tipo_dispositivo,
                "activo": True,
            },
        )
        return Response(
            {
                "subscribed": True,
                "tipo_dispositivo": suscripcion.tipo_dispositivo,
            },
            status=status.HTTP_201_CREATED if creada else status.HTTP_200_OK,
        )

    def delete(self, request):
        serializer = PushSubscriptionEndpointSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        restaurante = get_restaurante_actual(request)
        actualizadas = PushSubscription.objects.filter(
            restaurante=restaurante,
            endpoint=serializer.validated_data["endpoint"],
            activo=True,
        ).update(activo=False)
        return Response({"subscribed": False, "updated": bool(actualizadas)})


class PushSubscriptionStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PushSubscriptionEndpointSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        restaurante = get_restaurante_actual(request)
        suscripcion = PushSubscription.objects.filter(
            restaurante=restaurante,
            endpoint=serializer.validated_data["endpoint"],
            activo=True,
        ).only("tipo_dispositivo").first()
        return Response({
            "subscribed": bool(suscripcion),
            "tipo_dispositivo": suscripcion.tipo_dispositivo if suscripcion else None,
        })


class PedidoEspecialEstadoDashboardView(PedidoEspecialDetalleDashboardView):
    def patch(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        return cambiar_estado_desde_panel(
            request,
            pedido,
            "especial",
            PedidoEspecialSerializer,
        )


class PedidosManualesDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        perfil = get_perfil_activo(request)
        if not perfil.restaurante.pedidos_pos:
            return Response(
                {"error": "El modulo de pedidos POS no esta activo para este restaurante."},
                status=status.HTTP_403_FORBIDDEN,
            )
        pedidos = PedidoManual.objects.filter(
            restaurante=perfil.restaurante
        ).prefetch_related("items").order_by("-fecha_creacion", "-id")
        pedidos = filtrar_scope_pedidos(request, pedidos, perfil.restaurante)

        return paginated_response(
            request,
            pedidos,
            lambda page: PedidoManualSerializer(page, many=True, context={"request": request}).data
        )

    def post(self, request):
        perfil = get_perfil_activo(request)
        if not perfil.restaurante.pedidos_pos:
            return Response(
                {"error": "El modulo de pedidos POS no esta activo para este restaurante."},
                status=status.HTTP_403_FORBIDDEN,
            )
        bloqueo = bloquear_si_cuenta_inactiva(perfil)
        if bloqueo:
            return bloqueo

        serializer = PedidoManualSerializer(
            data=request.data,
            context={
                "restaurante": perfil.restaurante,
                "usuario": request.user,
                "request": request,
            }
        )

        if serializer.is_valid():
            pedido = serializer.save()
            return Response({
                "message": "Pedido creado correctamente.",
                "pedido": PedidoManualSerializer(pedido, context={"request": request}).data,
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PedidoManualDetalleDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get_pedido(self, request, pedido_id):
        perfil = get_perfil_activo(request)
        if not perfil.restaurante.pedidos_pos:
            raise PermissionDenied("El modulo de pedidos POS no esta activo para este restaurante.")
        return get_object_or_404(
            PedidoManual.objects.prefetch_related("items"),
            id=pedido_id,
            restaurante=perfil.restaurante,
        )

    def get(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        return Response(PedidoManualSerializer(pedido, context={"request": request}).data)

    def patch(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        serializer = PedidoManualSerializer(
            pedido,
            data=request.data,
            partial=True,
            context={
                "restaurante": pedido.restaurante,
                "usuario": request.user,
                "request": request,
            }
        )

        if serializer.is_valid():
            pedido = serializer.save()
            return Response({
                "message": "Pedido actualizado correctamente.",
                "pedido": PedidoManualSerializer(pedido, context={"request": request}).data,
            })

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class PedidoManualEstadoDashboardView(PedidoManualDetalleDashboardView):
    def patch(self, request, pedido_id):
        pedido = self.get_pedido(request, pedido_id)
        return cambiar_estado_desde_panel(
            request,
            pedido,
            "manual",
            PedidoManualSerializer,
        )


def aplicar_headers_cocina(response):
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def serializar_estado_local_cocina(restaurante):
    estado = calcular_estado_restaurante(restaurante)
    return {
        "abierto": estado["abierto_ahora"],
        "motivo": estado["motivo"],
        "dentro_de_horario": estado["dentro_de_horario"],
        "apertura_excepcional_activa": estado["apertura_excepcional_activa"],
        "apertura_excepcional_hasta": estado["apertura_excepcional_hasta"],
    }


class CocinaActivacionDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def post(self, request):
        perfil = get_perfil_activo(request)
        if perfil.rol not in ["dueno", "admin"]:
            return Response({"error": "No autorizado"}, status=status.HTTP_403_FORBIDDEN)

        bloqueo = bloquear_si_cuenta_inactiva(perfil)
        if bloqueo:
            return bloqueo

        data = crear_activacion_cocina(perfil.restaurante, request.user, request)
        return aplicar_headers_cocina(Response(data, status=status.HTTP_201_CREATED))


class CocinaActivarView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, token):
        sesion, token_sesion, error = consumir_activacion_cocina(token)
        if error:
            return aplicar_headers_cocina(Response({"error": error}, status=status.HTTP_400_BAD_REQUEST))

        response = Response({
            "message": "Cocina activada correctamente.",
            "redirect_to": "/pedidos-cocina",
            "restaurante": {
                "nombre_empresa": sesion.restaurante.nombre_empresa,
                "slug": sesion.restaurante.slug,
            },
            "expires_at": sesion.expira_en,
        })
        set_cookie_cocina(response, token_sesion, sesion.expira_en)
        return aplicar_headers_cocina(response)


class CocinaComandasView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        sesion = obtener_sesion_cocina(request)
        if not sesion:
            response = Response({"error": "Sesion de cocina expirada o invalida."}, status=status.HTTP_401_UNAUTHORIZED)
            limpiar_cookie_cocina(response)
            return aplicar_headers_cocina(response)

        estado_local = serializar_estado_local_cocina(sesion.restaurante)
        comandas = (
            obtener_comandas_activas(sesion.restaurante)
            if estado_local["abierto"]
            else []
        )
        response = Response({
            "restaurante": {
                "nombre_empresa": sesion.restaurante.nombre_empresa,
                "slug": sesion.restaurante.slug,
            },
            "fecha_operativa": sesion.fecha_operativa,
            "expires_at": sesion.expira_en,
            "estado_local": estado_local,
            "comandas": comandas,
        })
        renovar_sesion_cocina(response, request, sesion)
        return aplicar_headers_cocina(response)


class CocinaEstadoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        sesion = obtener_sesion_cocina(request)
        if not sesion:
            response = Response(
                {"error": "Sesion de cocina expirada o invalida."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            limpiar_cookie_cocina(response)
            return aplicar_headers_cocina(response)

        response = Response({
            "restaurante": {
                "nombre_empresa": sesion.restaurante.nombre_empresa,
                "slug": sesion.restaurante.slug,
            },
            "estado_local": serializar_estado_local_cocina(sesion.restaurante),
            "expires_at": sesion.expira_en,
        })
        renovar_sesion_cocina(response, request, sesion)
        return aplicar_headers_cocina(response)


class CocinaComandaEstadoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def patch(self, request, pedido_id):
        sesion = obtener_sesion_cocina(request)
        if not sesion:
            response = Response({"error": "Sesion de cocina expirada o invalida."}, status=status.HTTP_401_UNAUTHORIZED)
            limpiar_cookie_cocina(response)
            return aplicar_headers_cocina(response)

        estado_local = serializar_estado_local_cocina(sesion.restaurante)
        if not estado_local["abierto"]:
            response = Response(
                {
                    "error": "local_cerrado",
                    "message": "El local esta cerrado. No se pueden gestionar comandas.",
                    "estado_local": estado_local,
                },
                status=status.HTTP_409_CONFLICT,
            )
            renovar_sesion_cocina(response, request, sesion)
            return aplicar_headers_cocina(response)

        estado = request.data.get("estado")
        try:
            pedido, sin_cambios = cambiar_estado_comanda(
                sesion.restaurante,
                pedido_id,
                estado,
            )
        except EstadoPedidoInvalido:
            return aplicar_headers_cocina(Response(
                {
                    "error": "estado_invalido",
                    "message": "El estado solicitado no es válido.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            ))
        except TransicionEstadoInvalida as error:
            return aplicar_headers_cocina(Response(
                {
                    "error": "transicion_estado_invalida",
                    "message": str(error),
                    "estado_actual": error.estado_actual,
                    "estado_solicitado": error.estado_solicitado,
                    "estados_permitidos": error.estados_permitidos,
                },
                status=status.HTTP_409_CONFLICT,
            ))
        if not pedido:
            return aplicar_headers_cocina(Response(
                {"error": "Comanda no encontrada."},
                status=status.HTTP_404_NOT_FOUND,
            ))

        response = Response({
            "message": "Estado actualizado correctamente.",
            "pedido": {
                "id": pedido_id,
                "estado": pedido.estado,
            },
        })
        if sin_cambios:
            response.data["estado_sin_cambios"] = True
        renovar_sesion_cocina(response, request, sesion)
        return aplicar_headers_cocina(response)


class CocinaCerrarView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        sesion = obtener_sesion_cocina(request)
        if sesion:
            sesion.activa = False
            sesion.cerrada_en = now()
            sesion.save(update_fields=["activa", "cerrada_en"])

        response = Response({"message": "Sesion de cocina cerrada."})
        limpiar_cookie_cocina(response)
        return aplicar_headers_cocina(response)


class PedidosMetricasDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request):
        perfil = get_perfil_activo(request)
        return Response(construir_payload_pedidos_compat(perfil.restaurante))


class MetricasResumenView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request):
        perfil = get_perfil_activo(request)

        if not perfil.restaurante_id:
            return Response(
                {"error": "El usuario no tiene un restaurante asociado."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            return Response(construir_resumen_metricas(perfil.restaurante))
        except Exception:
            logger.exception(
                "Error al construir resumen de metricas",
                extra={"restaurante_id": perfil.restaurante_id},
            )
            return respuesta_metricas_vacia(
                "No se pudieron cargar las metricas.",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class SegmentacionClientesView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request):
        perfil = get_perfil_activo(request)
        if not establecimiento_tiene_acceso_ml(perfil.restaurante):
            return Response(
                {"error": "Funcionalidad disponible exclusivamente para el plan Full Pro."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(obtener_segmentacion(perfil.restaurante))


class ReporteMensualMetricasView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        bloqueo = validar_plan_reportes(restaurante, "reporte mensual")
        if bloqueo:
            return bloqueo

        return Response(calcular_reporte_mensual(restaurante))


class ReporteAnualMetricasView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        bloqueo = validar_plan_reportes(restaurante, "reporte anual")
        if bloqueo:
            return bloqueo

        return Response(calcular_reporte_anual(restaurante))


class ReportesMetricasView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request):
        perfil = get_perfil_activo(request)
        reportes = ReporteMetrica.objects.filter(
            restaurante=perfil.restaurante,
            activo=True
        )

        tipo = request.query_params.get("tipo")
        anio = request.query_params.get("anio")
        mes = request.query_params.get("mes")

        if tipo in dict(ReporteMetrica.TIPOS):
            reportes = reportes.filter(tipo=tipo)
        if anio:
            reportes = reportes.filter(periodo_anio=str(anio))
        if mes:
            reportes = reportes.filter(periodo_mes=str(mes))

        return Response(ReporteMetricaSerializer(reportes, many=True).data)


class ReporteMetricaDetalleView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def get(self, request, reporte_id):
        perfil = get_perfil_activo(request)
        reporte = get_object_or_404(
            ReporteMetrica,
            id=reporte_id,
            restaurante=perfil.restaurante,
            activo=True
        )

        return Response(ReporteMetricaSerializer(reporte).data)


class ReporteMetricaGuardarView(APIView):
    permission_classes = [IsAuthenticated, IsDuenoOrAdmin]

    def post(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        bloqueo = validar_plan_reportes(restaurante, "guardado de reportes")
        if bloqueo:
            return bloqueo

        tipo = request.data.get("tipo")
        periodo_mes = request.data.get("periodo_mes")
        periodo_anio = request.data.get("periodo_anio")
        titulo = (request.data.get("titulo") or "").strip()
        if tipo not in dict(ReporteMetrica.TIPOS):
            return Response(
                {"tipo": "Tipo de reporte invalido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if tipo == ReporteMetrica.TIPO_MENSUAL and not periodo_mes:
            return Response(
                {"periodo_mes": "El periodo mensual es obligatorio."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if tipo == ReporteMetrica.TIPO_ANUAL and not periodo_anio:
            return Response(
                {"periodo_anio": "El periodo anual es obligatorio."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            if tipo == ReporteMetrica.TIPO_MENSUAL:
                anio_calculo, mes_calculo = map(int, str(periodo_mes).split("-"))
                if str(periodo_mes) != f"{anio_calculo:04d}-{mes_calculo:02d}":
                    raise ValueError
                datos = calcular_reporte_mensual(
                    restaurante,
                    anio=anio_calculo,
                    mes=mes_calculo,
                )
            else:
                if str(periodo_anio) != f"{int(periodo_anio):04d}":
                    raise ValueError
                datos = calcular_reporte_anual(
                    restaurante,
                    anio=int(periodo_anio),
                )
        except (TypeError, ValueError):
            campo = "periodo_mes" if tipo == ReporteMetrica.TIPO_MENSUAL else "periodo_anio"
            return Response(
                {campo: "El periodo tiene un formato invalido."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        resumen = datos["resumen_global"]

        filtros = {
            "restaurante": restaurante,
            "tipo": tipo,
            "activo": True,
        }
        if tipo == ReporteMetrica.TIPO_MENSUAL:
            filtros["periodo_mes"] = periodo_mes
            periodo_anio = str(periodo_mes).split("-")[0] if periodo_mes else periodo_anio
        else:
            filtros["periodo_anio"] = str(periodo_anio)
            periodo_mes = None

        existente = ReporteMetrica.objects.filter(**filtros).first()
        if tipo == ReporteMetrica.TIPO_MENSUAL and existente:
            inicio_mes_actual = timezone.localdate().replace(day=1)
            periodo = date(anio_calculo, mes_calculo, 1)
            if periodo < inicio_mes_actual:
                return Response(
                    {
                        "message": (
                            "El reporte mensual cerrado ya existe y se conserva como "
                            "snapshot histórico. La regeneración sólo está disponible "
                            "para superadministradores desde Django Admin."
                        ),
                        "reporte": ReporteMetricaSerializer(existente).data,
                        "created": False,
                    },
                    status=status.HTTP_200_OK,
                )

        reporte, creado = ReporteMetrica.objects.update_or_create(
            **filtros,
            defaults={
                "periodo_mes": periodo_mes,
                "periodo_anio": str(periodo_anio) if periodo_anio else None,
                "titulo": titulo or ("Reporte mensual Menly" if tipo == ReporteMetrica.TIPO_MENSUAL else "Reporte anual Menly"),
                "resumen": resumen,
                "datos": datos,
                "generado_por": request.user,
            }
        )

        return Response(
            {
                "message": "Reporte guardado correctamente." if creado else "Reporte actualizado correctamente.",
                "reporte": ReporteMetricaSerializer(reporte).data,
                "created": creado,
            },
            status=status.HTTP_201_CREATED if creado else status.HTTP_200_OK
        )


class DashboardUltimosPedidosView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        perfil = get_perfil_activo(request)

        if not perfil.restaurante_id:
            return Response(
                {"error": "El usuario no tiene un restaurante asociado."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            rango_turno = obtener_turno_operativo_actual(perfil.restaurante)
            filtros_turno = {
                "fecha_creacion__gte": rango_turno.inicio,
                "fecha_creacion__lt": rango_turno.fin,
            } if rango_turno.inicio and rango_turno.fin else None
            pedidos_whatsapp = (
                PedidoWhatsApp.objects.filter(
                    restaurante=perfil.restaurante,
                    **filtros_turno,
                ).order_by("-fecha_creacion", "-id")[:10]
                if filtros_turno
                else []
            )
            pedidos_manuales = (
                PedidoManual.objects.filter(
                    restaurante=perfil.restaurante,
                    **filtros_turno,
                ).order_by("-fecha_creacion", "-id")[:10]
                if filtros_turno
                else []
            )
            pedidos_especiales = (
                PedidoEspecial.objects.filter(
                    restaurante=perfil.restaurante,
                    **filtros_turno,
                ).order_by("-fecha_creacion", "-id")[:10]
                if perfil.restaurante.solicitudes_especiales_activas and filtros_turno
                else []
            )

            pedidos = sorted(
                [
                    {
                        "id": pedido.id,
                        "numero_pedido": pedido.numero_pedido,
                        "nombre_cliente": pedido.nombre_cliente or "Cliente",
                        "tipo_entrega": pedido.tipo_entrega or "",
                        "fecha_creacion": pedido.fecha_creacion,
                        "hora_formateada": (
                            localtime(pedido.fecha_creacion).strftime("%H:%M")
                            if pedido.fecha_creacion
                            else ""
                        ),
                        "estado": pedido.estado,
                        "tipo": "whatsapp",
                        "origen": "whatsapp",
                    }
                    for pedido in pedidos_whatsapp
                ] + [
                    {
                        "id": pedido.id,
                        "numero_pedido": pedido.numero_pedido,
                        "nombre_cliente": pedido.nombre_cliente or "Cliente",
                        "tipo_entrega": pedido.tipo_entrega or "",
                        "fecha_creacion": pedido.fecha_creacion,
                        "hora_formateada": (
                            localtime(pedido.fecha_creacion).strftime("%H:%M")
                            if pedido.fecha_creacion
                            else ""
                        ),
                        "estado": pedido.estado,
                        "tipo": "manual",
                        "origen": pedido.origen,
                    }
                    for pedido in pedidos_manuales
                ] + [
                    {
                        "id": pedido.id,
                        "numero_pedido": pedido.numero_pedido,
                        "nombre_cliente": pedido.nombre_cliente or "Cliente",
                        "tipo_entrega": "",
                        "fecha_creacion": pedido.fecha_creacion,
                        "hora_formateada": (
                            localtime(pedido.fecha_creacion).strftime("%H:%M")
                            if pedido.fecha_creacion
                            else ""
                        ),
                        "estado": pedido.estado,
                        "tipo": "especial",
                        "origen": "especial",
                    }
                    for pedido in pedidos_especiales
                ],
                key=lambda item: item["fecha_creacion"],
                reverse=True,
            )[:10]

            return Response(pedidos)
        except Exception:
            logger.exception(
                "Error al cargar ultimos pedidos del dashboard",
                extra={"restaurante_id": perfil.restaurante_id},
            )
            return Response(
                {"error": "No se pudieron cargar los ultimos pedidos.", "results": []},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ReservasDashboardView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def get(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        reservas = Reserva.objects.filter(
            restaurante=restaurante
        ).select_related(
            "creada_por__user",
            "gestionada_por__user",
        ).order_by("-fecha_creacion")

        return paginated_response(
            request,
            reservas,
            lambda page: ReservaDashboardSerializer(page, many=True).data,
            ReservasPagination
        )


class CrearReservaManualView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def post(self, request):
        usuario_restaurante = get_perfil_activo(request)

        restaurante = usuario_restaurante.restaurante
        serializer = ReservaManualSerializer(
            data=request.data,
            context={"restaurante": restaurante}
        )

        if serializer.is_valid():
            fecha = serializer.validated_data.get("fecha")
            hoy = now().date()
            hora = serializer.validated_data.get("hora")

            if not validar_horario_reserva(
                restaurante,
                fecha,
                hora,
                permitir_sin_horario=True
            ):
                return Response(
                    {"error": "La hora seleccionada está fuera del horario de atención."},
                    status=status.HTTP_400_BAD_REQUEST
                    
                )
            if fecha < hoy:
                return Response(
                    {"error": "Solo se pueden crear reservas desde mañana en adelante."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if existe_reserva_duplicada(
                restaurante,
                fecha,
                hora,
                serializer.validated_data.get("email"),
                serializer.validated_data.get("telefono"),
            ):
                return Response(
                    {"error": "Ya existe una reserva registrada para esa fecha y hora."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            mesa = serializer.validated_data.get("mesa_asignada")
            if mesa and existe_mesa_ocupada(restaurante, mesa, fecha, hora):
                return Response(
                    {"error": "La mesa ya tiene una reserva para esa fecha y hora."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            reserva = serializer.save(
                restaurante=restaurante,
                creada_por=usuario_restaurante,
                estado="confirmada"
            )

            return Response(
                {
                    "message": "Reserva creada manualmente.",
                    "reserva": ReservaDashboardSerializer(reserva).data
                },
                status=status.HTTP_201_CREATED
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ActualizarReservaView(APIView):
    permission_classes = [IsAuthenticated, CanManageReservas]

    def patch(self, request, reserva_id):
        usuario_restaurante = get_perfil_activo(request)

        reserva = get_object_for_restaurante_or_404(
            Reserva,
            usuario_restaurante.restaurante,
            id=reserva_id,
        )

        estado = request.data.get("estado")
        mesa_asignada = request.data.get("mesa_asignada")
        observacion_admin = request.data.get("observacion_admin")

        fecha = request.data.get("fecha")
        hora = request.data.get("hora")
        cantidad_personas = request.data.get("cantidad_personas")
        mensaje = request.data.get("mensaje")
        cambia_datos_reserva = any(
            campo in request.data
            for campo in ["fecha", "hora", "cantidad_personas", "mensaje"]
        )
        fecha_final = reserva.fecha
        hora_final = reserva.hora

        if cambia_datos_reserva:
            try:
                fecha_final = (
                    datetime.strptime(fecha, "%Y-%m-%d").date()
                    if fecha is not None
                    else reserva.fecha
                )
                hora_final = (
                    datetime.strptime(hora, "%H:%M").time()
                    if hora is not None
                    else reserva.hora
                )
            except ValueError:
                return Response(
                    {"error": "Formato de fecha u hora invalido."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # 3. Validamos que la fecha no sea hoy ni anterior
            hoy = now().date()

            if fecha_final < hoy:
                return Response(
                    {"error": "No se puede modificar una reserva para una fecha pasada."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # 4. Validamos horario de atención
            if not validar_horario_reserva(
                reserva.restaurante,
                fecha_final,
                hora_final,
                permitir_sin_horario=True
            ):
                return Response(
                {"error": "La hora seleccionada está fuera del horario de atención."},
                status=status.HTTP_400_BAD_REQUEST
            )

            if existe_reserva_duplicada(
                reserva.restaurante,
                fecha_final,
                hora_final,
                reserva.email,
                reserva.telefono,
                reserva_id=reserva.id,
            ):
                return Response(
                    {"error": "Ya existe una reserva registrada para esa fecha y hora."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        if estado and estado not in dict(Reserva.ESTADOS):
            return Response(
                {"error": "Estado de reserva invalido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if mesa_asignada not in (None, ""):
            mesa = buscar_mesa_asignada(
                usuario_restaurante.restaurante,
                mesa_asignada
            )

            if not mesa:
                return Response(
                    {"error": "La mesa asignada no existe o no esta activa en este restaurante."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if existe_mesa_ocupada(
                usuario_restaurante.restaurante,
                mesa,
                fecha_final,
                hora_final,
                reserva_id=reserva.id,
            ):
                return Response(
                    {"error": "La mesa ya tiene una reserva para esa fecha y hora."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # 5. Guardamos cambios permitidos
        if fecha is not None:
            reserva.fecha = fecha_final

        if hora is not None:
            reserva.hora = hora_final

        if cantidad_personas is not None:
            reserva.cantidad_personas = cantidad_personas

        if mensaje is not None:
            reserva.mensaje = mensaje

        if estado:
            reserva.estado = estado

        if mesa_asignada is not None:
            reserva.mesa_asignada = mesa_asignada

        if observacion_admin is not None:
            reserva.observacion_admin = observacion_admin

        reserva.gestionada_por = usuario_restaurante
        reserva.save()

        return Response({
            "message": "Reserva actualizada correctamente.",
            "reserva": ReservaDashboardSerializer(reserva).data
        })

#HISTORIAL
class HistorialBitacoraView(APIView):
    permission_classes = [IsAuthenticated, CanViewBitacora]

    def get(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        historial = BitacoraProducto.objects.filter(
            restaurante=restaurante
        ).select_related("usuario").order_by("-fecha")

        def serialize_historial(items):
            return [
                {
                    "id": b.id,
                    "accion": b.accion,
                    "producto": b.producto_nombre,
                    "descripcion": b.descripcion,
                    "fecha": b.fecha,
                    "usuario": b.usuario.username if b.usuario else "Sistema"
                }
                for b in items
            ]

        return paginated_response(request, historial, serialize_historial, HistorialPagination)


class HistorialPedidosView(APIView):
    permission_classes = [IsAuthenticated, CanViewBitacora]

    def get(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante
        hoy = localtime(now()).date()
        busqueda = (request.query_params.get("search") or "").strip()
        estado = (request.query_params.get("estado") or "").strip()
        fecha_desde = (request.query_params.get("fecha_desde") or "").strip()
        fecha_hasta = (request.query_params.get("fecha_hasta") or "").strip()

        pedidos_whatsapp = PedidoWhatsApp.objects.filter(
            restaurante=restaurante,
            fecha_creacion__date__lt=hoy,
        )
        pedidos_manuales = PedidoManual.objects.filter(
            restaurante=restaurante,
            fecha_creacion__date__lt=hoy,
        ).prefetch_related("items")

        if busqueda:
            filtros_busqueda_whatsapp = (
                Q(nombre_cliente__icontains=busqueda)
                | Q(telefono_cliente__icontains=busqueda)
            )
            filtros_busqueda_manual = (
                Q(nombre_cliente__icontains=busqueda)
                | Q(telefono_cliente__icontains=busqueda)
            )
            if busqueda.isdigit():
                filtros_busqueda_whatsapp |= Q(numero_pedido=int(busqueda))
                filtros_busqueda_manual |= Q(numero_pedido=int(busqueda))
            pedidos_whatsapp = pedidos_whatsapp.filter(filtros_busqueda_whatsapp)
            pedidos_manuales = pedidos_manuales.filter(filtros_busqueda_manual)

        if estado and estado != "todos":
            pedidos_whatsapp = pedidos_whatsapp.filter(estado=estado)
            estado_manual = "preparando" if estado == "en_preparacion" else estado
            pedidos_manuales = pedidos_manuales.filter(estado=estado_manual)

        if fecha_desde:
            try:
                fecha = datetime.strptime(fecha_desde, "%Y-%m-%d").date()
                pedidos_whatsapp = pedidos_whatsapp.filter(fecha_creacion__date__gte=fecha)
                pedidos_manuales = pedidos_manuales.filter(fecha_creacion__date__gte=fecha)
            except ValueError:
                pass

        if fecha_hasta:
            try:
                fecha = datetime.strptime(fecha_hasta, "%Y-%m-%d").date()
                pedidos_whatsapp = pedidos_whatsapp.filter(fecha_creacion__date__lte=fecha)
                pedidos_manuales = pedidos_manuales.filter(fecha_creacion__date__lte=fecha)
            except ValueError:
                pass

        pedidos = sorted(
            [
                *(('whatsapp', pedido) for pedido in pedidos_whatsapp),
                *(('manual', pedido) for pedido in pedidos_manuales),
            ],
            key=lambda item: (item[1].fecha_creacion, item[1].id),
            reverse=True,
        )

        def serialize_pedidos(items):
            resultado = []
            for tipo, pedido in items:
                serializer_class = (
                    PedidoWhatsAppDashboardSerializer
                    if tipo == "whatsapp"
                    else PedidoManualSerializer
                )
                data = dict(serializer_class(pedido, context={"request": request}).data)
                data["tipo_origen"] = tipo
                resultado.append(data)
            return resultado

        return paginated_response(request, pedidos, serialize_pedidos, HistorialPagination)


#PRODUCTOS
class ProductoListView(TenantScopedQuerysetMixin, APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def get(self, request):
        restaurante = self.get_restaurante_actual()

        productos = Producto.objects.select_related("categoria").prefetch_related(
            "variantes",
            "grupos_opciones__opciones",
        ).filter(
            restaurante=restaurante
        ).order_by("categoria__orden", "orden", "id")

        def serialize_productos(items):
            return [
                {
                    "id": p.id,
                    "nombre": p.nombre,
                    "descripcion": p.descripcion,
                    "precio": str(p.precio),
                    "en_oferta": p.en_oferta,
                    "porcentaje_descuento": p.porcentaje_descuento,
                    "precio_oferta": str(p.precio_oferta) if p.precio_oferta is not None else None,
                    "precio_efectivo": str(p.precio_efectivo),
                    "imagen": p.imagen.url if p.imagen else None,
                    "disponible": p.disponible,
                    "categoria": {
                        "id": p.categoria_id,
                        "nombre": p.categoria.nombre,
                        "activa": p.categoria.activa,
                    },
                    "fecha_creacion": p.fecha_creacion,
                    "destacado": p.destacado,
                    "orden": p.orden,
                    "variantes": ProductoVarianteSerializer(p.variantes.all(), many=True).data,
                    "grupos_opciones": GrupoOpcionesProductoSerializer(
                        p.grupos_opciones.all(), many=True
                    ).data,
                }
                for p in items
            ]

        return paginated_response(request, productos, serialize_productos, ProductosPagination)


class ProductoUpdateView(TenantScopedQuerysetMixin, UpdateAPIView):
    serializer_class = ProductoCreateSerializer
    permission_classes = [IsAuthenticated, CanManageProductos]
    lookup_field = "id"

    def get_queryset(self):
        perfil = get_perfil_activo(self.request)
        return Producto.objects.filter(restaurante=perfil.restaurante)

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        producto = self.get_object()

        nombre_anterior = producto.nombre
        precio_anterior = producto.precio
        porcentaje_descuento_anterior = producto.porcentaje_descuento
        descripcion_anterior = producto.descripcion
        condiciones_anterior = producto.condiciones
        disponible_anterior = producto.disponible
        destacado_anterior = producto.destacado
        orden_anterior = producto.orden
        categoria_anterior = producto.categoria.nombre
        imagen_anterior = producto.imagen.url if producto.imagen else None

        serializer = self.get_serializer(producto, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        datos_validados = dict(serializer.validated_data)
        nuevo_orden = datos_validados.pop("orden", producto.orden)
        nueva_categoria = datos_validados.pop("categoria", producto.categoria)

        for campo, valor in datos_validados.items():
            setattr(producto, campo, valor)
        campos_producto_actualizados = list(datos_validados.keys())

        if Producto.objects.filter(
            restaurante=producto.restaurante,
            nombre__iexact=producto.nombre
        ).exclude(id=producto.id).exists():
            return Response(
                {"error": "Ya existe un producto con ese nombre en este restaurante."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if campos_producto_actualizados:
            producto.save(update_fields=campos_producto_actualizados)

        # productos de la categoría
        producto = reordenar_producto(
            producto=producto,
            categoria=nueva_categoria,
            nuevo_orden=nuevo_orden,
        )

        # insertar en nueva posición


        # 🔥 fase 1: evitar choque (orden temporal)


        # 🔥 fase 2: orden real


        cambios = []

        if nombre_anterior != producto.nombre:
            cambios.append(f"Nombre: {nombre_anterior} → {producto.nombre}")

        if str(precio_anterior) != str(producto.precio):
            cambios.append(f"Precio: {precio_anterior} → {producto.precio}")

        if porcentaje_descuento_anterior != producto.porcentaje_descuento:
            anterior = porcentaje_descuento_anterior or "sin oferta"
            nuevo = producto.porcentaje_descuento or "sin oferta"
            cambios.append(f"Oferta: {anterior} -> {nuevo}")

        if descripcion_anterior != producto.descripcion:
            cambios.append("Descripción actualizada")

        if condiciones_anterior != producto.condiciones:
            cambios.append("Condiciones actualizadas")

        if disponible_anterior != producto.disponible:
            estado_anterior = "Disponible" if disponible_anterior else "No disponible"
            estado_nuevo = "Disponible" if producto.disponible else "No disponible"
            cambios.append(f"Disponibilidad: {estado_anterior} → {estado_nuevo}")

        if destacado_anterior != producto.destacado:
            destacado_ant = "Destacado" if destacado_anterior else "No destacado"
            destacado_nuevo = "Destacado" if producto.destacado else "No destacado"
            cambios.append(f"Destacado: {destacado_ant} → {destacado_nuevo}")

        if orden_anterior != producto.orden:
            cambios.append(f"Orden: {orden_anterior} → {producto.orden}")

        if categoria_anterior != producto.categoria.nombre:
            cambios.append(f"Categoría: {categoria_anterior} → {producto.categoria.nombre}")

        imagen_nueva = producto.imagen.url if producto.imagen else None
        if imagen_anterior != imagen_nueva:
            cambios.append("Imagen actualizada")

        if cambios:
            BitacoraProducto.objects.create(
                restaurante=producto.restaurante,
                producto_id=producto.id,
                producto_nombre=producto.nombre,
                usuario=request.user,
                accion="EDITADO",
                descripcion="; ".join(cambios),
                valor_anterior="Edición de producto",
                valor_nuevo="; ".join(cambios)
            )
        invalidate_menu_cache(producto.restaurante)
        serializer = self.get_serializer(producto)
        return Response(serializer.data)


class ProductoVariantesView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def get_producto(self, request, producto_id):
        perfil = get_perfil_activo(request)
        return get_object_for_restaurante_or_404(Producto, perfil.restaurante, id=producto_id)

    def get(self, request, producto_id):
        producto = self.get_producto(request, producto_id)
        return Response(ProductoVarianteSerializer(producto.variantes.all(), many=True).data)

    def post(self, request, producto_id):
        producto = self.get_producto(request, producto_id)
        serializer = ProductoVarianteSerializer(data=request.data, context={"producto": producto})
        serializer.is_valid(raise_exception=True)
        variante = serializer.save(producto=producto)
        invalidate_menu_cache(producto.restaurante)
        return Response(ProductoVarianteSerializer(variante).data, status=status.HTTP_201_CREATED)


class ProductoVarianteDetalleView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def get_variante(self, request, producto_id, variante_id):
        perfil = get_perfil_activo(request)
        return get_object_or_404(
            ProductoVariante.objects.select_related("producto"),
            id=variante_id,
            producto_id=producto_id,
            producto__restaurante=perfil.restaurante,
        )

    def patch(self, request, producto_id, variante_id):
        variante = self.get_variante(request, producto_id, variante_id)
        serializer = ProductoVarianteSerializer(
            variante, data=request.data, partial=True, context={"producto": variante.producto}
        )
        serializer.is_valid(raise_exception=True)
        variante = serializer.save()
        invalidate_menu_cache(variante.producto.restaurante)
        return Response(ProductoVarianteSerializer(variante).data)

    def delete(self, request, producto_id, variante_id):
        variante = self.get_variante(request, producto_id, variante_id)
        restaurante = variante.producto.restaurante
        variante.delete()
        invalidate_menu_cache(restaurante)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductoGruposOpcionesView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def get_producto(self, request, producto_id):
        perfil = get_perfil_activo(request)
        return get_object_for_restaurante_or_404(
            Producto,
            perfil.restaurante,
            id=producto_id,
        )

    def get(self, request, producto_id):
        producto = self.get_producto(request, producto_id)
        grupos = producto.grupos_opciones.prefetch_related("opciones").all()
        return Response(GrupoOpcionesProductoSerializer(grupos, many=True).data)

    def post(self, request, producto_id):
        producto = self.get_producto(request, producto_id)
        serializer = GrupoOpcionesProductoSerializer(
            data=request.data,
            context={"producto": producto},
        )
        serializer.is_valid(raise_exception=True)
        grupo = serializer.save(producto=producto)
        invalidate_menu_cache(producto.restaurante)
        return Response(
            GrupoOpcionesProductoSerializer(grupo).data,
            status=status.HTTP_201_CREATED,
        )


class ProductoGrupoOpcionesDetalleView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def get_grupo(self, request, producto_id, grupo_id):
        perfil = get_perfil_activo(request)
        return get_object_or_404(
            GrupoOpcionesProducto.objects.select_related("producto").prefetch_related("opciones"),
            id=grupo_id,
            producto_id=producto_id,
            producto__restaurante=perfil.restaurante,
        )

    def get(self, request, producto_id, grupo_id):
        grupo = self.get_grupo(request, producto_id, grupo_id)
        return Response(GrupoOpcionesProductoSerializer(grupo).data)

    @transaction.atomic
    def patch(self, request, producto_id, grupo_id):
        grupo = self.get_grupo(request, producto_id, grupo_id)
        grupo = GrupoOpcionesProducto.objects.select_for_update().get(pk=grupo.pk)
        serializer = GrupoOpcionesProductoSerializer(
            grupo,
            data=request.data,
            partial=True,
            context={"producto": grupo.producto},
        )
        serializer.is_valid(raise_exception=True)
        grupo = serializer.save()
        invalidate_menu_cache(grupo.producto.restaurante)
        return Response(GrupoOpcionesProductoSerializer(grupo).data)

    def delete(self, request, producto_id, grupo_id):
        grupo = self.get_grupo(request, producto_id, grupo_id)
        restaurante = grupo.producto.restaurante
        grupo.delete()
        invalidate_menu_cache(restaurante)
        return Response(status=status.HTTP_204_NO_CONTENT)


class GrupoOpcionesOpcionesView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def get_grupo(self, request, producto_id, grupo_id):
        perfil = get_perfil_activo(request)
        return get_object_or_404(
            GrupoOpcionesProducto.objects.select_related("producto"),
            id=grupo_id,
            producto_id=producto_id,
            producto__restaurante=perfil.restaurante,
        )

    def get(self, request, producto_id, grupo_id):
        grupo = self.get_grupo(request, producto_id, grupo_id)
        return Response(OpcionProductoSerializer(grupo.opciones.all(), many=True).data)

    def post(self, request, producto_id, grupo_id):
        grupo = self.get_grupo(request, producto_id, grupo_id)
        serializer = OpcionProductoSerializer(
            data=request.data,
            context={"grupo": grupo},
        )
        serializer.is_valid(raise_exception=True)
        opcion = serializer.save(grupo=grupo)
        invalidate_menu_cache(grupo.producto.restaurante)
        return Response(
            OpcionProductoSerializer(opcion).data,
            status=status.HTTP_201_CREATED,
        )


class GrupoOpcionesOpcionDetalleView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def get_opcion(self, request, producto_id, grupo_id, opcion_id):
        perfil = get_perfil_activo(request)
        return get_object_or_404(
            OpcionProducto.objects.select_related("grupo__producto"),
            id=opcion_id,
            grupo_id=grupo_id,
            grupo__producto_id=producto_id,
            grupo__producto__restaurante=perfil.restaurante,
        )

    def get(self, request, producto_id, grupo_id, opcion_id):
        opcion = self.get_opcion(request, producto_id, grupo_id, opcion_id)
        return Response(OpcionProductoSerializer(opcion).data)

    @transaction.atomic
    def patch(self, request, producto_id, grupo_id, opcion_id):
        opcion = self.get_opcion(request, producto_id, grupo_id, opcion_id)
        grupo = GrupoOpcionesProducto.objects.select_for_update().get(
            pk=opcion.grupo_id
        )
        opcion.grupo = grupo
        serializer = OpcionProductoSerializer(
            opcion,
            data=request.data,
            partial=True,
            context={"grupo": grupo},
        )
        serializer.is_valid(raise_exception=True)
        opcion = serializer.save()
        invalidate_menu_cache(opcion.grupo.producto.restaurante)
        return Response(OpcionProductoSerializer(opcion).data)

    @transaction.atomic
    def delete(self, request, producto_id, grupo_id, opcion_id):
        opcion = self.get_opcion(request, producto_id, grupo_id, opcion_id)
        grupo = GrupoOpcionesProducto.objects.select_for_update().get(
            pk=opcion.grupo_id
        )
        if opcion.disponible:
            validar_viabilidad_grupo_opciones(
                nombre=grupo.nombre,
                minimo_selecciones=grupo.minimo_selecciones,
                obligatorio=grupo.obligatorio,
                opciones_disponibles=(
                    grupo.opciones.filter(disponible=True).count() - 1
                ),
                accion="eliminar esta opcion",
            )
        restaurante = grupo.producto.restaurante
        opcion.delete()
        invalidate_menu_cache(restaurante)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductoCreateView(CreateAPIView):
    serializer_class = ProductoCreateSerializer
    permission_classes = [IsAuthenticated, CanManageProductos]

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        perfil = get_perfil_activo(request)
        nombre = request.data.get("nombre")

        if nombre and Producto.objects.filter(
            restaurante=perfil.restaurante,
            nombre__iexact=nombre
        ).exists():
            return Response(
                {"error": "Ya existe un producto con ese nombre en este restaurante."},
                status=status.HTTP_400_BAD_REQUEST
            )

        restaurante = perfil.restaurante

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            nuevo_orden = int(serializer.validated_data.get("orden") or 1)
        except (TypeError, ValueError):
            return Response(
                {"error": "Orden invalido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        categoria = serializer.validated_data["categoria"]
        producto = Producto(
            restaurante=restaurante,
            categoria=categoria,
            nombre=serializer.validated_data["nombre"],
            precio=serializer.validated_data["precio"],
            porcentaje_descuento=serializer.validated_data.get("porcentaje_descuento"),
            descripcion=serializer.validated_data.get("descripcion", ""),
            condiciones=serializer.validated_data.get("condiciones", ""),
            imagen=serializer.validated_data.get("imagen"),
            disponible=serializer.validated_data.get("disponible", True),
            destacado=serializer.validated_data.get("destacado", False),
        )

        producto = reordenar_producto(
            producto=producto,
            categoria=categoria,
            nuevo_orden=nuevo_orden,
        )

        BitacoraProducto.objects.create(
            restaurante=restaurante,
            producto_id=producto.id,
            producto_nombre=producto.nombre,
            usuario=self.request.user,
            accion="CREADO",
            descripcion=f"Se creó el producto {producto.nombre}",
            valor_nuevo=f"Precio: {producto.precio}, Orden: {producto.orden}"
        )
        invalidate_menu_cache(restaurante)

        return Response(
            self.get_serializer(producto).data,
            status=status.HTTP_201_CREATED
        )

class EliminarProductoView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def delete(self, request, id):
        perfil = get_perfil_activo(request)
        producto = get_object_for_restaurante_or_404(
            Producto,
            perfil.restaurante,
            id=id,
        )

        BitacoraProducto.objects.create(
            restaurante=producto.restaurante,
            producto_id=producto.id,
            producto_nombre=producto.nombre,
            usuario=request.user,
            accion="ELIMINADO",
            descripcion=f"Se eliminó el producto {producto.nombre}",
            valor_anterior=f"Precio: {producto.precio}, Categoría: {producto.categoria.nombre}",
            valor_nuevo="Producto eliminado"
        )
        restaurante = producto.restaurante
        producto.delete()
        invalidate_menu_cache(restaurante)

        return Response(
            {"message": "Producto eliminado correctamente"},
            status=status.HTTP_200_OK
        )

class ActualizarDisponibilidadProductoView(APIView):
    permission_classes = [IsAuthenticated, CanManageProductos]

    def patch(self, request, id):
        perfil = get_perfil_activo(request)
        producto = get_object_for_restaurante_or_404(
            Producto,
            perfil.restaurante,
            id=id,
        )

        disponible = request.data.get("disponible")

        if disponible is None:
            return Response(
                {"error": "El campo 'disponible' es obligatorio"},
                status=status.HTTP_400_BAD_REQUEST
            )

        producto.disponible = disponible
        producto.save()
        invalidate_menu_cache(producto.restaurante)

        return Response(
            {
                "message": "Disponibilidad actualizada correctamente",
                "id": producto.id,
                "disponible": producto.disponible,
            },
            status=status.HTTP_200_OK
        )


#LOGIN Y LOGOUT DE USUARIOS
class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        response = Response(
            {"message": "Sesion cerrada correctamente"},
            status=status.HTTP_205_RESET_CONTENT,
        )
        refresh_token = get_admin_refresh_token(request)
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except TokenError:
                pass

        clear_admin_refresh_cookie(response)
        return response


class CookieTokenRefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        refresh_token = get_admin_refresh_token(request)
        if not refresh_token:
            response = Response(
                {"detail": "Sesion no disponible."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_admin_refresh_cookie(response)
            return response

        serializer = TokenRefreshSerializer(data={"refresh": refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except (InvalidToken, TokenError):
            response = Response(
                {"detail": "Sesion expirada o revocada."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_admin_refresh_cookie(response)
            return response

        data = dict(serializer.validated_data)
        rotated_refresh = data.pop("refresh", None)
        response = Response(data, status=status.HTTP_200_OK)
        if rotated_refresh:
            set_admin_refresh_cookie(
                response,
                rotated_refresh,
                remember_me=get_admin_remember_me(request),
            )
        return response


class CustomLoginView(TokenObtainPairView):
        serializer_class = CustomTokenObtainPairSerializer
        throttle_classes = [LoginRateThrottle]

        def post(self, request, *args, **kwargs):
            response = super().post(request, *args, **kwargs)
            if response.status_code != status.HTTP_200_OK:
                EventoAuditoria.objects.create(
                    evento="inicio_sesion_fallido",
                    metadatos={"motivo": "credenciales_invalidas"},
                    ip_hash=ip_hash(request),
                )
                return response

            perfil = UsuarioRestaurante.objects.filter(
                user__username__iexact=str(request.data.get("username") or ""),
                activo=True,
            ).select_related("user", "restaurante").first()
            if perfil:
                EventoAuditoria.objects.create(
                    restaurante=perfil.restaurante,
                    actor=perfil.user,
                    evento="inicio_sesion_exitoso",
                    ip_hash=ip_hash(request),
                )

            refresh_token = response.data.pop("refresh", None)
            if refresh_token:
                set_admin_refresh_cookie(
                    response,
                    refresh_token,
                    remember_me=parse_remember_me(request.data.get("remember_me")),
                )
            return response


class PasswordResetRequestView(APIView):
        permission_classes = [AllowAny]
        throttle_classes = [PasswordResetRateThrottle]

        GENERIC_MESSAGE = (
            "Si el correo está registrado, el administrador será notificado."
        )

        def post(self, request):
            email = (request.data.get("email") or "").strip().lower()

            if not email:
                return Response(
                    {"email": "El correo electrónico es obligatorio."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                validate_email(email)
            except ValidationError:
                return Response(
                    {"email": "Ingresa un correo electrónico válido."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user = User.objects.filter(email__iexact=email).first()
            perfil = None

            if user:
                try:
                    perfil = user.perfil_restaurante
                except UsuarioRestaurante.DoesNotExist:
                    perfil = None

            restaurante = perfil.restaurante if perfil else None
            admin_email = (
                getattr(settings, "ADMIN_NOTIFICATION_EMAIL", None)
                or settings.DEFAULT_FROM_EMAIL
            )

            if not admin_email:
                logger.warning(
                    "Solicitud de recuperación para %s sin email admin configurado.",
                    email,
                )
                return Response({"message": self.GENERIC_MESSAGE})

            usuario_encontrado = "Sí" if user else "No"
            detalles_usuario = (
                f"- username: {user.username}\n"
                f"- email: {user.email}\n"
                f"- restaurante asociado: {restaurante.nombre_empresa if restaurante else 'Sin restaurante'}\n"
                f"- rol: {perfil.rol if perfil else 'Sin rol'}\n"
                if user
                else "- Sin datos de usuario registrado.\n"
            )

            cuerpo = (
                "Se recibió una solicitud de recuperación de contraseña.\n\n"
                f"Correo solicitado:\n{email}\n\n"
                f"Usuario encontrado:\n{usuario_encontrado}\n\n"
                "Detalles:\n"
                f"{detalles_usuario}\n"
                "Acción sugerida:\n"
                "Contactar al usuario y restablecer la contraseña desde el panel admin de Django."
            )

            try:
                send_mail(
                    subject="Solicitud de recuperación de contraseña - Menly",
                    message=cuerpo,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[admin_email],
                    fail_silently=False,
                )
            except Exception:
                logger.exception(
                    "Error enviando notificación de recuperación para %s.",
                    email,
                )

            return Response({"message": self.GENERIC_MESSAGE})


class ContactoView(APIView):
        permission_classes = [AllowAny]
        throttle_classes = [ContactoRateThrottle]

        campos_obligatorios = {
            "nombre": "El nombre es obligatorio.",
            "restaurante": "El nombre del restaurante es obligatorio.",
            "correo": "El correo es obligatorio.",
            "telefono": "El teléfono es obligatorio.",
            "ciudad": "La ciudad es obligatoria.",
            "plan": "El plan es obligatorio.",
            "mensaje": "El mensaje es obligatorio.",
        }

        def post(self, request):
            datos = {
                campo: str(request.data.get(campo, "")).strip()
                for campo in self.campos_obligatorios
            }
            errores = {
                campo: mensaje
                for campo, mensaje in self.campos_obligatorios.items()
                if not datos[campo]
            }

            if datos["correo"]:
                try:
                    validate_email(datos["correo"])
                except ValidationError:
                    errores["correo"] = "Ingresa un correo válido."

            if errores:
                return Response(errores, status=status.HTTP_400_BAD_REQUEST)

            fecha = localtime(now()).strftime("%d-%m-%Y %H:%M")
            cuerpo = (
                "Nueva solicitud de información desde Menly.\n\n"
                f"Nombre: {datos['nombre']}\n"
                f"Restaurante: {datos['restaurante']}\n"
                f"Correo: {datos['correo']}\n"
                f"Teléfono: {datos['telefono']}\n"
                f"Ciudad: {datos['ciudad']}\n"
                f"Plan: {datos['plan']}\n"
                f"Mensaje: {datos['mensaje']}\n"
                f"Fecha: {fecha}\n"
            )

            try:
                send_mail(
                    subject=f"Nueva solicitud de información - {datos['plan']}",
                    message=cuerpo,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=["menly.contacto@gmail.com"],
                    fail_silently=False,
                )
            except Exception:
                logger.exception(
                    "Error enviando solicitud de contacto para plan %s.",
                    datos["plan"],
                )
                return Response(
                    {"error": "No se pudo enviar la solicitud. Intenta nuevamente."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return Response(
                {
                    "message": (
                        "Hemos recibido tu solicitud. Nos pondremos en contacto "
                        "contigo lo antes posible."
                    )
                },
                status=status.HTTP_200_OK,
            )


class ContactoPlanesView(APIView):
        permission_classes = [AllowAny]
        throttle_classes = [ContactoRateThrottle]

        campos_obligatorios = {
            "nombre": "El nombre es obligatorio.",
            "restaurante": "El nombre del restaurante es obligatorio.",
            "correo": "El correo es obligatorio.",
            "telefono": "El teléfono es obligatorio.",
            "ciudad": "La ciudad es obligatoria.",
            "plan": "Selecciona un plan de interés.",
            "mensaje": "El mensaje es obligatorio.",
        }

        def post(self, request):
            datos = {
                campo: str(request.data.get(campo, "")).strip()
                for campo in self.campos_obligatorios
            }
            errores = {
                campo: mensaje
                for campo, mensaje in self.campos_obligatorios.items()
                if not datos[campo]
            }

            if datos["correo"]:
                try:
                    validate_email(datos["correo"])
                except ValidationError:
                    errores["correo"] = "Ingresa un correo válido."

            if datos["plan"] and datos["plan"] not in {"Básico", "Pro", "Full Pro", "No estoy seguro"}:
                errores["plan"] = "Selecciona una opción válida."

            if errores:
                return Response(errores, status=status.HTTP_400_BAD_REQUEST)

            fecha = localtime(now()).strftime("%d-%m-%Y %H:%M")
            cuerpo = (
                "Nueva consulta de planes desde Menly.\n\n"
                f"Nombre: {datos['nombre']}\n"
                f"Restaurante: {datos['restaurante']}\n"
                f"Correo: {datos['correo']}\n"
                f"Teléfono: {datos['telefono']}\n"
                f"Ciudad: {datos['ciudad']}\n"
                f"Plan de interés: {datos['plan']}\n"
                f"Mensaje: {datos['mensaje']}\n"
                f"Fecha: {fecha}\n"
            )

            try:
                send_mail(
                    subject=f"Consulta de planes - Menly - {datos['plan']}",
                    message=cuerpo,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=["menly.contacto@gmail.com"],
                    fail_silently=False,
                )
            except Exception:
                logger.exception(
                    "Error enviando consulta de planes para %s.",
                    datos["plan"],
                )
                return Response(
                    {"error": "No se pudo enviar la consulta. Intenta nuevamente."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return Response(
                {"message": "Consulta enviada correctamente. Te contactaremos pronto."},
                status=status.HTTP_200_OK,
            )



class ContactoPlanesAPIView(APIView):
        permission_classes = [AllowAny]
        throttle_classes = [ContactoRateThrottle]

        def post(self, request):
            serializer = ContactoPlanesSerializer(data=request.data)

            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            datos = serializer.validated_data
            fecha = localtime(now()).strftime("%d-%m-%Y %H:%M")
            cuerpo = (
                "Nueva consulta de planes - Menly\n\n"
                f"Nombre: {datos['nombre']}\n"
                f"Restaurante: {datos['restaurante']}\n"
                f"Correo: {datos['correo']}\n"
                f"Teléfono: {datos['telefono']}\n"
                f"Ciudad: {datos['ciudad']}\n"
                f"Plan de interés: {datos['plan_interes']}\n"
                f"Mensaje: {datos['mensaje']}\n"
                f"Fecha: {fecha}\n"
            )

            try:
                send_mail(
                    subject="Nueva consulta de planes - Menly",
                    message=cuerpo,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=["menly.contacto@gmail.com"],
                    fail_silently=False,
                )
            except Exception:
                logger.exception(
                    "Error enviando consulta de planes para %s.",
                    datos["plan_interes"],
                )
                return Response(
                    {"error": "No se pudo enviar la consulta. Intenta nuevamente."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return Response(
                {"message": "Consulta enviada correctamente. Te contactaremos pronto."},
                status=status.HTTP_200_OK,
            )


class MiRestauranteView(APIView):

        permission_classes = [IsAuthenticated]

        def get(self, request):
            perfil = get_perfil_activo(request)

            restaurante = perfil.restaurante

            resumen = restaurante.productos.aggregate(
                        disponibles=Count("id", filter=Q(disponible=True)),
                        no_disponibles=Count("id", filter=Q(disponible=False)),
                        total=Count("id")
                    )
            categorias = Categoria.objects.filter(
                restaurante=restaurante,
                activa=True
            ).order_by("orden")
            categorias_todas = Categoria.objects.filter(
                restaurante=restaurante
            ).order_by("orden", "id")

            data_categorias = []
            todos_productos = Producto.objects.select_related("categoria").prefetch_related(
                "variantes",
                "grupos_opciones__opciones",
            ).filter(
                restaurante=restaurante
            )
            data_productos = [
                {
                    "id": p.id,
                    "nombre": p.nombre,
                    "descripcion": p.descripcion,
                    "precio": str(p.precio),
                    "en_oferta": p.en_oferta,
                    "porcentaje_descuento": p.porcentaje_descuento,
                    "precio_oferta": str(p.precio_oferta) if p.precio_oferta is not None else None,
                    "precio_efectivo": str(p.precio_efectivo),
                    "imagen": p.imagen.url if p.imagen else None,
                    "disponible": p.disponible,
                    "categoria": {
                        "id": p.categoria_id,
                        "nombre": p.categoria.nombre,
                        "activa": p.categoria.activa,
                    },
                    "fecha_creacion": p.fecha_creacion,
                    "destacado": p.destacado,
                    "orden": p.orden,
                    "variantes": ProductoVarianteSerializer(p.variantes.all(), many=True).data,
                    "grupos_opciones": GrupoOpcionesProductoSerializer(
                        p.grupos_opciones.all(), many=True
                    ).data,
                }
                for p in todos_productos
            ]
            ultimas_actualizaciones = BitacoraProducto.objects.filter(
                restaurante=restaurante
            ).order_by("-fecha")[:10]

            for categoria in categorias:
                productos = Producto.objects.filter(
                    categoria=categoria,
                    restaurante=restaurante,
                    disponible=True
                ).order_by("orden")

                data_categorias.append({
                    "id": categoria.id,
                    "nombre": categoria.nombre,
                    "productos": [
                        {
                            "id": p.id,
                            "nombre": p.nombre,
                            "descripcion": p.descripcion,
                            "precio": str(p.precio),
                            "en_oferta": p.en_oferta,
                            "porcentaje_descuento": p.porcentaje_descuento,
                            "precio_oferta": str(p.precio_oferta) if p.precio_oferta is not None else None,
                            "precio_efectivo": str(p.precio_efectivo),
                            "imagen": p.imagen.url if p.imagen else None,
                            "disponible": p.disponible,
                        }
                        for p in productos
                    ]
                })
            hoy = now().date()

            if restaurante.reservas_activas:
                reservas_hoy = Reserva.objects.filter(
                    restaurante=restaurante,
                    fecha=hoy
                ).count()
                reservas_pendientes = Reserva.objects.filter(
                    restaurante=restaurante,
                    estado="pendiente"
                ).count()
            else:
                reservas_hoy = 0
                reservas_pendientes = 0
            notificaciones_pendientes = Notificacion.objects.filter(
                restaurante=restaurante,
                leida=False
            ).count()

            return Response({
                "usuario": {
                    "id": request.user.id,
                    "username": request.user.username,
                    "rol": perfil.rol,
                },

                "restaurante": {
                    "id": restaurante.id,
                    "nombre_empresa": restaurante.nombre_empresa,
                    "logo": request.build_absolute_uri(restaurante.logo.url) if restaurante.logo else None,
                    "direccion": restaurante.direccion,
                    "telefono": restaurante.telefono,
                    "slug": restaurante.slug,
                    "activo": restaurante.activo,
                    "abierto": restaurante.abierto,
                    **serializar_estado_apertura(restaurante),
                    "imgen_principal": request.build_absolute_uri(restaurante.imgen_principal.url) if restaurante.imgen_principal else None,
                    "plan": serializar_plan_restaurante(restaurante),
                    "ml_habilitado": establecimiento_tiene_acceso_ml(restaurante),
                    **serializar_flags_restaurante(restaurante),
                },
                "cuenta_inactiva": not restaurante.activo,
                "mensaje_cuenta": (
                    "Cuenta inactiva. Contacta al soporte de Menly para reactivar tu cuenta."
                    if not restaurante.activo
                    else ""
                ),
                "resumen": {
                    "productos_disponibles": resumen["disponibles"],
                    "productos_no_disponibles": resumen["no_disponibles"],
                    "total_productos": resumen["total"],
                    "reservas_hoy": reservas_hoy,
                    "reservas_pendientes": reservas_pendientes,
                    "notificaciones_pendientes": notificaciones_pendientes,

                },
                "suscripcion": calcular_estado_suscripcion(restaurante),
                "categorias": data_categorias,
                "categorias_todas": [
                    {
                        "id": c.id,
                        "nombre": c.nombre,
                        "orden": c.orden,
                        "activa": c.activa,
                    }
                    for c in categorias_todas
                ],
                "productos":data_productos,
                "ultimas_actualizaciones": [
                    {
                        "id": b.id,
                        "accion": b.accion,
                        "producto": b.producto_nombre,
                        "descripcion": b.descripcion,
                        "fecha": b.fecha,
                    }
                    for b in ultimas_actualizaciones
                ]
            })


#PUBLICOS REQUESTS
@cache_control(public=True, max_age=300, stale_while_revalidate=60)
def menu_api(request, slug):
    restaurante = get_object_or_404(Restaurante, slug=slug)

    if not restaurante.activo:
        return JsonResponse(
            respuesta_publica_restaurante_inactivo(),
            status=status.HTTP_403_FORBIDDEN
        )

    cached_data = get_cached_menu(slug)
    if cached_data is not None:
        logger.info("Menu publico servido desde cache", extra={"slug": slug})
        return JsonResponse(cached_data, safe=False)

    variantes_activas = ProductoVariante.objects.filter(activo=True).order_by("orden", "id")
    opciones_disponibles = OpcionProducto.objects.filter(disponible=True).order_by("orden", "id")
    grupos_opciones = GrupoOpcionesProducto.objects.prefetch_related(
        Prefetch("opciones", queryset=opciones_disponibles)
    ).order_by("orden", "id")
    productos_disponibles = Producto.objects.filter(
        disponible=True
    ).prefetch_related(
        Prefetch("variantes", queryset=variantes_activas),
        Prefetch("grupos_opciones", queryset=grupos_opciones),
    ).order_by("orden", "id")

    categorias = Categoria.objects.filter(
        restaurante=restaurante,
        activa=True
    ).select_related("icono").prefetch_related(
        Prefetch("productos", queryset=productos_disponibles)
    )

    categorias_data = []

    for categoria in categorias:
        categorias_data.append({
            "id": categoria.id,
            "nombre": categoria.nombre,
            "icono": categoria.icono.clase_css if categoria.icono else None,
            "productos": [
                {
                    "id": p.id,
                    "nombre": p.nombre,
                    "descripcion": p.descripcion,
                    "precio": str(p.precio),
                    "en_oferta": p.en_oferta,
                    "porcentaje_descuento": p.porcentaje_descuento,
                    "precio_oferta": str(p.precio_oferta) if p.precio_oferta is not None else None,
                    "precio_efectivo": str(p.precio_efectivo),
                    "condiciones": p.condiciones,
                    "imagen": p.imagen.url if p.imagen else None,
                    "destacado": p.destacado,
                    "variantes": ProductoVarianteSerializer(p.variantes.all(), many=True).data,
                    "grupos_opciones": GrupoOpcionesProductoSerializer(
                        p.grupos_opciones.all(),
                        many=True,
                        context={"solo_opciones_disponibles": True},
                    ).data,
                }
                for p in categoria.productos.all()
            ]
        })

    data = {
        "restaurante": {
            "id": restaurante.id,
            "slug": restaurante.slug,
            "abierto": restaurante.abierto,
            "ml_habilitado": establecimiento_tiene_acceso_ml(restaurante),
            **serializar_estado_apertura(restaurante),
            **serializar_flags_restaurante(restaurante),
        },
        "categorias": categorias_data,
    }

    set_cached_menu(slug, data)
    logger.info("Menu publico cacheado", extra={"slug": slug})

    return JsonResponse(data)

class RestaurantePublicoDetalleView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        restaurante = get_object_or_404(
            Restaurante.objects.select_related("plan").prefetch_related("horarios", "metodos_pago", "imagenes"),
            slug=slug,
        )

        if not restaurante.activo:
            return Response(
                respuesta_publica_restaurante_inactivo(),
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = RestaurantePublicoDetalleSerializer(
            restaurante,
            context={"request": request}
        )
        response = Response(serializer.data)
        response["Cache-Control"] = "public, max-age=300, stale-while-revalidate=60"
        return response


class RespaldosRestauranteView(APIView):
    permission_classes = [IsAuthenticated, CanManageRespaldos]

    def get(self, request):
        perfil = get_perfil_activo(request)
        respaldos = RespaldoRestaurante.objects.filter(
            restaurante=perfil.restaurante
        ).order_by("-fecha_respaldo", "-id")

        return paginated_response(
            request,
            respaldos,
            lambda page: RespaldoRestauranteSerializer(page, many=True).data
        )

    @transaction.atomic
    def post(self, request):
        perfil = get_perfil_activo(request)
        restaurante = perfil.restaurante

        try:
            respaldo = RespaldoRestaurante.objects.create(
                restaurante=restaurante,
                responsable=perfil,
                nombre_responsable=perfil.user.get_full_name() or perfil.user.username,
                nombre_restaurante=restaurante.nombre_empresa,
                datos_json=construir_datos_respaldo(restaurante),
            )
        except Exception:
            return Response(
                {"error": "No se pudo crear el respaldo. Intenta nuevamente."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = RespaldoRestauranteSerializer(respaldo)
        return Response(serializer.data, status=status.HTTP_201_CREATED)




#PRODUCTOS MAS CLICKEADOS
class ProductoClickView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ProductoClickRateThrottle]

    def post(self, request, pk):
        try:
            producto = Producto.objects.get(id=pk, disponible=True)
        except Producto.DoesNotExist:
            return Response(
                {"error": "Producto no encontrado"},
                status=status.HTTP_404_NOT_FOUND
            )

        Producto.objects.filter(id=producto.id).update(clicks=F("clicks") + 1)

        return Response({"mensaje": "Click registrado"})

class ProductosMasClickeadosView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        perfil = request.user.perfil_restaurante
        restaurante = perfil.restaurante
        return Response(productos_mas_clickeados(restaurante))

class UltimoRespaldoRestauranteView(APIView):
    permission_classes = [IsAuthenticated, CanManageRespaldos]

    def get(self, request):
        perfil = get_perfil_activo(request)
        respaldo = RespaldoRestaurante.objects.filter(
            restaurante=perfil.restaurante
        ).first()

        if not respaldo:
            return Response({"ultimo_respaldo": None})

        return Response({
            "ultimo_respaldo": RespaldoRestauranteSerializer(respaldo).data
        })
