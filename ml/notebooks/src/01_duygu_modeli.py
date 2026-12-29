# %% [markdown]
# # 01 · Duygu tanıma modeli (BERTurk, 7 sınıf)
#
# **Kaggle ayarları (sağ panel):** Accelerator = GPU T4 · Internet = On ·
# Add Input = `mansuralp/tremo` ve kendi `chatbot-veri` veri setin.
#
# Sonra **Run All**. Yaklaşık 20-40 dakika sürer.
# Çıktı: `/kaggle/working/duygu_modeli.zip` ve `metrikler.json` (sağdaki Output bölümünden indir).

# %%
import glob, json, os, random, re, shutil, zipfile
import numpy as np
import pandas as pd
import torch

SEED = 42
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)

MODEL_ADI = "dbmdz/bert-base-turkish-cased"   # BERTurk
MAKS_UZUNLUK = 128
TUR = 3
YALNIZLIK_COGALTMA = 8   # az sayıdaki yalnızlık örneği eğitimde bu kadar tekrarlanır

ETIKETLER = ["mutluluk", "korku", "ofke", "uzuntu", "tiksinme", "saskinlik", "yalnizlik"]
ETIKET_ID = {e: i for i, e in enumerate(ETIKETLER)}

print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "YOK - sağ panelden GPU açın!")

# %% [markdown]
# ## 1. Verileri bul ve oku

# %%
tum_dosyalar = [p for p in glob.glob("/kaggle/input/**/*", recursive=True) if os.path.isfile(p)]
print("Bulunan girdi dosyaları:")
for p in tum_dosyalar:
    print("  ", p)

ESLEME = {
    "happy": "mutluluk", "happiness": "mutluluk", "joy": "mutluluk", "mutluluk": "mutluluk", "mutlu": "mutluluk",
    "fear": "korku", "korku": "korku",
    "anger": "ofke", "angry": "ofke", "öfke": "ofke", "ofke": "ofke", "kizgin": "ofke", "kızgın": "ofke",
    "sadness": "uzuntu", "sad": "uzuntu", "üzüntü": "uzuntu", "uzuntu": "uzuntu",
    "disgust": "tiksinme", "tiksinme": "tiksinme", "iğrenme": "tiksinme",
    "surprise": "saskinlik", "şaşkınlık": "saskinlik", "saskinlik": "saskinlik", "şaşırma": "saskinlik",
    "yalnizlik": "yalnizlik", "yalnızlık": "yalnizlik", "loneliness": "yalnizlik",
}
METIN_SUTUNLARI = ["entry", "text", "sentence", "metin", "cumle", "cümle", "tweet", "ifade"]
ETIKET_SUTUNLARI = ["validatedemotion", "emotion", "label", "duygu", "etiket", "class", "sinif"]


def tabloyu_oku(yol):
    uz = yol.lower().rsplit(".", 1)[-1]
    try:
        if uz == "csv":
            for kod in ("utf-8", "utf-8-sig", "cp1254", "iso-8859-9"):
                for ayr in (",", ";", "\t"):
                    try:
                        df = pd.read_csv(yol, encoding=kod, sep=ayr)
                        if df.shape[1] >= 2:
                            return df
                    except Exception:
                        pass
        if uz in ("xlsx", "xls"):
            return pd.read_excel(yol)
        if uz == "xml":
            return pd.read_xml(yol)
        if uz in ("json", "jsonl"):
            return pd.read_json(yol, lines=(uz == "jsonl"))
        if uz in ("tsv", "txt"):
            return pd.read_csv(yol, sep="\t")
    except Exception as hata:
        print("Okunamadı:", yol, hata)
    return None


def sutun_bul(df, adaylar):
    alt = {c.lower().strip(): c for c in df.columns}
    for a in adaylar:
        if a in alt:
            return alt[a]
    return None


