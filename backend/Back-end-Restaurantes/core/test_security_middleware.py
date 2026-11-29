from django.conf import settings
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from core.security_middleware import ProductionSecurityHeadersMiddleware


class ProductionSecurityHeadersMiddlewareTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/")

    def test_politica_configurada_no_autoriza_cdn_tipograficos(self):
        policy = settings.CONTENT_SECURITY_POLICY

        self.assertIn("script-src 'self'", policy)
        self.assertIn("script-src-attr 'none'", policy)
        self.assertNotIn("'unsafe-eval'", policy)
        self.assertNotIn("fonts.googleapis.com", policy)
        self.assertNotIn("fonts.gstatic.com", policy)
        self.assertNotIn("cdnjs.cloudflare.com", policy)

    @override_settings(
        CONTENT_SECURITY_POLICY=(
            "default-src 'self'; script-src 'self'; script-src-attr 'none'; "
            "style-src 'self' 'unsafe-inline'; font-src 'self' data:"
        )
    )
    def test_agrega_una_politica_csp_sin_cdn_tipograficos(self):
        middleware = ProductionSecurityHeadersMiddleware(
            lambda request: HttpResponse("ok")
        )

        response = middleware(self.request)

        policy = response["Content-Security-Policy"]
        self.assertIn("script-src 'self'", policy)
        self.assertIn("script-src-attr 'none'", policy)
        self.assertNotIn("fonts.googleapis.com", policy)
        self.assertNotIn("cdnjs.cloudflare.com", policy)

    @override_settings(CONTENT_SECURITY_POLICY="default-src 'self'")
    def test_no_duplica_ni_sobrescribe_una_csp_preexistente(self):
        def response_with_csp(request):
            response = HttpResponse("ok")
            response["Content-Security-Policy"] = "default-src 'none'"
            return response

        middleware = ProductionSecurityHeadersMiddleware(response_with_csp)

        response = middleware(self.request)

        self.assertEqual(response["Content-Security-Policy"], "default-src 'none'")
