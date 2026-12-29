"""İstem oluşturma (analiz raporu, işlem 5).

Biçim ml/notebooks/src/03_lora_egitimi.py içindeki sistem_mesaji() ile AYNI olmalıdır; LoRA bu biçimle eğitildi.
"""
from functools import lru_cache
from pathlib import Path

from .config import ayarlar
from .emotion import GORUNEN_AD


@lru_cache
def sistem_istemi() -> str:
    return Path(ayarlar.sistem_istemi_yolu).read_text(encoding="utf-8").strip()


def sistem_mesaji(duygu: str) -> str:
    return f"{sistem_istemi()}\n\nTespit edilen duygu: {GORUNEN_AD.get(duygu, duygu)}"


def mesajlar(duygu: str, gecmis: list[dict], yeni: str) -> list[dict]:
    """gecmis: [{"rol": "ogrenci"|"asistan", "metin": "..."}] (oturum belleğindeki son turlar)"""
    m = [{"role": "system", "content": sistem_mesaji(duygu)}]
    for t in gecmis:
        m.append({"role": "user" if t["rol"] == "ogrenci" else "assistant", "content": t["metin"]})
    m.append({"role": "user", "content": yeni})
    return m
