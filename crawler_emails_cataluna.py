#!/usr/bin/env python3
"""
Email crawler for animal adoption organizations in Catalonia (Spain).

Features
- Seed via Google Custom Search API (optional) OR from a text file of URLs/domains.
- Crawls each domain politely (robots.txt aware), limited depth & pages per domain.
- Looks for emails in page text and in mailto: links.
- De-obfuscates common patterns ("[at]", "(at)", " arroba ", " dot ", etc.).
- Targets Spanish/Catalan keywords related to adoption: protectora, adopción, gos/gat, refugi, associació, etc.
- Saves deduplicated results to CSV and JSONL with source URLs.

Usage examples
1) With Google CSE (recommended for discovery):
   export GOOGLE_CSE_KEY="YOUR_KEY"
   export GOOGLE_CSE_CX="YOUR_CX"
   python crawler_emails_cataluna.py --use-cse --queries  \
      "protectora animales Cataluña"  \
      "adopción perros Barcelona"  \
      "adopcio gats Catalunya"  \
      "refugi animals Tarragona"  \
      "protectora gossos Girona"  \
      "protectora Lleida" \
      --cse-pages 5 --pages-per-domain 40 --out emails_cat.csv

2) With a seed file (one URL or domain per line):
   python crawler_emails_cataluna.py --seed-file seeds.txt --pages-per-domain 50 --out emails_cat.csv

Notes
- Respect each site's terms and applicable laws. This script is for collecting publicly listed emails for outreach related to adoption. Avoid spamming.
- Consider setting a user-agent that identifies your organization.
"""

import asyncio
import os
import re
import json
from typing import Iterable, Set, Dict, List, Tuple
from urllib.parse import urljoin, urlparse, quote_plus
import aiohttp
from aiohttp import ClientTimeout
from bs4 import BeautifulSoup
import tldextract
import time
import csv
import logging
import urllib.robotparser as robotparser
from duckduckgo_search import DDGS

# ---------- Config ----------
DEFAULT_UA = (
    "Mozilla/5.0 (compatible; Catalonia-Adoption-EmailCrawler/1.0; +https://example.org/contact)"
)
DEFAULT_TIMEOUT = ClientTimeout(total=20)
CONNECT_LIMIT = 8          # Global concurrent connections
PER_HOST_LIMIT = 4         # Concurrent per host
REQUEST_DELAY = 0.8        # seconds between requests to same host
MAX_DEPTH = 2              # Max crawl depth within a domain
DEFAULT_PAGES_PER_DOMAIN = 40
READ_SIZE_LIMIT = 2_500_000  # 2.5MB per page

KEYWORDS = [
    # Spanish
    "adopcion", "adopción", "adoptar", "protectora", "protectoras", "asociacion", "asociación",
    "refugio", "perro", "perros", "gato", "gatos", "voluntariado", "acogida",
    # Catalan
    "adopcio", "adopció", "refugi", "associacio", "associació", "protectora", "gos", "gossos", "gat", "gats",
    # Geography
    "cataluna", "cataluña", "catalunya", "barcelona", "girona", "tarragona", "lleida"
]

CONTACT_PATHS = [
    "/contact", "/contacto", "/contacte", "/contactar", "/avis-legal", "/aviso-legal",
    "/legal", "/sobre-nosotros", "/qui-som", "/about"
]

EMAIL_REGEX = re.compile(r"[A-Z0-9._%+-]+\s*(?:\[?\s*(?:@|\(at\)|\[at\]|\{at\}|arroba|at)\s*\]?|\sat\s|\(at\)|@)\s*[A-Z0-9.-]+\s*(?:\.|\[dot\]|\(dot\)|\sdot\s|\.)\s*[A-Z]{2,}",
                         re.IGNORECASE)

PURE_EMAIL_REGEX = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE)

OBFUSCATIONS = [
    (re.compile(r"\s*\[?\s*(?:\(at\)|\[at\]|\{at\}|arroba|\sat\s)\s*\]?\s*", re.IGNORECASE), "@"),
    (re.compile(r"\s*(?:\[dot\]|\(dot\)|\sdot\s)\s*", re.IGNORECASE), "."),
    (re.compile(r"\s+\(at\)\s+", re.IGNORECASE), "@"),
]

