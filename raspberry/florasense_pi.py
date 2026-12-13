"""
FloraSense - Script de la Raspberry Pi 4 (placa GrovePi)

Que hace:
  1. Lee los sensores cada INTERVALO segundos.
  2. Decide sola si regar (bomba en D7) y si encender la luz de cultivo (D6),
     segun el perfil de la especie elegida en la app.
  3. Sube el estado actual a Firebase (Realtime Database) y registra eventos
     (riegos, LED, tanque bajo) para el historial de la app.

El control funciona aunque no haya internet: si Firebase falla, la maceta
sigue regando y manejando la luz con el ultimo perfil conocido.

Si se ejecuta en un PC sin GrovePi, entra en MODO SIMULADO y genera datos
falsos, para poder probar la app sin la maqueta.
"""

import math
import random
import time

import requests

# =====================================================================
# CONFIGURACION
# =====================================================================

ID_MACETA = "FS-01"   # Debe coincidir con lo que se escribe en la app

# URL de la Realtime Database (Configuracion del proyecto en Firebase).
# Ejemplo: "https://florasense-1234-default-rtdb.firebaseio.com"
# Si se deja vacio, el script funciona solo por consola (sin subir datos).
FIREBASE_URL = "https://florasense-proyect2-default-rtdb.firebaseio.com/"
FIREBASE_AUTH = ""    # Opcional: token o secreto de la base de datos

INTERVALO = 10        # Segundos entre cada lectura

# --- Puertos GrovePi ---
PIN_LUZ = 0           # A0  LDR
PIN_NIVEL = 1         # A1  Sensor de nivel de agua
PIN_SUELO = 2         # A2  Higrometro
PIN_DHT = 4           # D4  DHT11
PIN_BOMBA = 7         # D7  Rele 1 (minibomba)
PIN_LED = 6           # D6  LED (luz de cultivo)
DHT_TIPO = 0          # 0 = DHT11 (azul), 1 = DHT22 (blanco)
RELE_ENCENDIDO = 1    # Cambiar a 0 si los reles se activan con LOW

# --- Calibracion (valores crudos 0-1023, medirlos con calibrar.py) ---
SUELO_SECO = 1023     # Lectura con el higrometro al aire / tierra seca
SUELO_MOJADO = 350    # Lectura con la tierra recien regada
NIVEL_VACIO = 0       # Lectura con el tanque vacio
NIVEL_LLENO = 600     # Lectura con el tanque lleno

# --- Riego ---
DURACION_RIEGO = 2         # Segundos que se enciende la bomba (pulso corto)
ESPERA_ENTRE_RIEGOS = 120   # Segundos minimos entre riegos (deja que el agua baje)
TANQUE_MINIMO = 15          # % bajo el cual NO se riega (protege la bomba)
TANQUE_BAJO = 25            # % bajo el cual se avisa en la app

# --- Luz de cultivo ---
HORA_LED_INICIO = 7         # La luz de apoyo solo funciona de dia
HORA_LED_FIN = 21

# Perfiles por defecto. Se suben a Firebase la primera vez, y desde ahi
# se leen de Firebase (se pueden editar en la consola).
# luz_min esta en % de la lectura del LDR (0 = oscuro, 100 = mucha luz).
ESPECIES = {
    "monstera": {
        "nombre": "Costilla de Adán", "cientifico": "Monstera deliciosa",
        "suelo_min": 40, "suelo_max": 70,
        "temp_min": 18, "temp_max": 27,
        "hum_min": 50, "hum_max": 70,
        "luz_min": 60,
    },
    "poto": {
        "nombre": "Poto", "cientifico": "Epipremnum aureum",
        "suelo_min": 35, "suelo_max": 65,
        "temp_min": 15, "temp_max": 29,
        "hum_min": 40, "hum_max": 70,
        "luz_min": 30,
    },
    "lirio": {
        "nombre": "Lirio de la paz", "cientifico": "Spathiphyllum",
        "suelo_min": 50, "suelo_max": 75,
        "temp_min": 18, "temp_max": 27,
        "hum_min": 50, "hum_max": 80,
        "luz_min": 60,
    },
}
ESPECIE_POR_DEFECTO = "monstera"

