from django.test import SimpleTestCase

from core.redis_security import validate_production_redis_url


class ProductionRedisSecurityTests(SimpleTestCase):
    def test_permite_host_interno_render_expresamente_autorizado(self):
        result = validate_production_redis_url(
            "redis://default:secret@red-abc123def456:6379",
            running_on_render=True,
            allow_render_internal=True,
            allowed_internal_hosts=["red-abc123def456"],
        )

        self.assertEqual(result, "render_internal")

    def test_rechaza_host_interno_sin_autorizacion_explicita(self):
        with self.assertRaisesMessage(ValueError, "expresamente autorizado"):
            validate_production_redis_url(
                "redis://red-abc123def456:6379",
                running_on_render=True,
                allow_render_internal=False,
                allowed_internal_hosts=["red-abc123def456"],
            )

    def test_rechaza_redis_externo_sin_tls_aunque_figure_en_allowlist(self):
        with self.assertRaisesMessage(ValueError, "expresamente autorizado"):
            validate_production_redis_url(
                "redis://cache.example.com:6379",
                running_on_render=True,
                allow_render_internal=True,
                allowed_internal_hosts=["cache.example.com"],
            )

    def test_rechaza_hostname_que_imita_un_host_interno(self):
        with self.assertRaisesMessage(ValueError, "expresamente autorizado"):
            validate_production_redis_url(
                "redis://red-abc123.evil.example:6379",
                running_on_render=True,
                allow_render_internal=True,
                allowed_internal_hosts=["red-abc123.evil.example"],
            )

    def test_permite_rediss_externo_y_rechaza_desactivar_certificado(self):
        result = validate_production_redis_url(
            "rediss://default:secret@oregon-kv.render.com:6379",
            running_on_render=False,
            allow_render_internal=False,
            allowed_internal_hosts=[],
        )
        self.assertEqual(result, "external_tls")

        with self.assertRaisesMessage(ValueError, "certificado TLS"):
            validate_production_redis_url(
                "rediss://default:secret@oregon-kv.render.com:6379?ssl_cert_reqs=none",
                running_on_render=False,
                allow_render_internal=False,
                allowed_internal_hosts=[],
            )
