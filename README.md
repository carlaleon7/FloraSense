# FloraSense

Prototipo IoT para monitorear una planta de interior. El controlador funciona en una Raspberry Pi 4 con una placa GrovePi: lee sensores, controla automáticamente el riego y la luz, y comunica el estado de la maceta con Firebase Realtime Database.

Este repositorio contiene el módulo de Raspberry Pi y su manual de usuario.

## Contenido del repositorio

```text
FloraSense/
├── README.md
└── raspberry/
    ├── calibrar_sensores.py
    ├── florasense_pi.py
    ├── manual_de_usuario.pdf
    └── requirements.txt
```

- **`florasense_pi.py`**: programa principal del controlador.
- **`calibrar_sensores.py`**: muestra las lecturas crudas de los sensores analógicos para apoyar su calibración.
- **`requirements.txt`**: dependencias de Python.
- **`manual_de_usuario.pdf`**: guía de preparación y uso de la maceta y la aplicación.

## Requisitos

- Raspberry Pi 4 con Raspberry Pi OS.
- Python 3.
- Placa GrovePi.
- Sensores y actuadores compatibles.
- Conexión a internet para comunicarse con Firebase.

## Conexiones del prototipo

| Componente | Puerto GrovePi |
|---|---|
| Sensor de luz LDR | A0 |
| Sensor de nivel de agua | A1 |
| Higrómetro de suelo | A2 |
| Sensor DHT11 | D4 |
| Relé de la bomba | D7 |
| Relé de la luz | D6 |

## Instalación de GrovePi

Abre una terminal en la Raspberry Pi e instala las herramientas necesarias:

```bash
sudo apt update
sudo apt install git python3 python3-pip python3-venv -y
```

Clona GrovePi dentro de la carpeta personal del usuario:

```bash
cd ~
git clone https://github.com/DexterInd/GrovePi.git
```

El controlador FloraSense busca la biblioteca GrovePi en `~/GrovePi/Software/Python` y la importa con el nombre `grovepipi`. Para preparar la biblioteca como espera el programa:

```bash
cd ~/GrovePi/Software/Python
mv grovepi.py grovepipi.py
```

Este cambio de nombre corresponde a la configuración usada por el código de FloraSense.

## Instalación de dependencias

Desde la carpeta raíz del repositorio FloraSense, crea un entorno de Python e instala las dependencias:

```bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r raspberry/requirements.txt
```

## Configuración de Firebase

El controlador se comunica con Firebase Realtime Database mediante solicitudes HTTP REST.

La URL configurada actualmente es:

```text
https://florasense-proyect2-default-rtdb.firebaseio.com/
```

La variable `FIREBASE_AUTH` está vacía. La configuración actual de la base de datos permite lectura y escritura públicas, por lo que el prototipo no envía un token de autenticación.

Con estas reglas, otras personas podrían consultar o modificar los datos. Esta configuración corresponde al prototipo de demostración; si cambian las reglas de Firebase, puede ser necesario configurar autenticación en el programa.

## Ejecución del controlador

Desde la carpeta raíz del repositorio, activa el entorno e inicia el programa:

```bash
source .venv/bin/activate
python raspberry/florasense_pi.py
```

El programa toma lecturas periódicas, controla el riego y la luz según el perfil de la especie y publica el estado y los eventos en Firebase. Para detenerlo, presiona `Ctrl + C`.

## Calibración de sensores

Con la placa GrovePi conectada, ejecuta el calibrador desde la carpeta raíz:

```bash
source .venv/bin/activate
python raspberry/calibrar_sensores.py
```

El programa muestra las lecturas de los sensores analógicos. El equipo técnico puede usar esos valores para ajustar los parámetros de calibración definidos en `florasense_pi.py`.

Para salir del calibrador, presiona `Ctrl + C`.

## Modo simulado

Si `florasense_pi.py` no puede importar la biblioteca GrovePi, puede iniciarse en modo simulado. En ese modo genera lecturas de ejemplo y no controla los componentes físicos.

El modo simulado sirve para observar el funcionamiento general del programa sin la placa GrovePi. En la consola se indica si el programa se inició como simulado o con GrovePi.

## Manual de usuario

El [manual de usuario](raspberry/manual_de_usuario.pdf) explica cómo preparar la maceta, conectar la aplicación, elegir una especie, interpretar los avisos y resolver problemas frecuentes.

## Equipo

- Ayleen Humire Calle
- Carla León Flores
- Constanza Serrano Chura
- Fernanda Tobar Tapia