# =====================================================================
# HARDWARE (real o simulado)
# =====================================================================

import sys
from pathlib import Path

# Usar la libreria GrovePi de esta carpeta (la compatible con el firmware 1.4.0)
sys.path.insert(0, str(Path.home() / "GrovePi/Software/Python"))

try:
    import grovepipi as grovepi
    SIMULADO = False
except ImportError:
    grovepi = None
    SIMULADO = True


class Hardware:
    """Encapsula la placa GrovePi. En modo simulado inventa valores."""

    def __init__(self):
        # Estado interno de la simulacion
        self._sim_suelo = 55.0
        self._sim_tanque = 80.0
        self._sim_t0 = time.time()
        self.crudo = "simulado"
        self._ultimo_dht = None

        if not SIMULADO:
            grovepi.pinMode(PIN_BOMBA, "OUTPUT")
            grovepi.pinMode(PIN_LED, "OUTPUT")
        self.rele(PIN_BOMBA, False)
        self.rele(PIN_LED, False)

    # ---------- lecturas ----------
    def analogico(self, pin):
        """Lee un pin analogico. Descarta valores imposibles (la GrovePi
        devuelve 65535 o -1 cuando falla la comunicacion) y reintenta."""
        if SIMULADO:
            return None
        for _ in range(3):
            try:
                valor = grovepi.analogRead(pin)
                if valor is not None and 0 <= valor <= 1023:
                    return valor
            except (IOError, TypeError):
                pass
            time.sleep(0.1)
        return None

    def dht(self):
        """Devuelve (temperatura, humedad) o (None, None) si falla."""
        if SIMULADO:
            minutos = (time.time() - self._sim_t0) / 60
            return 22 + 3 * math.sin(minutos / 5), 55 + random.uniform(-3, 3)
        for _ in range(3):
            try:
                temp, hum = grovepi.dht(PIN_DHT, DHT_TIPO)
                if (not math.isnan(temp) and not math.isnan(hum)
                        and 0 < temp < 60 and 0 < hum <= 100):
                    self._ultimo_dht = (temp, hum, time.time())
                    return temp, hum
            except (IOError, TypeError, ValueError):
                pass
            time.sleep(1)   # el DHT11 necesita ~1 s entre lecturas
        # Si falla, usa la ultima lectura buena (si tiene menos de 2 minutos)
        if self._ultimo_dht and time.time() - self._ultimo_dht[2] < 120:
            return self._ultimo_dht[0], self._ultimo_dht[1]
        return None, None

    def leer(self):
        """Lee todos los sensores y los devuelve ya convertidos a %."""
        if SIMULADO:
            temp, hum = self.dht()
            self._sim_suelo = max(0, self._sim_suelo - random.uniform(0.5, 2))
            minutos = (time.time() - self._sim_t0) / 60
            luz = 50 + 40 * math.sin(minutos / 3)
            return {
                "suelo": round(self._sim_suelo),
                "luz": round(max(0, min(100, luz))),
                "tanque": round(self._sim_tanque),
                "temperatura": round(temp, 1),
                "humedad_aire": round(hum),
            }

        # Primero los analogicos, con pausas cortas; el DHT11 al final,
        # porque su lectura es lenta y puede dejar ocupado el bus I2C.
        crudo_luz = self.analogico(PIN_LUZ)
        time.sleep(0.05)
        crudo_nivel = self.analogico(PIN_NIVEL)
        time.sleep(0.05)
        crudo_suelo = self.analogico(PIN_SUELO)
        time.sleep(0.05)
        temp, hum = self.dht()

        # Valores crudos, para revisar la calibracion en la consola
        self.crudo = f"A0={crudo_luz} A1={crudo_nivel} A2={crudo_suelo}"
        return {
            "suelo": porcentaje(crudo_suelo, SUELO_SECO, SUELO_MOJADO),
            "luz": porcentaje(crudo_luz, 0, 1023),
            "tanque": porcentaje(crudo_nivel, NIVEL_VACIO, NIVEL_LLENO),
            "temperatura": round(temp, 1) if temp is not None else None,
            "humedad_aire": round(hum) if hum is not None else None,
        }

    # ---------- actuadores ----------
    def rele(self, pin, encender):
        if SIMULADO:
            return
        valor = RELE_ENCENDIDO if encender else 1 - RELE_ENCENDIDO
        try:
            grovepi.digitalWrite(pin, valor)
        except IOError:
            print(f"[!] No se pudo escribir en el rele D{pin}")

    def regar(self):
        """Pulso corto de la bomba."""
        self.rele(PIN_BOMBA, True)
        time.sleep(DURACION_RIEGO)
        self.rele(PIN_BOMBA, False)
        if SIMULADO:
            self._sim_suelo = min(100, self._sim_suelo + 25)
            self._sim_tanque = max(0, self._sim_tanque - 12)

    def apagar_todo(self):
        self.rele(PIN_BOMBA, False)
        self.rele(PIN_LED, False)


