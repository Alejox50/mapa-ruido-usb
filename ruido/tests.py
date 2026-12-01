import numpy as np
import pandas as pd
from django.test import TestCase

from ruido.management.commands.generar_datos import sumar_db
from ruido.procesamiento import leq


class PruebasRuido(TestCase):
    def test_suma_energetica(self):
        # Dos fuentes de 60 dB dan unos 63 dB
        self.assertAlmostEqual(float(sumar_db(60, 60)), 63.01, places=2)

    def test_leq_constante(self):
        # El Leq de una serie constante es esa misma constante
        serie = pd.Series([55.0, 55.0, 55.0])
        self.assertAlmostEqual(float(leq(serie)), 55.0, places=6)

    def test_atenuacion_distancia(self):
        # Al duplicar la distancia bajan unos 6 dB
        diferencia = 20 * np.log10(2)
        self.assertAlmostEqual(diferencia, 6.02, places=2)