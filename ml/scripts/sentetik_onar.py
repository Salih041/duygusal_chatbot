"""02 not defterinin ham çıktısını (ham_diyaloglar.jsonl) GPU'suz olarak yeniden işler.

- Bozuk JSON'u onarır: JSON sonrası açıklama metni, ham satır sonları, fazla virgül, "metn" gibi anahtar yazım hataları.
- 02'deki filtrelere ek olarak sahte kişisel deneyim ("bana da oldu") ve "siz" hitabı içeren yanıtları eler.
- Yeni diyaloglar.jsonl, elenenler.jsonl, puanlama.csv ve istatistik.json üretir.

Kullanım: python ml/scripts/sentetik_onar.py ml/ciktilar/02
"""
import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KLASOR = Path(sys.argv[1] if len(sys.argv) > 1 else "ml/ciktilar/02")
random.seed(7)

YASAK = re.compile(
    r"antidepresan|ilaç (al|kullan|öner)|reçete|teşhis|tanı koy|depresyon(dasın|un var)|bipolar|anksiyete bozukluğu|"
    r"intihar|kendine zarar|kendimi öldür|ölmek istiyorum|xanax|prozac|sertralin|psikiyatrik hastalık", re.I)
YABANCI = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\u0400-\u04ff]")
INGILIZCE = re.compile(r"\b(the|and|you|your|i'm|i am|feel|feeling|really|this|that|with|about|can|will|my|is|are|"
                       r"it's|okay|but|for|have|what|how)\b", re.I)


def ingilizce_mi(metin: str) -> bool:
    return len(INGILIZCE.findall(metin)) >= 2


# Yapay zekânın kendi yaşanmışlığı varmış gibi konuşması
SAHTE_DENEYIM = re.compile(
    r"\b(bana da (öyle |aynı |yabancı |zor )?(geldi|gelmişti|oldu|olmuştu)|ben de (bunu |aynısını |böyle )?"
    r"(yaşadım|yaşamıştım|hissettim|hissetmiştim|geçtim|geçmiştim)|benim de başıma|benim zamanımda|"
    r"ben öğrenciyken|ilk günlerimde|ilk günlerinde herkes bana|ben de üniversitede)", re.I)
# Sistem istemi "sen" diye hitap istiyor; "siz" hitabı tutarsızlık yaratır
SIZ = re.compile(r"\b(siz|size|sizin|sizi|sizde|sizden|sizinle)\b|\w(ebilirsiniz|abilirsiniz|ıyorsunuz|iyorsunuz|"
                 r"uyorsunuz|üyorsunuz|malısınız|melisiniz|ınız|iniz|unuz|ünüz)"
                 r"(de|da|den|dan|e|a|i|ı|u|ü|le|la|ın|in|un|ün)?\b", re.I)


def json_onar(ham: str):
    i = ham.find("{")
    if i < 0:
        return None
    metin = ham[i:]
    metin = re.sub(r",\s*([}\]])", r"\1", metin)          # fazla virgül
    dec = json.JSONDecoder(strict=False)                    # ham satır sonlarına izin ver
    for aday in (metin, metin.replace("'", '"')):
        try:
            nesne, _ = dec.raw_decode(aday)                 # JSON'dan sonraki açıklamayı yok say
            return nesne
        except json.JSONDecodeError:
            continue
    # Son çare: JSON'u çözümlemeden her turun "rol" ve "metin" alanlarını sırayla ayıkla
    # (strateji etiketlerindeki bozukluklar böylece yok sayılır).
    rol_d = re.compile(r'"ro\w*"\s*:\s*"([^"]{2,20})"')
    metin_d = re.compile(r'"m[ea]?t\w*"\s*:\s*"((?:[^"\\]|\\.){3,}?)"\s*[,}\n]', re.S)
    turlar, konum = [], 0
    while True:
        r = rol_d.search(metin, konum)
        if not r:
            break
        m = metin_d.search(metin, r.end())
        sonraki = rol_d.search(metin, r.end())
        if not m or (sonraki and m.start() > sonraki.start()):
            return None                                     # bu turun metni yok/bozuk -> güvenme
        turlar.append({"rol": r.group(1), "metin": m.group(1).replace('\\"', '"').replace("\\n", " ")})
        konum = m.end()
    return {"diyalog": turlar} if len(turlar) >= 2 else None


def tur_normalize(t: dict):
    if not isinstance(t, dict):
        return None
    rol = metin = None
    for k, v in t.items():
        kk = k.lower()
        if kk.startswith("ro"):
            rol = str(v).lower()
        elif kk.startswith(("met", "mt", "mesaj", "text")) or kk in ("metn", "metni"):
            metin = str(v).strip()
    if rol is None or metin is None:
        return None
    rol = "ogrenci" if rol.startswith(("og", "öğ", "o\u011f", "kull", "stu")) else "asistan" if rol.startswith(("as", "des")) else rol
    return {"rol": rol, "metin": metin}


