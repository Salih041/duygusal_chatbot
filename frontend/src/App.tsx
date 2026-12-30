import { useCallback, useEffect, useRef, useState } from "react";
import { istek, wsAdresi, type Kanal, type KrizKarti, type Oturum, type SunucuOlayi } from "./api";

/* Küçük çizgi simgeler (emoji yerine) */
const IkonAyar = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
  </svg>
);
const IkonCikis = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><polyline points="16 17 21 12 16 7" /><line x1="21" y1="12" x2="9" y2="12" />
  </svg>
);
const Ikon = ({ d, children }: { d?: string; children?: React.ReactNode }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {d ? <path d={d} /> : children}
  </svg>
);
const IkonGonder = () => <Ikon><line x1="12" y1="19" x2="12" y2="5" /><polyline points="5 12 12 5 19 12" /></Ikon>;
const IkonNefes = () => <Ikon d="M9.6 4.6A2 2 0 1 1 11 8H2m10.6 11.4A2 2 0 1 0 14 16H2m15.7-8.3A2.5 2.5 0 1 1 19.5 12H2" />;
/* Karşılamadaki örnek kartların simgeleri (sırayla: yalnızlık, sınav, ev arkadaşı, güzel haber) */
const KART_IKONLARI = [
  <Ikon key="d"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8" /></Ikon>,
  <Ikon key="a"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z" /><path d="M4 19.5V21h16" /></Ikon>,
  <Ikon key="c" d="M18 10h-1.3A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z" />,
  <Ikon key="b" d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z" />,
];
/* Asistanın simgesi: sarı daire içinde yaprak */
const Avatar = () => (
  <div className="avatar" aria-hidden="true">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z" /><path d="M2 21c0-3 1.9-5.4 5.1-6" />
    </svg>
  </div>
);
const IkonBegen = ({ ters }: { ters?: boolean }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
    aria-hidden="true" style={ters ? { transform: "rotate(180deg)" } : undefined}>
    <path d="M7 10v11H4a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1h3z" />
    <path d="M7 10l4-8a3 3 0 0 1 3 3v4h5.5a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 18.1 21H7" />
  </svg>
);

type Ileti =
  | { id: number; tur: "ogrenci"; metin: string; zaman: string; duygu?: { etiket: string; ad: string; olasilik: number } }
  | { id: number; tur: "asistan"; metin: string; zaman: string; bitti: boolean; puan?: number }
  | { id: number; tur: "kriz"; kart: KrizKarti }
  | { id: number; tur: "bilgi"; metin: string; cesit: "oneri" | "hatirlatma" | "hata" };

/* Açık pencereyi Esc tuşuyla kapatır */
function useEscKapat(kapat: () => void) {
  useEffect(() => {
    const dinle = (e: KeyboardEvent) => { if (e.key === "Escape") kapat(); };
    window.addEventListener("keydown", dinle);
    return () => window.removeEventListener("keydown", dinle);
  }, [kapat]);
}

