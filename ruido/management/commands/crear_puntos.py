from django.core.management.base import BaseCommand
from ruido.models import PuntoMedicion

SEPARACION = 8.37
ALTURA_PISO = 2.94


class Command(BaseCommand):
    help = "Crea los 36 puntos: 6 pisos x 6 puntos en línea"

    def handle(self, *args, **opts):
        for piso in range(1, 7):
            for n in range(1, 7):
                PuntoMedicion.objects.update_or_create(
                    piso=piso, numero=n,
                    defaults={
                        "x_m": round((n - 1) * SEPARACION, 2),
                        "y_m": 0.0,
                        "z_m": round((piso - 1) * ALTURA_PISO, 2),
                        "es_cafeteria": piso == 3,
                    },
                )
        self.stdout.write(self.style.SUCCESS("36 puntos listos"))