def porcentaje(valor, valor_0, valor_100):
    """Convierte una lectura cruda a 0-100 % segun la calibracion.
    Funciona aunque el sensor sea 'al reves' (valor_0 > valor_100)."""
    if valor is None or valor_0 == valor_100:
        return None
    pct = (valor - valor_0) / (valor_100 - valor_0) * 100
    return round(max(0, min(100, pct)))


# =====================================================================
# FIREBASE (Realtime Database por REST)
# =====================================================================

class Firebase:
    def __init__(self, url, auth=""):
        self.url = url.rstrip("/")
        self.auth = auth
        self.activo = bool(url)

    def _pedir(self, metodo, ruta, datos=None):
        if not self.activo:
            return None
        params = {"auth": self.auth} if self.auth else {}
        try:
            r = requests.request(metodo, f"{self.url}/{ruta}.json",
                                 json=datos, params=params, timeout=8)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"[!] Firebase no disponible ({e.__class__.__name__}). Sigo en local.")
            return None

    def leer(self, ruta):
        return self._pedir("GET", ruta)

    def guardar(self, ruta, datos):       # reemplaza
        return self._pedir("PUT", ruta, datos)

    def actualizar(self, ruta, datos):    # mezcla campos
        return self._pedir("PATCH", ruta, datos)

    def agregar(self, ruta, datos):       # agrega con id automatico
        return self._pedir("POST", ruta, datos)


# =====================================================================
# LOGICA PRINCIPAL
# =====================================================================

