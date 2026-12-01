from django.core.management.base import BaseCommand
from ruido.procesamiento import procesar


class Command(BaseCommand):
    help = "Calcula el resumen horario (Leq, máximo, P90)"

    def handle(self, *args, **opts):
        n = procesar()
        self.stdout.write(self.style.SUCCESS(f"Resúmenes creados: {n}"))