let sayac = 0;
const yeniId = () => ++sayac;
const saat = () => new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });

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
  const [okundu, setOkundu] = useState(false);   // aydınlatma metni açılmadan rıza kutusu işaretlenemez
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
        <div className="logo">Destek</div>
        <p className="alt-yazi">Üniversite öğrencileri için duygularını yargılanmadan paylaşabileceğin bir sohbet asistanı.</p>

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
                placeholder="Gerçek ad veya e-posta olmasın" autoComplete="username" />
            </label>
            <label>Parola
              <input type="password" value={parola} onChange={(e) => setParola(e.target.value)} required minLength={8}
                placeholder="En az 8 karakter" autoComplete={mod === "kayit" ? "new-password" : "current-password"} />
            </label>
            {mod === "kayit" && (
              <>
                <details className="aydinlatma" onToggle={(e) => { if ((e.currentTarget as HTMLDetailsElement).open) setOkundu(true); }}>
                  <summary>Aydınlatma metnini oku</summary>
                  <p>Yazdığın mesajlar duygu ve ruh hâline ilişkin bilgi içerebilir; bu bilgiler 6698 sayılı KVKK kapsamında
                    özel nitelikli kişisel veri sayılabilir. Mesajların yalnızca sana yanıt üretmek için, yurt içindeki
                    sunucularda işlenir. Konuşma kaydı varsayılan olarak kapalıdır; açarsan konuşmaların şifreli saklanır
                    ve 30 gün sonra silinir. Mesajların model eğitiminde kullanılmaz. Ayarlardan tüm verini tek adımda
                    silebilirsin. Kuruma bireysel bilgi aktarılmaz, yalnızca kimlik içermeyen toplu sayılar raporlanır.</p>
                </details>
                <label className={`onay ${okundu ? "" : "kilitli"}`}>
                  <input type="checkbox" checked={riza} disabled={!okundu} onChange={(e) => setRiza(e.target.checked)} />
                  <span>Aydınlatma metnini okudum, mesajlarımın bu amaçla işlenmesine açık rıza veriyorum.
                    {!okundu && <span className="ipucu">Önce yukarıdaki aydınlatma metnini aç.</span>}</span>
                </label>
                <label className="onay"><input type="checkbox" checked={yas} onChange={(e) => setYas(e.target.checked)} />
                  18 yaşından büyüğüm.</label>
              </>
            )}
            {hata && <div className="hata">{hata}</div>}
            <button type="submit" disabled={bekle}>{bekle ? "Bekleyin..." : mod === "kayit" ? "Kayıt ol ve başla" : "Giriş yap"}</button>
          </form>
        )}
        <p className="ai-uyari">Bu bir yapay zekâdır; psikolog veya doktor değildir, tanı koymaz ve tedavi önermez.</p>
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
          {k.numara ? <a href={`tel:${k.numara.replace(/\s/g, "")}`} className="numara">{k.numara}</a> : <span className="numara">—</span>}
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
  const [nefesAcik, setNefesAcik] = useState(false);
  const yazmaAlani = useRef<HTMLTextAreaElement>(null);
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
          l.push({ id: yeniId(), tur: "asistan", metin: "", zaman: saat(), bitti: false });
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
    setIletiler((l) => [...l, { id: yeniId(), tur: "ogrenci", metin: t, zaman: saat() }]);
    ws.current?.send(JSON.stringify({ metin: t }));
    setMetin("");
    if (yazmaAlani.current) yazmaAlani.current.style.height = "";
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

  // Yazdıkça uzayan yazma alanı (en fazla ~5 satır)
  function yaziDegisti(e: React.ChangeEvent<HTMLTextAreaElement>) {
    setMetin(e.target.value);
    const t = e.target;
    t.style.height = "auto";
    t.style.height = Math.min(t.scrollHeight, 140) + "px";
  }

  const son = iletiler[iletiler.length - 1];
  const yaziyorGoster = bekliyor && (son?.tur === "ogrenci" || (son?.tur === "asistan" && !son.metin));

  return (
    <div className="sohbet-sayfa">
      <header>
        <div className="baslik-sol">
          <Avatar />
          <div>
            <div className="logo">Destek</div>
            <span className={`durum ${bagli ? "acik" : ""}`}>{bagli ? "Çevrim içi" : "Bağlanıyor..."}</span>
          </div>
        </div>
        <div className="baslik-sag">
          <button className="ust-dugme ayar" onClick={() => setNefesAcik(true)} title="Nefes egzersizi" aria-label="Nefes egzersizi"><IkonNefes /><span className="etiket">Nefes</span></button>
          <button className="ust-dugme ayar" onClick={() => setAyarAcik(true)} aria-label="Ayarlar"><IkonAyar /><span className="etiket">Ayarlar</span></button>
          <button className="ust-dugme cikis" onClick={cikisYap} aria-label="Çıkış"><IkonCikis /><span className="etiket">Çıkış</span></button>
        </div>
      </header>
      <div className="ai-serit">
        Bir yapay zekâ ile konuşuyorsun. Tanı koymaz, tedavi önermez; acil durumda <a href="tel:112">112</a>'yi ara.
        {!oturum.kayit_izni && " Konuşmaların kaydedilmiyor."}
      </div>

      <main>
        {iletiler.length === 0 && (
          <div className="karsilama">
            <div className="karsilama-avatar"><Avatar /></div>
            <h2>Merhaba {oturum.takma_ad}</h2>
            <p>Bugün nasıl hissediyorsun? Burada acele yok; aklından ne geçiyorsa yazabilirsin.</p>
            <div className="rozetler">
              <span>Ücretsiz</span><span>Takma adla</span>
              <span>{oturum.kayit_izni ? "Şifreli saklanıyor" : "Kaydedilmiyor"}</span>
            </div>
            <p className="ornek-baslik">Ne anlatacağını bilemiyorsan şunlardan biriyle başlayabilirsin:</p>
            <div className="ornekler">
              {ornekler.map((o, i) => (
                <button key={o} className="ornek-kart" onClick={() => gonder(o)} disabled={!bagli}>
                  <span className="ornek-ikon">{KART_IKONLARI[i % KART_IKONLARI.length]}</span>
                  <span>{o}</span>
                </button>
              ))}
              <button className="ornek-kart nefes-kart" onClick={() => setNefesAcik(true)}>
                <span className="ornek-ikon"><IkonNefes /></span>
                <span>Önce biraz sakinleşmek istiyorum: <strong>nefes egzersizi</strong></span>
              </button>
            </div>
          </div>
        )}
        {iletiler.map((x) => {
          if (x.tur === "ogrenci")
            return (
              <div key={x.id} className="satir sag giris-anim">
                <div className="balon ogrenci">{x.metin}</div>
                <div className="alt-bilgi">
                  {x.duygu && (
                    <span className={`duygu-etiketi duygu-${x.duygu.etiket}`} title={`Olasılık: ${Math.round(x.duygu.olasilik * 100)}%`}>
                      {x.duygu.ad}
                    </span>
                  )}
                  <span className="zaman">{x.zaman}</span>
                </div>
              </div>
            );
          if (x.tur === "asistan") {
            if (!x.metin) return null;   // boşken aşağıdaki "yazıyor" göstergesi görünür
            return (
              <div key={x.id} className="asistan-satir giris-anim">
                <Avatar />
                <div className="satir sol">
                  <div className="gonderen">Destek <span className="zaman">{x.zaman}</span></div>
                  <div className="balon asistan">{x.metin}</div>
                  {x.bitti && (
                    <div className="geri-bildirim">
                      <button className={x.puan === 1 ? "secili" : ""} onClick={() => puanla(x.id, 1)} aria-label="Beğendim"><IkonBegen /></button>
                      <button className={x.puan === -1 ? "secili" : ""} onClick={() => puanla(x.id, -1)} aria-label="Beğenmedim"><IkonBegen ters /></button>
                    </div>
                  )}
                </div>
              </div>
            );
          }
          if (x.tur === "kriz")
            return (
              <div key={x.id} className="kriz-karti giris-anim" role="alert">
                <h3>{x.kart.baslik}</h3>
                <p>{x.kart.metin}</p>
                <DestekKanallari kanallar={x.kart.kanallar} />
              </div>
            );
          return <div key={x.id} className={`bilgi ${x.cesit} giris-anim`}>{x.metin}</div>;
        })}
        {yaziyorGoster && (
          <div className="asistan-satir giris-anim" aria-live="polite">
            <Avatar />
            <div className="satir sol">
              <div className="gonderen">Destek yazıyor</div>
              <div className="balon asistan"><span className="yaziyor"><i /><i /><i /></span></div>
            </div>
          </div>
        )}
        <div ref={alt} />
      </main>

      <form className="yazma" onSubmit={(e) => { e.preventDefault(); gonder(metin); }}>
        <div className="yazma-kapsul">
          <textarea ref={yazmaAlani} value={metin} maxLength={1000} rows={1} placeholder="Aklından geçenleri yaz..."
            onChange={yaziDegisti}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); gonder(metin); } }} />
          <button type="submit" className="gonder" disabled={!metin.trim() || bekliyor || !bagli} aria-label="Gönder"><IkonGonder /></button>
        </div>
        <div className="yazma-not">
          <span>Enter ile gönder, Shift+Enter ile yeni satır</span>
          {metin.length > 800 && <span className="sayac">{metin.length}/1000</span>}
        </div>
      </form>

      {ayarAcik && <Ayarlar oturum={oturum} kapat={() => setAyarAcik(false)} guncelle={guncelle} silindi={cikis} />}
      {nefesAcik && <Nefes kapat={() => setNefesAcik(false)} />}
    </div>
  );
}

