# AGENTS.md: yapay zekâ kod asistanları için proje rehberi

Bu dosya Claude, Copilot, Cursor, ChatGPT vb. asistanların projeyi doğru anlaması içindir. İnsanlar için: `README.md`.

## Proje
"Duygusal Zekâya Sahip Chatbot": ESOGÜ Tasarım Süreçleri ders projesi. Türkçe, üniversite öğrencilerine yönelik
empatik sohbet robotu. Ekip Türkçe konuşur; **yanıtlar, kod yorumları, değişken ve fonksiyon adları Türkçedir**
(ASCII'ye yakın: `kriz_karti`, `sadelestir`, `oturum_dogrula`). Yeni kodda bu tutarlılığı koru.

Teslim baskısı var: çalışan demo öncelikli. Büyük yeniden yapılandırma yerine küçük, test edilmiş değişiklik yap.

## Mimari
- `backend/` FastAPI (Python 3.11+), SQLAlchemy 2, SQLite (varsayılan) / PostgreSQL. Giriş noktası `app/main.py`.
- `frontend/` React 18 + TypeScript + Vite. Tüm arayüz `src/App.tsx`; sunucu olay tipleri `src/api.ts`.
  Vite dev sunucusu `/api` ve `/ws` isteklerini `127.0.0.1:8000`'e yönlendirir.
- `ml/` Kaggle not defterleri, kurgusal veriler, Ollama `Modelfile`.

Sohbet akışı `app/main.py` → `_isle()`: maskeleme → `crisis.denetle` → `moderation.enjeksiyon_mu` →
`DuyguServisi.tahmin` (thread'de) → `prompts.mesajlar` → `llm.akis` (akışlı) → cümle cümle `moderation.denetle` → kayıt.

WebSocket protokolü (`/ws/sohbet?belirtec=...`): istemci `{"metin": "..."}` gönderir; sunucu sırayla şu olayları yollar:
`duygu`, `parca`*, `degistir` (yanıt engellendiyse), `bitti`; ya da yalnızca `kriz`; ek olarak `oneri`, `hatirlatma`, `hata`.
Yeni olay tipi eklersen `frontend/src/api.ts` içindeki `SunucuOlayi` tipini ve `App.tsx` → `olayIsle`'yi güncelle.

## DEĞİŞMEZ KURALLAR (güvenlik ve KVKK: bunları bozma)
1. **Kriz denetimi dil modelinden ÖNCE çalışır.** Risk varsa mesaj dil modeline hiç gönderilmez.
2. **Kriz yanıtları asla dil modelinden üretilmez**; yalnızca `backend/data/kriz_sablonlari.yaml` içindeki sabit metinler.
   Şablon ve kural değişiklikleri psikolog onayı gerektirir; kendi başına metin "iyileştirme".
3. **Günlüklere (log) mesaj içeriği yazılmaz.** Hata kaydında yalnızca hata tipi.
4. **Konuşma kaydı varsayılan kapalıdır**; yalnızca `kayit_izni=True` ise `sifrele()` ile saklanır.
5. **Kullanıcı verisi buluta/harici API'ye gönderilmez.** Kaggle'a yalnızca açık veri (TREMO) ve kurgusal veri yüklenir.
   Harici bir LLM API'si (OpenAI, Gemini vb.) ekleme; dil modeli yerel Ollama/vLLM'dir.
6. **Sistem istemi biçimi iki yerde aynı olmalı:** `backend/app/prompts.py::sistem_mesaji` ve
   `ml/notebooks/src/03_lora_egitimi.py::sistem_mesaji` ("<sistem_istemi.txt>\n\nTespit edilen duygu: <ad>").
   LoRA bu biçimle eğitildi; birini değiştirirsen diğerini de değiştir.
7. Yanıtta tanı, ilaç önerisi, yargılayıcı ifade, olumsuz genellemeyi onaylama yasak (`moderation.py`).
8. `kriz_kurallari.yaml` açık kaynak paylaşılmaz (depo gizli tutulur).

## Komutlar
```powershell
# arka uç
cd backend
.venv\Scripts\python -m pytest -q                        # testler (geçici DB + sahte LLM ile çalışır)
.venv\Scripts\python -m uvicorn app.main:app --port 8000
.venv\Scripts\python scripts\yuk_testi.py --kullanici 20 --mesaj 5   # arka uç çalışırken
# arayüz
cd frontend
npm run dev        # http://localhost:5173
npm run build      # tsc + vite build (tip denetimi)
# not defterleri: .ipynb dosyalarını ELLE DÜZENLEME
python ml/scripts/not_defteri_olustur.py    # ml/notebooks/src/*.py (# %% hücreleri) -> ml/notebooks/*.ipynb
```
Değişiklikten sonra: arka uçta `pytest`, arayüzde `npm run build` geçmeli. Kriz kuralını değiştirdiysen
`test_kriz_test_kumesi_duyarlilik` (duyarlılık ≥ 0,95) geçmeli.

## Ayarlar
Hepsi `backend/app/config.py` (`Ayarlar`), `.env` ile değişir. Önemli olanlar: `LLM_BASE_URL` (boşsa sahte yanıt),
`LLM_MODEL` (`qwen2.5:7b` istemli, `duygu-lora` LoRA), `DUYGU_MODEL_YOLU` (varsayılan `backend/models/duygu_modeli`,
yoksa anahtar kelime yedeği), `DATABASE_URL`.

## Git'te olmayanlar
`backend/models/` (BERTurk, 440 MB), `*.gguf` (LoRA modeli, ~4,7 GB), `.env`, `backend/.anahtar` (şifreleme anahtarı;
kaybolursa kayıtlı konuşmalar çözülemez), `*.db`, `node_modules/`, `.venv/`.

## Kaggle not defterleri hakkında
- Kaggle'ın kütüphane sürümleri sık değişir (transformers 5 `warmup_ratio`'yu kaldırdı, `apply_chat_template` dönüş tipi
  değişti). Ayar adlarını sürümden bağımsız yaz (`inspect.signature` ile filtrelemek gibi) ve `try/except` yedekleri koru.
- Ücretsiz hesapta aynı anda tek GPU oturumu açılabilir; "Save Version" işleri kuyrukta uzun bekleyebilir.
- Not defterlerinin girdileri `/kaggle/input/**` altında `glob` ile aranır; veri seti adına bağımlı değildir.

## Bekleyen işler
02 (sentetik veri) ve 03 (LoRA) çalıştırılacak; Ollama ekipteki GPU'lu bilgisayarda kurulacak; gerçek modelle yük
testi; kriz şablonları psikolog onayı; danışma birimi iletişim bilgisi. Güncel durum: `ml/KAGGLE_REHBERI.md`.
