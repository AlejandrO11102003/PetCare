
#!/usr/bin/env python3

import csv
import subprocess
import time
import os
from datetime import datetime
from collections import defaultdict

# Configuración
INTERVALO = 1
DURACION = 15

script_dir = os.path.dirname(os.path.abspath(__file__))
carpeta_evidencias = os.path.join(script_dir, "..", "evidencias")
carpeta_evidencias = os.path.normpath(carpeta_evidencias)

os.makedirs(carpeta_evidencias, exist_ok=True)

fecha = datetime.now().strftime("%Y%m%d_%H%M%S")
archivo = os.path.join(
    carpeta_evidencias,
    f"recursos_docker_{fecha}.csv"
)

campos = [
    "fecha_hora",
    "contenedor",
    "cpu_pct",
    "memoria_usada_mb",
    "memoria_limite_mb",
    "memoria_pct",
    "red_recibida_mb",
    "red_enviada_mb"
]

# Métricas numéricas
metricas = [
    "cpu_pct",
    "memoria_usada_mb",
    "memoria_limite_mb",
    "memoria_pct",
    "red_recibida_mb",
    "red_enviada_mb"
]


def convertir_memoria(valor):

    valor = valor.strip()

    unidades = {
        "KiB": 1 / 1024,
        "MiB": 1,
        "GiB": 1024,
        "B": 1 / (1024 * 1024)
    }

    for unidad, factor in unidades.items():

        if valor.endswith(unidad):
            numero = float(valor[:-len(unidad)].strip())
            return numero * factor

    return 0


def convertir_red(valor):

    valor = valor.strip()

    unidades = {
        "kB": 1 / 1024,
        "MB": 1,
        "GB": 1024,
        "B": 1 / (1024 * 1024)
    }

    for unidad, factor in unidades.items():

        if valor.endswith(unidad):
            numero = float(valor[:-len(unidad)].strip())
            return numero * factor

    return 0


def obtener_metricas():

    resultado = subprocess.run(
        [
            "docker", "stats",
            "--no-stream",
            "--format",
            "{{.Name}};{{.CPUPerc}};{{.MemUsage}};{{.MemPerc}};{{.NetIO}}"
        ],
        capture_output=True,
        text=True,
        check=True
    )

    registros = []

    for linea in resultado.stdout.strip().splitlines():

        partes = linea.split(";")

        if len(partes) != 5:
            continue

        nombre, cpu, memoria, mem_pct, red = partes

        try:

            mem_usada, mem_limite = memoria.split("/")
            red_rx, red_tx = red.split("/")

            registros.append({
                "fecha_hora": datetime.now().isoformat(
                    timespec="seconds"
                ),
                "contenedor": nombre,
                "cpu_pct": float(cpu.replace("%", "")),
                "memoria_usada_mb": round(
                    convertir_memoria(mem_usada), 2
                ),
                "memoria_limite_mb": round(
                    convertir_memoria(mem_limite), 2
                ),
                "memoria_pct": float(
                    mem_pct.replace("%", "")
                ),
                "red_recibida_mb": round(
                    convertir_red(red_rx), 4
                ),
                "red_enviada_mb": round(
                    convertir_red(red_tx), 4
                )
            })

        except (ValueError, IndexError):
            continue

    return registros


def mostrar_estadisticas(registros):

    # Agrupar registros por contenedor
    datos = defaultdict(list)

    for registro in registros:
        datos[registro["contenedor"]].append(registro)

    print("\n" + "=" * 75)
    print("ESTADÍSTICAS FINALES DEL MONITOREO DE DOCKER")
    print("=" * 75)

    if not datos:
        print("No se registraron datos para calcular estadísticas.")
        return

    for contenedor, muestras in datos.items():

        print(f"\nCONTENEDOR: {contenedor}")
        print("-" * 75)

        print(
            f"{'MÉTRICA':<25}"
            f"{'PROMEDIO':>15}"
            f"{'MÍNIMO':>15}"
            f"{'MÁXIMO':>15}"
        )

        print("-" * 75)

        for metrica in metricas:

            valores = [
                registro[metrica]
                for registro in muestras
            ]

            promedio = sum(valores) / len(valores)
            minimo = min(valores)
            maximo = max(valores)

            print(
                f"{metrica:<25}"
                f"{promedio:>15.4f}"
                f"{minimo:>15.4f}"
                f"{maximo:>15.4f}"
            )

        print(f"\nTotal de muestras: {len(muestras)}")

    print("\n" + "=" * 75)


# Ejecución del monitor

print("Iniciando monitoreo de Docker...")
print(f"Duración: {DURACION} segundos")
print(f"Intervalo: {INTERVALO} segundo(s)")

inicio = time.monotonic()

# Almacenar todos los registros para calcular estadísticas
todos_los_registros = []

with open(
    archivo,
    "w",
    newline="",
    encoding="utf-8-sig"
) as f:

    writer = csv.DictWriter(f, fieldnames=campos)
    writer.writeheader()

    while time.monotonic() - inicio < DURACION:

        try:

            registros = obtener_metricas()

            writer.writerows(registros)
            f.flush()

            # Guardar registros en memoria
            todos_los_registros.extend(registros)

            print(
                f"Registrados {len(registros)} contenedores"
            )

        except subprocess.CalledProcessError as e:

            print(f"Error ejecutando Docker: {e}")

        time.sleep(INTERVALO)


print("\nMonitoreo finalizado.")
print(f"CSV generado: {archivo}")

# Mostrar estadísticas al finalizar
mostrar_estadisticas(todos_los_registros)
