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

## 3. Sentetik veri: `02_sentetik_veri.ipynb`
- [x] Yeni sekmede yeni not defteri açıldı, `02_sentetik_veri.ipynb` import edildi
- [x] Sağ panel: GPU T4 x2, Internet On, input olarak `chatbot-veri`
- [x] **Save Version** ile çalıştırıldı (arka planda çalışıyor, canlı çıktı göstermez; ilerleme "active events" → log)
- [ ] Kuyruktan çıktı, "Running" oldu (Salih'in hesabında uzun süre "Queued" kaldı)
- [x] **Yedek yol:** `02_sentetik_veri.ipynb` + `sistem_istemi.txt` arkadaşa gönderildi
- [ ] Arkadaş Run All ile başlattı (hangisi önce biterse o kullanılır)
- [ ] Bitti (1-3 saat). Kaydedilen sürümün Output bölümünden `diyaloglar.jsonl` ve `puanlama.csv` indirildi
- [ ] `puanlama.csv` Excel'de açıldı, `puan` sütununa 1-5 yazıldı, `puanlama_sonuc.csv` adıyla kaydedildi

## 4. LoRA: `03_lora_egitimi.ipynb`
- [ ] `chatbot-veri` → yeni sürüm: `diyaloglar.jsonl` (ve varsa `puanlama_sonuc.csv`) eklendi
- [ ] `03_lora_egitimi.ipynb` import edildi, GPU T4, Internet On, input `chatbot-veri` (en son sürüm)
- [ ] **Save Version** ile çalıştırıldı (1-2 saat + 20 dk)
- [ ] Output'tan indirildi: `duygu-lora.Q4_K_M.gguf`, `duygu_lora_adaptor.zip`, `karsilastirma.csv`, `kor_puanlama.csv`, `kor_anahtar.csv`, `egitim_kaydi.json`
- [ ] `kor_puanlama.csv` puanlandı (A ve B yanıtlarına 1-5)

## 5. Ollama (02 çalışırken yapılabilir)
- [ ] Hangi bilgisayar olacağına karar verildi (en az 8 GB ekran kartı tercih; bu laptop 4 GB)
- [ ] [ollama.com/download](https://ollama.com/download) indirildi ve kuruldu
- [ ] PowerShell: `ollama pull qwen2.5:7b`
- [ ] `duygu-lora.Q4_K_M.gguf` dosyası `ml\ollama` klasörüne kondu
- [ ] PowerShell (`ml\ollama` klasöründe): `ollama create duygu-lora -f Modelfile`
- [ ] Deneme: `ollama run duygu-lora "Bu şehirde kimseyi tanımıyorum"`

## 6. Modelleri uygulamaya bağla
- [x] `duygu_modeli.zip` → `backend\models\duygu_modeli\` klasörüne açıldı (Claude)
- [x] Duygu modeli arka uçta çalışıyor: 30 test mesajında 26/30 doğru, ~48 ms/mesaj
- [x] Uygulama uçtan uca denendi (kayıt, sohbet, duygu etiketi, kriz kartı) — dil modeli şimdilik sahte
- [x] Yük testi (sahte modelle): 20 eşzamanlı kullanıcı, 100/100 yanıt, ilk parça %95'lik 0,47 sn (bulunan bağlantı havuzu hatası düzeltildi)
- [ ] Ollama bağlandı (`backend\.env` içinde `LLM_BASE_URL`, README'de anlatıldı)
- [ ] LoRA sürümü bağlandı (`LLM_MODEL=duygu-lora`)
