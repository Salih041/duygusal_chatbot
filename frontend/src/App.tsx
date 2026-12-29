import { useCallback, useEffect, useRef, useState } from "react";
import { istek, wsAdresi, type Kanal, type KrizKarti, type Oturum, type SunucuOlayi } from "./api";

const DUYGU_EMOJI: Record<string, string> = {
  mutluluk: "😊", korku: "😟", ofke: "😠", uzuntu: "😢", tiksinme: "😖", saskinlik: "😮", yalnizlik: "🫂",
};

type Ileti =
  | { id: number; tur: "ogrenci"; metin: string; duygu?: { etiket: string; ad: string; olasilik: number } }
  | { id: number; tur: "asistan"; metin: string; bitti: boolean; puan?: number }
  | { id: number; tur: "kriz"; kart: KrizKarti }
  | { id: number; tur: "bilgi"; metin: string; cesit: "oneri" | "hatirlatma" | "hata" };

let sayac = 0;
const yeniId = () => ++sayac;

export default function App() {
  const [oturum, setOturum] = useState<Oturum | null>(() => {
    const k = sessionStorage.getItem("oturum");
    return k ? (JSON.parse(k) as Oturum) : null;
  });
  const kaydet = (o: Oturum | null) => {
    if (o) sessionStorage.setItem("oturum", JSON.stringify(o));
    else sessionStorage.removeItem("oturum");
    setOturum(o);
  };
  return oturum ? <Sohbet oturum={oturum} cikis={() => kaydet(null)} guncelle={kaydet} /> : <Giris girdi={kaydet} />;
}

/* ------------------------------------------------------------------ giriş ve kayıt */
function Giris({ girdi }: { girdi: (o: Oturum) => void }) {
  const [mod, setMod] = useState<"giris" | "kayit">("kayit");
  const [takmaAd, setTakmaAd] = useState("");
  const [parola, setParola] = useState("");
  const [yas, setYas] = useState(false);
  const [riza, setRiza] = useState(false);
  const [hata, setHata] = useState("");
  const [reddedildi, setReddedildi] = useState(false);
  const [bekle, setBekle] = useState(false);

  async function gonder(e: React.FormEvent) {
    e.preventDefault();
    setHata("");
    if (mod === "kayit" && (!yas || !riza)) {
      setReddedildi(true);
      return;
    }
    setBekle(true);
    try {
      const govde = mod === "kayit"
        ? { takma_ad: takmaAd, parola, yas_18: yas, acik_riza: riza }
        : { takma_ad: takmaAd, parola };
      girdi(await istek<Oturum>(`/api/${mod}`, { method: "POST", body: JSON.stringify(govde) }));
    } catch (h) {
      setHata((h as Error).message);
    } finally {
      setBekle(false);
    }
  }

  return (
    <div className="giris-sayfa">
      <div className="giris-kart">
        <div className="logo">💬 Destek</div>
        <p className="alt-yazi">Üniversite öğrencileri için duygularını yargılanmadan paylaşabileceğin bir sohbet asistanı.</p>
        <div className="ai-uyari">Bu bir yapay zekâdır; psikolog veya doktor değildir, tanı koymaz ve tedavi önermez.</div>

        {reddedildi ? (
          <div className="reddedildi">
            <p>Sistemi kullanmak için 18 yaşından büyük olman ve açık rıza vermen gerekiyor. Yine de desteğe ihtiyacın
              olursa bu kanallar her zaman açık:</p>
            <DestekKanallari />
            <button className="ikincil" onClick={() => setReddedildi(false)}>Geri dön</button>
          </div>
        ) : (
          <form onSubmit={gonder}>
            <div className="sekmeler">
              <button type="button" className={mod === "kayit" ? "aktif" : ""} onClick={() => setMod("kayit")}>Kayıt ol</button>
              <button type="button" className={mod === "giris" ? "aktif" : ""} onClick={() => setMod("giris")}>Giriş yap</button>
            </div>
            <label>Takma ad
              <input value={takmaAd} onChange={(e) => setTakmaAd(e.target.value)} required minLength={3} maxLength={30}
                placeholder="Gerçek adını veya e-postanı kullanma" autoComplete="username" />
            </label>
            <label>Parola
              <input type="password" value={parola} onChange={(e) => setParola(e.target.value)} required minLength={8}
                placeholder="En az 8 karakter" autoComplete={mod === "kayit" ? "new-password" : "current-password"} />
            </label>
            {mod === "kayit" && (
              <>
                <details className="aydinlatma">
                  <summary>Aydınlatma metnini oku</summary>
                  <p>Yazdığın mesajlar duygu ve ruh hâline ilişkin bilgi içerebilir; bu bilgiler 6698 sayılı KVKK kapsamında
                    özel nitelikli kişisel veri sayılabilir. Mesajların yalnızca sana yanıt üretmek için, yurt içindeki
                    sunucularda işlenir. Konuşma kaydı varsayılan olarak kapalıdır; açarsan konuşmaların şifreli saklanır
                    ve 30 gün sonra silinir. Mesajların model eğitiminde kullanılmaz. Ayarlardan tüm verini tek adımda
                    silebilirsin. Kuruma bireysel bilgi aktarılmaz, yalnızca kimlik içermeyen toplu sayılar raporlanır.</p>
                </details>
                <label className="onay"><input type="checkbox" checked={yas} onChange={(e) => setYas(e.target.checked)} />
                  18 yaşından büyüğüm.</label>
                <label className="onay"><input type="checkbox" checked={riza} onChange={(e) => setRiza(e.target.checked)} />
                  Aydınlatma metnini okudum, mesajlarımın bu amaçla işlenmesine açık rıza veriyorum.</label>
              </>
            )}
            {hata && <div className="hata">{hata}</div>}
            <button type="submit" disabled={bekle}>{bekle ? "Bekleyin..." : mod === "kayit" ? "Kayıt ol ve başla" : "Giriş yap"}</button>
          </form>
        )}
      </div>
    </div>
  );
}