/* ------------------------------------------------------------------ nefes egzersizi */
// Basit, yavaş nefes: 4 sn al, 4 sn tut, 6 sn ver. Uzun nefes verme sakinleşmeye yardım eder.
const EVRELER = [
  { ad: "Nefes al", sn: 4, cesit: "al" },
  { ad: "Tut", sn: 4, cesit: "tut" },
  { ad: "Yavaşça ver", sn: 6, cesit: "ver" },
] as const;
const TUR_SAYISI = 4;

function Nefes({ kapat }: { kapat: () => void }) {
  useEscKapat(kapat);
  const [basladi, setBasladi] = useState(false);
  const [tur, setTur] = useState(1);
  const [evre, setEvre] = useState(0);
  const [kalan, setKalan] = useState<number>(EVRELER[0].sn);
  const [bitti, setBitti] = useState(false);

  useEffect(() => {
    if (!basladi || bitti) return;
    const t = window.setTimeout(() => {
      if (kalan > 1) { setKalan(kalan - 1); return; }
      const sonraki = (evre + 1) % EVRELER.length;
      if (sonraki === 0) {
        if (tur >= TUR_SAYISI) { setBitti(true); return; }
        setTur(tur + 1);
      }
      setEvre(sonraki);
      setKalan(EVRELER[sonraki].sn);
    }, 1000);
    return () => window.clearTimeout(t);
  }, [basladi, bitti, kalan, evre, tur]);

  function bastan() { setTur(1); setEvre(0); setKalan(EVRELER[0].sn); setBitti(false); setBasladi(true); }
  const e = EVRELER[evre];

  return (
    <div className="perde" onClick={kapat}>
      <div className="pencere nefes-pencere" onClick={(ev) => ev.stopPropagation()} role="dialog" aria-label="Nefes egzersizi">
        <h2>Nefes egzersizi</h2>
        <p className="soluk">Rahat bir şekilde otur, omuzlarını gevşet. Daireyi takip et: 4 saniye al, 4 saniye tut, 6 saniye ver.</p>
        <div className="nefes-alan">
          <div className={`nefes-daire ${basladi && !bitti ? e.cesit : ""}`}
            style={basladi && !bitti && e.cesit !== "tut" ? { transitionDuration: `${e.sn}s` } : undefined} />
          <div className="nefes-yazi">
            {!basladi ? "Hazır mısın?" : bitti ? "Tebrikler" : <><strong>{e.ad}</strong><span>{kalan}</span></>}
          </div>
        </div>
        <p className="soluk nefes-tur">{basladi && !bitti ? `Tur ${tur} / ${TUR_SAYISI}` : bitti ? "Kendini nasıl hissediyorsun? İstersen sohbete dönüp anlatabilirsin." : "\u00a0"}</p>
        <div className="dugmeler orta">
          {!basladi || bitti
            ? <button onClick={bastan}>{bitti ? "Bir daha yap" : "Başla"}</button>
            : <button className="ikincil" onClick={() => setBasladi(false)}>Durdur</button>}
          <button className="ikincil" onClick={kapat}>Sohbete dön</button>
        </div>
        <button className="kapat" onClick={kapat} aria-label="Kapat">✕</button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ ayarlar */
function Ayarlar({ oturum, kapat, guncelle, silindi }:
  { oturum: Oturum; kapat: () => void; guncelle: (o: Oturum) => void; silindi: () => void }) {
  const [gecmis, setGecmis] = useState<{ id: number; rol: string; metin: string; zaman: string }[] | null>(null);
  const [onay, setOnay] = useState(false);
  const [bilgi, setBilgi] = useState("");
  useEscKapat(kapat);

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
