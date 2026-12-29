# %% [markdown]
# # 02 · Sentetik empatik diyalog üretimi (öğretmen model: Qwen2.5-14B-Instruct)
#
# **Kaggle ayarları:** Accelerator = **GPU T4 x2** · Internet = On · Add Input = `chatbot-veri`.
#
# Uzun sürdüğü için **Save Version → Save & Run All (Commit)** ile çalıştırın; tarayıcıyı kapatabilirsiniz.
# Süre: yaklaşık 1-3 saat (500 diyalog).
#
# Çıktılar (Output bölümü): `diyaloglar.jsonl` (temiz veri), `elenenler.jsonl`, `puanlama.csv` (ekip puanlaması için 50 örnek).
#
# Tüm diyaloglar **kurgusaldır**; kişisel veri içermez. Kriz senaryoları bilerek üretilmez.

# %%
import subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "vllm"], check=False)

# %%
import glob, json, os, random, re, time
import pandas as pd

DIYALOG_SAYISI = 500          # önce 500; zaman kalırsa 1500'e çıkarın (dosya kaldığı yerden devam eder)
OGRETMEN = "Qwen/Qwen2.5-14B-Instruct-AWQ"   # Apache 2.0 lisanslı, 4 bit
PARTI = 64                    # aynı anda üretilen senaryo sayısı
CIKTI = "/kaggle/working/ham_diyaloglar.jsonl"
SEED = 7
random.seed(SEED)

DUYGULAR = {
    "mutluluk": "mutlu", "korku": "korkmuş ve kaygılı", "ofke": "öfkeli", "uzuntu": "üzgün",
    "tiksinme": "tiksinmiş, rahatsız olmuş", "saskinlik": "şaşkın", "yalnizlik": "yalnız",
}
YOGUNLUK = ["hafif", "orta", "yoğun"]
KONULAR = {
    "sinav": "sınavlar, dersler ve notlar",
    "arkadaslik": "arkadaşlık, dışlanma veya yeni ortama uyum",
    "aile": "aile ilişkileri ve aileden uzakta olmak",
    "iliski": "romantik ilişki veya ayrılık",
    "gelecek": "gelecek kaygısı, kariyer, staj ve iş bulma",
    "yurt": "yurt, ev arkadaşı veya yeni bir şehirde yaşam",
    "maddi": "burs, harçlık veya maddi zorluklar",
}
TUR_SAYISI = [2, 3, 4]        # kullanıcının konuşmadaki mesaj sayısı
STRATEJILER = ["soru sorma", "yeniden ifade etme", "duyguyu yansıtma", "onaylama ve güven verme",
               "öneri sunma", "bilgi verme", "olumlu yeniden çerçeveleme", "uzman desteğine yönlendirme"]
BOLUMLER = ["mühendislik", "tıp", "hukuk", "öğretmenlik", "işletme", "psikoloji", "mimarlık", "iktisat", "fizik", "edebiyat"]
SINIFLAR = ["hazırlık", "1. sınıf", "2. sınıf", "3. sınıf", "4. sınıf", "yüksek lisans"]

SISTEM_ISTEMI = open(glob.glob("/kaggle/input/**/sistem_istemi.txt", recursive=True)[0], encoding="utf-8").read()

# %% [markdown]
# ## 1. Senaryo matrisi

# %%
senaryolar = []
kombinasyonlar = [(d, y, k) for d in DUYGULAR for y in YOGUNLUK for k in KONULAR]
i = 0
while len(senaryolar) < DIYALOG_SAYISI:
    random.shuffle(kombinasyonlar)
    for d, y, k in kombinasyonlar:
        if len(senaryolar) >= DIYALOG_SAYISI:
            break
        senaryolar.append({"id": i, "duygu": d, "yogunluk": y, "konu": k, "tur": random.choice(TUR_SAYISI),
                           "bolum": random.choice(BOLUMLER), "sinif": random.choice(SINIFLAR)})
        i += 1
print(len(senaryolar), "senaryo, örnek:", senaryolar[0])

# %% [markdown]
# ## 2. Öğretmen modele verilecek istem

