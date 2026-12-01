import numpy as np
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from ruido.models import PuntoMedicion, Medicion

X_CAFE = 25.11       # posición de la cafetería en la línea (m)
PISO_CAFE = 3
ALTURA_PISO = 3.5    # m


def sumar_db(*niveles):
    """Suma energética de niveles en dB."""
    return 10 * np.log10(sum(10 ** (n / 10) for n in niveles))


def nivel(punto, t):
    h = t.hour
    laboral = t.weekday() < 6 and 7 <= h < 21      # lunes a sábado, 7-21 h
    pico = 4 if h in (7, 8, 12, 13, 17, 18) else 0

    # 1) Calle: entra por x = 0 y por los pisos bajos
    d_calle = 5 + punto.x_m + ALTURA_PISO * (punto.piso - 1)
    calle = 75 + pico - 20 * np.log10(d_calle)

    # 2) Fondo del edificio
    fondo = 45 if laboral else 32

    # 3) Cafetería (piso 3)
    if laboral:
        saltos = abs(punto.piso - PISO_CAFE)
        dz = ALTURA_PISO * saltos
        d = max(np.hypot(punto.x_m - X_CAFE, dz), 1.0)
        perdida_losa = 0 if saltos == 0 else 10 + 3 * (saltos - 1)
        almuerzo = 5 if 12 <= h <= 14 else 0
        cafe = 72 + almuerzo - 20 * np.log10(d) - perdida_losa
    else:
        cafe = 0

    # Suma energética + variación aleatoria
    return float(sumar_db(calle, fondo, cafe) + np.random.normal(0, 2))


class Command(BaseCommand):
    help = "Genera mediciones sintéticas cada 5 minutos"

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=7)
        parser.add_argument("--semilla", type=int, default=42)
        parser.add_argument("--limpiar", action="store_true")

    def handle(self, *args, **o):
        np.random.seed(o["semilla"])
        if o["limpiar"]:
            Medicion.objects.all().delete()

        ahora = timezone.localtime(timezone.now()).replace(minute=0, second=0, microsecond=0)
        inicio = ahora - timedelta(days=o["dias"])
        pasos = o["dias"] * 24 * 12

        lote = []
        for p in PuntoMedicion.objects.all():
            for i in range(pasos):
                t = inicio + timedelta(minutes=5 * i)
                lote.append(Medicion(punto=p, fecha_hora=t, nivel_db=round(nivel(p, t), 1)))
                if len(lote) >= 5000:
                    Medicion.objects.bulk_create(lote)
                    lote = []
        if lote:
            Medicion.objects.bulk_create(lote)

        self.stdout.write(self.style.SUCCESS(f"Mediciones: {Medicion.objects.count()}"))