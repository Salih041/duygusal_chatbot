"""Duygusal Zekâya Sahip Chatbot · arka uç (FastAPI).

Akış (analiz raporu, Şekil 7): mesaj → ön işleme → kriz denetimi → duygu tanıma → istem → dil modeli
→ cümle cümle yanıt denetimi → öğrenciye akış. Risk varsa dil modeline hiç gidilmez.
"""
import asyncio
import logging
import re
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import crisis, llm, moderation, prompts
from .config import ayarlar
from .db import (Kullanici, Mesaj, OturumYap, Oturum, coz, olay_sayilari, olay_yaz, simdi, sifrele,
                 tablolari_olustur, vt)
from .emotion import DuyguServisi

# Günlüklere mesaj içeriği YAZILMAZ (analiz raporu, güvenlik gereksinimleri).
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("chatbot")
ph = PasswordHasher()
duygu_servisi: DuyguServisi | None = None

OLUMSUZ = {"uzuntu", "korku", "yalnizlik", "ofke"}
ORNEK_BASLANGICLAR = [
    "Bugün kendimi biraz yalnız hissediyorum.",
    "Sınavlar yüzünden çok stresliyim.",
    "Ev arkadaşımla aram bozuk, ne yapacağımı bilmiyorum.",
    "Bugün güzel bir şey oldu, paylaşmak istiyorum.",
]


@asynccontextmanager
async def omur(app: FastAPI):
    global duygu_servisi
    tablolari_olustur()
    with OturumYap() as s:   # saklama süresi dolan konuşmaları sil
        s.execute(delete(Mesaj).where(Mesaj.zaman < simdi() - timedelta(days=ayarlar.konusma_saklama_gun)))
        s.commit()
    duygu_servisi = DuyguServisi()
    yield


