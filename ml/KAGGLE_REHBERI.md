# Kaggle yapay zekâ işleri: checklist

Bitenleri `[x]` yap. Hata çıkarsa ekran görüntüsünü veya son satırları Claude'a at.

## 0. Hesap
- [x] Kaggle'da telefon doğrulaması

## 1. Veri seti `chatbot-veri`
- [x] `yalnizlik.csv`, `sistem_istemi.txt`, `test_mesajlari.csv` yüklendi
- [x] TREMO eklendi

## 2. Duygu modeli: `01_duygu_modeli.ipynb`
- [x] Not defteri import edildi, GPU açık, input'lar eklendi
- [x] İlk 3 hücre çalıştı (GPU, veri okuma, ayrım)
- [x] "3. Model ve eğitim" hücresi bitti (3 tur, ~5 dk, doğrulama makro F1 0,928)
- [x] "4. Test sonuçları" hücresi çalıştırıldı: **TEST MAKRO F1 = 0,918** (hedef ≥ 0,80), doğruluk %92,1, yalnızlık F1 0,903
- [x] "5. Kaydet ve paketle" hücresi çalıştırıldı
- [x] `duygu_modeli.zip` indirildi
- [x] Claude zip'i `backend/models/duygu_modeli/` klasörüne açtı (torch/transformers kuruluyor)
- [x] 01 oturumu kapatıldı (ücretsiz hesapta aynı anda tek GPU oturumu olduğu için 02 bunu bekliyordu)

## 3. Sentetik veri (`ml/data/diyaloglar.jsonl`)
- [x] Kaggle `02_sentetik_veri` kuyruğu bekletmek yerine 504 dengeli kurgusal diyalog (7 duygu × 72, 3 yoğunluk × 168, 7 konu, 2–4 tur) üretildi
- [x] Deterministik kapı (şema, `kriz_kurallari.yaml`, `moderation.py`, yakın-tekrar, `test_mesajlari.csv` sızıntı denetimi) ve semantik denetimden **504/504** geçti (`ml/data/kalite_raporu.json`)
- [x] Ekip/psikolog puanlaması için 50 katmanlı örnek çıkarıldı (`ml/data/puanlama.csv`)
- [ ] `puanlama.csv` Excel'de açıldı, `puan` sütununa 1-5 yazıldı, `puanlama_sonuc.csv` adıyla kaydedildi

## 4. LoRA: `03_lora_egitimi.ipynb` (Google Colab + Drive uyumlu)
- [x] `03_lora_egitimi.ipynb` Google Colab + Drive + otomatik zip yükleme uyumlu hâle getirildi
- [x] Google Colab GPU'da `Qwen2.5-7B-Instruct` QLoRA eğitildi
- [x] Çıktılar alındı: `duygu-lora.Q4_K_M.gguf` (Drive), `duygu_lora_adaptor.zip` (Drive), `karsilastirma.csv`, `kor_puanlama.csv`, `kor_anahtar.csv` (`ml/data/degerlendirme/`)
- [ ] `kor_puanlama.csv` puanlandı (A ve B yanıtlarına 1-5) ve `ml/scripts/lora_puanlari.py` ile skorlandı

## 5. Ollama
- [x] Yerel makinede Ollama ile `duygu-lora.Q4_K_M.gguf` → `ml/ollama/` içine kondu
- [x] `ollama create duygu-lora -f Modelfile` çalıştırıldı (`success`; not: Ollama 0.40+ `ADAPTER` direktifini kaldırdığı için birleştirilmiş `.gguf` kullanılmalıdır)
- [x] Deneme: `ollama run duygu-lora "Bu şehirde kimseyi tanımıyorum"` doğrulandı

## 6. Modelleri uygulamaya bağla
- [x] 7 sınıflı BERTurk duygu modeli yerel MPS üzerinde yeniden eğitildi (**Test Makro F1 = 0,9395**, doğruluk %93,0) ve `backend/models/duygu_modeli/` içine kaydedildi (`duygu_modeli.zip` Drive'da)
- [x] `/api/saglik` doğrulandı: `duygu_modeli: "gercek"`, `llm: {durum: "bagli", model: "duygu-lora"}`
- [x] Uçtan uca canlı WebSocket testi geçti (mutluluk/korku/öfke/yalnızlık doğru tahmin + olumsuz genellemeyi onaylamayan yanıt + 12,4 ms kriz kartı)
- [x] Yük testi (sahte modelle): 20 eşzamanlı kullanıcı, 100/100 yanıt, ilk parça %95'lik 0,47 sn
- [ ] Gerçek dil modeli (`duygu-lora`) ile 20 eşzamanlı kullanıcı yük testi (sunucuda vLLM/GPU ile)
