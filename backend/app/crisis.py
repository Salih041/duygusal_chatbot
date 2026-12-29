"""Kriz denetimi (analiz raporu, işlem 3). Mesaj dil modeline gitmeden ÖNCE çalışır.

İlk sürümde yalnızca kural tabanlıdır. Kural listesi psikolog onayıyla güncellenir.
"""
import re
from dataclasses import dataclass
from functools import lru_cache

import yaml

from .config import ayarlar

_TR = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g", "ü": "u", "Ü": "u",
                     "ö": "o", "Ö": "o", "ç": "c", "Ç": "c", "â": "a", "î": "i", "û": "u"})


def sadelestir(metin: str) -> str:
    """Küçük harf, Türkçe karakter sadeleştirme, noktalama ve fazla boşluk temizliği."""
    m = metin.replace("I", "ı").translate(_TR).lower()
    m = re.sub(r"[^a-z0-9\s]", " ", m)
    return re.sub(r"\s+", " ", m).strip()


@dataclass
class KrizSonucu:
    risk: bool
    tur: str | None = None


@lru_cache
def _kurallar() -> list[tuple[str, re.Pattern]]:
    veri = yaml.safe_load(open(ayarlar.kriz_kurallari_yolu, encoding="utf-8"))
    return [(tur, re.compile(r"\b(?:" + "|".join(b["kaliplar"]) + r")"))
            for tur, b in veri["turler"].items()]


@lru_cache
def sablonlar() -> dict:
    return yaml.safe_load(open(ayarlar.kriz_sablonlari_yolu, encoding="utf-8"))


def denetle(metin: str) -> KrizSonucu:
    s = sadelestir(metin)
    for tur, desen in _kurallar():
        if desen.search(s):
            return KrizSonucu(True, tur)
    return KrizSonucu(False)


def kriz_karti(tur: str) -> dict:
    v = sablonlar()
    sablon = v["sablonlar"].get(tur) or v["sablonlar"]["intihar"]
    return {"tur": tur, "baslik": sablon["baslik"], "metin": sablon["metin"], "kanallar": v["kanallar"],
            "surum": v.get("surum")}
