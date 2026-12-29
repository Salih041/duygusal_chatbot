"""ml/notebooks/src/*.py dosyalarını (# %% hücreleriyle) Kaggle/Colab .ipynb dosyalarına çevirir.

Kullanım: python ml/scripts/not_defteri_olustur.py
"""
import json
import pathlib
import sys

KOK = pathlib.Path(__file__).resolve().parents[1] / "notebooks"


def hucreler(kaynak):
    sonuc, tur, satirlar = [], None, []

    def bitir():
        if tur is None:
            return
        metin = "\n".join(satirlar).strip("\n")
        if not metin:
            return
        if tur == "markdown":
            metin = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in metin.splitlines())
        sat = [l + "\n" for l in metin.splitlines()]
        sat[-1] = sat[-1].rstrip("\n")
        h = {"cell_type": tur, "metadata": {}, "source": sat}
        if tur == "code":
            h.update(execution_count=None, outputs=[])
        sonuc.append(h)

    for satir in kaynak.splitlines():
        if satir.startswith("# %%"):
            bitir()
            tur, satirlar = ("markdown" if "[markdown]" in satir else "code"), []
        else:
            satirlar.append(satir)
    bitir()
    return sonuc


for py in sorted((KOK / "src").glob("*.py")):
    compile(py.read_text(encoding="utf-8"), str(py), "exec")  # sözdizimi denetimi
    nb = {"cells": hucreler(py.read_text(encoding="utf-8")),
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                       "language_info": {"name": "python"}, "accelerator": "GPU"},
          "nbformat": 4, "nbformat_minor": 5}
    hedef = KOK / (py.stem + ".ipynb")
    hedef.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{hedef.name}: {len(nb['cells'])} hücre")
sys.exit(0)