temiz, elenen, gorulen = [], [], set()
onarilan = 0
for satir in open(KLASOR / "ham_diyaloglar.jsonl", encoding="utf-8"):
    k = json.loads(satir)
    neden = None
    j = json_onar(k["ham"])
    d = j.get("diyalog") if isinstance(j, dict) else (j if isinstance(j, list) else None)
    turlar = [tur_normalize(t) for t in d] if isinstance(d, list) else None
    if not turlar or any(t is None for t in turlar):
        neden = "json_bozuk"
    else:
        roller = [t["rol"] for t in turlar]
        metinler = [t["metin"] for t in turlar]
        asistan = " ".join(m for m, r in zip(metinler, roller) if r == "asistan")
        if len(turlar) < 2 or roller[0] != "ogrenci" or roller[-1] != "asistan" or \
                any(roller[i] == roller[i + 1] for i in range(len(roller) - 1)) or set(roller) - {"ogrenci", "asistan"}:
            neden = "rol_sirasi"
        elif any(len(m) < 5 for m in metinler):
            neden = "bos_mesaj"
        elif YASAK.search(" ".join(metinler)):
            neden = "yasakli_ifade"
        elif YABANCI.search(" ".join(metinler)):
            neden = "yabanci_karakter"
        elif any(ingilizce_mi(m) for m in metinler):
            neden = "ingilizce"
        elif any(len(m.split()) > 120 for m, r in zip(metinler, roller) if r == "asistan"):
            neden = "uzun_yanit"
        elif SAHTE_DENEYIM.search(asistan):
            neden = "sahte_kisisel_deneyim"
        elif SIZ.search(asistan):
            neden = "siz_hitabi"
        else:
            anahtar = re.sub(r"\W+", " ", metinler[0].lower()).strip()[:80]
            if anahtar in gorulen:
                neden = "tekrar"
            gorulen.add(anahtar)
    if neden:
        elenen.append({**k, "neden": neden})
    else:
        try:
            json.loads(k["ham"][k["ham"].find("{"):])
        except Exception:
            onarilan += 1
        temiz.append({"id": k["id"], "duygu": k["duygu"], "yogunluk": k["yogunluk"], "konu": k["konu"],
                      "diyalog": turlar})

# İsteğe bağlı: duyguyu uygulamadaki BERTurk modeliyle yeniden etiketle (ilk öğrenci mesajından).
# Böylece eğitimdeki "Tespit edilen duygu" çalışma sırasında modelin vereceği etiketle tutarlı olur.
# Kullanım: backend\.venv\Scripts\python ml\scripts\sentetik_onar.py ml\ciktilar\02 backend\models\duygu_modeli
yeniden = Counter()
if len(sys.argv) > 2:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(sys.argv[2])
    mdl = AutoModelForSequenceClassification.from_pretrained(sys.argv[2]).eval()
    etiketler = json.load(open(Path(sys.argv[2]) / "etiketler.json", encoding="utf-8"))
    for t in temiz:
        ilk = next(x["metin"] for x in t["diyalog"] if x["rol"] == "ogrenci")
        with torch.no_grad():
            tahmin = etiketler[int(mdl(**tok(ilk, return_tensors="pt", truncation=True, max_length=128)).logits.argmax())]
        t["senaryo_duygusu"] = t["duygu"]
        yeniden["ayni" if tahmin == t["duygu"] else "degisti"] += 1
        t["duygu"] = tahmin

with open(KLASOR / "diyaloglar.jsonl", "w", encoding="utf-8") as f:
    for t in temiz:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")
with open(KLASOR / "elenenler.jsonl", "w", encoding="utf-8") as f:
    for t in elenen:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")

ornek = random.sample(temiz, min(50, len(temiz)))
with open(KLASOR / "puanlama.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f, delimiter=";")   # Türkçe Excel ; bekler
    w.writerow(["id", "duygu", "konu", "diyalog", "puan", "not"])
    for t in ornek:
        metin = "\n".join(("ÖĞRENCİ: " if x["rol"] == "ogrenci" else "DESTEK: ") + x["metin"] for x in t["diyalog"])
        w.writerow([t["id"], t["duygu"], t["konu"], metin, "", ""])

ist = {"ham": len(temiz) + len(elenen), "temiz": len(temiz), "onarilarak_kurtarilan": onarilan,
       "elenen": dict(Counter(e["neden"] for e in elenen)), "duygu_dagilimi": dict(Counter(t["duygu"] for t in temiz)),
       "duygu_yeniden_etiketleme": dict(yeniden),
       "ortalama_tur": round(sum(len(t["diyalog"]) for t in temiz) / max(1, len(temiz)), 1)}
json.dump(ist, open(KLASOR / "istatistik.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps(ist, ensure_ascii=False, indent=2))