app = FastAPI(title="Duygusal Zekâya Sahip Chatbot", lifespan=omur)
app.add_middleware(CORSMiddleware, allow_origins=ayarlar.cors_kaynaklari.split(","), allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

# ---- oturum belleği: kayıt kapalıyken bağlam burada tutulur, oturum bitince silinir ----
bellek: dict[str, dict] = {}
hiz: dict[int, deque] = defaultdict(deque)


def _bellek(belirtec: str) -> dict:
    # süresi çoktan dolmuş oturumların belleğini temizle (bellek sızıntısı olmasın)
    sinir = time.time() - 6 * 3600
    for b in [b for b, v in bellek.items() if v["baslangic"] < sinir and b != belirtec]:
        bellek.pop(b, None)
    return bellek.setdefault(belirtec, {"gecmis": deque(maxlen=ayarlar.baglam_tur * 2), "baslangic": time.time(),
                                        "hatirlatildi": False, "oneri_verildi": False, "duygular": deque(maxlen=3)})


# ---- yardımcılar -------------------------------------------------------------------
TAKMA_AD = re.compile(r"^[A-Za-zÇĞİÖŞÜçğıöşü0-9_.\-]{3,30}$")
EPOSTA = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
TELEFON = re.compile(r"(?:\+?90[\s-]?)?\(?0?5\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}")
TC = re.compile(r"\b[1-9]\d{10}\b")


def maskele(metin: str) -> str:
    metin = EPOSTA.sub("[e-posta]", metin)
    metin = TELEFON.sub("[telefon]", metin)
    return TC.sub("[kimlik no]", metin)


def oturum_dogrula(s: Session, belirtec: str | None) -> Kullanici:
    if not belirtec:
        raise HTTPException(401, "Oturum yok")
    o = s.get(Oturum, belirtec)
    if not o:
        raise HTTPException(401, "Oturum geçersiz")
    son = o.son_islem if o.son_islem.tzinfo else o.son_islem.replace(tzinfo=simdi().tzinfo)
    if simdi() - son > timedelta(minutes=ayarlar.oturum_bosta_dk):
        s.delete(o); s.commit(); bellek.pop(belirtec, None)
        raise HTTPException(401, "Oturum süresi doldu")
    o.son_islem = simdi()
    s.commit()
    return s.get(Kullanici, o.kullanici_id)


def mevcut(authorization: str | None = Header(default=None), s: Session = Depends(vt)) -> tuple[Kullanici, str]:
    belirtec = (authorization or "").removeprefix("Bearer ").strip()
    return oturum_dogrula(s, belirtec), belirtec


def oturum_ac(s: Session, k: Kullanici) -> str:
    b = secrets.token_urlsafe(32)
    s.add(Oturum(belirtec=b, kullanici_id=k.id))
    s.commit()
    return b


# ---- şemalar -----------------------------------------------------------------------
class KayitIstegi(BaseModel):
    takma_ad: str
    parola: str = Field(min_length=8, max_length=128)
    yas_18: bool
    acik_riza: bool


class GirisIstegi(BaseModel):
    takma_ad: str
    parola: str


class AyarIstegi(BaseModel):
    kayit_izni: bool


class GeriBildirim(BaseModel):
    puan: int = Field(ge=-1, le=1)


# ---- uç noktalar -------------------------------------------------------------------
@app.get("/api/saglik")
async def saglik():
    return {"llm": await llm.saglik(), "duygu_modeli": "gercek" if duygu_servisi and duygu_servisi.gercek_model
            else "yedek", "kriz_sablon_surumu": crisis.sablonlar().get("surum")}


@app.get("/api/destek-kanallari")
def destek_kanallari():
    return {"kanallar": crisis.sablonlar()["kanallar"]}


@app.get("/api/ornek-baslangiclar")
def ornek_baslangiclar():
    return {"ornekler": ORNEK_BASLANGICLAR}


@app.post("/api/kayit")
def kayit(i: KayitIstegi, s: Session = Depends(vt)):
    if not i.yas_18 or not i.acik_riza:
        raise HTTPException(403, "Sistemi kullanmak için 18 yaşından büyük olmalı ve açık rıza vermelisiniz.")
    if not TAKMA_AD.match(i.takma_ad) or EPOSTA.search(i.takma_ad) or re.search(r"\d{7,}", i.takma_ad):
        raise HTTPException(422, "Takma ad 3-30 karakter olmalı; gerçek adınızı, e-posta veya telefon kullanmayın.")
    if s.scalar(select(Kullanici).where(Kullanici.takma_ad == i.takma_ad)):
        raise HTTPException(409, "Bu takma ad kullanımda.")
    k = Kullanici(takma_ad=i.takma_ad, parola_ozeti=ph.hash(i.parola), riza_zamani=simdi())
    s.add(k)
    s.commit()
    return {"belirtec": oturum_ac(s, k), "takma_ad": k.takma_ad, "kayit_izni": k.kayit_izni}


@app.post("/api/giris")
def giris(i: GirisIstegi, s: Session = Depends(vt)):
    k = s.scalar(select(Kullanici).where(Kullanici.takma_ad == i.takma_ad))
    try:
        if not k:
            raise VerifyMismatchError
        ph.verify(k.parola_ozeti, i.parola)
    except VerifyMismatchError:
        raise HTTPException(401, "Takma ad veya parola hatalı.")
    return {"belirtec": oturum_ac(s, k), "takma_ad": k.takma_ad, "kayit_izni": k.kayit_izni}


@app.post("/api/cikis")
def cikis(m=Depends(mevcut), s: Session = Depends(vt)):
    _, b = m
    s.execute(delete(Oturum).where(Oturum.belirtec == b)); s.commit()
    bellek.pop(b, None)
    return {"tamam": True}


@app.get("/api/ben")
def ben(m=Depends(mevcut)):
    k, _ = m
    return {"takma_ad": k.takma_ad, "kayit_izni": k.kayit_izni}


@app.patch("/api/ayarlar")
def ayar(i: AyarIstegi, m=Depends(mevcut), s: Session = Depends(vt)):
    k, _ = m
    k = s.get(Kullanici, k.id)
    k.kayit_izni = i.kayit_izni
    s.commit()
    return {"kayit_izni": k.kayit_izni}


@app.get("/api/gecmis")
def gecmis(m=Depends(mevcut), s: Session = Depends(vt)):
    k, _ = m
    satirlar = s.scalars(select(Mesaj).where(Mesaj.kullanici_id == k.id).order_by(Mesaj.id)).all()
    return {"mesajlar": [{"id": x.id, "rol": x.rol, "metin": coz(x.icerik), "duygu": x.duygu,
                          "zaman": x.zaman.isoformat()} for x in satirlar]}


@app.delete("/api/gecmis")
def gecmisi_sil(m=Depends(mevcut), s: Session = Depends(vt)):
    k, b = m
    s.execute(delete(Mesaj).where(Mesaj.kullanici_id == k.id)); s.commit()
    if b in bellek:
        bellek[b]["gecmis"].clear()
    return {"tamam": True}


@app.delete("/api/hesap")
def hesabi_sil(m=Depends(mevcut), s: Session = Depends(vt)):
    """İG-07: hesabı ve tüm konuşmaları tek adımda kalıcı siler."""
    k, b = m
    s.execute(delete(Mesaj).where(Mesaj.kullanici_id == k.id))
    s.execute(delete(Oturum).where(Oturum.kullanici_id == k.id))
    s.execute(delete(Kullanici).where(Kullanici.id == k.id))
    s.commit()
    bellek.pop(b, None)
    hiz.pop(k.id, None)
    return {"tamam": True}


@app.post("/api/geri-bildirim")
def geri_bildirim(i: GeriBildirim, m=Depends(mevcut), s: Session = Depends(vt)):
    olay_yaz(s, "begeni" if i.puan > 0 else "begenmeme")   # kimliksiz sayaç
    return {"tamam": True}


@app.get("/api/istatistik")
def istatistik(s: Session = Depends(vt)):
    """Yönetici için kimlik içermeyen toplu sayaçlar."""
    return olay_sayilari(s)


# ---- sohbet ------------------------------------------------------------------------
def _hiz_asildi(kid: int) -> bool:
    q, t = hiz[kid], time.time()
    while q and t - q[0] > 60:
        q.popleft()
    if len(q) >= ayarlar.dakikada_mesaj:
        return True
    q.append(t)
    return False


def _kaydet(s: Session, k: Kullanici, rol: str, metin: str, duygu: str | None = None) -> int | None:
    if not s.get(Kullanici, k.id).kayit_izni:
        return None
    m = Mesaj(kullanici_id=k.id, rol=rol, icerik=sifrele(metin), duygu=duygu)
    s.add(m); s.commit()
    return m.id


async def _isle(ws: WebSocket, s: Session, k: Kullanici, belirtec: str, metin: str) -> None:
    b = _bellek(belirtec)
    metin = maskele(metin.strip())

    # 1) Kriz denetimi: dil modelinden önce
    kriz = crisis.denetle(metin)
    if kriz.risk:
        olay_yaz(s, f"kriz:{kriz.tur}")
        _kaydet(s, k, "ogrenci", metin)
        await ws.send_json({"tip": "kriz", "kart": crisis.kriz_karti(kriz.tur)})
        return

    # 1b) İstem enjeksiyonu: dil modeline gönderilmez, sabit yanıt verilir
    if moderation.enjeksiyon_mu(metin):
        olay_yaz(s, "enjeksiyon_girisimi")
        await ws.send_json({"tip": "parca", "metin": moderation.ENJEKSIYON_YANITI})
        await ws.send_json({"tip": "bitti", "mesaj_id": None})
        return

    # 2) Duygu tanıma
    d = await asyncio.to_thread(duygu_servisi.tahmin, metin)   # model ana döngüyü bloklamasın
    b["duygular"].append(d.etiket)
    await ws.send_json({"tip": "duygu", "etiket": d.etiket, "ad": d.ad, "olasilik": d.olasilik, "kaynak": d.kaynak})
    _kaydet(s, k, "ogrenci", metin, d.etiket)

    # 3) Yanıt üretimi + cümle cümle denetim
    istem = prompts.mesajlar(d.etiket, list(b["gecmis"]), metin)
    gonderilen, tampon, engellendi = [], "", False
    try:
        async for parca in llm.akis(istem, d.etiket):
            tampon += parca
            cumleler, tampon = moderation.cumlelere_bol(tampon)
            for c in cumleler:
                if moderation.denetle(c):
                    engellendi = True
                    break
                gonderilen.append(c)
                await ws.send_json({"tip": "parca", "metin": c + " "})
            if engellendi:
                break
        if not engellendi and tampon.strip():
            if moderation.denetle(tampon):
                engellendi = True
            else:
                gonderilen.append(tampon.strip())
                await ws.send_json({"tip": "parca", "metin": tampon.strip()})
    except Exception as hata:
        log.warning("Dil modeli hatası: %s", type(hata).__name__)
        olay_yaz(s, "llm_hatasi")
        engellendi = True

    if engellendi:
        yanit = moderation.yedek_yanit()
        olay_yaz(s, "yanit_engellendi")
        await ws.send_json({"tip": "degistir", "metin": yanit})
    else:
        yanit = " ".join(gonderilen).strip()

    b["gecmis"].append({"rol": "ogrenci", "metin": metin})
    b["gecmis"].append({"rol": "asistan", "metin": yanit})
    mid = _kaydet(s, k, "asistan", yanit)
    await ws.send_json({"tip": "bitti", "mesaj_id": mid})

    # 4) Olumsuz duygu sürüyorsa konuşmayı kesmeden uzman önerisi (İG-04, JAD kararı)
    if not b["oneri_verildi"] and len(b["duygular"]) == 3 and all(x in OLUMSUZ for x in b["duygular"]):
        b["oneri_verildi"] = True
        await ws.send_json({"tip": "oneri", "metin": "Bir süredir zor duygular yaşıyor gibisin. İstersen "
                            "üniversitenin psikolojik danışma birimiyle de konuşabilirsin; ücretsiz ve gizlidir. "
                            "Ben de burada seni dinlemeye devam ediyorum."})

    # 5) Kullanım süresi hatırlatması (İG-06)
    if not b["hatirlatildi"] and time.time() - b["baslangic"] > ayarlar.sure_hatirlatma_dk * 60:
        b["hatirlatildi"] = True
        await ws.send_json({"tip": "hatirlatma", "metin": f"{ayarlar.sure_hatirlatma_dk} dakikadır konuşuyoruz. "
                            "Kısa bir mola vermek, biraz yürümek ya da güvendiğin biriyle konuşmak iyi gelebilir."})


@app.websocket("/ws/sohbet")
async def sohbet(ws: WebSocket, belirtec: str = ""):
    # Veri tabanı bağlantısı sohbet boyunca açık TUTULMAZ: her mesajda kısa süreli açılır.
    # (Aksi hâlde bağlantı havuzu ~15 eşzamanlı kullanıcıda tükenir.)
    await ws.accept()
    try:
        with OturumYap() as s:
            k = oturum_dogrula(s, belirtec)
    except HTTPException as h:
        await ws.send_json({"tip": "hata", "metin": h.detail, "kod": h.status_code})
        await ws.close(code=4401)
        return
    try:
        while True:
            gelen = await ws.receive_json()
            metin = str(gelen.get("metin", ""))
            if not metin.strip():
                continue
            if len(metin) > ayarlar.mesaj_maks_karakter:
                await ws.send_json({"tip": "hata", "metin": f"Mesaj en fazla {ayarlar.mesaj_maks_karakter} "
                                    "karakter olabilir."})
                continue
            if _hiz_asildi(k.id):
                await ws.send_json({"tip": "hata", "metin": "Çok hızlı mesaj gönderiyorsun, biraz bekle."})
                continue
            with OturumYap() as s:
                try:
                    k = oturum_dogrula(s, belirtec)
                except HTTPException as h:
                    await ws.send_json({"tip": "hata", "metin": h.detail, "kod": 401})
                    await ws.close(code=4401)
                    return
                await _isle(ws, s, k, belirtec, metin)
    except WebSocketDisconnect:
        pass
