"""
Muestra las lecturas crudas (0-1023) de los sensores analogicos cada segundo.
Sirve para obtener los valores de calibracion de florasense_pi.py:

  - Higrometro (A2): anotar la lectura con la tierra seca (SUELO_SECO)
    y recien regada (SUELO_MOJADO).
  - Nivel de agua (A1): anotar la lectura con el tanque vacio (NIVEL_VACIO)
    y lleno (NIVEL_LLENO).

Ctrl + C para salir.
"""
import time
import grovepipi as grovepi

PINES = {"LDR (A0)": 0, "Nivel agua (A1)": 1, "Higrometro (A2)": 2}

while True:
    try:
        lecturas = "  |  ".join(f"{n}: {grovepi.analogRead(p):4d}" for n, p in PINES.items())
        print(lecturas)
    except IOError:
        print("Error de lectura")
    time.sleep(1)
