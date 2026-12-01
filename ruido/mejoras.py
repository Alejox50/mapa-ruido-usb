"""
Mejoras opcionales del mapa de ruido. Todo lo nuevo vive en este archivo:
no modifica models.py, procesamiento.py ni las vistas originales.

  - api_subir:      sube mediciones reales (CSV) y recalcula los resúmenes
  - api_recalcular: vuelve a calcular ResumenHorario con procesar()
  - api_exportar:   descarga ResumenHorario en CSV
  - api_alertas:    pisos sobre el límite durante varias horas seguidas
  - api_plantilla:  CSV de ejemplo con el formato esperado
"""
import csv
import io
from datetime import timedelta

import pandas as pd
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import Medicion, PuntoMedicion, ResumenHorario
from .procesamiento import procesar
from .views import leq_energetico, limite_para

TAMANO_MAX = 10 * 1024 * 1024      # 10 MB por archivo
NIVEL_MIN, NIVEL_MAX = 20, 140     # dB(A) plausibles; fuera de esto se descarta
COLUMNAS = ["piso", "numero", "fecha_hora", "nivel_db"]


def _error(texto, status=400):
    return JsonResponse({"error": texto}, status=status)


@require_POST
def api_subir(request):
    """
    Recibe un CSV con columnas: piso, numero, fecha_hora, nivel_db.
    Las horas que toca el archivo se reemplazan completas (para ese punto):
    así una hora nunca mezcla datos sintéticos con datos reales.
    """
    archivo = request.FILES.get("archivo")
    if archivo is None:
        return _error("No se recibió ningún archivo.")
    if archivo.size > TAMANO_MAX:
        return _error("El archivo supera los 10 MB.")
    if not PuntoMedicion.objects.exists():
        return _error("Aún no existen los puntos. Corre primero: python manage.py crear_puntos")

    # Leer el texto (UTF-8, o Latin-1 si viene de Excel en Windows)
    crudo = archivo.read()
    try:
        texto = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = crudo.decode("latin-1")
    if not texto.strip():
        return _error("El archivo está vacío.")

    # Excel en español guarda con ';'; si no, se asume ','
    primera = texto.splitlines()[0]
    sep = ";" if primera.count(";") > primera.count(",") else ","
    try:
        df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str)
    except Exception:
        return _error("No pude leer el archivo. Debe ser un CSV.")

    df.columns = [str(c).strip().lower() for c in df.columns]
    faltan = [c for c in COLUMNAS if c not in df.columns]
    if faltan:
        return _error("El archivo debe tener las columnas " + ", ".join(COLUMNAS)
                      + " (faltan: " + ", ".join(faltan) + ").")

    # Limpiar y validar
    try:
        df["piso"] = pd.to_numeric(df["piso"], errors="coerce")
        df["numero"] = pd.to_numeric(df["numero"], errors="coerce")
        df["nivel_db"] = pd.to_numeric(
            df["nivel_db"].str.strip().str.replace(",", ".", regex=False), errors="coerce")
        texto_fecha = df["fecha_hora"].str.strip()
        fechas = pd.to_datetime(texto_fecha, errors="coerce", format="ISO8601")
        no_iso = fechas.isna()
        if no_iso.any():  # p. ej. 16/11/2026 10:00 (día primero, como en Colombia)
            fechas = fechas.fillna(pd.to_datetime(texto_fecha.where(no_iso),
                                                  errors="coerce", dayfirst=True))
        df["fecha_hora"] = fechas
        if df["fecha_hora"].dt.tz is None:
            df["fecha_hora"] = df["fecha_hora"].dt.tz_localize(
                settings.TIME_ZONE, ambiguous="NaT", nonexistent="NaT")
        else:
            df["fecha_hora"] = df["fecha_hora"].dt.tz_convert(settings.TIME_ZONE)
    except Exception:
        return _error("No pude interpretar las fechas. Usa un formato como 2026-11-16 10:00 "
                      "o 16/11/2026 10:00, sin mezclar zonas horarias.")

    total = len(df)
    valido = (df["piso"].between(1, 6) & df["numero"].between(1, 6)
              & df["fecha_hora"].notna()
              & df["nivel_db"].between(NIVEL_MIN, NIVEL_MAX))
    df = df[valido].copy()
    if df.empty:
        return _error("Ninguna fila es válida. Revisa piso (1-6), numero (1-6), "
                      f"fecha_hora y nivel_db ({NIVEL_MIN}-{NIVEL_MAX} dB).")
    df["piso"] = df["piso"].astype(int)
    df["numero"] = df["numero"].astype(int)

    puntos = {(p.piso, p.numero): p for p in PuntoMedicion.objects.all()}
    nuevas, reemplazadas = [], 0

    with transaction.atomic():
        for (piso, numero), g in df.groupby(["piso", "numero"]):
            punto = puntos.get((piso, numero))
            if punto is None:
                continue
            inicio = g["fecha_hora"].min().floor("h")
            fin = g["fecha_hora"].max().floor("h") + pd.Timedelta(hours=1)
            reemplazadas += Medicion.objects.filter(
                punto=punto,
                fecha_hora__gte=inicio.to_pydatetime(),
                fecha_hora__lt=fin.to_pydatetime(),
            ).delete()[0]
            nuevas += [
                Medicion(punto=punto, fecha_hora=t.to_pydatetime(), nivel_db=round(float(n), 1))
                for t, n in zip(g["fecha_hora"], g["nivel_db"])
            ]
        Medicion.objects.bulk_create(nuevas, batch_size=5000)
        resumenes = procesar()

    return JsonResponse({
        "insertadas": len(nuevas),
        "reemplazadas": reemplazadas,
        "descartadas": total - len(nuevas),
        "resumenes": resumenes,
    })


