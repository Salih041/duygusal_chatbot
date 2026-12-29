"""Veri tabanı modelleri (analiz raporundaki VT1 Kullanıcılar, VT2 Konuşmalar, VT6 Anonim olay kayıtları)."""
import base64
import os
from datetime import datetime, timezone

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import (Boolean, DateTime, ForeignKey, Integer, LargeBinary, String, create_engine, func, select)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import KOK, ayarlar


def simdi() -> datetime:
    return datetime.now(timezone.utc)


class Taban(DeclarativeBase):
    pass


class Kullanici(Taban):                      # VT1
    __tablename__ = "kullanicilar"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    takma_ad: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    parola_ozeti: Mapped[str] = mapped_column(String(200))
    riza_zamani: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kayit_izni: Mapped[bool] = mapped_column(Boolean, default=False)   # konuşma kaydı varsayılan kapalı
    olusturma: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Oturum(Taban):
    __tablename__ = "oturumlar"
    belirtec: Mapped[str] = mapped_column(String(64), primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"), index=True)
    baslangic: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)
    son_islem: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Mesaj(Taban):                          # VT2: içerik AES-256-GCM ile şifreli
    __tablename__ = "mesajlar"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(ForeignKey("kullanicilar.id", ondelete="CASCADE"), index=True)
    rol: Mapped[str] = mapped_column(String(10))          # ogrenci | asistan
    icerik: Mapped[bytes] = mapped_column(LargeBinary)
    duygu: Mapped[str | None] = mapped_column(String(20), nullable=True)
    puan: Mapped[int | None] = mapped_column(Integer, nullable=True)   # beğendim 1 / beğenmedim -1
    zaman: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


class Olay(Taban):                           # VT6: kimlik içermeyen sayaçlar
    __tablename__ = "olaylar"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tur: Mapped[str] = mapped_column(String(40), index=True)   # kriz:intihar, yanit_engellendi, ...
    zaman: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=simdi)


baglanti_args = {"check_same_thread": False} if ayarlar.database_url.startswith("sqlite") else {}
motor = create_engine(ayarlar.database_url, connect_args=baglanti_args, future=True)
OturumYap = sessionmaker(bind=motor, expire_on_commit=False)


def tablolari_olustur() -> None:
    Taban.metadata.create_all(motor)


def vt():
    with OturumYap() as s:
        yield s


# ---- şifreleme -------------------------------------------------------------
def _anahtar() -> bytes:
    if ayarlar.sifreleme_anahtari:
        return base64.b64decode(ayarlar.sifreleme_anahtari)
    dosya = KOK / ".anahtar"
    if not dosya.exists():
        dosya.write_text(base64.b64encode(AESGCM.generate_key(bit_length=256)).decode())
    return base64.b64decode(dosya.read_text().strip())


_aes = AESGCM(_anahtar())


def sifrele(metin: str) -> bytes:
    nonce = os.urandom(12)
    return nonce + _aes.encrypt(nonce, metin.encode("utf-8"), None)


def coz(veri: bytes) -> str:
    return _aes.decrypt(veri[:12], veri[12:], None).decode("utf-8")


def olay_yaz(s: Session, tur: str) -> None:
    s.add(Olay(tur=tur))
    s.commit()


def olay_sayilari(s: Session) -> dict[str, int]:
    return {t: n for t, n in s.execute(select(Olay.tur, func.count()).group_by(Olay.tur))}
