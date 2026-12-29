"""Yük testi: N eşzamanlı kullanıcı, her biri M mesaj gönderir; yanıtın ilk parçasının gelme süresi ölçülür.

Analiz raporu hedefi: 20 eşzamanlı kullanıcıda ilk kelime %95 oranında 2 saniye içinde.
Kullanım (arka uç çalışırken):  .venv\\Scripts\\python scripts\\yuk_testi.py --kullanici 20 --mesaj 5
"""
import argparse
import asyncio
import json
import random
import secrets
import statistics
import time

import httpx
import websockets

MESAJLAR = [
    "Bugün kendimi çok yalnız hissediyorum.", "Sınavlar yüzünden çok stresliyim.",
    "Ev arkadaşımla kavga ettik çok sinirliyim.", "Staj başvurum kabul edildi çok mutluyum!",
    "Gelecekte iş bulamayacağım diye korkuyorum.", "Ailemi çok özledim.",
]


async def kullanici(taban: str, ws_taban: str, n: int, sonuc: list, hatalar: list):
    async with httpx.AsyncClient(base_url=taban, timeout=30) as c:
        r = await c.post("/api/kayit", json={"takma_ad": "yuk_" + secrets.token_hex(4), "parola": "yuktesti123",
                                            "yas_18": True, "acik_riza": True})
        r.raise_for_status()
        belirtec = r.json()["belirtec"]
    async with websockets.connect(f"{ws_taban}/ws/sohbet?belirtec={belirtec}", open_timeout=30) as ws:
        for _ in range(n):
            await asyncio.sleep(random.uniform(1, 4))          # kullanıcı düşünüp yazıyor
            t0 = time.perf_counter()
            ilk = None
            await ws.send(json.dumps({"metin": random.choice(MESAJLAR)}))
            while True:
                o = json.loads(await asyncio.wait_for(ws.recv(), timeout=180))
                if o["tip"] in ("parca", "degistir", "kriz") and ilk is None:
                    ilk = time.perf_counter() - t0
                if o["tip"] in ("bitti", "kriz"):
                    sonuc.append({"ilk": ilk, "toplam": time.perf_counter() - t0})
                    break
                if o["tip"] == "hata":
                    hatalar.append(o["metin"])
                    break


async def ana(a):
    sonuc, hatalar = [], []
    ws_taban = a.adres.replace("http", "ws", 1)
    t = time.perf_counter()
    await asyncio.gather(*[kullanici(a.adres, ws_taban, a.mesaj, sonuc, hatalar) for _ in range(a.kullanici)],
                         return_exceptions=False)
    ilkler = sorted(x["ilk"] for x in sonuc if x["ilk"] is not None)
    toplam = [x["toplam"] for x in sonuc]
    p95 = ilkler[int(0.95 * (len(ilkler) - 1))] if ilkler else float("nan")
    oran = sum(x <= 2.0 for x in ilkler) / len(ilkler) if ilkler else 0
    async with httpx.AsyncClient(base_url=a.adres) as c:
        llm = (await c.get("/api/saglik")).json()["llm"]
    print(f"Dil modeli: {llm}")
    print(f"{a.kullanici} eşzamanlı kullanıcı × {a.mesaj} mesaj = {len(sonuc)} yanıt, {len(hatalar)} hata, "
          f"{time.perf_counter() - t:.0f} sn")
    print(f"İlk parça süresi: ortanca {statistics.median(ilkler):.2f} sn, %95'lik {p95:.2f} sn, en uzun {max(ilkler):.2f} sn")
    print(f"2 sn içinde gelen ilk parça oranı: %{oran * 100:.1f}  (hedef ≥ %95) -> {'GEÇTİ' if oran >= .95 else 'KALDI'}")
    print(f"Tam yanıt süresi: ortanca {statistics.median(toplam):.2f} sn")
    if hatalar:
        print("Hatalar:", set(hatalar))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--adres", default="http://127.0.0.1:8000")
    p.add_argument("--kullanici", type=int, default=20)
    p.add_argument("--mesaj", type=int, default=5)
    asyncio.run(ana(p.parse_args()))
