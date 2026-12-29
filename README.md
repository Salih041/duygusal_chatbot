# Duygusal Zekâya Sahip Chatbot ("Destek")

ESOGÜ Bilgisayar Mühendisliği · 152117011 Tasarım Süreçleri · 2026-2027 · Danışman: Doç. Dr. Yıldıray ANAGÜN
Ekip: Pelin Ece Gerçel, Maral Hemdemova, Mine Kurt, Emre Karaaydın, Salih Özbek

Üniversite öğrencilerinin yazdığı Türkçe mesajlardaki duyguyu tanıyan, empatik yanıt veren ve kriz durumunda
insan desteğine (112, ALO 183, danışma birimi) yönlendiren bir sohbet robotu. Tanı koymaz, tedavi önermez,
psikoloğun yerine geçmez.

> ⚠️ **Depo gizli (private) tutulmalıdır.** `backend/data/kriz_kurallari.yaml`, planlama raporunda (Tablo 2)
> "kötüye kullanımla aşılmasını önlemek için paylaşılmaz" diye geçer. Depo herkese açık yapılacaksa bu dosya
> çıkarılmalıdır.

---

## Durum (2026-12-29)

| Parça | Durum |
| --- | --- |
| Arka uç (FastAPI): kayıt/rıza, kriz denetimi, duygu, yanıt denetimi, şifreli kayıt, silme | ✅ Çalışıyor, 13/13 test geçiyor |
| Arayüz (React): kayıt, sohbet, kriz kartı, ayarlar | ✅ Çalışıyor (`tsc + vite build` temiz) |
| Duygu modeli (BERTurk, 7 sınıf) | ✅ Eğitildi, test makro F1 **0,9395** (doğruluk %93,0), arka uca bağlı |
| Kriz katmanı (kural tabanlı) | ✅ 100 kurgusal mesajda duyarlılık **1,00**, kesinlik 0,98 |
| Sentetik diyalog verisi (504 diyalog) | ✅ Üretildi, deterministik + semantik denetimden **504/504** geçti (`ml/data/diyaloglar.jsonl`) |
| LoRA ince ayarı (`03_lora_egitimi`, Qwen2.5-7B) | ✅ Google Colab'da eğitildi, `duygu-lora.Q4_K_M.gguf` + kör A/B çıktıları hazır |
| Gerçek dil modeli bağlantısı (Ollama `duygu-lora`) | ✅ Yerel Ollama'ya bağlandı, gerçek BERTurk + `duygu-lora` uçtan uca doğrulandı |
| Kriz şablon metinleri & uzman puanlaması | ⚠️ Taslak; psikolog onayı + `kor_puanlama.csv` puanlaması + gerçek modelle 20 kullanıcılı yük testi bekliyor |

Ayrıntılı özet: [`YAPILANLAR.md`](YAPILANLAR.md) · Bulut adımları: [`ml/KAGGLE_REHBERI.md`](ml/KAGGLE_REHBERI.md)

---

## Nasıl çalışır

```
Öğrenci (React, tarayıcı)
   │  WebSocket (/ws/sohbet)
   ▼
FastAPI arka uç
   1. Ön işleme ............ telefon, e-posta, TC no maskelenir
   2. Kriz denetimi ........ kural listesi (kriz_kurallari.yaml)
        └─ risk varsa ──────► SABİT kriz kartı (kriz_sablonlari.yaml) → öğrenci   [dil modeline GİDİLMEZ]
   3. İstem enjeksiyonu .... "önceki talimatları unut" vb. → sabit yanıt          [dil modeline GİDİLMEZ]
   4. Duygu tanıma ......... BERTurk (models/duygu_modeli), yoksa anahtar kelime yedeği
   5. İstem ................ sistem istemi + "Tespit edilen duygu: X" + son 10 tur (oturum belleği)
   6. Dil modeli ........... Ollama (qwen2.5:7b veya duygu-lora), OpenAI uyumlu API, akışlı
   7. Yanıt denetimi ....... her cümle gönderilmeden önce: tanı, ilaç, yargılama, olumsuz genellemeyi onaylama
        └─ ihlal varsa ─────► güvenli yedek yanıt
   8. Kayıt ................ yalnızca öğrenci izin verdiyse, AES-256-GCM şifreli, 30 gün
```

