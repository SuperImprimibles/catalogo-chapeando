"""
procesar_nuevas.py
==================
Procesa todas las imágenes de la carpeta "Nuevas":
1. Abre cada imagen
2. Recorta el espacio en blanco/fondo sobrante (crop al contenido real)
3. Convierte a WebP (calidad 85)
4. Elimina el archivo original

Uso:
    python procesar_nuevas.py

Requisitos:
    pip install Pillow
"""

from PIL import Image, ImageOps
import os
from pathlib import Path

ROOT    = Path(__file__).parent
NUEVAS  = ROOT / "Nuevas"
QUALITY = 85
EXTS    = {'.jpg', '.jpeg', '.png', '.webp'}

# Umbral de "blanco" — píxeles más claros que este valor se consideran fondo
# 240 de 255 captura blancos, grises muy claros y casi-blancos
UMBRAL_BLANCO = 240


def recortar_fondo(img: Image.Image) -> Image.Image:
    """
    Recorta el fondo sobrante alrededor del contenido.
    Funciona con fondos blancos, negros y transparentes.
    """
    # Convertir a RGBA para manejar transparencia
    rgba = img.convert("RGBA")
    r, g, b, a = rgba.split()

    # Crear máscara: píxeles que NO son fondo blanco/casi-blanco
    # Un píxel es "fondo" si R, G y B son todos >= UMBRAL_BLANCO
    # (y no es transparente)
    mascara = Image.new("L", img.size, 0)
    datos_r = list(r.getdata())
    datos_g = list(g.getdata())
    datos_b = list(b.getdata())
    datos_a = list(a.getdata())

    pixeles_mascara = []
    for i in range(len(datos_r)):
        es_blanco = (datos_r[i] >= UMBRAL_BLANCO and
                     datos_g[i] >= UMBRAL_BLANCO and
                     datos_b[i] >= UMBRAL_BLANCO)
        es_transparente = datos_a[i] < 10
        if es_blanco or es_transparente:
            pixeles_mascara.append(0)   # fondo → negro en máscara
        else:
            pixeles_mascara.append(255) # contenido → blanco en máscara

    mascara.putdata(pixeles_mascara)

    # Obtener bounding box del contenido
    bbox = mascara.getbbox()

    if bbox is None:
        # La imagen es completamente fondo — devolver original sin cambios
        return img

    # Agregar un margen pequeño para no cortar justo al borde
    margen = 4
    ancho, alto = img.size
    x1 = max(0, bbox[0] - margen)
    y1 = max(0, bbox[1] - margen)
    x2 = min(ancho, bbox[2] + margen)
    y2 = min(alto, bbox[3] + margen)

    return img.crop((x1, y1, x2, y2))


def procesar():
    archivos = [f for f in NUEVAS.iterdir()
                if f.is_file() and f.suffix.lower() in EXTS]

    if not archivos:
        print("No se encontraron imágenes en la carpeta Nuevas.")
        return

    total  = len(archivos)
    ok     = 0
    errores = []

    print(f"Imágenes a procesar: {total}")
    print(f"Calidad WebP: {QUALITY}")
    print(f"Umbral fondo blanco: {UMBRAL_BLANCO}/255")
    print("-" * 60)

    for i, src in enumerate(sorted(archivos), 1):
        dst = src.with_suffix(".webp")

        # Si ya es webp y no hay original que reemplazar, saltar
        if src.suffix.lower() == ".webp" and dst == src:
            # Procesar igualmente para recortar
            dst_tmp = src.with_name(src.stem + "_tmp.webp")
        else:
            dst_tmp = None

        try:
            with Image.open(src) as img:
                # Recortar fondo
                img_recortada = recortar_fondo(img)

                # Preparar para guardar
                if img_recortada.mode in ("RGBA", "LA", "P"):
                    final = img_recortada.convert("RGBA")
                else:
                    final = img_recortada.convert("RGB")

                destino = dst_tmp if dst_tmp else dst
                final.save(destino, "webp", quality=QUALITY)

            # Verificar que el webp se escribió bien
            destino_real = dst_tmp if dst_tmp else dst
            if destino_real.exists() and destino_real.stat().st_size > 0:
                orig_kb   = src.stat().st_size / 1024
                nuevo_kb  = destino_real.stat().st_size / 1024

                # Calcular recorte
                with Image.open(src) as orig_img:
                    ow, oh = orig_img.size
                with Image.open(destino_real) as nuevo_img:
                    nw, nh = nuevo_img.size

                recorte_info = f"{ow}x{oh} → {nw}x{nh}"

                # Si era webp procesando sobre sí mismo, reemplazar
                if dst_tmp:
                    src.unlink()
                    dst_tmp.rename(src)
                elif src != dst:
                    src.unlink()  # eliminar original

                print(f"[{i}/{total}] {src.name}")
                print(f"         {recorte_info} | {orig_kb:.0f}KB → {nuevo_kb:.0f}KB")
                ok += 1
            else:
                errores.append(src.name)
                print(f"[{i}/{total}] ERROR: WebP vacío — {src.name}")

        except Exception as e:
            errores.append(src.name)
            print(f"[{i}/{total}] ERROR: {src.name} — {e}")
            if dst_tmp and dst_tmp.exists():
                dst_tmp.unlink()

    print("-" * 60)
    print(f"Procesados: {ok}/{total}")
    if errores:
        print(f"Errores ({len(errores)}):")
        for e in errores:
            print(f"  {e}")
    print("\nListo. Las imagenes estan recortadas y en WebP.")
    print("Podés correr calcular_precios.py para calcular sus medidas.")


if __name__ == "__main__":
    procesar()
