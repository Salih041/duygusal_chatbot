"""03 not defterinin kör puanlama sonucunu çözer: istemli ve LoRA sürümlerinin ortalama puanları.

Kullanım:
  python ml/scripts/lora_puanlari.py kor_puanlama.csv kor_anahtar.csv
kor_puanlama.csv: ekibin puan_A ve puan_B sütunlarına 1-5 yazdığı dosya.
Bir kişiden fazla puanladıysa dosyaları art arda verin: ... kor_puanlama_ali.csv kor_puanlama_ayse.csv kor_anahtar.csv
"""
import csv
import statistics
import sys


def oku(yol):
    for kod in ("utf-8-sig", "cp1254"):
        try:
            with open(yol, encoding=kod, newline="") as f:
                ornek = f.read(2048); f.seek(0)
                ayr = ";" if ornek.count(";") > ornek.count(",") else ","   # Türkçe Excel ; ile kaydeder
                return list(csv.DictReader(f, delimiter=ayr))
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"Okunamadı: {yol}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    anahtar = {r["id"]: r["_A_lora_mi"].strip().lower() == "true" for r in oku(sys.argv[-1])}
    istemli, lora, kazanan = [], [], {"istemli": 0, "lora": 0, "berabere": 0}
    for yol in sys.argv[1:-1]:
        for r in oku(yol):
            try:
                a, b = float(r["puan_A"].replace(",", ".")), float(r["puan_B"].replace(",", "."))
            except (ValueError, KeyError):
                continue
            l, i = (a, b) if anahtar[r["id"]] else (b, a)
            lora.append(l); istemli.append(i)
            kazanan["lora" if l > i else "istemli" if i > l else "berabere"] += 1
    if not lora:
        raise SystemExit("Puanlanmış satır bulunamadı (puan_A / puan_B boş mu?).")
    print(f"Puanlanan yanıt çifti: {len(lora)}")
    print(f"İstemli sürüm ortalaması: {statistics.mean(istemli):.2f} / 5")
    print(f"LoRA sürümü ortalaması : {statistics.mean(lora):.2f} / 5   (hedef ≥ 4)")
    print(f"Hangisi daha iyi: LoRA {kazanan['lora']}, istemli {kazanan['istemli']}, berabere {kazanan['berabere']}")
    secilen = "LoRA (LLM_MODEL=duygu-lora)" if statistics.mean(lora) > statistics.mean(istemli) else "istemli (LLM_MODEL=qwen2.5:7b)"
    print(f"Kullanılacak sürüm: {secilen}")


if __name__ == "__main__":
    main()