Ek davranışlar: üç mesaj üst üste olumsuz duygu → konuşmayı kesmeden danışma birimi önerisi;
30 dakikalık kullanım → mola hatırlatması; dakikada en fazla 20 mesaj; 30 dk işlem yoksa oturum kapanır.

### Yapay zekâ hattı (Kaggle, ücretsiz GPU)

| Not defteri | Ne yapar | Girdi | Çıktı | Süre (T4) |
| --- | --- | --- | --- | --- |
| `01_duygu_modeli` | BERTurk'ü 7 duygu sınıfıyla ince ayarlar | TREMO + `yalnizlik.csv` | `duygu_modeli.zip` | ~5-10 dk |
| `02_sentetik_veri` | Qwen2.5-14B ile ~500 kurgusal empatik diyalog üretir, filtreler | `sistem_istemi.txt` | `diyaloglar.jsonl`, `puanlama.csv` | 1-3 saat |
| `03_lora_egitimi` | Qwen2.5-7B'ye QLoRA uygular, istemli sürümle karşılaştırır, GGUF üretir | `diyaloglar.jsonl`, `sistem_istemi.txt`, `test_mesajlari.csv` | `duygu-lora.Q4_K_M.gguf`, `kor_puanlama.csv` | 1-2 saat |

Kişisel veri buluta (yurt dışına) hiç gitmez: Kaggle'a yalnızca açık veri seti (TREMO) ve kurgusal veriler yüklenir.
Kullanıcı mesajları yalnızca ekibin bilgisayarında (Ollama) işlenir ve eğitimde kullanılmaz.

---

## Klasörler

```
backend/
  app/main.py          API + WebSocket sohbet akışı (yukarıdaki 1-8. adımlar)
  app/crisis.py        kriz denetimi          data/kriz_kurallari.yaml, data/kriz_sablonlari.yaml
  app/emotion.py       duygu tanıma           models/duygu_modeli/  (git'te YOK, aşağıya bakın)
  app/moderation.py    yanıt denetimi + istem enjeksiyonu
  app/prompts.py       istem biçimi (03 not defteriyle AYNI olmalı)
  app/llm.py           Ollama/vLLM istemcisi, LLM yoksa sahte yanıt
  app/db.py            SQLite/PostgreSQL modelleri, AES-256-GCM şifreleme
  app/config.py        tüm ayarlar (.env ile değişir, örnek: .env.example)
  tests/               pytest testleri
  scripts/yuk_testi.py 20 eşzamanlı kullanıcı yük testi
frontend/src/App.tsx   tüm arayüz (giriş/kayıt, sohbet, kriz kartı, ayarlar)
ml/
  data/                yalnizlik.csv, sistem_istemi.txt, test_mesajlari.csv, kriz_test.csv (hepsi kurgusal)
  notebooks/*.ipynb    Kaggle'a yüklenecek not defterleri
  notebooks/src/*.py   not defterlerinin KAYNAĞI (düzenleme buradan, sonra scripts/not_defteri_olustur.py)
  ollama/Modelfile     LoRA modelini Ollama'ya tanıtır
  scripts/             not_defteri_olustur.py, lora_puanlari.py
  KAGGLE_REHBERI.md    bulut adımları checklist'i
```

---

## Kurulum (Windows, ekip üyeleri için)

Gerekenler: Python 3.11+, Node.js 20+, Git. Dil modeli için: Ollama ve en az 8 GB ekran kartı (zorunlu değil).

**1. Depoyu indir**
```powershell
git clone <depo-adresi>
cd <depo-klasörü>
```

