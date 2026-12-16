import os

from django.http import FileResponse, Http404


def entregar_archivo(archivo, nombre, descargar=True):
    """Envía al navegador un archivo privado (fuera de media/, sin URL pública).

    nombre: cómo se llamará el archivo al guardarlo (se le agrega la extensión original).
    descargar=True: el navegador lo guarda. descargar=False: lo muestra (por ejemplo, una imagen).
    """
    if not archivo.storage.exists(archivo.name):
        raise Http404("El archivo no existe.")
    extension = os.path.splitext(archivo.name)[1]
    return FileResponse(archivo.open("rb"), as_attachment=descargar, filename=f"{nombre}{extension}")