parcalar = []
for yol in tum_dosyalar:
    df = tabloyu_oku(yol)
    if df is None:
        continue
    m, e = sutun_bul(df, METIN_SUTUNLARI), sutun_bul(df, ETIKET_SUTUNLARI)
    if not m or not e:
        print(f"Atlandı (metin/etiket sütunu yok): {yol} -> {list(df.columns)}")
        continue
    p = pd.DataFrame({"text": df[m].astype(str), "ham_etiket": df[e].astype(str)})
    p["label"] = p["ham_etiket"].str.strip().str.lower().map(ESLEME)
    eslesmeyen = p.loc[p["label"].isna(), "ham_etiket"].value_counts()
    if len(eslesmeyen):
        print(f"{yol}: eşleşmeyen etiketler atılıyor ->", dict(eslesmeyen.head(10)))
    p = p.dropna(subset=["label"])
    p["kaynak"] = "yalnizlik" if "yalnizlik" in yol.lower() else "tremo"
    print(f"Okundu: {yol}  ({len(p)} satır)")
    parcalar.append(p)

assert parcalar, "Hiç veri okunamadı. Sağ panelden TREMO ve chatbot-veri eklendi mi?"
veri = pd.concat(parcalar, ignore_index=True)
veri["text"] = veri["text"].str.strip()
veri = veri[veri["text"].str.len() > 2].drop_duplicates(subset=["text"])
print("\nSınıf dağılımı:")
print(veri["label"].value_counts())
assert set(veri["label"]) >= set(ETIKETLER) - {"yalnizlik"}, "TREMO etiketleri eksik görünüyor, yukarıdaki çıktıyı kontrol edin."
if "yalnizlik" not in set(veri["label"]):
    print("UYARI: yalnızlık verisi bulunamadı, model 6 sınıfla eğitilecek.")
    ETIKETLER = [e for e in ETIKETLER if e != "yalnizlik"]
    ETIKET_ID = {e: i for i, e in enumerate(ETIKETLER)}

# %% [markdown]
# ## 2. Eğitim / doğrulama / test ayrımı (%80 / %10 / %10)

# %%
from sklearn.model_selection import train_test_split

egitim, gecici = train_test_split(veri, test_size=0.2, stratify=veri["label"], random_state=SEED)
dogrulama, test = train_test_split(gecici, test_size=0.5, stratify=gecici["label"], random_state=SEED)

az = egitim[egitim["label"] == "yalnizlik"]
if len(az):
    egitim = pd.concat([egitim] + [az] * (YALNIZLIK_COGALTMA - 1), ignore_index=True)
egitim = egitim.sample(frac=1, random_state=SEED)
print(len(egitim), "eğitim |", len(dogrulama), "doğrulama |", len(test), "test")

# %% [markdown]
# ## 3. Model ve eğitim

# %%
from transformers import (AutoModelForSequenceClassification, AutoTokenizer, Trainer,
                          TrainingArguments, DataCollatorWithPadding)
from sklearn.metrics import f1_score, classification_report, confusion_matrix

tok = AutoTokenizer.from_pretrained(MODEL_ADI)


class VeriKumesi(torch.utils.data.Dataset):
    def __init__(self, df):
        self.k = tok(list(df["text"]), truncation=True, max_length=MAKS_UZUNLUK)
        self.y = [ETIKET_ID[e] for e in df["label"]]

    def __len__(self):
        return len(self.y)

    def __getitem__(self, i):
        o = {k: v[i] for k, v in self.k.items()}
        o["labels"] = self.y[i]
        return o


model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_ADI, num_labels=len(ETIKETLER),
    id2label={i: e for i, e in enumerate(ETIKETLER)}, label2id=ETIKET_ID)


def metrik(p):
    tahmin = np.argmax(p.predictions, axis=-1)
    return {"makro_f1": f1_score(p.label_ids, tahmin, average="macro"),
            "dogruluk": float((tahmin == p.label_ids).mean())}


