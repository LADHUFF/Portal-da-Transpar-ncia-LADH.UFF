"""Busca notícias de direitos humanos em feeds RSS/Atom e salva em noticias.json.
Roda sozinho no GitHub (veja atualizar-noticias.yml). Para trocar as fontes, edite a lista FEEDS."""
import json, re, sys, unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

# (nome do veículo, idioma, endereço do feed, filtrar por palavras-chave?)
FEEDS = [
    ("ONU News", "Português", "https://news.un.org/feed/subscribe/pt/news/topic/human-rights/feed/rss.xml", True),
    ("UN News", "English", "https://news.un.org/feed/subscribe/en/news/topic/human-rights/feed/rss.xml", True),
    ("The Guardian", "English", "https://www.theguardian.com/law/human-rights/rss", True),
    ("Al Jazeera", "English", "https://www.aljazeera.com/xml/rss/all.xml", True),
    ("BBC News", "English", "https://feeds.bbci.co.uk/news/world/rss.xml", True),
    ("DW Brasil", "Português", "https://rss.dw.com/rdf/rss-br-all", True),
    ("Agência Brasil", "Português", "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml", True),
    ("Conjur", "Português", "https://www.conjur.com.br/rss.xml", True),
]
# Só entra notícia que tenha pelo menos uma destas palavras (sem acento, minúsculas).
PALAVRAS = ["direitos humanos", "human rights", "direitos fundamentais", "fundamental rights", "constituicao", "constitution",
            "constitucional", "stf", "supremo tribunal", "supreme court", "tribunal", "justica", "justice", "defensoria",
            "ministerio publico", "cidadania", "democracia", "racismo", "racism", "tortura", "torture", "refugiad", "refugee",
            "discriminacao", "discrimination", "trabalho escravo", "slavery", "indigena", "indigenous", "quilombola",
            "genocid", "liberdade de expressao", "freedom of expression", "liberdade de imprensa", "press freedom",
            "migrante", "migrant", "crimes de guerra", "war crime", "humanitari", "violencia contra a mulher",
            "feminicid", "femicid", "lgbt", "violencia policial", "police violence", "asylum", "asilo",
            "sistema prisional", "encarceramento", "prison", "direitos das mulheres", "women's rights", "direito do trabalho"]
# Notícia com qualquer uma destas palavras é descartada, mesmo que tenha palavra acima (esporte e entretenimento).
BLOQUEIO = ["futebol", "football", "soccer", "brasileirao", "campeonato", "libertadores", "copa do mundo", "world cup",
            "rodada", "gol ", "goleada", "tecnico do", "flamengo", "corinthians", "palmeiras", "vasco", "fluminense", "botafogo",
            "formula 1", "nba", "olimpiada", "olympic", "tenis", "tennis", "celebridade", "celebrity", "novela", "reality show",
            "big brother", "horoscopo", "premier league", "champions league", "transfer window", "mercado da bola"]
POR_FONTE = 6
TOTAL = 24

def norm(s):
    return unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode()

def local(tag):
    return tag.rsplit("}", 1)[-1].lower()

def limpa(html):
    t = re.sub(r"<[^>]+>", " ", html or "")
    t = re.sub(r"&nbsp;|&#160;", " ", t)
    t = re.sub(r"&amp;", "&", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > 220:
        t = t[:220].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return t

def data_de(txt):
    if not txt:
        return datetime.now(timezone.utc)
    txt = txt.strip()
    try:
        d = parsedate_to_datetime(txt)
    except Exception:
        try:
            d = datetime.fromisoformat(txt.replace("Z", "+00:00"))
        except Exception:
            return datetime.now(timezone.utc)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d

def le_feed(conteudo):
    raiz = ET.fromstring(conteudo)
    itens = []
    for el in raiz.iter():
        if local(el.tag) not in ("item", "entry"):
            continue
        campos = {}
        for f in el:
            k = local(f.tag)
            if k == "link":
                campos.setdefault("link", f.get("href") or (f.text or "").strip())
            elif k in ("title", "description", "summary", "pubdate", "published", "updated", "date"):
                campos.setdefault(k, (f.text or "").strip())
        titulo = limpa(campos.get("title", ""))
        link = campos.get("link", "")
        if not titulo or not link.startswith("http"):
            continue
        resumo = limpa(campos.get("description") or campos.get("summary") or "")
        quando = data_de(campos.get("pubdate") or campos.get("published") or campos.get("updated") or campos.get("date"))
        itens.append({"titulo": titulo, "resumo": resumo, "link": link, "quando": quando})
    return itens

def main():
    todas = []
    for nome, idioma, url, filtrar in FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (LADH-transparencia)"})
            with urllib.request.urlopen(req, timeout=25) as r:
                itens = le_feed(r.read())
        except Exception as e:
            print("FALHOU:", nome, "-", e)
            continue
        itens = [i for i in itens if not any(b in norm(i["titulo"] + " " + i["resumo"]) for b in BLOQUEIO)]
        if filtrar:
            itens = [i for i in itens if any(p in norm(i["titulo"] + " " + i["resumo"]) for p in PALAVRAS)]
        itens.sort(key=lambda i: i["quando"], reverse=True)
        print("OK:", nome, "-", len(itens), "notícias")
        for i in itens[:POR_FONTE]:
            todas.append({"titulo": i["titulo"], "fonte": nome, "idioma": idioma, "data": i["quando"].strftime("%Y-%m-%d"),
                          "resumo": i["resumo"], "link": i["link"], "_q": i["quando"]})
    if not todas:
        print("Nenhuma notícia obtida; noticias.json não foi alterado.")
        return
    vistos, finais = set(), []
    for n in sorted(todas, key=lambda n: n["_q"], reverse=True):
        if n["link"] in vistos:
            continue
        vistos.add(n["link"])
        n.pop("_q")
        finais.append(n)
    with open("noticias.json", "w", encoding="utf-8") as f:
        json.dump(finais[:TOTAL], f, ensure_ascii=False, indent=1)
    print("Salvo:", len(finais[:TOTAL]), "notícias")

if __name__ == "__main__":
    main()