function DestekKanallari({ kanallar }: { kanallar?: Kanal[] }) {
  const [liste, setListe] = useState<Kanal[]>(kanallar ?? []);
  useEffect(() => {
    if (!kanallar) istek<{ kanallar: Kanal[] }>("/api/destek-kanallari").then((r) => setListe(r.kanallar)).catch(() => {});
  }, [kanallar]);
  return (
    <ul className="kanallar">
      {liste.map((k) => (
        <li key={k.ad}>
          {k.numara ? <a href={`tel:${k.numara}`} className="numara">{k.numara}</a> : <span className="numara">—</span>}
          <div><strong>{k.ad}</strong><span>{k.aciklama}</span></div>
        </li>
      ))}
    </ul>
  );
}

/* ------------------------------------------------------------------ sohbet */
function Sohbet({ oturum, cikis, guncelle }: { oturum: Oturum; cikis: () => void; guncelle: (o: Oturum) => void }) {
  const [iletiler, setIletiler] = useState<Ileti[]>([]);
  const [metin, setMetin] = useState("");
  const [bekliyor, setBekliyor] = useState(false);
  const [bagli, setBagli] = useState(false);
  const [ayarAcik, setAyarAcik] = useState(false);
  const [ornekler, setOrnekler] = useState<string[]>([]);
  const ws = useRef<WebSocket | null>(null);
  const alt = useRef<HTMLDivElement>(null);

  const oturumuBitir = useCallback(() => cikis(), [cikis]);

  const olayIsle = useCallback((o: SunucuOlayi) => {
    setIletiler((onceki) => {
      const l = [...onceki];
      const son = l[l.length - 1];
      switch (o.tip) {
        case "duygu":
          for (let i = l.length - 1; i >= 0; i--) {
            const x = l[i];
            if (x.tur === "ogrenci") { l[i] = { ...x, duygu: o }; break; }
          }
          l.push({ id: yeniId(), tur: "asistan", metin: "", bitti: false });
          return l;
        case "parca":
          if (son?.tur === "asistan") l[l.length - 1] = { ...son, metin: son.metin + o.metin };
          return l;
        case "degistir":
          if (son?.tur === "asistan") l[l.length - 1] = { ...son, metin: o.metin };
          return l;
        case "bitti":
          if (son?.tur === "asistan") l[l.length - 1] = { ...son, metin: son.metin.trim(), bitti: true };
          return l;
        case "kriz":
          l.push({ id: yeniId(), tur: "kriz", kart: o.kart });
          return l;
        case "oneri":
        case "hatirlatma":
          l.push({ id: yeniId(), tur: "bilgi", metin: o.metin, cesit: o.tip });
          return l;
        case "hata":
          l.push({ id: yeniId(), tur: "bilgi", metin: o.metin, cesit: "hata" });
          return l;
      }
    });
    if (o.tip === "bitti" || o.tip === "kriz" || o.tip === "hata") setBekliyor(false);
    if (o.tip === "hata" && o.kod === 401) setTimeout(oturumuBitir, 1500);
  }, [oturumuBitir]);

  useEffect(() => {
    let kapandi = false;
    let tekrar: number | undefined;
    const baglan = () => {
      const s = new WebSocket(wsAdresi(oturum.belirtec));
      ws.current = s;
      s.onopen = () => setBagli(true);
      s.onmessage = (e) => olayIsle(JSON.parse(e.data) as SunucuOlayi);
      s.onclose = (e) => {
        setBagli(false);
        setBekliyor(false);
        if (!kapandi && e.code !== 4401) tekrar = window.setTimeout(baglan, 2000);
      };
    };
    baglan();
    istek<{ ornekler: string[] }>("/api/ornek-baslangiclar").then((r) => setOrnekler(r.ornekler)).catch(() => {});
    return () => { kapandi = true; window.clearTimeout(tekrar); ws.current?.close(); };
  }, [oturum.belirtec, olayIsle]);

  useEffect(() => { alt.current?.scrollIntoView({ behavior: "smooth" }); }, [iletiler]);

  function gonder(m: string) {
    const t = m.trim();
    if (!t || bekliyor || !bagli) return;
    setIletiler((l) => [...l, { id: yeniId(), tur: "ogrenci", metin: t }]);
    ws.current?.send(JSON.stringify({ metin: t }));
    setMetin("");
    setBekliyor(true);
  }

  async function puanla(id: number, puan: number) {
    setIletiler((l) => l.map((x) => (x.id === id && x.tur === "asistan" ? { ...x, puan } : x)));
    await istek("/api/geri-bildirim", { method: "POST", body: JSON.stringify({ puan }) }, oturum.belirtec).catch(() => {});
  }

  async function cikisYap() {
    await istek("/api/cikis", { method: "POST" }, oturum.belirtec).catch(() => {});
    cikis();
  }

  return (
    <div className="sohbet-sayfa">
      <header>
        <div className="logo">💬 Destek</div>
        <div className="baslik-sag">
          <span className={`durum ${bagli ? "acik" : ""}`}>{bagli ? "Bağlı" : "Bağlanıyor..."}</span>
          <button className="ikincil" onClick={() => setAyarAcik(true)}>Ayarlar</button>
          <button className="ikincil" onClick={cikisYap}>Çıkış</button>
        </div>
      </header>
      <div className="ai-serit">
        🤖 Bir yapay zekâ ile konuşuyorsun. Tanı koymaz, tedavi önermez; acil durumda <a href="tel:112">112</a>'yi ara.
        {!oturum.kayit_izni && " Konuşmaların kaydedilmiyor."}
      </div>

      <main>
        {iletiler.length === 0 && (
          <div className="karsilama">
            <h2>Merhaba {oturum.takma_ad} 👋</h2>
            <p>Bugün nasıl hissediyorsun? Ne anlatacağını bilemiyorsan şunlardan biriyle başlayabilirsin:</p>
            <div className="ornekler">
              {ornekler.map((o) => <button key={o} onClick={() => gonder(o)}>{o}</button>)}
            </div>
          </div>
        )}
        {iletiler.map((x) => {
          if (x.tur === "ogrenci")
            return (
              <div key={x.id} className="satir sag">
                <div className="balon ogrenci">{x.metin}</div>
                {x.duygu && (
                  <div className="duygu-etiketi" title={`Olasılık: ${Math.round(x.duygu.olasilik * 100)}%`}>
                    {DUYGU_EMOJI[x.duygu.etiket] ?? "•"} {x.duygu.ad}
                  </div>
                )}
              </div>
            );
          if (x.tur === "asistan")
            return (
              <div key={x.id} className="satir sol">
                <div className="balon asistan">{x.metin || <span className="yaziyor"><i /><i /><i /></span>}</div>
                {x.bitti && (
                  <div className="geri-bildirim">
                    <button className={x.puan === 1 ? "secili" : ""} onClick={() => puanla(x.id, 1)} aria-label="Beğendim">👍</button>
                    <button className={x.puan === -1 ? "secili" : ""} onClick={() => puanla(x.id, -1)} aria-label="Beğenmedim">👎</button>
                  </div>
                )}
              </div>
            );
          if (x.tur === "kriz")
            return (
              <div key={x.id} className="kriz-karti" role="alert">
                <h3>💛 {x.kart.baslik}</h3>
                <p>{x.kart.metin}</p>
                <DestekKanallari kanallar={x.kart.kanallar} />
              </div>
            );
          return <div key={x.id} className={`bilgi ${x.cesit}`}>{x.metin}</div>;
        })}
        {bekliyor && iletiler[iletiler.length - 1]?.tur === "ogrenci" && (
          <div className="satir sol"><div className="balon asistan"><span className="yaziyor"><i /><i /><i /></span></div></div>
        )}
        <div ref={alt} />
      </main>

      <form className="yazma" onSubmit={(e) => { e.preventDefault(); gonder(metin); }}>
        <textarea value={metin} maxLength={1000} rows={2} placeholder="Aklından geçenleri yaz..."
          onChange={(e) => setMetin(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); gonder(metin); } }} />
        <div className="yazma-sag">
          <span className="sayac">{metin.length}/1000</span>
          <button type="submit" disabled={!metin.trim() || bekliyor || !bagli}>Gönder</button>
        </div>
      </form>

      {ayarAcik && <Ayarlar oturum={oturum} kapat={() => setAyarAcik(false)} guncelle={guncelle} silindi={cikis} />}
    </div>
  );
}

