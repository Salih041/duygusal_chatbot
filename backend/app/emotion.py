"""Duygu tanıma servisi (analiz raporu, işlem 4).

Kaggle'da eğitilen BERTurk modeli backend/models/duygu_modeli/ altında varsa onu kullanır
(requirements-ml.txt kurulu olmalı). Yoksa basit bir anahtar kelime yedeğiyle çalışır, böylece
geliştirme sırasında model olmadan da uygulama açılır.
"""
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from .config import ayarlar
from .crisis import sadelestir

log = logging.getLogger(__name__)

ETIKETLER = ["mutluluk", "korku", "ofke", "uzuntu", "tiksinme", "saskinlik", "yalnizlik"]
GORUNEN_AD = {"mutluluk": "mutluluk", "korku": "korku", "ofke": "öfke", "uzuntu": "üzüntü",
              "tiksinme": "tiksinme", "saskinlik": "şaşkınlık", "yalnizlik": "yalnızlık"}

_YEDEK = {
    "yalnizlik": ["yalniz", "kimse yok", "kimsem yok", "tek basima", "kimseyle", "arkadasim yok", "dislan"],
    "korku": ["kork", "endise", "kaygi", "gergin", "panik", "tedirgin"],
    "ofke": ["sinir", "ofke", "kizgin", "kiziyorum", "delir", "nefret"],
    "uzuntu": ["uzgun", "uzul", "agla", "kotu hissed", "mutsuz", "kaldim", "kaybett", "ozluyorum"],
    "tiksinme": ["igrenc", "tiksin", "mide bulan", "pis"],
    "saskinlik": ["sasir", "inanamiyorum", "beklemiyordum", "hic beklemedi", "sok oldum"],
    "mutluluk": ["mutlu", "sevin", "harika", "cok iyi", "kabul edildi", "basardim", "gecitim", "gectim"],
}


@dataclass
class DuyguSonucu:
    etiket: str
    olasilik: float
    kaynak: str            # model | yedek

    @property
    def ad(self) -> str:
        return GORUNEN_AD.get(self.etiket, self.etiket)


class DuyguServisi:
    def __init__(self) -> None:
        self.model = self.tok = None
        self.etiketler = ETIKETLER
        yol = Path(ayarlar.duygu_model_yolu)
        if (yol / "config.json").exists():
            try:
                import torch  # noqa: F401
                from transformers import AutoModelForSequenceClassification, AutoTokenizer
                self.tok = AutoTokenizer.from_pretrained(yol)
                self.model = AutoModelForSequenceClassification.from_pretrained(yol).eval()
                if (yol / "etiketler.json").exists():
                    self.etiketler = json.loads((yol / "etiketler.json").read_text(encoding="utf-8"))
                log.info("Duygu modeli yüklendi: %s", yol)
            except Exception as hata:  # torch/transformers kurulu değilse
                log.warning("Duygu modeli yüklenemedi, yedek kullanılacak: %s", hata)
                self.model = None
        else:
            log.info("Duygu modeli bulunamadı (%s), anahtar kelime yedeği kullanılıyor.", yol)

    @property
    def gercek_model(self) -> bool:
        return self.model is not None

    def tahmin(self, metin: str) -> DuyguSonucu:
        if self.model is not None:
            import torch
            g = self.tok(metin, return_tensors="pt", truncation=True, max_length=128)
            with torch.no_grad():
                o = torch.softmax(self.model(**g).logits, -1)[0]
            i = int(o.argmax())
            return DuyguSonucu(self.etiketler[i], round(float(o[i]), 2), "model")
        s = sadelestir(metin)
        for etiket, kelimeler in _YEDEK.items():
            if any(k in s for k in kelimeler):
                return DuyguSonucu(etiket, 0.5, "yedek")
        return DuyguSonucu("uzuntu", 0.3, "yedek")
