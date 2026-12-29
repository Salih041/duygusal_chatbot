"""Uygulama ayarları. Hepsi ortam değişkeniyle veya backend/.env dosyasıyla değiştirilebilir."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

KOK = Path(__file__).resolve().parents[1]          # backend/
PROJE = KOK.parent                                 # proje kökü


class Ayarlar(BaseSettings):
    model_config = SettingsConfigDict(env_file=KOK / ".env", env_file_encoding="utf-8", extra="ignore")

    # Veri tabanı: geliştirmede SQLite, sunucuda PostgreSQL (postgresql+psycopg://...)
    database_url: str = f"sqlite:///{(KOK / 'chatbot.db').as_posix()}"
    # Konuşma metinlerini şifreleyen anahtar (32 bayt, base64). Boşsa ilk açılışta üretilip .anahtar dosyasına yazılır.
    sifreleme_anahtari: str = ""

    # Dil modeli: OpenAI uyumlu uç nokta (Ollama: http://localhost:11434/v1). Boşsa sahte yanıt üretilir.
    llm_base_url: str = ""
    llm_model: str = "qwen2.5:7b"          # LoRA sürümü için: duygu-lora
    llm_api_key: str = "ollama"
    llm_zaman_asimi: float = 120.0
    llm_max_tokens: int = 300

    # Duygu modeli klasörü (Kaggle'dan inen duygu_modeli.zip buraya açılır). Yoksa anahtar kelime yedeği çalışır.
    duygu_model_yolu: str = str(KOK / "models" / "duygu_modeli")

    sistem_istemi_yolu: str = str(PROJE / "ml" / "data" / "sistem_istemi.txt")
    kriz_kurallari_yolu: str = str(KOK / "data" / "kriz_kurallari.yaml")
    kriz_sablonlari_yolu: str = str(KOK / "data" / "kriz_sablonlari.yaml")

    oturum_bosta_dk: int = 30              # 30 dk işlem yoksa oturum kapanır
    dakikada_mesaj: int = 20               # hız sınırı
    mesaj_maks_karakter: int = 1000
    baglam_tur: int = 10                   # isteme eklenen son konuşma turu
    sure_hatirlatma_dk: int = 30           # kullanım süresi hatırlatması
    konusma_saklama_gun: int = 30
    cors_kaynaklari: str = "http://localhost:5173,http://127.0.0.1:5173"


ayarlar = Ayarlar()
