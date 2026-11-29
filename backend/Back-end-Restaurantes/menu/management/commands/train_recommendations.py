from django.core.management.base import BaseCommand, CommandError

from menu.models import Restaurante
from menu.services.ml_access import (
    establecimiento_tiene_acceso_ml,
    establecimientos_con_acceso_ml,
    invalidar_artefactos_de_establecimientos_sin_acceso,
)
from menu.services.recomendaciones import entrenar_recomendaciones


class Command(BaseCommand):
    help = "Entrena KNN de productos complementarios y lo almacena temporalmente en cache/Redis."

    def add_arguments(self, parser):
        parser.add_argument("--restaurant", help="Slug del restaurante; omitir para procesar todos los activos.")

    def handle(self, *args, **options):
        invalidar_artefactos_de_establecimientos_sin_acceso()
        if options.get("restaurant"):
            restaurante = Restaurante.objects.select_related("plan").filter(slug=options["restaurant"]).first()
            if not restaurante:
                raise CommandError("Restaurante no encontrado.")
            if not establecimiento_tiene_acceso_ml(restaurante):
                raise CommandError("El restaurante no tiene un plan Full Pro activo.")
            restaurantes = [restaurante]
        else:
            restaurantes = establecimientos_con_acceso_ml(
                Restaurante.objects.order_by("id")
            ).iterator()
        for restaurante in restaurantes:
            resultado = entrenar_recomendaciones(restaurante)
            evaluacion = resultado.get("evaluation", {})
            self.stdout.write(
                f"{restaurante.slug}: mode={resultado['mode']} "
                f"orders={resultado['valid_orders']} examples={resultado['training_examples']} "
                f"evaluation={evaluacion}"
            )
        self.stdout.write(self.style.SUCCESS("Entrenamiento de recomendaciones completado."))