class Maceta:
    def __init__(self):
        self.hw = Hardware()
        self.fb = Firebase(FIREBASE_URL, FIREBASE_AUTH)
        self.base = f"macetas/{ID_MACETA}"

        self.especie = ESPECIE_POR_DEFECTO
        self.perfil = ESPECIES[ESPECIE_POR_DEFECTO]
        self.led = False
        self.ultimo_riego = 0
        self.aviso_tanque = False     # ya se aviso que el tanque esta bajo
        self.aviso_bloqueo = False    # ya se aviso que no se pudo regar

    def preparar_firebase(self):
        """Sube los perfiles de especies y la configuracion inicial si no existen."""
        if not self.fb.activo:
            return
        if self.fb.leer("especies") is None:
            self.fb.guardar("especies", ESPECIES)
        if self.fb.leer(f"{self.base}/config") is None:
            self.fb.guardar(f"{self.base}/config", {"especie": ESPECIE_POR_DEFECTO})

    def cargar_perfil(self):
        """Lee la especie elegida en la app. Si no hay conexion, usa la ultima."""
        config = self.fb.leer(f"{self.base}/config")
        if config and config.get("especie"):
            especie = config["especie"]
            perfil = self.fb.leer(f"especies/{especie}") or ESPECIES.get(especie)
            if perfil:
                if especie != self.especie:
                    self.evento("especie", f"Perfil cambiado a {perfil.get('nombre', especie)}")
                self.especie, self.perfil = especie, perfil

    def evento(self, tipo, mensaje):
        print(f"    -> {mensaje}")
        self.fb.agregar(f"{self.base}/eventos",
                        {"tipo": tipo, "mensaje": mensaje, "hora": int(time.time())})

    def controlar_luz(self, luz):
        hora = time.localtime().tm_hour
        de_dia = HORA_LED_INICIO <= hora < HORA_LED_FIN
        debe_encender = luz is not None and de_dia and luz < self.perfil["luz_min"]

        if debe_encender != self.led:
            self.led = debe_encender
            self.hw.rele(PIN_LED, self.led)
            if self.led:
                self.evento("led_on", f"Luz de cultivo encendida (luz {luz} %)")
            else:
                self.evento("led_off", "Luz de cultivo apagada")

    def controlar_riego(self, suelo, tanque):
        if suelo is None or suelo >= self.perfil["suelo_min"]:
            self.aviso_bloqueo = False
            return False

        if tanque is not None and tanque < TANQUE_MINIMO:
            if not self.aviso_bloqueo:
                self.evento("riego_bloqueado",
                            f"Riego bloqueado: tanque al {tanque} %, recargar")
                self.aviso_bloqueo = True
            return False

        if time.time() - self.ultimo_riego < ESPERA_ENTRE_RIEGOS:
            return False

        self.hw.regar()
        self.ultimo_riego = time.time()
        self.evento("riego", f"Riego automático (suelo en {suelo} %)")
        return True

    def revisar_tanque(self, tanque):
        if tanque is None:
            return
        if tanque < TANQUE_BAJO and not self.aviso_tanque:
            self.evento("tanque_bajo", f"Tanque bajo: {tanque} % disponible")
            self.aviso_tanque = True
        elif tanque >= TANQUE_BAJO + 5 and self.aviso_tanque:
            self.evento("tanque_ok", "Tanque recargado")
            self.aviso_tanque = False

    def ciclo(self):
        self.cargar_perfil()
        datos = self.hw.leer()

        self.controlar_luz(datos["luz"])
        self.controlar_riego(datos["suelo"], datos["tanque"])
        self.revisar_tanque(datos["tanque"])

        estado = {
            **datos,
            "led": self.led,
            "ultimo_riego": int(self.ultimo_riego) or None,
            "actualizado": int(time.time()),
            "simulado": SIMULADO,
        }
        self.fb.guardar(f"{self.base}/estado", estado)

        print(f"[{time.strftime('%H:%M:%S')}] suelo={datos['suelo']}% "
              f"luz={datos['luz']}% tanque={datos['tanque']}% "
              f"T={datos['temperatura']}C HR={datos['humedad_aire']}% "
              f"LED={'ON' if self.led else 'OFF'}  [{self.hw.crudo}]")

    def ejecutar(self):
        print(f"FloraSense {ID_MACETA} | {'SIMULADO' if SIMULADO else 'GrovePi'} | "
              f"Firebase {'activo' if self.fb.activo else 'desactivado'}")
        self.preparar_firebase()
        try:
            while True:
                try:
                    self.ciclo()
                except Exception as e:  # un error puntual no debe detener la maceta
                    print(f"[!] Error en el ciclo: {e}")
                time.sleep(INTERVALO)
        except KeyboardInterrupt:
            print("\nDeteniendo...")
        finally:
            self.hw.apagar_todo()


if __name__ == "__main__":
    Maceta().ejecutar()
