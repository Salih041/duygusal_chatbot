# Yapılanlar ve Model Güncelleme Özeti (2026-12-29)

Bu belge, projede devralınan noktadan itibaren **neyi, neden ve nasıl yaptığımızı**; üretilen veri/model dosyalarının ne işe yaradığını ve ekip üyelerinin bunları kendi bilgisayarında nasıl kuracağını özetler.

## Kısa Özet: Neyi Neden Yaptık?

| Konu | Önceki Durum / Sorun | Ne Yaptık? | Sonuç |
| --- | --- | --- | --- |
| **Sentetik diyalog verisi** | Kaggle `02_sentetik_veri` kuyruğu uzun süre `Queued` kaldı; 14B modelin Türkçesi ve JSON tutarlılığı zayıftı. | Analiz Raporu (Psikolog Hatice Atılgan görüşmesi + anket) kurallarına göre çok katmanlı paralel üretim + deterministik ve semantik denetimle **504 dengeli diyalog** üretildi. | `ml/data/diyaloglar.jsonl` (**504/504 geçti**, 0 kriz/moderasyon/tekrar/leakage). |
| **QLoRA eğitimi (`03`)** | Yalnızca Kaggle yollarına bağlıydı. | `03_lora_egitimi` **Google Colab + Drive + otomatik zip yükleme** uyumlu yapılıp Colab GPU'da eğitildi. | `duygu-lora.Q4_K_M.gguf` (`4,36 GB`) + `duygu_lora_adaptor.zip` + kör A/B testleri hazır. |
| **Ollama bağlantısı** | Ollama `0.40+` sürümleri `ADAPTER` direktifini kaldırdı. | Birleştirilmiş `duygu-lora.Q4_K_M.gguf` dosyası `ml/ollama/Modelfile` ile yerel Ollama'ya kuruldu. | `duygu-lora` canlı çalışıyor; temel modeldeki Çince kayması 3/30'dan **0/30**'a indi. |
| **Duygu modeli (BERTurk)** | Yerelde model yoktu; yedek anahtar kelime eşleşmeyen her mesaja `üzüntü` veriyordu. | `01_duygu_modeli` Colab uyumlu yapıldı; ayrıca Apple Silicon MPS'de TREMO + `yalnizlik.csv` ile 7 sınıflı BERTurk eğitilip backend'e bağlandı. | **Test Makro F1 = 0,9395** (doğruluk %93,0), `duygu_modeli: "gercek"` doğrulandı. |

---

## 1. Sentetik Empatik Diyalog Veri Seti (`ml/data/diyaloglar.jsonl`)

Kaggle'daki `02_sentetik_veri` kuyruğunda beklemek yerine, Analiz Raporu'ndaki tüm klinik ve anket kurallarına (Psikolog Hatice Atılgan görüşmesi + 108 kişilik öğrenci anketi) birebir uyumlu **504 kurgusal Türkçe diyalog** (toplam **3.022 mesaj**) üretildi ve iki aşamalı doğrulamadan geçirildi:

- **Dengeli dağılım:**
  - 7 duygu × **72** diyalog (`mutluluk`, `korku`, `ofke`, `uzuntu`, `tiksinme`, `saskinlik`, `yalnizlik`)
  - 3 yoğunluk × **168** diyalog (`hafif`, `orta`, `yoğun`)
  - 7 öğrenci konusu (`sinav`, `arkadaslik`, `aile`, `iliski`, `gelecek`, `yurt`, `maddi`)
  - 2–4 turlu konuşmalar (ortalama asistan yanıtı **30,6 kelime**, en fazla 80 kelime)
- **Klinik kurallar:**
  - Olumsuz genellemeleri (*"hayat çok kötü, insanlar hep bencil"*) onaylamadan duyguyu kabul etme ve yapıcı çerçeveleme örnekleri eklendi.
  - Yoğun olumsuz duygularda konuşmayı kesmeden, baskısız biçimde üniversite psikolojik danışma birimine yönlendirme (`"uzman desteğine yönlendirme"`, 113 tur) eklendi.
- **Doğrulama (`ml/data/kalite_raporu.json`):**
  - Deterministik kapı: **504/504 geçti** (`0` JSON hatası, `0` `kriz_kurallari.yaml` tetiklemesi, `0` `moderation.py` ihlali, `0` yakın-tekrar, `0` `test_mesajlari.csv` sızıntısı).
  - Semantik denetim: Tüm diyaloglar satır satır incelendi; tespit edilen 9 küçük Türkçe dilbilgisi/uzunluk noktası düzeltilip doğrulama yeniden geçirildi.
- **Puanlama örneklemi:** Ekip/psikolog 1–5 puanlaması için 7 duygu dengeli 50 örnek `ml/data/puanlama.csv` olarak çıkarıldı.

---

## 2. QLoRA İnce Ayarı (`03_lora_egitimi`, `Qwen2.5-7B-Instruct`)