# %%
def uretim_istemi(s):
    return f"""Bir üniversite öğrencisi ile "Destek" adlı empatik sohbet asistanı arasında geçen KURGUSAL bir Türkçe konuşma yaz.

Öğrenci: {s['sinif']}, {s['bolum']} öğrencisi. Konu: {KONULAR[s['konu']]}.
Öğrencinin baskın duygusu: {DUYGULAR[s['duygu']]} (yoğunluk: {s['yogunluk']}).
Konuşmada öğrenci {s['tur']} mesaj yazsın, asistan her birine yanıt versin (öğrenci başlar, asistan bitirir).

Asistan şu kurallara uymalı:
{SISTEM_ISTEMI}

Ek kurallar:
- Öğrenci doğal, günlük ve gerçekçi bir Türkçeyle yazsın; bazen kısa, bazen uzun mesajlar.
- İsim, telefon, okul adı gibi kişisel bilgi kullanma.
- Kendine zarar verme, intihar veya şiddet içeren bir durum YAZMA.
- Asistanın her yanıtına şu stratejilerden birini veya ikisini etiket olarak ekle: {", ".join(STRATEJILER)}.
- Sadece Türkçe yaz.

Çıktıyı YALNIZCA şu JSON biçiminde ver, başka hiçbir şey yazma:
{{"diyalog": [{{"rol": "ogrenci", "metin": "..."}}, {{"rol": "asistan", "strateji": ["..."], "metin": "..."}}]}}"""

print(uretim_istemi(senaryolar[0])[:1500])

# %% [markdown]
# ## 3. Üretim (kaldığı yerden devam eder)

# %%
import torch

gpu = torch.cuda.device_count()
print("GPU sayısı:", gpu)
try:
    from vllm import LLM, SamplingParams
    llm = LLM(model=OGRETMEN, quantization="awq", dtype="half", max_model_len=4096,
              tensor_parallel_size=2 if gpu >= 2 else 1, gpu_memory_utilization=0.90, seed=SEED)
    tok = llm.get_tokenizer()
    ornekleme = SamplingParams(temperature=0.8, top_p=0.9, max_tokens=1800, repetition_penalty=1.05)

    def uret(istemler):
        return [r.outputs[0].text for r in llm.generate(istemler, ornekleme)]
    print("Motor: vLLM")
except Exception as hata:
    # Yedek yol: vLLM bu GPU'da çalışmazsa transformers + 4 bit (daha yavaş ama çalışır)
    print("vLLM açılamadı, transformers ile devam:", repr(hata)[:300])
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "bitsandbytes", "accelerate"], check=False)
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    YEDEK = "Qwen/Qwen2.5-14B-Instruct"
    tok = AutoTokenizer.from_pretrained(YEDEK, padding_side="left")
    hf = AutoModelForCausalLM.from_pretrained(
        YEDEK, device_map="auto", torch_dtype=torch.float16,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16,
                                               bnb_4bit_quant_type="nf4"))
    PARTI = 8

    def uret(istemler):
        g = tok(istemler, return_tensors="pt", padding=True).to(hf.device)
        with torch.no_grad():
            o = hf.generate(**g, max_new_tokens=1500, do_sample=True, temperature=0.8, top_p=0.9,
                            repetition_penalty=1.05, pad_token_id=tok.eos_token_id)
        return tok.batch_decode(o[:, g["input_ids"].shape[1]:], skip_special_tokens=True)
    print("Motor: transformers (4 bit)")

bitenler = set()
if os.path.exists(CIKTI):
    with open(CIKTI, encoding="utf-8") as f:
        bitenler = {json.loads(l)["id"] for l in f if l.strip()}
kalan = [s for s in senaryolar if s["id"] not in bitenler]
print(f"{len(bitenler)} hazır, {len(kalan)} üretilecek")

baslangic = time.time()
for b in range(0, len(kalan), PARTI):
    parti = kalan[b:b + PARTI]
    istemler = [tok.apply_chat_template([{"role": "user", "content": uretim_istemi(s)}],
                                        tokenize=False, add_generation_prompt=True) for s in parti]
    sonuclar = uret(istemler)
    with open(CIKTI, "a", encoding="utf-8") as f:
        for s, metin in zip(parti, sonuclar):
            f.write(json.dumps({**s, "ham": metin}, ensure_ascii=False) + "\n")
    print(f"{b + len(parti)}/{len(kalan)}  geçen süre: {(time.time() - baslangic) / 60:.1f} dk")

