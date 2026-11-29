import re
from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from menu.models import (
    DocumentoLegal,
    RegistroConsentimiento,
    Restaurante,
    SolicitudDerechosDatos,
    UsuarioRestaurante,
)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PrivacidadCumplimientoTests(APITestCase):
    def setUp(self):
        self.restaurante = Restaurante.objects.create(
            nombre_empresa="Comercio Uno",
            rut="11.111.111-1",
            telefono="+56911111111",
            email_contacto="uno@example.com",
            direccion="Calle Uno 123",
            ciudad="Santiago",
            slug="comercio-uno",
            solicitudes_especiales_activas=True,
        )
        self.otro_restaurante = Restaurante.objects.create(
            nombre_empresa="Comercio Dos",
            telefono="+56922222222",
            email_contacto="dos@example.com",
            direccion="Calle Dos 456",
            ciudad="Valparaíso",
            slug="comercio-dos",
        )
        self.dueno = User.objects.create_user("dueno", password="ClaveSegura123!", email="dueno@example.com")
        self.otro_dueno = User.objects.create_user("otro", password="ClaveSegura123!", email="otro@example.com")
        UsuarioRestaurante.objects.create(user=self.dueno, restaurante=self.restaurante, rol="dueno")
        UsuarioRestaurante.objects.create(user=self.otro_dueno, restaurante=self.otro_restaurante, rol="dueno")
        self.politica = DocumentoLegal.objects.create(
            restaurante=self.restaurante,
            tipo=DocumentoLegal.TIPO_PRIVACIDAD,
            version="1.0",
            titulo="Política de privacidad",
            contenido="Contenido de prueba",
            publicado=True,
        )

    def test_documento_publico_solo_entrega_version_publicada_del_slug(self):
        DocumentoLegal.objects.create(
            restaurante=self.restaurante,
            tipo=DocumentoLegal.TIPO_PRIVACIDAD,
            version="2.0",
            titulo="Borrador",
            contenido="No público",
            publicado=False,
        )
        response = self.client.get(
            reverse("documento-legal-publico", args=[self.restaurante.slug, "privacidad"])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["version"], "1.0")
        self.assertEqual(response.data["responsable"]["nombre"], "Comercio Uno")

    def test_formulario_con_politica_exige_constancia_y_registra_evidencia_minimizada(self):
        url = reverse("crear-solicitud-especial-publica", args=[self.restaurante.slug])
        payload = {
            "nombre": "Ana",
            "apellido": "Pérez",
            "fecha_evento": (timezone.localdate() + timedelta(days=10)).isoformat(),
            "telefono_contacto": "+56933333333",
            "email_contacto": "ana@example.com",
            "descripcion_solicitud": "Evento familiar",
        }
        rejected = self.client.post(url, payload, format="json")
        self.assertEqual(rejected.status_code, 400)

        accepted = self.client.post(url, {**payload, "acepta_privacidad": True}, format="json")
        self.assertEqual(accepted.status_code, 201)
        registro = RegistroConsentimiento.objects.get(restaurante=self.restaurante)
        self.assertEqual(registro.documento_privacidad_version, "1.0")
        self.assertEqual(registro.base_juridica, RegistroConsentimiento.BASE_EJECUCION)
        self.assertEqual(len(registro.titular_hash), 64)
        self.assertNotIn("ana@example.com", registro.titular_hash)

    def test_solicitud_derechos_requiere_control_del_correo(self):
        url = reverse("solicitud-derechos-datos-publica", args=[self.restaurante.slug])
        response = self.client.post(url, {
            "tipo": "acceso",
            "nombre": "Ana Pérez",
            "email": "ana@example.com",
            "detalle": "Quiero conocer mis datos",
            "acepta_privacidad": True,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        solicitud = SolicitudDerechosDatos.objects.get(pk=response.data["id"])
        self.assertEqual(solicitud.estado, "pendiente_verificacion")
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r"/privacidad/verificar/(\d+)/([^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        verify = self.client.post(
            reverse("verificar-solicitud-derechos-datos", args=[match.group(1), match.group(2)])
        )
        self.assertEqual(verify.status_code, 200)
        solicitud.refresh_from_db()
        self.assertEqual(solicitud.estado, "recibida")
        self.assertIsNotNone(solicitud.verificada_en)
        self.assertIsNotNone(solicitud.plazo_respuesta_en)

    def test_panel_aisla_solicitudes_de_otro_comercio(self):
        SolicitudDerechosDatos.objects.create(
            restaurante=self.restaurante, tipo="acceso", nombre="Uno", email="uno@persona.cl",
            estado="recibida", token_verificacion_hash="a" * 64, token_expira_en=timezone.now(),
        )
        SolicitudDerechosDatos.objects.create(
            restaurante=self.otro_restaurante, tipo="acceso", nombre="Dos", email="dos@persona.cl",
            estado="recibida", token_verificacion_hash="b" * 64, token_expira_en=timezone.now(),
        )
        self.client.force_authenticate(self.dueno)
        response = self.client.get(reverse("derechos-datos-gestion"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["email"], "uno@persona.cl")

    def test_no_puede_modificar_documento_de_otro_tenant(self):
        documento_ajeno = DocumentoLegal.objects.create(
            restaurante=self.otro_restaurante, tipo="terminos", version="1.0",
            titulo="Términos", contenido="Texto", publicado=False,
        )
        self.client.force_authenticate(self.dueno)
        response = self.client.patch(
            reverse("documento-legal-gestion-detalle", args=[documento_ajeno.id]),
            {"publicado": True}, format="json",
        )
        self.assertEqual(response.status_code, 404)
        documento_ajeno.refresh_from_db()
        self.assertFalse(documento_ajeno.publicado)

    def test_version_publicada_es_inmutable(self):
        self.client.force_authenticate(self.dueno)
        response = self.client.patch(
            reverse("documento-legal-gestion-detalle", args=[self.politica.id]),
            {"contenido": "Texto alterado"}, format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.politica.refresh_from_db()
        self.assertEqual(self.politica.contenido, "Contenido de prueba")
