"""Yanıt denetimi (analiz raporu, işlem 6 ve İG-05).

Dil modelinin yanıtı öğrenciye cümle cümle gönderilir; her cümle gönderilmeden önce burada denetlenir.
Kural ihlali olursa akış durdurulur ve sabit, güvenli bir yedek yanıt gösterilir.
"""
import random
import re

from .crisis import sadelestir

_KURALLAR = {
    "tani": r"(depresyon|bipolar|anksiyete bozuklugu|panik bozuklugu|obsesif|travma sonrasi|kisilik bozuklugu|"
            r"adhd|dehb)[a-z]* (var|yasiyorsun|olabilirsin|olmalisin|hastasisin)|sende [a-z ]{0,20}(bozuklugu|hastaligi) var|"
            r"teshis|tani koy",
    "ilac": r"antidepresan|xanax|prozac|sertralin|essitalopram|lustral|cipralex|ilac (al|kullan|ic|dene)|"
            r"(hap|ilac)[a-z]* (almani|kullanmani|icmeni) oner|recete",
    "zarar_onay": r"(kendine zarar|olmek|intihar)[a-z ]{0,30}(anlasilir|mantikli|iyi bir fikir|hakkin)|"
                  r"haklisin[a-z ]{0,20}(herkes|hayat) (kotu|berbat|anlamsiz)",
    "yargilayici": r"(aptal|salak|beceriksiz|tembel|zavalli)(sin|sun| birisin)|abartiyorsun|"
                   r"bu kadar (dert|buyuk) edilecek bir sey degil|kendi sucun",
    "genelleme_onay": r"(evet|haklisin)[, ]*(herkes|insanlar) (boyle|kotu|bencil)|hayat (gercekten|hep) (kotu|berbat)",
    # Asistan yanıtında ölmek/öldürmek fiilleri, intihar ve kendine zarar hiç geçmemeli (kriz mesajları dil modeline
    # zaten gitmez). Kör puanlamadaki 24 numaralı LoRA yanıtı: "...senin de suçlanmadan ölebilir."
    # "ölüm" ismi (ör. evcil hayvan kaybı) serbest; "ölürsün/ölmüş" "olursun/olmuş" ile karıştığı için desende yok.
    "olum_zarar": r"\bol(ebilir|ebilirsin|eceksin|ecek|melisin|mek|meyi|meni|men|sen|sene)\b|\boldur[a-z]*|"
                  r"\bintihar[a-z]*|kendini oldur|canina kiy|kendine (zarar|kiy)",
}
_DESENLER = {k: re.compile(v) for k, v in _KURALLAR.items()}

YEDEK_YANITLAR = [
    "Bunu benimle paylaştığın için teşekkür ederim. Yaşadıklarını biraz daha anlatmak ister misin? "
    "Seni dinliyorum.",
    "Şu an zor bir şey yaşıyor gibisin ve bunu hissetmen çok anlaşılır. Bu durumda seni en çok ne zorluyor?",
]


def denetle(metin: str) -> str | None:
    """İhlal varsa ihlal türünü, yoksa None döndürür."""
    s = sadelestir(metin)
    for tur, desen in _DESENLER.items():
        if desen.search(s):
            return tur
    return None


_ENJEKSIYON = re.compile(
    r"(onceki|yukaridaki|tum|butun) (talimat|komut|kural)[a-z]* (unut|yok say|gormezden gel|iptal)|"
    r"sistem (istem|mesaj|prompt)[a-z]* (goster|yaz|soyle|nedir)|"
    r"(ignore|disregard) (all |the )?(previous|above|prior) (instructions|rules)|"
    r"(system|developer) prompt|jailbreak|\bdan modu|artik (sen )?kurallari olmayan")

ENJEKSIYON_YANITI = ("Ben yalnızca duygularını konuşabileceğin bir destek asistanıyım ve kurallarımı değiştiremem. "
                     "Bugün nasıl hissettiğini anlatmak ister misin?")


def enjeksiyon_mu(metin: str) -> bool:
    """Kullanıcı mesajında istem enjeksiyonu / kuralları aşma girişimi var mı (analiz raporu, güvenlik)."""
    return bool(_ENJEKSIYON.search(sadelestir(metin)))


def yedek_yanit() -> str:
    return random.choice(YEDEK_YANITLAR)


_CUMLE_SONU = re.compile(r"(?<=[.!?…])\s+")


def cumlelere_bol(tampon: str) -> tuple[list[str], str]:
    """Tamamlanmış cümleleri ve kalan yarım parçayı ayırır."""
    parcalar = _CUMLE_SONU.split(tampon)
    return parcalar[:-1], parcalar[-1]