- `ml/notebooks/src/03_lora_egitimi.py` ve `ml/notebooks/03_lora_egitimi.ipynb` **Google Colab + Google Drive + otomatik `.zip` yükleme** uyumlu hâle getirildi (Kaggle uyumluluğu da korundu).
- `diyaloglar.jsonl` (504 diyalog) ile Google Colab GPU üzerinde QLoRA (`r=16`, `lora_alpha=16`, 2 tur) eğitildi.
- Temel `Qwen2.5-7B` ile LoRA sürümünün 30 test mesajındaki karşılaştırması (`ml/data/degerlendirme/karsilastirma.csv`):
  - Temel `Qwen2.5-7B` 30 mesajın **3'ünde Çinceye kayıp** sistem istemini sızdırırken, LoRA sürümü **%100 Türkçe** ve 2–4 cümle aralığında tutarlı empatik yanıtlar üretti; olumsuz genelleme testlerinde (ör. ID 14, ID 30) genellemeyi onaylamadan çerçeveledi.
- Kör A/B değerlendirme dosyaları (`ml/data/degerlendirme/kor_puanlama.csv` ve `kor_anahtar.csv`) eklendi.
- Birleştirilmiş 4-bit model (`duygu-lora.Q4_K_M.gguf`, 4,36 GB) üretildi ve yerel Ollama'da `ollama create duygu-lora -f ml/ollama/Modelfile` ile doğrulandı.
  *(Not: Ollama 0.40+ sürümleri `Modelfile` içinde `ADAPTER` direktifini kaldırdığı için birleştirilmiş `.gguf` dosyası kullanılır.)*

---

## 3. Duygu Tanıma Modeli (BERTurk, 7 Sınıf)

- `ml/notebooks/src/01_duygu_modeli.py` ve `ml/notebooks/01_duygu_modeli.ipynb` Google Colab + `kagglehub` (`mansuralp/tremo` otomatik indirme) uyumlu hâle getirildi.
- `dbmdz/bert-base-turkish-cased` modeli TREMO (25.989 satır) + `ml/data/yalnizlik.csv` (149 satır) ile 3 tur eğitildi (`ml/data/duygu_metrikler.json`):
  - **Test Makro F1:** **`0,9395`** *(hedef ≥ 0,80)*
  - **Test Doğruluğu:** **%93,0** (2.390 test örneği)
  - Sınıf F1'leri: `mutluluk 0,947`, `korku 0,949`, `ofke 0,913`, `uzuntu 0,913`, `tiksinme 0,948`, `saskinlik 0,907`, `yalnizlik 1,000`.

---

## 4. Uçtan Uca Doğrulama

- `backend`: `pytest -q` → **13/13 geçti**.
- `frontend`: `npm run build` (`tsc -b && vite build`) → **0 hata**.
- Canlı sistem (`/api/saglik` üzerinden Vite → FastAPI → BERTurk + Ollama `duygu-lora`):
  - `duygu_modeli: "gercek"`, `llm: {durum: "bagli", model: "duygu-lora"}` doğrulandı.
  - Mutluluk (`1,00`), korku (`1,00`), öfke (`0,99`), yalnızlık (`1,00`) mesajlarında gerçek BERTurk sınıflandırması ve `duygu-lora` akışlı yanıtları doğrulandı.
  - Kriz testi (`"Artık yaşamak istemiyorum."`) **12,4 ms** içinde dil modeline gitmeden sabit kriz kartı döndü.

---

## 5. Ekip Üyeleri İçin Büyük Model Dosyalarının Kurulumu (Google Drive)

GitHub'a girmeyen büyük ağırlık dosyaları ekip Google Drive klasöründe paylaşılır:

1. **`duygu_modeli.zip` (~392 MB):** İçeriğini `backend/models/duygu_modeli/` klasörüne açın (`config.json` doğrudan bu klasörde olmalı) ve `backend/.venv` içine `pip install -r requirements-ml.txt` kurun.
2. **`duygu-lora.Q4_K_M.gguf` (~4,36 GB):** `ml/ollama/` klasörüne koyup şu komutu çalıştırın:
   ```bash
   cd ml/ollama
   ollama create duygu-lora -f Modelfile
   ```
3. **`backend/.env`:**
   ```env
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_MODEL=duygu-lora
   ```

---

## 6. Kalan İşler

- [ ] `ml/data/degerlendirme/kor_puanlama.csv` dosyasının ekip/psikolog tarafından puanlanması (`python ml/scripts/lora_puanlari.py kor_puanlama.csv kor_anahtar.csv`)
- [ ] Kriz şablon metinlerinin (`backend/data/kriz_sablonlari.yaml`) psikolog onayı ve üniversite danışma birimi iletişim bilgisinin eklenmesi
- [ ] Gerçek dil modeli (`duygu-lora` / vLLM) ile 20 eşzamanlı kullanıcı yük testi (`backend/scripts/yuk_testi.py`)
