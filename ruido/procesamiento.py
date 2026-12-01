import numpy as np
import pandas as pd
from ruido.models import Medicion, ResumenHorario


def leq(serie):
    """Nivel equivalente: promedio energético en dB."""
    return 10 * np.log10(np.mean(10 ** (serie / 10)))


def procesar():
    datos = Medicion.objects.values("punto_id", "fecha_hora", "nivel_db")
    df = pd.DataFrame(list(datos))
    if df.empty:
        return 0

    df["hora"] = df["fecha_hora"].dt.tz_convert("America/Bogota").dt.floor("h")
    resumen = (
        df.groupby(["punto_id", "hora"])["nivel_db"]
        .agg(leq=leq, maximo="max", p90=lambda s: s.quantile(0.9))
        .reset_index()
    )

    ResumenHorario.objects.all().delete()
    objetos = [
        ResumenHorario(
            punto_id=int(f.punto_id),
            hora=f.hora.to_pydatetime(),
            leq=float(f.leq),
            maximo=float(f.maximo),
            p90=float(f.p90),
        )
        for f in resumen.itertuples()
    ]
    ResumenHorario.objects.bulk_create(objetos, batch_size=5000)
    return len(objetos)