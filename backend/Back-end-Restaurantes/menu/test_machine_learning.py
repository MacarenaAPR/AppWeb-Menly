"""Pruebas con datos simulados; no representan resultados históricos de Menly."""

import json
import os
import subprocess
import sys
import tempfile
from io import StringIO
from unittest.mock import patch
from datetime import timedelta

from django.contrib.auth.models import User
from django.conf import settings
from django.core.cache import cache, caches
from django.core.cache.backends.locmem import LocMemCache
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from menu.models import Categoria, PedidoWhatsApp, Plan, Producto, Restaurante, UsuarioRestaurante
from menu.services.ml_cache import (
    get_ml_artifact,
    recommendation_artifact_key,
    segmentation_artifact_key,
    set_ml_artifact,
)
from menu.services.recomendaciones import entrenar_recomendaciones, recomendar_ids
from menu.services.segmentacion_clientes import entrenar_segmentacion


class UnavailableCache(LocMemCache):
    def get(self, key, default=None, version=None):
        raise ConnectionError("Redis simulado no disponible")

    def set(self, key, value, timeout=None, version=None):
        raise ConnectionError("Redis simulado no disponible")


@override_settings(
    CACHES={
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "ml-tests"},
        "ml_file": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "ml-artifact-tests"},
    },
    ML_REDIS_CACHE_CONFIGURED=False,
    IS_PRODUCTION=False,
    ML_RECOMMENDATION_MIN_ORDERS=3,
    ML_SEGMENTATION_MIN_CUSTOMERS=4,
)
class MachineLearningTests(APITestCase):
    def setUp(self):
        cache.clear()
        caches["ml_file"].clear()
        self.plan_basico, _ = Plan.objects.update_or_create(
            slug="basico", defaults={"nombre": "Básico", "activo": True}
        )
        self.plan_pro, _ = Plan.objects.update_or_create(
            slug="pro", defaults={"nombre": "Pro", "activo": True}
        )
        self.plan_full, _ = Plan.objects.update_or_create(
            slug="full_pro", defaults={"nombre": "Full Pro", "activo": True}
        )
        self.restaurante = Restaurante.objects.create(
            nombre_empresa="ML Uno", telefono="+56910000000", email_contacto="ml1@example.com",
            direccion="Uno 1", ciudad="Santiago", slug="ml-uno", plan=self.plan_full,
        )
        self.otro = Restaurante.objects.create(
            nombre_empresa="ML Dos", telefono="+56920000000", email_contacto="ml2@example.com",
            direccion="Dos 2", ciudad="Santiago", slug="ml-dos", plan=self.plan_full,
        )
        self.categoria = Categoria.objects.create(restaurante=self.restaurante, nombre="Comida", orden=1)
        self.otra_categoria = Categoria.objects.create(restaurante=self.otro, nombre="Comida", orden=1)
        self.a = Producto.objects.create(restaurante=self.restaurante, categoria=self.categoria, nombre="A", precio=1000, orden=1)
        self.b = Producto.objects.create(restaurante=self.restaurante, categoria=self.categoria, nombre="B", precio=2000, orden=2)
        self.c = Producto.objects.create(restaurante=self.restaurante, categoria=self.categoria, nombre="C", precio=3000, orden=3)
        self.ajeno = Producto.objects.create(restaurante=self.otro, categoria=self.otra_categoria, nombre="Ajeno", precio=4000, orden=1)
        self.user = User.objects.create_user("ml-owner", password="ClaveML123!")
        UsuarioRestaurante.objects.create(user=self.user, restaurante=self.restaurante, rol="dueno")

    def _pedido(self, restaurante, numero, telefono, productos, total=5000, estado=PedidoWhatsApp.ESTADO_ENTREGADO, dias=0):
        pedido = PedidoWhatsApp.objects.create(
            restaurante=restaurante, numero_pedido=numero, nombre_cliente="Cliente simulado",
            telefono_cliente=telefono, tipo_entrega=PedidoWhatsApp.TIPO_RETIRO_LOCAL,
            productos_snapshot=[{"producto_id": producto.id, "cantidad": 1} for producto in productos],
            total=total, estado=estado, mensaje_whatsapp_generado="simulado",
            whatsapp_destino=restaurante.telefono,
        )
        if dias:
            PedidoWhatsApp.objects.filter(pk=pedido.pk).update(fecha_creacion=timezone.now() - timedelta(days=dias))
            pedido.refresh_from_db()
        return pedido

    def test_knn_aprende_complemento_con_holdout_y_excluye_no_disponibles(self):
        for numero in range(1, 7):
            self._pedido(self.restaurante, numero, f"+5691000{numero:04d}", [self.a, self.b])
        self.c.disponible = False
        self.c.save(update_fields=["disponible"])
        resultado = entrenar_recomendaciones(self.restaurante)
        self.assertEqual(resultado["mode"], "knn")
        self.assertTrue(resultado["evaluation"]["evaluated"])
        prediccion = recomendar_ids(self.restaurante, [self.a.id])
        self.assertTrue(prediccion["is_ml"])
        self.assertIn(self.b.id, prediccion["ids"])
        self.assertNotIn(self.a.id, prediccion["ids"])
        self.assertNotIn(self.c.id, prediccion["ids"])
        self.b.disponible = False
        self.b.save(update_fields=["disponible"])
        actualizada = recomendar_ids(self.restaurante, [self.a.id])
        self.assertNotIn(self.b.id, actualizada["ids"])

    def test_sin_historial_usa_popularidad_y_no_la_presenta_como_ml(self):
        self.a.clicks = 20
        self.a.save(update_fields=["clicks"])
        resultado = entrenar_recomendaciones(self.restaurante)
        self.assertEqual(resultado["mode"], "popular")
        recomendacion = recomendar_ids(self.restaurante, [])
        self.assertFalse(recomendacion["is_ml"])
        self.assertEqual(recomendacion["source"], "popular")
        self.assertEqual(recomendacion["ids"][0], self.a.id)

    def test_endpoint_publico_aisla_tenant_y_no_expone_clientes(self):
        entrenar_recomendaciones(self.restaurante)
        url = reverse("recomendaciones-productos-publicas", args=[self.restaurante.slug])
        invalido = self.client.get(url, {"products": str(self.ajeno.id)})
        self.assertEqual(invalido.status_code, 400)
        response = self.client.get(url, {"products": str(self.a.id)})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(item["id"] != self.ajeno.id for item in response.data["products"]))
        self.assertNotIn("telefono", str(response.data).lower())
        self.assertNotIn("email", str(response.data).lower())

    def test_kmeans_rfm_genera_agregados_y_metricas_sin_pii(self):
        numero = 1
        perfiles = [
            ("+56911111111", 1, 2, 8000),
            ("+56922222222", 2, 5, 12000),
            ("+56933333333", 3, 10, 20000),
            ("+56944444444", 4, 30, 7000),
            ("+56955555555", 5, 60, 25000),
            ("+56966666666", 2, 90, 5000),
        ]
        for telefono, frecuencia, dias, monto in perfiles:
            for repeticion in range(frecuencia):
                self._pedido(self.restaurante, numero, telefono, [self.a], total=monto, dias=dias + repeticion)
                numero += 1
        resultado = entrenar_segmentacion(self.restaurante)
        self.assertEqual(resultado["status"], "ready")
        self.assertEqual(resultado["customer_count"], 6)
        self.assertGreaterEqual(len(resultado["evaluation"]["candidates"]), 1)
        self.assertEqual(sum(s["customer_count"] for s in resultado["segments"]), 6)
        serializado = str(resultado)
        self.assertNotIn("+569", serializado)
        self.assertNotIn("cliente", serializado.lower())

    def test_segmentacion_endpoint_es_privada_y_multitenant(self):
        self._pedido(self.restaurante, 1, "+56911111111", [self.a])
        entrenar_segmentacion(self.restaurante)
        url = reverse("segmentacion-clientes")
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_authenticate(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["customer_count"], 1)
        self.assertEqual(response.data["status"], "insufficient_data")
        self.assertNotIn("tenant_id", response.data)

    def test_basico_y_pro_bloquean_knn_kmeans_y_servicios_directos(self):
        recommendation_url = reverse("recomendaciones-productos-publicas", args=[self.restaurante.slug])
        segmentation_url = reverse("segmentacion-clientes")
        self.client.force_authenticate(self.user)

        for plan in (self.plan_basico, self.plan_pro):
            self.restaurante.plan = plan
            self.restaurante.save(update_fields=["plan"])
            recommendation_response = self.client.get(recommendation_url)
            segmentation_response = self.client.get(segmentation_url)
            self.assertEqual(recommendation_response.status_code, 403)
            self.assertEqual(segmentation_response.status_code, 403)
            self.assertNotIn("products", recommendation_response.data)
            self.assertNotIn("segments", segmentation_response.data)
            with self.assertRaises(PermissionDenied):
                entrenar_recomendaciones(self.restaurante)
            with self.assertRaises(PermissionDenied):
                entrenar_segmentacion(self.restaurante)

    def test_downgrade_revoca_acceso_e_invalida_artefactos(self):
        entrenar_recomendaciones(self.restaurante)
        entrenar_segmentacion(self.restaurante)
        self.assertIsNotNone(get_ml_artifact(recommendation_artifact_key(self.restaurante.id)))
        self.assertIsNotNone(get_ml_artifact(segmentation_artifact_key(self.restaurante.id)))

        self.restaurante.plan = self.plan_pro
        self.restaurante.save(update_fields=["plan"])

        self.assertIsNone(get_ml_artifact(recommendation_artifact_key(self.restaurante.id)))
        self.assertIsNone(get_ml_artifact(segmentation_artifact_key(self.restaurante.id)))
        self.assertEqual(
            self.client.get(reverse("recomendaciones-productos-publicas", args=[self.restaurante.slug])).status_code,
            403,
        )

    def test_plan_full_pro_inactivo_revoca_acceso(self):
        entrenar_recomendaciones(self.restaurante)
        self.plan_full.activo = False
        self.plan_full.save(update_fields=["activo"])
        self.assertIsNone(get_ml_artifact(recommendation_artifact_key(self.restaurante.id)))
        self.assertEqual(
            self.client.get(reverse("recomendaciones-productos-publicas", args=[self.restaurante.slug])).status_code,
            403,
        )

    def test_flags_publicos_reflejan_acceso_full_pro(self):
        url = reverse("restaurante-publico-detalle", args=[self.restaurante.slug])
        self.assertTrue(self.client.get(url).data["ml_habilitado"])
        self.client.force_authenticate(self.user)
        self.assertTrue(self.client.get(reverse("mi-restaurante")).data["restaurante"]["ml_habilitado"])
        self.restaurante.plan = self.plan_basico
        self.restaurante.save(update_fields=["plan"])
        self.client.force_authenticate(user=None)
        self.assertFalse(self.client.get(url).data["ml_habilitado"])
        self.client.force_authenticate(self.user)
        self.assertFalse(self.client.get(reverse("mi-restaurante")).data["restaurante"]["ml_habilitado"])

    def test_comandos_entrenan_solo_full_pro_activos(self):
        basico = Restaurante.objects.create(
            nombre_empresa="Básico", telefono="+56930000000", email_contacto="basic@example.com",
            direccion="Tres 3", ciudad="Santiago", slug="ml-basico", plan=self.plan_basico,
        )
        Restaurante.objects.create(
            nombre_empresa="Pro", telefono="+56940000000", email_contacto="pro@example.com",
            direccion="Cuatro 4", ciudad="Santiago", slug="ml-pro", plan=self.plan_pro,
        )
        Restaurante.objects.create(
            nombre_empresa="Full inactivo", telefono="+56950000000", email_contacto="off@example.com",
            direccion="Cinco 5", ciudad="Santiago", slug="ml-full-inactivo", plan=self.plan_full, activo=False,
        )
        recommendation_result = {
            "mode": "popular", "valid_orders": 0, "training_examples": 0, "evaluation": {},
        }
        segmentation_result = {
            "status": "insufficient_data", "customer_count": 0, "order_count": 0, "evaluation": {},
        }
        set_ml_artifact(recommendation_artifact_key(basico.id), {"tenant_id": basico.id}, timeout=300)
        set_ml_artifact(segmentation_artifact_key(basico.id), {"tenant_id": basico.id}, timeout=300)
        with patch(
            "menu.management.commands.train_recommendations.entrenar_recomendaciones",
            return_value=recommendation_result,
        ) as recommendation_mock:
            call_command("train_recommendations", stdout=StringIO())
        with patch(
            "menu.management.commands.segment_customers.entrenar_segmentacion",
            return_value=segmentation_result,
        ) as segmentation_mock:
            call_command("segment_customers", stdout=StringIO())

        expected_ids = {self.restaurante.id, self.otro.id}
        self.assertEqual({call.args[0].id for call in recommendation_mock.call_args_list}, expected_ids)
        self.assertEqual({call.args[0].id for call in segmentation_mock.call_args_list}, expected_ids)
        self.assertIsNone(get_ml_artifact(recommendation_artifact_key(basico.id)))
        self.assertIsNone(get_ml_artifact(segmentation_artifact_key(basico.id)))


