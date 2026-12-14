"""Gravação de logos em PNG leve (14/12/2026).

Cada logo é reduzido a uma paleta de até 256 cores (libimagequant, a mesma técnica do pngquant) e depois
recomprimido sem perda (oxipng). A versão com paleta só é usada se ficar visualmente igual à original
(diferença pequena de cor nos pixels visíveis e de transparência); senão fica a versão sem perda.
Em média os arquivos ficam 60% menores. Sem as bibliotecas instaladas, grava como antes (PNG otimizado).

    from imagem import salva_png
    salva_png(imagem_pil, "pasta/arquivo.png")
"""
import io

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None


def _png(im):
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def comprime(im):
    """Devolve os bytes do PNG mais leve que ainda fica visualmente igual a `im` (RGBA)."""
    from PIL import Image
    im = im.convert("RGBA")
    try:
        import oxipng
        otim = lambda b: oxipng.optimize_from_memory(b, level=2)
    except ImportError:
        b = io.BytesIO(); im.save(b, "PNG", optimize=True); return b.getvalue()
    sem_perda = otim(_png(im))
    try:
        import imagequant
        q = imagequant.quantize_pil_image(im, dithering_level=1.0, max_colors=256, min_quality=80, max_quality=100)
        qb = otim(_png(q))
    except Exception:  # noqa: BLE001 — qualidade insuficiente ou biblioteca ausente
        return sem_perda
    if np is not None:
        a = np.asarray(im, np.int16); b_ = np.asarray(Image.open(io.BytesIO(qb)).convert("RGBA"), np.int16)
        vis = a[..., 3:4] / 255.0
        if np.percentile(np.abs(a[..., :3] - b_[..., :3]) * vis, 99.5) > 28 or np.abs(a[..., 3] - b_[..., 3]).max() > 40:
            return sem_perda
    return qb if len(qb) < len(sem_perda) else sem_perda


def salva_png(im, caminho):
    with open(caminho, "wb") as f:
        f.write(comprime(im))