@require_POST
def api_recalcular(request):
    return JsonResponse({"resumenes": procesar()})


@require_GET
def api_exportar(request):
    """CSV del resumen horario. ?excel=1 usa ';' y coma decimal (Excel en español)."""
    excel = request.GET.get("excel") == "1"
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="resumen_horario.csv"'
    resp.write("\ufeff")  # BOM: Excel respeta las tildes
    w = csv.writer(resp, delimiter=";" if excel else ",")

    def num(v, dec):
        s = f"{v:.{dec}f}"
        return s.replace(".", ",") if excel else s

    w.writerow(["piso", "punto", "x_m", "hora", "leq_dba", "maximo_dba", "p90_dba"])
    qs = (ResumenHorario.objects.select_related("punto")
          .order_by("hora", "punto__piso", "punto__numero"))
    for r in qs.iterator():
        w.writerow([r.punto.piso, r.punto.numero, num(r.punto.x_m, 2),
                    timezone.localtime(r.hora).strftime("%Y-%m-%d %H:%M"),
                    num(r.leq, 1), num(r.maximo, 1), num(r.p90, 1)])
    return resp


def _cerrar_racha(alertas, piso, racha, minimo):
    if len(racha) >= minimo:
        fin = racha[-1][0] + timedelta(hours=1)
        alertas.append({
            "piso": piso,
            "desde": racha[0][0].strftime("%d/%m %H:%M"),
            "hasta": fin.strftime("%d/%m %H:%M"),
            "horas": len(racha),
            "leq_max": round(max(n for _, n in racha), 1),
        })


@require_GET
def api_alertas(request):
    """Rachas de horas consecutivas en que el Leq de un piso supera el límite."""
    try:
        minimo = max(1, int(request.GET.get("horas", 3)))
    except ValueError:
        minimo = 3

    por_piso = {}
    for piso, hora, leq in ResumenHorario.objects.values_list("punto__piso", "hora", "leq"):
        por_piso.setdefault(piso, {}).setdefault(hora, []).append(leq)

    alertas = []
    for piso in sorted(por_piso):
        racha, previa = [], None
        for hora in sorted(por_piso[piso]):
            local = timezone.localtime(hora)
            nivel = leq_energetico(por_piso[piso][hora])
            excede = nivel > limite_para(local)
            sigue = previa is not None and hora - previa == timedelta(hours=1)
            if excede and sigue and racha:
                racha.append((local, nivel))
            else:
                _cerrar_racha(alertas, piso, racha, minimo)
                racha = [(local, nivel)] if excede else []
            previa = hora
        _cerrar_racha(alertas, piso, racha, minimo)

    return JsonResponse({"horas_minimas": minimo, "alertas": alertas})


@require_GET
def api_plantilla(request):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="plantilla_mediciones.csv"'
    resp.write("\ufeffpiso,numero,fecha_hora,nivel_db\n"
               "1,1,2026-11-16 10:00,62.4\n"
               "1,1,2026-11-16 10:05,61.8\n"
               "3,4,2026-11-16 12:00,71.3\n")
    return resp
