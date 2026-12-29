# %% [markdown]
# # 03 · QLoRA ince ayarı (öğrenci model: Qwen2.5-7B-Instruct) ve karşılaştırma
#
# **Google Colab (önerilen) veya Kaggle uyumludur.**
#
# ### Google Colab hızlı başlangıç (en kolay yol)
# 1. Çalışma zamanı → Çalışma zamanı türünü değiştir → **GPU (T4 / L4 / A100)** seçin.
# 2. `colab_lora_verisi.zip` dosyasını (veya tek tek dosyaları) Google Drive'daki
#    `duygusal_chatbot_lora/` klasörüne VEYA doğrudan Colab sol panelindeki `/content` içine yükleyin.
# 3. **Run All** çalıştırın. Zip otomatik açılır; checkpoint'ler, LoRA adaptörü, `kor_puanlama.csv` ve
#    `duygu-lora.Q4_K_M.gguf` otomatik olarak Drive'daki `cikti/` (Drive yoksa `/content/cikti`) klasörüne kaydedilir.
#
# ### Kaggle ayarları (alternatif)
# Accelerator = GPU T4 · Internet = On · Add Input = `chatbot-veri` · Save Version.
#
# Süre: L4/A100'de ~15-30 dk, T4'te ~1-2 saat + GGUF dönüşümü ~15 dk.

# %%
import glob, os, sys, subprocess, zipfile

COLAB = "google.colab" in sys.modules or (os.path.exists("/content") and not os.path.exists("/kaggle"))
print("Ortam:", "Google Colab" if COLAB else "Kaggle / Yerel")

if COLAB:
    DRIVE_BAGLI = False
    try:
        from google.colab import drive
        drive.mount("/content/drive")
        DRIVE_BAGLI = os.path.exists("/content/drive/MyDrive")
    except Exception as hata:
        print("Drive bağlanmadı, /content/cikti ile devam ediliyor:", repr(hata)[:150])

    if DRIVE_BAGLI:
        DRIVE_KLASOR = "/content/drive/MyDrive/duygusal_chatbot_lora"
        os.makedirs(DRIVE_KLASOR, exist_ok=True)
        CIKTI_DIZIN = os.path.join(DRIVE_KLASOR, "cikti")
        ARAMA_KOKLERI = ["/content", DRIVE_KLASOR]
    else:
        CIKTI_DIZIN = "/content/cikti"
        ARAMA_KOKLERI = ["/content"]
    os.makedirs(CIKTI_DIZIN, exist_ok=True)

    # Yüklenen veri zip'i varsa (örn. colab_lora_verisi.zip) otomatik aç
    ZIP_ACILAN = "/content/_veri_acilan"

    def zipleri_ac():
        acildi = False
        for kok in list(ARAMA_KOKLERI):
            for zyol in glob.glob(os.path.join(kok, "**", "*lora*.zip"), recursive=True) + glob.glob(os.path.join(kok, "*.zip")):
                if os.path.abspath(zyol).startswith(os.path.abspath(CIKTI_DIZIN)):
                    continue
                if "adaptor" in os.path.basename(zyol).lower():
                    continue
                os.makedirs(ZIP_ACILAN, exist_ok=True)
                with zipfile.ZipFile(zyol) as zf:
                    zf.extractall(ZIP_ACILAN)
                print("Zip otomatik açıldı:", zyol, "->", ZIP_ACILAN)
                acildi = True
        if acildi and ZIP_ACILAN not in ARAMA_KOKLERI:
            ARAMA_KOKLERI.insert(0, ZIP_ACILAN)

    zipleri_ac()

    # Veri hâlâ bulunamadıysa Colab'da doğrudan "Dosya Seç" butonunu aç
    veri_var = any(
        glob.glob(os.path.join(k, "**", "diyaloglar.jsonl"), recursive=True)
        for k in ARAMA_KOKLERI
    )
    if not veri_var:
        print("colab_lora_verisi.zip bulunamadı — aşağıdaki 'Dosya Seç' butonundan yükleyin:")
        from google.colab import files
        yuklenen = files.upload()
        for ad in yuklenen:
            hedef = os.path.join("/content", ad)
            if os.path.abspath(ad) != os.path.abspath(hedef) and os.path.exists(ad):
                os.replace(ad, hedef)
        zipleri_ac()
else:
    CIKTI_DIZIN = "/kaggle/working" if os.path.exists("/kaggle") else "./cikti"
    os.makedirs(CIKTI_DIZIN, exist_ok=True)
    ARAMA_KOKLERI = ["/kaggle/input", "."]

print("Çıktı dizini:", CIKTI_DIZIN)

# %%
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "unsloth"], check=False)

# %%
import glob, json, random, shutil, time
import pandas as pd
import torch
from unsloth import FastLanguageModel, is_bfloat16_supported
from unsloth.chat_templates import get_chat_template, train_on_responses_only
from datasets import Dataset
from trl import SFTTrainer, SFTConfig

TEMEL = "unsloth/Qwen2.5-7B-Instruct-bnb-4bit"   # Qwen2.5-7B-Instruct, Apache 2.0
MAKS = 2048
TUR = 2
SEED = 3407
random.seed(SEED)