ROBOTS_CACHE: Dict[str, robotparser.RobotFileParser] = {}
LAST_REQUEST_TIME: Dict[str, float] = {}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger("crawler")

# ---------- Utilities ----------

def is_valid_email(email: str) -> bool:
    """Validate email format and basic structure."""
    if not email or '@' not in email:
        return False
    
    parts = email.split('@')
    if len(parts) != 2:
        return False
    
    local, domain = parts
    if not local or not domain:
        return False
    
    # Check domain has at least one dot
    if '.' not in domain:
        return False
    
    # Basic length checks
    if len(local) > 64 or len(domain) > 253:
        return False
    
    # Check for valid characters (basic check)
    valid_chars = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._%+-')
    if not all(c in valid_chars for c in local):
        return False
    
    return True


def normalize_email(raw: str) -> str:
    s = raw.strip()
    for pat, rep in OBFUSCATIONS:
        s = pat.sub(rep, s)
    # remove surrounding punctuation like 'mailto:' or trailing commas
    s = re.sub(r"^mailto:", "", s, flags=re.IGNORECASE)
    s = re.sub(r"[<>(),;\s]+$", "", s)
    # collapse spaces
    s = re.sub(r"\s+", "", s)
    # sometimes people write e.g. info@domain dot com
    s = s.replace(" dot ", ".")
    return s.lower()  # Normalize to lowercase


def extract_domain(url: str) -> str:
    ext = tldextract.extract(url)
    if not ext.top_domain_under_public_suffix:
        return urlparse(url).netloc
    return ext.top_domain_under_public_suffix


def is_same_reg_domain(url_a: str, url_b: str) -> bool:
    return extract_domain(url_a) == extract_domain(url_b)


async def load_robots(session: aiohttp.ClientSession, base_url: str) -> robotparser.RobotFileParser:
    domain = urlparse(base_url).scheme + "://" + urlparse(base_url).netloc
    if domain in ROBOTS_CACHE:
        return ROBOTS_CACHE[domain]
    rp = robotparser.RobotFileParser()
    robots_url = urljoin(domain, "/robots.txt")
    try:
        async with session.get(robots_url, timeout=DEFAULT_TIMEOUT, headers={"User-Agent": DEFAULT_UA}) as resp:
            if resp.status == 200:
                text = await resp.text()
                rp.parse(text.splitlines())
            else:
                rp.allow_all = True
    except Exception:
        rp.allow_all = True
    ROBOTS_CACHE[domain] = rp
    return rp


async def polite_get(session: aiohttp.ClientSession, url: str) -> Tuple[int, str, str]:
    host = urlparse(url).netloc
    # rate limit per host
    last = LAST_REQUEST_TIME.get(host, 0.0)
    wait = REQUEST_DELAY - (time.time() - last)
    if wait > 0:
        await asyncio.sleep(wait)
    try:
        async with session.get(url, timeout=DEFAULT_TIMEOUT, headers={"User-Agent": DEFAULT_UA}) as resp:
            LAST_REQUEST_TIME[host] = time.time()
            if resp.content_length and resp.content_length > READ_SIZE_LIMIT:
                return resp.status, "", url
            content = await resp.text(errors="ignore")
            return resp.status, content, str(resp.url)
    except Exception as e:
        return -1, str(e), url


