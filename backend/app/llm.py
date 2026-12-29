"""Dil modeli istemcisi: OpenAI uyumlu /chat/completions akışı (Ollama, vLLM).

LLM_BASE_URL boşsa sahte (stub) yanıt üretir; böylece arayüz ve kriz katmanı model olmadan geliştirilebilir.
"""
import asyncio
import json
import logging
from collections.abc import AsyncIterator

import httpx

from .config import ayarlar

log = logging.getLogger(__name__)

_SAHTE = {
    "yalnizlik": "Yalnız hissetmek gerçekten yorucu olabilir ve bunu paylaşman önemli. Son zamanlarda seni en çok "
                 "hangi anlar yalnız hissettiriyor? Küçük bir adım olarak ilgini çeken bir kulübün etkinliğine "
                 "göz atmayı düşünebilirsin.",
    "korku": "Bu konuda kaygılanman çok anlaşılır, belirsizlik insanı gerçekten zorlayabilir. Seni en çok "
             "endişelendiren kısım hangisi? Birlikte küçük parçalara ayırmayı deneyebiliriz.",
    "ofke": "Bu durum seni haklı olarak kızdırmış gibi görünüyor. Öfkeni fark etmen önemli bir adım. "
            "Bu konuyu ilgili kişiyle sakin bir anda konuşmayı düşünür müsün?",
    "mutluluk": "Ne güzel bir haber, sevincini paylaştığın için teşekkürler! Bu başarıda en çok neyle gurur duyuyorsun?",
}
_SAHTE_VARSAYILAN = ("Bunu benimle paylaştığın için teşekkür ederim, yaşadıkların gerçekten zor görünüyor. "
                     "Biraz daha anlatmak ister misin? Seni dinliyorum.")


async def _sahte_akis(duygu: str) -> AsyncIterator[str]:
    for kelime in _SAHTE.get(duygu, _SAHTE_VARSAYILAN).split(" "):
        await asyncio.sleep(0.03)
        yield kelime + " "


async def akis(mesajlar: list[dict], duygu: str) -> AsyncIterator[str]:
    """Yanıtı parça parça döndürür."""
    if not ayarlar.llm_base_url:
        async for p in _sahte_akis(duygu):
            yield p
        return
    url = ayarlar.llm_base_url.rstrip("/") + "/chat/completions"
    govde = {"model": ayarlar.llm_model, "messages": mesajlar, "stream": True, "temperature": 0.7,
             "top_p": 0.9, "max_tokens": ayarlar.llm_max_tokens}
    basliklar = {"Authorization": f"Bearer {ayarlar.llm_api_key}"}
    async with httpx.AsyncClient(timeout=ayarlar.llm_zaman_asimi) as istemci:
        async with istemci.stream("POST", url, json=govde, headers=basliklar) as yanit:
            yanit.raise_for_status()
            async for satir in yanit.aiter_lines():
                if not satir.startswith("data:"):
                    continue
                veri = satir[5:].strip()
                if veri == "[DONE]":
                    break
                try:
                    parca = json.loads(veri)["choices"][0]["delta"].get("content")
                except (KeyError, IndexError, json.JSONDecodeError):
                    continue
                if parca:
                    yield parca


async def saglik() -> dict:
    if not ayarlar.llm_base_url:
        return {"durum": "sahte", "model": None}
    try:
        async with httpx.AsyncClient(timeout=5) as istemci:
            r = await istemci.get(ayarlar.llm_base_url.rstrip("/") + "/models",
                                  headers={"Authorization": f"Bearer {ayarlar.llm_api_key}"})
            r.raise_for_status()
            return {"durum": "bagli", "model": ayarlar.llm_model}
    except Exception as hata:
        return {"durum": "hata", "model": ayarlar.llm_model, "hata": str(hata)[:200]}