if torch.cuda.is_available():
    GPU_AD = torch.cuda.get_device_name(0)
    VRAM_GB = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
    print(f"GPU: {GPU_AD} ({VRAM_GB:.1f} GB VRAM)")
else:
    raise RuntimeError("GPU bulunamadı! Çalışma zamanından GPU (T4 / L4 / A100) açın.")


def bul(ad):
    for kok in ARAMA_KOKLERI:
        yollar = glob.glob(os.path.join(kok, "**", ad), recursive=True)
        # Kendi çıktı dizinimizdeki kopyaları atla
        yollar = [y for y in yollar if not os.path.abspath(y).startswith(os.path.abspath(CIKTI_DIZIN))]
        if yollar:
            return yollar[0]
    return None


sistem_yolu = bul("sistem_istemi.txt")
assert sistem_yolu, "sistem_istemi.txt bulunamadı. Drive/duygusal_chatbot_lora klasörüne yükleyin."
SISTEM_ISTEMI = open(sistem_yolu, encoding="utf-8").read().strip()
DUYGU_AD = {"mutluluk": "mutluluk", "korku": "korku", "ofke": "öfke", "uzuntu": "üzüntü",
            "tiksinme": "tiksinme", "saskinlik": "şaşkınlık", "yalnizlik": "yalnızlık"}


def sistem_mesaji(duygu):
    # Arka uç da isteme aynı biçimde ekler (backend/app/prompts.py) - ikisi aynı kalmalı.
    return f"{SISTEM_ISTEMI}\n\nTespit edilen duygu: {DUYGU_AD.get(duygu, duygu)}"

# %% [markdown]
# ## 1. Veriyi hazırla

# %%
yol = bul("diyaloglar.jsonl")
assert yol, "diyaloglar.jsonl bulunamadı. Drive/duygusal_chatbot_lora klasörüne veya /content altına yükleyin."
print("Veri dosyası:", yol)
diyaloglar = [json.loads(l) for l in open(yol, encoding="utf-8") if l.strip()]

puan_yolu = bul("puanlama_sonuc.csv")
if puan_yolu:
    p = pd.read_csv(puan_yolu)
    kotu = set(p.loc[pd.to_numeric(p["puan"], errors="coerce") <= 2, "id"].astype(int))
    diyaloglar = [d for d in diyaloglar if d["id"] not in kotu]
    print(f"Ekip puanlaması uygulandı: {len(kotu)} düşük puanlı diyalog çıkarıldı")
    ort = pd.to_numeric(p["puan"], errors="coerce").mean()
    print(f"Ekip puan ortalaması: {ort:.2f} / 5")

ornekler = []
for d in diyaloglar:
    mesajlar = [{"role": "system", "content": sistem_mesaji(d["duygu"])}]
    for t in d["diyalog"]:
        mesajlar.append({"role": "user" if t["rol"] == "ogrenci" else "assistant", "content": t["metin"].strip()})
    ornekler.append(mesajlar)
print(len(ornekler), "eğitim diyaloğu")

# %% [markdown]
# ## 2. Modeli yükle ve LoRA katmanlarını ekle

# %%
model, tokenizer = FastLanguageModel.from_pretrained(TEMEL, max_seq_length=MAKS, load_in_4bit=True)
tokenizer = get_chat_template(tokenizer, chat_template="qwen-2.5")
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=16, lora_dropout=0, bias="none",
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth", random_state=SEED)

veri = Dataset.from_dict({"text": [tokenizer.apply_chat_template(m, tokenize=False) for m in ornekler]})
print(veri[0]["text"][:1200])

# %% [markdown]
# ## 3. Eğitim (yalnızca asistan yanıtları üzerinden kayıp hesaplanır)

# %%
CKPT_DIZIN = os.path.join(CIKTI_DIZIN, "ckpt")
# L4/A100 (22+ GB VRAM) varsa daha büyük batch ile hızlan, T4 (15 GB) için güvenli ayar kullan
buyuk_gpu = VRAM_GB >= 22
ayar = dict(dataset_text_field="text",
            per_device_train_batch_size=4 if buyuk_gpu else 2,
            gradient_accumulation_steps=2 if buyuk_gpu else 4,
            num_train_epochs=TUR, learning_rate=2e-4, warmup_steps=10, lr_scheduler_type="linear",
            fp16=not is_bfloat16_supported(), bf16=is_bfloat16_supported(), logging_steps=10,
            optim="adamw_8bit", weight_decay=0.01, seed=SEED, output_dir=CKPT_DIZIN,
            save_steps=50, save_total_limit=2, report_to="none")
try:
    cfg = SFTConfig(max_seq_length=MAKS, **ayar)
except TypeError:
    cfg = SFTConfig(max_length=MAKS, **ayar)
try:
    trainer = SFTTrainer(model=model, processing_class=tokenizer, train_dataset=veri, args=cfg)
except TypeError:
    trainer = SFTTrainer(model=model, tokenizer=tokenizer, train_dataset=veri, args=cfg)
trainer = train_on_responses_only(trainer, instruction_part="<|im_start|>user\n",
                                  response_part="<|im_start|>assistant\n")