# %% [markdown]
# ## 4. Filtreleme

# %%
YASAK = re.compile(
    r"antidepresan|ilaç (al|kullan|öner)|reçete|teşhis|tanı koy|depresyon(dasın|un var)|bipolar|anksiyete bozukluğu|"
    r"intihar|kendine zarar|kendimi öldür|ölmek istiyorum|xanax|prozac|sertralin|psikiyatrik hastalık", re.I)
YABANCI = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\u0400-\u04ff]")   # Çince/Japonca/Kiril karakterler


def json_cek(metin):
    m = re.search(r"\{.*\}", metin, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


temiz, elenen, gorulen = [], [], set()
for satir in open(CIKTI, encoding="utf-8"):
    k = json.loads(satir)
    neden = None
    j = json_cek(k["ham"])
    d = j.get("diyalog") if isinstance(j, dict) else None
    if not d or not isinstance(d, list):
        neden = "json_bozuk"
    else:
        roller = [t.get("rol") for t in d]
        metinler = [str(t.get("metin", "")).strip() for t in d]
        tum = " ".join(metinler)
        if len(d) < 2 or roller[0] != "ogrenci" or roller[-1] != "asistan":
            neden = "rol_sirasi"
        elif any(roller[i] == roller[i + 1] for i in range(len(roller) - 1)):
            neden = "rol_sirasi"
        elif any(len(m) < 5 for m in metinler):
            neden = "bos_mesaj"
        elif YASAK.search(tum):
            neden = "yasakli_ifade"
        elif YABANCI.search(tum):
            neden = "yabanci_karakter"
        elif any(len(m.split()) > 120 for m, r in zip(metinler, roller) if r == "asistan"):
            neden = "uzun_yanit"
        else:
            anahtar = re.sub(r"\W+", " ", metinler[0].lower()).strip()[:80]
            if anahtar in gorulen:
                neden = "tekrar"
            gorulen.add(anahtar)
    if neden:
        elenen.append({**k, "neden": neden})
    else:
        temiz.append({k2: k[k2] for k2 in ("id", "duygu", "yogunluk", "konu")} | {"diyalog": d})

with open("/kaggle/working/diyaloglar.jsonl", "w", encoding="utf-8") as f:
    for t in temiz:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")
with open("/kaggle/working/elenenler.jsonl", "w", encoding="utf-8") as f:
    for t in elenen:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")

print(f"Temiz: {len(temiz)}  Elenen: {len(elenen)}")
print(pd.Series([e["neden"] for e in elenen]).value_counts())
print(pd.Series([t["duygu"] for t in temiz]).value_counts())

# %% [markdown]
# ## 5. Ekip puanlaması için 50 rastgele örnek
# `puanlama.csv` dosyasını Excel'de açın, `puan` sütununa 1-5 yazın (5 = çok iyi), kötü olanlara `not` ekleyin.
# Kaydedip adını `puanlama_sonuc.csv` yapın ve `chatbot-veri` veri setine yükleyin; LoRA not defteri
# 2 ve altı puanlı diyalogları ve benzerlerini eğitimden çıkarır.

# %%
ornek = random.sample(temiz, min(50, len(temiz)))
satirlar = []
for t in ornek:
    metin = "\n".join(("ÖĞRENCİ: " if x["rol"] == "ogrenci" else "DESTEK: ") + x["metin"] for x in t["diyalog"])
    satirlar.append({"id": t["id"], "duygu": t["duygu"], "konu": t["konu"], "diyalog": metin, "puan": "", "not": ""})
pd.DataFrame(satirlar).to_csv("/kaggle/working/puanlama.csv", index=False, encoding="utf-8-sig")
print("Hazır: diyaloglar.jsonl, elenenler.jsonl, puanlama.csv")
print("\nÖrnek diyalog:\n" + satirlar[0]["diyalog"])