def should_visit(url: str) -> bool:
    # Basic filters
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    path = parsed.path.lower()
    if any(path.endswith(ext) for ext in [".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".zip", ".rar", ".7z", ".mp4", ".mp3", ".avi", ".mov", ".ppt", ".pptx", ".doc", ".docx", ".xls", ".xlsx"]):
        return False
    return True


def find_links(base_url: str, html: str) -> Tuple[List[str], Set[str]]:
    soup = BeautifulSoup(html, "html.parser")
    links = []
    emails = set()
    
    for a in soup.find_all('a', href=True):
        if 'mailto:' in a['href']:
            email = a['href'].replace('mailto:', '').split('?')[0]  # Remove query parameters
            if email and '@' in email:
                normalized = normalize_email(email)
                if is_valid_email(normalized):
                    emails.add(normalized)
                    logger.info(f"Found mailto email: {normalized}")
        else:
            href = a["href"]
            abs_url = urljoin(base_url, href)
            if should_visit(abs_url) and is_same_reg_domain(base_url, abs_url):
                links.append(abs_url)
    
    # add common contact paths
    for p in CONTACT_PATHS:
        abs_url = urljoin(base_url, p)
        links.append(abs_url)
    
    return list(dict.fromkeys(links)), emails


def extract_emails_from_text(text: str) -> Set[str]:
    found = set()
    # Extract from text using regex
    for match in EMAIL_REGEX.findall(text):
        normalized = normalize_email(match)
        if is_valid_email(normalized):
            found.add(normalized)
    
    # Also extract from mailto links in the text
    mailto_pattern = re.compile(r'mailto:([^\s"\'<>]+)', re.IGNORECASE)
    for match in mailto_pattern.findall(text):
        email = match.split('?')[0]  # Remove query parameters
        normalized = normalize_email(email)
        if is_valid_email(normalized):
            found.add(normalized)
    
    if not found:
        logger.debug("No emails found in current page.")
    else:
        logger.info(f"Found {len(found)} emails in current page.")
    return found


def extract_address_from_text(text: str) -> str:
    # Busca patrones típicos de direcciones en España (puedes mejorar este regex)
    match = re.search(r'(C\/|Calle|Avda\.|Avenida|Plaza|Passeig|Pg\.|Rambla)[^\n,]{5,100}\d{1,4}', text, re.IGNORECASE)
    if match:
        return match.group(0)
    return ""


def google_maps_link(address: str) -> str:
    if address:
        return f"https://www.google.com/maps/search/?api=1&query={quote_plus(address)}"
    return ""


async def crawl_domain(session: aiohttp.ClientSession, start_url: str, pages_per_domain: int) -> List[Tuple[str, str, str, str]]:
    rp = await load_robots(session, start_url)
    if not rp.can_fetch(DEFAULT_UA, start_url):
        logger.warning(f"Robots.txt forbids crawling {start_url}")
        return []

    seen: Set[str] = set()
    queue: List[Tuple[str, int]] = [(start_url, 0)]
    results: List[Tuple[str, str, str, str]] = []  # (email, source_url, address, maps_url)

    while queue and len(seen) < pages_per_domain:
        url, depth = queue.pop(0)
        if url in seen or depth > MAX_DEPTH:
            continue
        seen.add(url)

        if not rp.can_fetch(DEFAULT_UA, url):
            logger.info(f"Robots.txt forbids {url}")
            continue

        status, content, final_url = await polite_get(session, url)
        if status != 200:
            logger.info(f"Failed to fetch {url} (status {status})")
            continue

        # Extract emails
        emails = extract_emails_from_text(content)
        address = extract_address_from_text(content)
        maps_url = google_maps_link(address)
        if emails:
            logger.info(f"Found {len(emails)} emails at {url}")
        else:
            logger.debug(f"No emails at {url}")
        for e in emails:
            results.append((e, url, address, maps_url))

        # Enqueue more links within the same domain
        if depth < MAX_DEPTH:
            links, new_emails = find_links(final_url, content)
            logger.debug(f"Found {len(links)} links at {url}")
            for link in links:
                if extract_domain(link) == extract_domain(start_url) and link not in seen:
                    queue.append((link, depth + 1))
            emails.update(new_emails) # Add new emails found in this page

    logger.info(f"Finished crawling {start_url}: {len(results)} emails found, {len(seen)} pages visited.")
    return results


from duckduckgo_search import DDGS

async def discover_with_duckduckgo(queries: List[str], max_results: int = 30) -> Set[str]:
    seeds: Set[str] = set()
    try:
        with DDGS(backend="lite") as ddgs:  # Usa backend lite si está disponible
            for q in queries:
                try:
                    for r in ddgs.text(q, max_results=max_results):
                        url = r.get("href") or r.get("url")
                        if url:
                            seeds.add(url)
                except Exception as e:
                    logger.warning(f"DDG search failed for query '{q}': {e}")
    except TypeError:
        # Si tu versión de duckduckgo-search no soporta backend, usa sin parámetro
        with DDGS() as ddgs:
            for q in queries:
                try:
                    for r in ddgs.text(q, max_results=max_results):
                        url = r.get("href") or r.get("url")
                        if url:
                            seeds.add(url)
                except Exception as e:
                    logger.warning(f"DDG search failed for query '{q}': {e}")
    # Limita a un dominio por URL
    by_domain: Dict[str, str] = {}
    for u in seeds:
        d = extract_domain(u)
        by_domain.setdefault(d, u)
    logger.info(f"DDG discovery: {len(by_domain)} unique domains found.")
    return set(by_domain.values())


def load_seed_file(seed_file: str) -> List[str]:
    seeds: List[str] = []
    with open(seed_file, "r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if not s.startswith("http"):
                s = "https://" + s
            seeds.append(s)
    return seeds


def is_relevant_domain(url: str, html: str = "") -> bool:
    # Palabras clave relevantes para Cataluña
    catalonia_keywords = [
        "protectora", "asociacion", "asociación", "animalista", "refugio",
        "voluntariado", "acogida", "ong", "adopcion", "adopción", "gatos", "perros", "animales"
    ]
    
    # Ubicaciones específicas de Cataluña
    catalonia_locations = [
        "barcelona", "girona", "tarragona", "lleida", "catalunya", "cataluña", "cataluna",
        "barcelonès", "barcelones", "maresme", "vallès", "valles", "baix llobregat", "baix llobregat",
        "garraf", "alt penedès", "alt penedes", "baix penedès", "baix penedes", "garraf",
        "alt camp", "baix camp", "conca de barberà", "conca de barbera", "priorat", "riu d'ebre", "riu d'ebre",
        "terra alta", "segrià", "segria", "urgell", "plana d'urgell", "plana d'urgell", "noguera",
        "pallars jussà", "pallars jussa", "pallars sobirà", "pallars sobira", "alt urgell", "cerdanya",
        "berguedà", "bergueda", "solsonès", "solsones", "bages", "moianès", "moianes", "osona",
        "ripollès", "ripolles", "garrotxa", "alt empordà", "alt emporda", "baix empordà", "baix emporda",
        "selva", "gironès", "girones"
    ]
    
    url_l = url.lower()
    
    # Verificar si la URL contiene palabras clave relevantes
    has_relevant_keywords = any(k in url_l for k in catalonia_keywords)
    
    # Verificar si la URL contiene ubicaciones de Cataluña
    has_catalonia_location = any(loc in url_l for loc in catalonia_locations)
    
    # Si no tiene ubicación de Cataluña, probablemente no es relevante
    if not has_catalonia_location:
        return False
    
    # Si tiene ubicación de Cataluña y palabras clave relevantes, es muy probable que sea relevante
    if has_catalonia_location and has_relevant_keywords:
        return True
    
    # Si solo tiene ubicación de Cataluña, verificar el contenido HTML
    if has_catalonia_location and html:
        soup = BeautifulSoup(html, "html.parser")
        
        # Verificar título
        title = soup.title.string.lower() if soup.title and soup.title.string else ""
        if any(k in title for k in catalonia_keywords):
            return True
        
        # Verificar contenido visible
        text_content = soup.get_text().lower()
        if any(k in text_content for k in catalonia_keywords):
            return True
    
    return False


async def main():
    print("El script se está ejecutando")
    import argparse

    parser = argparse.ArgumentParser(description="Catalonia adoption email crawler")
    parser.add_argument("--use-cse", action="store_true", help="Discover seeds automatically using DuckDuckGo")
    parser.add_argument("--queries", nargs="*", default=[], help="Queries for DuckDuckGo discovery")
    parser.add_argument("--cse-pages", type=int, default=3, help="Pages per query in DuckDuckGo (x10 results)")
    parser.add_argument("--seed-file", type=str, default=None, help="File with seed URLs/domains (one per line)")
    parser.add_argument("--pages-per-domain", type=int, default=DEFAULT_PAGES_PER_DOMAIN, help="Max pages to crawl per domain")
    parser.add_argument("--out", type=str, default="emails_cat.csv", help="Output CSV path")
    parser.add_argument("--jsonl", type=str, default="emails_cat.jsonl", help="Output JSONL path with sources")
    parser.add_argument("--user-agent", type=str, default=DEFAULT_UA, help="Custom User-Agent")

    args = parser.parse_args()

    # Validate arguments
    if args.pages_per_domain <= 0:
        print("Error: pages-per-domain must be positive")
        return
    
    if args.cse_pages <= 0:
        print("Error: cse-pages must be positive")
        return

    seeds: Set[str] = set()

    if args.use_cse:
        # Descubrimiento automático - QUERIES MÁS ESPECÍFICAS PARA CATALUÑA
        default_queries = [
            "protectora animales Barcelona Cataluña",
            "protectora animales Girona Cataluña",
            "protectora animales Tarragona Cataluña",
            "protectora animales Lleida Cataluña",
            "asociación protectora animales Barcelona",
            "asociación protectora animales Girona",
            "asociación protectora animales Tarragona",
            "asociación protectora animales Lleida",
            "refugio animales Barcelona Cataluña",
            "refugio animales Girona Cataluña",
            "refugio animales Tarragona Cataluña",
            "refugio animales Lleida Cataluña",
            "adopción perros Barcelona protectora",
            "adopción gatos Barcelona protectora",
            "adopción perros Girona protectora",
            "adopción gatos Girona protectora",
            "adopción perros Tarragona protectora",
            "adopción gatos Tarragona protectora",
            "adopción perros Lleida protectora",
            "adopción gatos Lleida protectora",
            "voluntariado protectora Barcelona",
            "voluntariado protectora Girona",
            "voluntariado protectora Tarragona",
            "voluntariado protectora Lleida",
            "ONG animales Barcelona Cataluña",
            "ONG animales Girona Cataluña",
            "ONG animales Tarragona Cataluña",
            "ONG animales Lleida Cataluña"
        ]
        q = args.queries or default_queries
        try:
            discovered = await discover_with_duckduckgo(q, max_results=args.cse_pages * 10)
            seeds.update(discovered)
        except Exception as e:
            logger.error(f"Error during DuckDuckGo discovery: {e}")
            print("Error during discovery. Please check your internet connection.")

        # --- FILTRO DE RELEVANCIA ---
        if seeds:
            print("Filtrando seeds por relevancia...")
            filtered_seeds = set()
            connector = aiohttp.TCPConnector(limit=CONNECT_LIMIT)
            async with aiohttp.ClientSession(connector=connector) as session_filter:
                for url in seeds:
                    try:
                        status, html, _ = await polite_get(session_filter, url)
                        if status == 200 and is_relevant_domain(url, html):
                            filtered_seeds.add(url)
                    except Exception as e:
                        logger.warning(f"Error filtrando {url}: {e}")
            seeds = filtered_seeds
            print(f"Seeds relevantes tras filtrar: {len(seeds)}")
            if seeds:
                print(f"Seeds relevantes: {list(seeds)[:5]}")

    if args.seed_file:
        try:
            file_seeds = load_seed_file(args.seed_file)
            seeds.update(file_seeds)
            print(f"Loaded {len(file_seeds)} seeds from file")
        except FileNotFoundError:
            print(f"Error: Seed file '{args.seed_file}' not found")
            return
        except Exception as e:
            print(f"Error reading seed file: {e}")
            return

    print(f"Total seeds cargadas: {len(seeds)}")
    if seeds:
        print(f"Seeds: {list(seeds)[:5]}")

    if not seeds:
        print("No seeds provided or discovered. Provide --seed-file or --use-cse.")
        return

    # Limit one start URL per registered domain
    by_domain: Dict[str, str] = {}
    for u in seeds:
        d = extract_domain(u)
        by_domain.setdefault(d, u)

    start_urls = list(by_domain.values())
    print(f"Discovered {len(start_urls)} unique domains to crawl.")

    all_results: Dict[str, Dict[str, Set[Tuple[str, str, str]]]] = {}  # domain -> email -> {(source, address, maps_url)}

    # --- CREA LA SESIÓN AQUÍ ---
    connector = aiohttp.TCPConnector(limit=CONNECT_LIMIT)
    async with aiohttp.ClientSession(connector=connector) as session:
        for start in start_urls:
            domain = extract_domain(start)
            logger.info("Crawling domain: %s", domain)
            try:
                res = await crawl_domain(session, start, args.pages_per_domain)
                for email, src, address, maps_url in res:
                    all_results.setdefault(domain, {}).setdefault(email, set()).add((src, address, maps_url))
            except Exception as e:
                logger.error(f"Error crawling domain {domain}: {e}")
                continue

        # Flatten & save
        rows: List[Tuple[str, str, str]] = []
        try:
            with open(args.jsonl, "w", encoding="utf-8") as jf:
                for domain, emails_map in sorted(all_results.items()):
                    for email, sources in sorted(emails_map.items()):
                        for s, address, maps_url in sources:
                            jf.write(json.dumps({
                                "domain": domain,
                                "email": email,
                                "source": s,
                                "address": address,
                                "google_maps": maps_url
                            }, ensure_ascii=False) + "\n")
                    # Solo URLs fuente:
                    for email, sources in emails_map.items():
                        rows.append((email, domain, ";".join(sorted(s for s, address, maps_url in sources))))

            with open(args.out, "w", encoding="utf-8", newline="") as cf:
                writer = csv.writer(cf)
                writer.writerow(["email", "domain", "sources"])
                writer.writerows(rows)

            logger.info(f"Saved {len(rows)} email-source rows to {args.out} and detailed sources to {args.jsonl}.")
            logger.info(f"Total unique domains with emails: {len(all_results)}")
            logger.info(f"Total unique emails: {len(set(email for domain in all_results for email in all_results[domain]))}")
        except Exception as e:
            logger.error(f"Error saving results: {e}")
            print(f"Error saving results: {e}")


if __name__ == "__main__":
    try:
        # Run test if no arguments provided
        import sys
        if len(sys.argv) == 1:
            test_crawler()
        else:
            asyncio.run(main())
    except KeyboardInterrupt:
        print("\nCrawler interrupted by user.")
    except Exception as e:
        print(f"Unexpected error: {e}")
        logger.error(f"Unexpected error: {e}")


# Bajo tu bloque de imports y funciones...
import asyncio

async def _run_crawler_async(use_cse: bool = True, pages_per_domain: int = DEFAULT_PAGES_PER_DOMAIN, max_depth: int = MAX_DEPTH, custom_queries: List[str] = None):
    """Async function that replicates main() logic but returns results instead of writing files."""
    seeds: Set[str] = set()

    if use_cse:
        # Descubrimiento automático
        default_queries = [
            "protectora animales Cataluña",
            "asociación protectora animales Cataluña",
            "asociación animalista Cataluña",
            "voluntariado protectora animales Cataluña",
            "acogida animales Cataluña",
            "adopción perros protectora Cataluña",
            "adopción gatos protectora Cataluña",
            "refugio animales Cataluña",
            "ONG animales Cataluña",
            "asociación gatos Cataluña",
            "asociación perros Cataluña",
            "voluntariado gatos Cataluña",
            "voluntariado perros Cataluña",
            "acogida perros Cataluña",
            "acogida gatos Cataluña",
        ]
        q = custom_queries or default_queries
        discovered = await discover_with_duckduckgo(q, max_results=30)
        seeds.update(discovered)

        # --- FILTRO DE RELEVANCIA ---
        logger.info("Filtrando seeds por relevancia...")
        filtered_seeds = set()
        connector = aiohttp.TCPConnector(limit=CONNECT_LIMIT)
        async with aiohttp.ClientSession(connector=connector) as session_filter:
            for url in seeds:
                try:
                    status, html, _ = await polite_get(session_filter, url)
                    if status == 200 and is_relevant_domain(url, html):
                        filtered_seeds.add(url)
                except Exception as e:
                    logger.warning(f"Error filtrando {url}: {e}")
        seeds = filtered_seeds
        logger.info(f"Seeds relevantes tras filtrar: {len(seeds)}")

    if not seeds:
        logger.warning("No seeds provided or discovered.")
        return {}

    # Limit one start URL per registered domain
    by_domain: Dict[str, str] = {}
    for u in seeds:
        d = extract_domain(u)
        by_domain.setdefault(d, u)

    start_urls = list(by_domain.values())
    logger.info(f"Discovered {len(start_urls)} unique domains to crawl.")

    all_results: Dict[str, Dict[str, Set[Tuple[str, str, str]]]] = {}  # domain -> email -> {(source, address, maps_url)}

    # --- CREA LA SESIÓN AQUÍ ---
    connector = aiohttp.TCPConnector(limit=CONNECT_LIMIT)
    async with aiohttp.ClientSession(connector=connector) as session:
        for start in start_urls:
            domain = extract_domain(start)
            logger.info("Crawling domain: %s", domain)
            res = await crawl_domain(session, start, pages_per_domain)
            for email, src, address, maps_url in res:
                all_results.setdefault(domain, {}).setdefault(email, set()).add((src, address, maps_url))

    logger.info(f"Total unique domains with emails: {len(all_results)}")
    logger.info(f"Total unique emails: {len(set(email for domain in all_results for email in all_results[domain]))}")
    
    return all_results

def results_to_lambda_response(all_results: Dict[str, Dict[str, Set[Tuple[str, str, str]]]]) -> Dict:
    """Convert crawler results to a format suitable for AWS Lambda response."""
    response = {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": {
            "total_domains": len(all_results),
            "total_emails": len(set(email for domain in all_results for email in all_results[domain])),
            "results": []
        }
    }
    
    for domain, emails_map in all_results.items():
        domain_data = {
            "domain": domain,
            "emails": []
        }
        
        for email, sources in emails_map.items():
            email_data = {
                "email": email,
                "sources": []
            }
            
            for source, address, maps_url in sources:
                email_data["sources"].append({
                    "url": source,
                    "address": address,
                    "google_maps": maps_url
                })
            
            domain_data["emails"].append(email_data)
        
        response["body"]["results"].append(domain_data)
    
    response["body"] = json.dumps(response["body"], ensure_ascii=False)
    return response


def run_scraper(use_cse: bool = True, pages_per_domain: int = DEFAULT_PAGES_PER_DOMAIN, max_depth: int = MAX_DEPTH, custom_queries: List[str] = None):
    """Wrapper síncrono para llamar a la parte async desde Lambda."""
    return asyncio.run(_run_crawler_async(use_cse, pages_per_domain, max_depth, custom_queries))


def test_crawler():
    """Simple test function to verify the crawler works."""
    print("Testing crawler functionality...")
    
    # Test email validation
    test_emails = [
        "test@example.com",
        "info[at]domain.com",
        "contact(at)site.org",
        "invalid-email",
        "user@domain",
        "user@domain.",
        ""
    ]
    
    print("Testing email validation:")
    for email in test_emails:
        normalized = normalize_email(email)
        is_valid = is_valid_email(normalized)
        print(f"  {email} -> {normalized} -> {'✓' if is_valid else '✗'}")
    
    # Test domain extraction
    test_urls = [
        "https://www.example.com/path",
        "http://subdomain.example.org",
        "https://example.co.uk/page",
        "invalid-url"
    ]
    
    print("\nTesting domain extraction:")
    for url in test_urls:
        domain = extract_domain(url)
        print(f"  {url} -> {domain}")
    
    print("\nCrawler test completed!")
