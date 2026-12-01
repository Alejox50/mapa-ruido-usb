# Mapa de ruido: bloque de 6 pisos, USB Salento

Proyecto del curso Control de ruido. Aplicación Django que muestra el nivel sonoro
equivalente (Leq) en 36 puntos (6 pisos x 6 puntos en línea).

Los datos incluidos son **sintéticos**, generados con un modelo simplificado de
propagación (calle, ruido de fondo y cafetería en el piso 3). No son mediciones reales.

## Funciones

- Mapa de calor del Leq por posición y piso.
- Leq por piso comparado con el límite (65 dB de día, 55 dB de noche).
- Serie horaria por punto.
- Carga de mediciones reales en CSV (`piso,numero,fecha_hora,nivel_db`).
- Exportación a CSV y alertas por horas seguidas sobre el límite.

## Cómo correrlo

Requiere Python 3.12 o superior.

```bash
python -m venv venv
venv\Scripts\activate        # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py crear_puntos
python manage.py generar_datos --dias 7
python manage.py procesar
python manage.py runserver
```

Abrir http://127.0.0.1:8000/. Pruebas: `python manage.py test ruido`.

## Advertencia

Solo para uso local: `DEBUG=True` y las rutas para subir y recalcular datos no
piden autenticación. No desplegar así en un servidor público.
