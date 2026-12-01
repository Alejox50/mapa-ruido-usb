import numpy as np
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import ResumenHorario


def limite_para(hora_local):
    clave = "dia" if 7 <= hora_local.hour < 21 else "noche"
    return settings.LIMITE_DB[clave]


def leq_energetico(valores):
    v = np.array(valores)
    return float(10 * np.log10(np.mean(10 ** (v / 10))))


def index(request):
    return render(request, "ruido/index.html")


def api_horas(request):
    horas = (ResumenHorario.objects.order_by("hora")
             .values_list("hora", flat=True).distinct())
    salida = []
    for h in horas:
        local = timezone.localtime(h)
        salida.append({"valor": local.isoformat(),
                       "texto": local.strftime("%d/%m %H:%M")})
    return JsonResponse(salida, safe=False)


def api_mapa(request):
    hora = parse_datetime(request.GET.get("hora", ""))
    if hora is None:
        return JsonResponse({"error": "hora inválida"}, status=400)

    qs = (ResumenHorario.objects.filter(hora=hora)
          .select_related("punto")
          .order_by("punto__piso", "punto__numero"))
    puntos = [{"piso": r.punto.piso, "numero": r.punto.numero,
               "x": r.punto.x_m, "leq": round(r.leq, 1)} for r in qs]

    por_piso = {}
    for p in puntos:
        por_piso.setdefault(p["piso"], []).append(p["leq"])
    leq_piso = [{"piso": k, "leq": round(leq_energetico(v), 1)}
                for k, v in sorted(por_piso.items())]

    return JsonResponse({
        "puntos": puntos,
        "leq_piso": leq_piso,
        "limite": limite_para(timezone.localtime(hora)),
    })


def api_serie(request):
    piso = int(request.GET.get("piso", 1))
    qs = (ResumenHorario.objects.filter(punto__piso=piso)
          .select_related("punto").order_by("punto__numero", "hora"))
    series = {}
    for r in qs:
        s = series.setdefault(r.punto.numero, {"numero": r.punto.numero,
                                               "horas": [], "leq": []})
        s["horas"].append(timezone.localtime(r.hora).strftime("%Y-%m-%d %H:%M"))
        s["leq"].append(round(r.leq, 1))
    return JsonResponse({"piso": piso, "series": list(series.values())})