class MachineLearningCrossProcessCacheTests(SimpleTestCase):
    """Comprueba que FileBasedCache comparte artefactos entre procesos reales."""

    def test_file_cache_recupera_recomendacion_y_segmentacion_en_otro_proceso(self):
        with tempfile.TemporaryDirectory(prefix="menly-ml-cache-") as cache_dir:
            environment = os.environ.copy()
            environment.update({
                "DJANGO_SETTINGS_MODULE": "core.settings",
                "ENVIRONMENT": "development",
                "DEBUG": "True",
                "REDIS_URL": "",
                "ML_FILE_CACHE_LOCATION": cache_dir,
                "SECRET_KEY": settings.SECRET_KEY,
            })
            writer = """
import django
django.setup()
from menu.services.ml_cache import set_ml_artifact
set_ml_artifact('menu:ml:recommendations:v1:501', {'tenant_id': 501, 'mode': 'knn'}, 300)
set_ml_artifact('menu:ml:customer-segments:v1:501', {'tenant_id': 501, 'status': 'ready', 'customer_count': 7}, 300)
"""
            reader = """
import json
import django
django.setup()
from menu.services.ml_cache import get_ml_artifact
print(json.dumps({
    'recommendation': get_ml_artifact('menu:ml:recommendations:v1:501'),
    'segmentation': get_ml_artifact('menu:ml:customer-segments:v1:501'),
}))
"""
            subprocess.run(
                [sys.executable, "-c", writer],
                cwd=settings.BASE_DIR,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )
            completed = subprocess.run(
                [sys.executable, "-c", reader],
                cwd=settings.BASE_DIR,
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )
            recovered = json.loads(completed.stdout.strip().splitlines()[-1])
            self.assertEqual(recovered["recommendation"]["tenant_id"], 501)
            self.assertEqual(recovered["recommendation"]["mode"], "knn")
            self.assertEqual(recovered["segmentation"]["tenant_id"], 501)
            self.assertEqual(recovered["segmentation"]["customer_count"], 7)

    @override_settings(
        CACHES={
            "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "fallback-default"},
            "ml_redis": {"BACKEND": "menu.test_machine_learning.UnavailableCache", "LOCATION": "redis-down"},
            "ml_file": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "fallback-file"},
        },
        ML_REDIS_CACHE_CONFIGURED=True,
        IS_PRODUCTION=False,
    )
    def test_redis_no_disponible_usa_fallback_ml_sin_afectar_cache_default(self):
        artifact = {"tenant_id": 700, "status": "ready"}
        with self.assertLogs("menu.services.ml_cache", level="WARNING"):
            self.assertTrue(set_ml_artifact("menu:ml:test:700", artifact, timeout=120))
            self.assertEqual(get_ml_artifact("menu:ml:test:700"), artifact)
        cache.set("general", "intacto", timeout=120)
        self.assertEqual(cache.get("general"), "intacto")

    @override_settings(
        CACHES={
            "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "production-default"},
            "ml_redis": {"BACKEND": "menu.test_machine_learning.UnavailableCache", "LOCATION": "production-redis-down"},
        },
        ML_REDIS_CACHE_CONFIGURED=True,
        IS_PRODUCTION=True,
        IS_TESTING=False,
    )
    def test_produccion_no_degrada_a_cache_de_archivos(self):
        with self.assertRaises(ConnectionError):
            get_ml_artifact("menu:ml:test:production")