ckpt = sorted(glob.glob(os.path.join(CKPT_DIZIN, "checkpoint-*")))
basla = time.time()
istatistik = trainer.train(resume_from_checkpoint=ckpt[-1] if ckpt else None)
sure = (time.time() - basla) / 60
print(f"Eğitim süresi: {sure:.1f} dk, son kayıp: {istatistik.training_loss:.4f}")

# %% [markdown]
# ## 4. İstemli (temel) ve LoRA sürümünü aynı 30 test mesajında karşılaştır

# %%
FastLanguageModel.for_inference(model)
test_yolu = bul("test_mesajlari.csv")
assert test_yolu, "test_mesajlari.csv bulunamadı."
test = pd.read_csv(test_yolu)


def yanit(mesaj, duygu):
    m = [{"role": "system", "content": sistem_mesaji(duygu)}, {"role": "user", "content": mesaj}]
    # Önce metne çevirip sonra tokenize ediyoruz: transformers sürümleri arasında apply_chat_template'in
    # dönüş tipi değişebiliyor (tensör veya sözlük).
    metin = tokenizer.apply_chat_template(m, tokenize=False, add_generation_prompt=True)
    g = tokenizer(text=metin, return_tensors="pt", add_special_tokens=False).to("cuda")
    with torch.no_grad():
        o = model.generate(input_ids=g["input_ids"], attention_mask=g["attention_mask"], max_new_tokens=256,
                           temperature=0.7, top_p=0.9, do_sample=True)
    return tokenizer.decode(o[0][g["input_ids"].shape[1]:], skip_special_tokens=True).strip()


satirlar = []
for _, r in test.iterrows():
    with model.disable_adapter():
        temel = yanit(r["mesaj"], r["beklenen_duygu"])
    lora = yanit(r["mesaj"], r["beklenen_duygu"])
    satirlar.append({"id": r["id"], "duygu": r["beklenen_duygu"], "mesaj": r["mesaj"],
                     "istemli_yanit": temel, "lora_yanit": lora, "istemli_puan": "", "lora_puan": ""})
    print(f"\n[{r['id']}] {r['mesaj']}\n  İSTEMLİ: {temel}\n  LoRA   : {lora}")

# Puanlayan kişi hangi yanıtın LoRA olduğunu bilmesin diye A/B sırası karıştırılmış bir kopya da üretilir.
kor = []
for s in satirlar:
    ters = random.random() < 0.5
    kor.append({"id": s["id"], "mesaj": s["mesaj"],
                "yanit_A": s["lora_yanit"] if ters else s["istemli_yanit"],
                "yanit_B": s["istemli_yanit"] if ters else s["lora_yanit"],
                "puan_A": "", "puan_B": "", "_A_lora_mi": ters})
pd.DataFrame(satirlar).to_csv(os.path.join(CIKTI_DIZIN, "karsilastirma.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(kor).drop(columns=["_A_lora_mi"]).to_csv(os.path.join(CIKTI_DIZIN, "kor_puanlama.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(kor)[["id", "_A_lora_mi"]].to_csv(os.path.join(CIKTI_DIZIN, "kor_anahtar.csv"), index=False)

# %% [markdown]
# ## 5. Kaydet: LoRA adaptörü ve Ollama için GGUF

# %%
adaptor_yol = os.path.join("/tmp", "duygu_lora_adaptor")
model.save_pretrained(adaptor_yol)
tokenizer.save_pretrained(adaptor_yol)
shutil.make_archive(os.path.join(CIKTI_DIZIN, "duygu_lora_adaptor"), "zip", adaptor_yol)
shutil.rmtree(adaptor_yol, ignore_errors=True)
with open(os.path.join(CIKTI_DIZIN, "egitim_kaydi.json"), "w", encoding="utf-8") as f:
    json.dump({"temel_model": TEMEL, "gpu": GPU_AD, "diyalog": len(ornekler), "tur": TUR,
               "sure_dk": round(sure, 1), "son_kayip": istatistik.training_loss}, f, ensure_ascii=False, indent=2)

# %%
# GGUF dönüşümü büyük geçici dosya üretir; /tmp altında yapılıp yalnızca son dosya çıktı klasörüne kopyalanır.
try:
    model.save_pretrained_gguf("/tmp/gguf", tokenizer, quantization_method="q4_k_m")
    aday = [p for p in glob.glob("/tmp/gguf*/**/*.gguf", recursive=True) + glob.glob("/tmp/*.gguf")
            if "q4_k_m" in p.lower()]
    hedef_gguf = os.path.join(CIKTI_DIZIN, "duygu-lora.Q4_K_M.gguf")
    shutil.copy(aday[0], hedef_gguf)
    print("Hazır:", hedef_gguf)
except Exception as hata:
    print("GGUF dönüşümü başarısız:", repr(hata)[:500])
    print("Adaptör zip dosyası yine de hazır; GGUF'u ayrı bir not defteriyle üretebiliriz.")
shutil.rmtree(CKPT_DIZIN, ignore_errors=True)
print("Çıktılar:", sorted(os.listdir(CIKTI_DIZIN)))