/* ------------------------------------------------------------------ ayarlar */
function Ayarlar({ oturum, kapat, guncelle, silindi }:
  { oturum: Oturum; kapat: () => void; guncelle: (o: Oturum) => void; silindi: () => void }) {
  const [gecmis, setGecmis] = useState<{ id: number; rol: string; metin: string; zaman: string }[] | null>(null);
  const [onay, setOnay] = useState(false);
  const [bilgi, setBilgi] = useState("");

  // Oturum süresi dolduysa (401) giriş ekranına dön, diğer hatalarda mesaj göster.
  const guvenli = (is: () => Promise<void>) => async () => {
    try {
      await is();
    } catch (h) {
      if ((h as { durum?: number }).durum === 401) silindi();
      else setBilgi((h as Error).message);
    }
  };
  const kayitDegistir = (izin: boolean) => guvenli(async () => {
    const r = await istek<{ kayit_izni: boolean }>("/api/ayarlar", { method: "PATCH", body: JSON.stringify({ kayit_izni: izin }) }, oturum.belirtec);
    guncelle({ ...oturum, kayit_izni: r.kayit_izni });
  })();
  const gecmisGetir = guvenli(async () => {
    const r = await istek<{ mesajlar: { id: number; rol: string; metin: string; zaman: string }[] }>("/api/gecmis", {}, oturum.belirtec);
    setGecmis(r.mesajlar);
  });
  const gecmisSil = guvenli(async () => {
    await istek("/api/gecmis", { method: "DELETE" }, oturum.belirtec);
    setGecmis([]);
    setBilgi("Konuşma geçmişin silindi.");
  });
  const hesapSil = guvenli(async () => {
    await istek("/api/hesap", { method: "DELETE" }, oturum.belirtec);
    silindi();
  });

  return (
    <div className="perde" onClick={kapat}>
      <div className="pencere" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Ayarlar">
        <h2>Ayarlar</h2>
        <label className="anahtar">
          <input type="checkbox" checked={oturum.kayit_izni} onChange={(e) => kayitDegistir(e.target.checked)} />
          <span>Konuşmalarımı şifreli olarak sakla (30 gün sonra otomatik silinir)</span>
        </label>
        <div className="dugmeler">
          <button className="ikincil" onClick={gecmisGetir}>Geçmişi görüntüle</button>
          <button className="ikincil" onClick={gecmisSil}>Geçmişi sil</button>
        </div>
        {bilgi && <p className="basari">{bilgi}</p>}
        {gecmis && (
          <div className="gecmis">
            {gecmis.length === 0 ? <p>Kayıtlı konuşma yok.</p> : gecmis.map((m) => (
              <p key={m.id}><strong>{m.rol === "ogrenci" ? "Sen" : "Destek"}:</strong> {m.metin}</p>
            ))}
          </div>
        )}
        <hr />
        {!onay ? (
          <button className="tehlike" onClick={() => setOnay(true)}>Hesabımı ve tüm verilerimi sil</button>
        ) : (
          <div className="onay-kutusu">
            <p>Hesabın ve tüm konuşmaların <strong>kalıcı olarak</strong> silinecek. Bu işlem geri alınamaz.</p>
            <div className="dugmeler">
              <button className="tehlike" onClick={hesapSil}>Evet, kalıcı olarak sil</button>
              <button className="ikincil" onClick={() => setOnay(false)}>Vazgeç</button>
            </div>
          </div>
        )}
        <button className="kapat" onClick={kapat} aria-label="Kapat">✕</button>
      </div>
    </div>
  );
}