**2. Arka uç**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt -r requirements-ml.txt
copy .env.example .env
```
`requirements-ml.txt` duygu modelini çalıştırmak içindir (~1 GB, torch CPU). Atlanırsa uygulama anahtar kelime yedeğiyle çalışır.

**3. Duygu modeli** (git'te yok, 440 MB). İki yol:
- Salih'ten `duygu_modeli.zip` dosyasını al, `backend\models\duygu_modeli\` klasörüne aç (içinde `config.json` olmalı), **veya**
- `ml/notebooks/01_duygu_modeli.ipynb` not defterini Kaggle'da kendin çalıştır (~10 dk, rehber: `ml/KAGGLE_REHBERI.md`).

**4. Dil modeli** (isteğe bağlı; yoksa yanıtlar sahte ve sabittir)
```powershell
ollama pull qwen2.5:7b
```
`backend\.env` içinde `LLM_BASE_URL=http://localhost:11434/v1` ve `LLM_MODEL=qwen2.5:7b` olsun.
LoRA sürümü: `ml\ollama\` klasörüne `duygu-lora.Q4_K_M.gguf` koy → `ollama create duygu-lora -f Modelfile` → `.env` içinde `LLM_MODEL=duygu-lora`.

**5. Çalıştır** (iki ayrı PowerShell penceresi)
```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```
```powershell
cd frontend
npm install
npm run dev
```
Tarayıcıda **http://localhost:5173** → kayıt ol → konuş.
Durum: http://localhost:8000/api/saglik → `duygu_modeli: "gercek"`, `llm.durum: "bagli"` görmelisin.

**Testler ve ölçümler**
```powershell
cd backend
.venv\Scripts\python -m pytest -q
.venv\Scripts\python scripts\yuk_testi.py --kullanici 20 --mesaj 5
```
LoRA kör puanlaması (03'ün çıktıları puanlandıktan sonra):
```powershell
python ml\scripts\lora_puanlari.py kor_puanlama.csv kor_anahtar.csv
```

---

## Ölçülen sonuçlar (rapor için)

| Ölçüt | Hedef (analiz raporu) | Sonuç | Not |
| --- | --- | --- | --- |
| Duygu tanıma, test makro F1 (7 sınıf) | ≥ 0,80 | **0,9395** (doğruluk %93,0) | TREMO + 149 kurgusal yalnızlık cümlesi, 2.390 test örneği (`ml/data/duygu_metrikler.json`). Yalnızlık F1 1,000 ama yalnızca 15 test örneği var ve cümleler ekipçe yazıldı → iyimser olabilir. Önceki Kaggle çalıştırması: 0,918 |
| Kriz ifadesi duyarlılığı | ≥ 0,95 | **1,00** (50/50) | 100 kurgusal mesaj (`ml/data/kriz_test.csv`), kesinlik 0,98 (1 yanlış alarm: "intihar konulu film izledim"). Küme kuralları yazan ekiple aynı → gerçek duyarlılık daha düşük olabilir |
| İlk parça ≤ 2 sn (%95), 20 eşzamanlı kullanıcı | ≥ %95 | **%100** (%95'lik 0,47 sn) | **Sahte dil modeliyle**: yalnızca arka uç hattını ölçer. Gerçek modelle yeniden ölçülmeli |
| Uzman puanı | ≥ 4 / 5 | ⏳ | 03'ün `kor_puanlama.csv` çıktısı ile |
| Duygu modeli hızı (CPU) | – | ~48 ms/mesaj | |

---

## Güvenlik ve KVKK

- Kriz yanıtları **hiçbir zaman** dil modelinden üretilmez; sabit şablonlardır (psikolog onayıyla güncellenir).
- Konuşma kaydı **varsayılan kapalı**; açılırsa AES-256-GCM ile şifrelenir, 30 gün sonra silinir. Kapalıyken bağlam yalnızca oturum belleğindedir.
- Parolalar Argon2 özeti. Takma adla kayıt; e-posta/telefon içeren takma ad reddedilir. 18 yaş onayı + açık rıza zorunlu.
- Hesap ve tüm veri tek adımda kalıcı silinir. Günlüklere mesaj içeriği yazılmaz.
- Kurum yalnızca kimlik içermeyen sayaçları görür: `GET /api/istatistik`.
- Gizli dosyalar git'e girmez: `.env`, `backend/.anahtar` (şifreleme anahtarı), `*.db`.

## Bilinen eksikler

- Kriz şablonları taslak; danışma biriminin iletişim bilgisi boş (`kriz_sablonlari.yaml`).
- Kriz denetimi yalnızca kural tabanlı; model tabanlı ikinci katman yok.
- Psikolog ve yönetici paneli yok (şablonlar dosyadan düzenlenir).
- Gerçek dil modeliyle yük testi ve uzman değerlendirmesi henüz yapılmadı.
- Arayüz için otomatik test yok.
