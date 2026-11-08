import wave
import numpy as np
from Rutas import BASE

# Configuración
ARCHIVO_BASE = str(BASE/"sound/loop_5.wav")
RPM_BASE = 2000  # Las RPM a las que grabaste tu archivo original
SAMPLE_RATE = 44100

# Las 10 frecuencias que quieres generar automáticamente
RPMS_OBJETIVO = [
    3000,
    3200,
    3400,
    3600,
    3800,  # Tramo bajo-medio
    4000,
    4200,
    4400,
    4600,
    4800,  # Tramo medio
    5000,
    5200,
    5400,
    5600,
    5800,  # Tramo medio-alto
    6000,
    6200,
    6400,
    6600,
    6800,  # Tramo alto
    7000,
    7200,
    7400,
    7600,
    7800,  # Zona de potencia
    8000,
    8200,
    8400,
    8600,
    8800,  # Línea roja / Corte
]


def guardar_wav(ruta, array_datos, sample_rate):
  """Guarda un array de NumPy (mono o estéreo de 16-bit) como archivo WAV

  utilizando únicamente el módulo estándar 'wave' de Python.
  """
  is_stereo = array_datos.ndim == 2
  num_channels = 2 if is_stereo else 1

  with wave.open(ruta, "w") as wf:
    wf.setnchannels(num_channels)
    wf.setsampwidth(2)  # 16 bits (-16)
    wf.setframerate(sample_rate)

    if is_stereo:
      # Entrelazar canales izquierdo y derecho para el formato WAV estándar
      interleaved = np.empty(
          (array_datos.shape[0] * 2,), dtype=array_datos.dtype
      )
      interleaved[0::2] = array_datos[:, 0]
      interleaved[1::2] = array_datos[:, 1]
      wf.writeframes(interleaved.tobytes())
    else:
      wf.writeframes(array_datos.tobytes())


def main():
  # 1. Leer el archivo WAV base usando el módulo wave
  try:
    with wave.open(ARCHIVO_BASE, "rb") as wf:
      sr = wf.getframerate()
      n_channels = wf.getnchannels()
      samp_width = wf.getsampwidth()
      n_frames = wf.getnframes()
      audio_bytes = wf.readframes(n_frames)
  except FileNotFoundError:
    print(
        f"No se encuentra el archivo '{ARCHIVO_BASE}'"
    )
    return

  # Convertir bytes a array de NumPy de 16 bits
  if samp_width != 2:
    print("El archivo WAV debe ser de 16-bit PCM.")
    return

  array_orig = np.frombuffer(audio_bytes, dtype=np.int16)
  if n_channels == 2:
    array_orig = array_orig.reshape((-1, 2))

  print(f"Procesando banco de motores a partir de '{ARCHIVO_BASE}'...")

  # 2. Generar cada una de las frecuencias mediante resampling
  for rpm in RPMS_OBJETIVO:
    factor = rpm / RPM_BASE

    if factor == 1.0:
      array_resampleado = array_orig
    else:
      nueva_longitud = int(len(array_orig) / factor)
      indices_nuevos = np.linspace(0, len(array_orig) - 1, nueva_longitud)

      if n_channels == 2:
        canal_izq = np.interp(
            indices_nuevos, np.arange(len(array_orig)), array_orig[:, 0]
        )
        canal_der = np.interp(
            indices_nuevos, np.arange(len(array_orig)), array_orig[:, 1]
        )
        array_resampleado = np.column_stack((canal_izq, canal_der))
      else:
        array_resampleado = np.interp(
            indices_nuevos, np.arange(len(array_orig)), array_orig
        )

      array_resampleado = np.int16(array_resampleado)

    # 3. Guardar el resultado en un archivo físico en la carpeta
    nombre_salida = str(BASE/f"sound/motor_{rpm}.wav")
    guardar_wav(nombre_salida, array_resampleado, sr)
    print(f"   -> Generado: {nombre_salida} (Factor: {factor:.2f})")

  print("¡Proceso completado con éxito! Ya tienes tus archivos listos.")


if __name__ == "__main__":
  main()