import inspect, math
toplam_adim = math.ceil(len(egitim) / 32) * TUR
ortak = dict(output_dir="/kaggle/working/ckpt", per_device_train_batch_size=32, per_device_eval_batch_size=64,
             learning_rate=3e-5, num_train_epochs=TUR, weight_decay=0.01, warmup_steps=int(toplam_adim * 0.1),
             save_strategy="epoch", load_best_model_at_end=True, metric_for_best_model="makro_f1",
             save_total_limit=1, fp16=torch.cuda.is_available(), logging_steps=50, report_to="none", seed=SEED)
# transformers sürümüne göre ayar adları değişebiliyor: bu sürümde olmayanlar atlanır
kabul = set(inspect.signature(TrainingArguments.__init__).parameters)
ortak["eval_strategy" if "eval_strategy" in kabul else "evaluation_strategy"] = "epoch"
print("Bu sürümde olmadığı için atlanan ayarlar:", [k for k in ortak if k not in kabul])
args = TrainingArguments(**{k: v for k, v in ortak.items() if k in kabul})

trainer = Trainer(model=model, args=args, train_dataset=VeriKumesi(egitim), eval_dataset=VeriKumesi(dogrulama),
                  data_collator=DataCollatorWithPadding(tok), compute_metrics=metrik)
trainer.train()

# %% [markdown]
# ## 4. Test sonuçları (raporda kullanılacak)

# %%
p = trainer.predict(VeriKumesi(test))
tahmin = np.argmax(p.predictions, axis=-1)
makro = f1_score(p.label_ids, tahmin, average="macro")
print(f"TEST MAKRO F1 = {makro:.4f}   (hedef >= 0.80)\n")
rapor = classification_report(p.label_ids, tahmin, target_names=ETIKETLER, digits=3, output_dict=True)
print(classification_report(p.label_ids, tahmin, target_names=ETIKETLER, digits=3))
print("Karışıklık matrisi (satır = gerçek, sütun = tahmin):")
print(pd.DataFrame(confusion_matrix(p.label_ids, tahmin), index=ETIKETLER, columns=ETIKETLER))

# %%
for cumle in ["Bu şehre geldiğimden beri kimseyle konuşamadım.",
              "Sınavı geçtim, inanamıyorum çok mutluyum!",
              "Yarınki sunum için çok gerginim, ya rezil olursam?",
              "Ev arkadaşım yine bulaşıkları yıkamamış, çıldıracağım."]:
    g = tok(cumle, return_tensors="pt").to(trainer.model.device)
    with torch.no_grad():
        o = torch.softmax(trainer.model(**g).logits, -1)[0]
    print(f"{ETIKETLER[int(o.argmax())]:10s} {float(o.max()):.2f}  {cumle}")

# %% [markdown]
# ## 5. Kaydet ve paketle

# %%
CIKTI = "/kaggle/working/duygu_modeli"
trainer.save_model(CIKTI)
tok.save_pretrained(CIKTI)
with open(f"{CIKTI}/etiketler.json", "w", encoding="utf-8") as f:
    json.dump(ETIKETLER, f, ensure_ascii=False)
metrikler = {"test_makro_f1": makro, "test_ornek": len(test), "egitim_ornek": len(egitim),
             "sinif_raporu": rapor, "model": MODEL_ADI, "tur": TUR}
with open("/kaggle/working/metrikler.json", "w", encoding="utf-8") as f:
    json.dump(metrikler, f, ensure_ascii=False, indent=2)
shutil.make_archive("/kaggle/working/duygu_modeli", "zip", CIKTI)
shutil.rmtree("/kaggle/working/ckpt", ignore_errors=True)
print("Hazır: /kaggle/working/duygu_modeli.zip  ->  sağdaki Output bölümünden indir.")

# %% [markdown]
# ## 6. İndirme bağlantısı (sağdaki Output bölümünden indirme takılırsa)

# %%
from IPython.display import FileLink
FileLink("duygu_modeli.zip")
