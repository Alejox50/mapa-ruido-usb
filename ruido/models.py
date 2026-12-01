from django.db import models


class PuntoMedicion(models.Model):
    piso = models.PositiveSmallIntegerField()
    numero = models.PositiveSmallIntegerField()
    x_m = models.FloatField()
    y_m = models.FloatField(default=0)
    z_m = models.FloatField(default=0)
    es_cafeteria = models.BooleanField(default=False)

    class Meta:
        unique_together = ("piso", "numero")
        ordering = ["piso", "numero"]

    def __str__(self):
        return f"Piso {self.piso} - P{self.numero}"


class Medicion(models.Model):
    punto = models.ForeignKey(PuntoMedicion, on_delete=models.CASCADE)
    fecha_hora = models.DateTimeField(db_index=True)
    nivel_db = models.FloatField()

    class Meta:
        indexes = [models.Index(fields=["punto", "fecha_hora"])]


class ResumenHorario(models.Model):
    punto = models.ForeignKey(PuntoMedicion, on_delete=models.CASCADE)
    hora = models.DateTimeField(db_index=True)
    leq = models.FloatField()
    maximo = models.FloatField()
    p90 = models.FloatField()

    class Meta:
        unique_together = ("punto", "hora")