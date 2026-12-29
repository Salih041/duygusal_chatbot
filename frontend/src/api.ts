export type Kanal = { ad: string; numara: string; aciklama: string };
export type KrizKarti = { tur: string; baslik: string; metin: string; kanallar: Kanal[]; surum?: string };
export type Oturum = { belirtec: string; takma_ad: string; kayit_izni: boolean };

export type SunucuOlayi =
  | { tip: "duygu"; etiket: string; ad: string; olasilik: number; kaynak: string }
  | { tip: "parca"; metin: string }
  | { tip: "degistir"; metin: string }
  | { tip: "bitti"; mesaj_id: number | null }
  | { tip: "kriz"; kart: KrizKarti }
  | { tip: "oneri"; metin: string }
  | { tip: "hatirlatma"; metin: string }
  | { tip: "hata"; metin: string; kod?: number };

export async function istek<T>(yol: string, secenek: RequestInit = {}, belirtec?: string): Promise<T> {
  const r = await fetch(yol, {
    ...secenek,
    headers: {
      "Content-Type": "application/json",
      ...(belirtec ? { Authorization: `Bearer ${belirtec}` } : {}),
    },
  });
  const govde = await r.json().catch(() => ({}));
  if (!r.ok) {
    const d = (govde as { detail?: unknown }).detail;
    const mesaj =
      typeof d === "string" ? d : r.status === 422 ? "Lütfen bilgileri kontrol edin (parola en az 8 karakter)." : "Bir sorun oluştu.";
    throw Object.assign(new Error(mesaj), { durum: r.status });
  }
  return govde as T;
}

export function wsAdresi(belirtec: string): string {
  const p = location.protocol === "https:" ? "wss" : "ws";
  return `${p}://${location.host}/ws/sohbet?belirtec=${encodeURIComponent(belirtec)}`;
}
