#!/usr/bin/env python3
"""
Crawler rápido y específico para protectoras de Cataluña.
Se detiene cuando encuentra suficientes resultados de Cataluña.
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

# Configuración específica para Cataluña
DEFAULT_UA = "Mozilla/5.0 (compatible; Catalonia-Protectora-Crawler/1.0; +https://example.org/contact)"
DEFAULT_TIMEOUT = ClientTimeout(total=15)
CONNECT_LIMIT = 6
PER_HOST_LIMIT = 3
REQUEST_DELAY = 1.0
MAX_DEPTH = 2
DEFAULT_PAGES_PER_DOMAIN = 50
READ_SIZE_LIMIT = 1_500_000

# Queries específicas para Cataluña
CATALONIA_QUERIES = [
    "protectora animales Barcelona adopción",
    "protectora animales Girona adopción",
    "protectora animales Tarragona adopción", 
    "protectora animales Lleida adopción",
    "asociación protectora animales Barcelona",
    "asociación protectora animales Girona",
    "asociación protectora animales Tarragona",
    "asociación protectora animales Lleida",
    "refugio animales Barcelona adopción",
    "refugio animales Girona adopción",
    "refugio animales Tarragona adopción",
    "refugio animales Lleida adopción",
    "protectora perros Barcelona Cataluña",
    "protectora gatos Barcelona Cataluña",
    "protectora perros Girona Cataluña",
    "protectora gatos Girona Cataluña",
    "protectora perros Tarragona Cataluña",
    "protectora gatos Tarragona Cataluña",
    "protectora perros Lleida Cataluña",
    "protectora gatos Lleida Cataluña",
    "ONG protectora animales Barcelona",
    "ONG protectora animales Girona",
    "ONG protectora animales Tarragona",
    "ONG protectora animales Lleida"
]

# Ubicaciones específicas de Cataluña
CATALONIA_LOCATIONS = [
    "barcelona", "girona", "tarragona", "lleida", "catalunya", "cataluña", "cataluna",
    "barcelonès", "barcelones", "maresme", "vallès", "valles", "baix llobregat",
    "garraf", "alt penedès", "alt penedes", "baix penedès", "baix penedes",
    "alt camp", "baix camp", "conca de barberà", "conca de barbera", "priorat",
    "riu d'ebre", "terra alta", "segrià", "segria", "urgell", "plana d'urgell",
    "noguera", "pallars jussà", "pallars jussa", "pallars sobirà", "pallars sobira",
    "alt urgell", "cerdanya", "berguedà", "bergueda", "solsonès", "solsones",
    "bages", "moianès", "moianes", "osona", "ripollès", "ripolles", "garrotxa",
    "alt empordà", "alt emporda", "baix empordà", "baix emporda", "selva", "gironès", "girones"
]

# Palabras clave relevantes
RELEVANT_KEYWORDS = [
    "protectora", "asociacion", "asociación", "animalista", "refugio",
    "voluntariado", "acogida", "ong", "adopcion", "adopción", "gatos", "perros", "animales"
]

EMAIL_REGEX = re.compile(r"[A-Z0-9._%+-]+\s*(?:\[?\s*(?:@|\(at\)|\[at\]|\{at\}|arroba|at)\s*\]?|\sat\s|\(at\)|@)\s*[A-Z0-9.-]+\s*(?:\.|\[dot\]|\(dot\)|\sdot\s|\.)\s*[A-Z]{2,}",
                         re.IGNORECASE)

OBFUSCATIONS = [
    (re.compile(r"\s*\[?\s*(?:\(at\)|\[at\]|\{at\}|arroba|\sat\s)\s*\]?\s*", re.IGNORECASE), "@"),
    (re.compile(r"\s*(?:\[dot\]|\(dot\)|\sdot\s)\s*", re.IGNORECASE), "."),
    (re.compile(r"\s+\(at\)\s+", re.IGNORECASE), "@"),
]

ROBOTS_CACHE: Dict[str, robotparser.RobotFileParser] = {}
LAST_REQUEST_TIME: Dict[str, float] = {}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("crawler_cataluna")

def is_valid_email(email: str) -> bool:
    """Validate email format and exclude fake/bad emails."""
    if not email or '@' not in email:
        return False
    
    # Excluir emails obviamente falsos
    fake_patterns = [
        'john@doe.com',
        'example.com',
        'test.com',
        'sample.com',
        'demo.com',
        '.jpg',
        '.png',
        '.gif',
        '.pdf',
        '.doc',
        'null',
        'undefined',
        'void',
        'none',
        'n/a'
    ]
    
    email_lower = email.lower()
    if any(pattern in email_lower for pattern in fake_patterns):
        return False
    
    parts = email.split('@')
    if len(parts) != 2:
        return False
    
    local, domain = parts
    if not local or not domain or '.' not in domain:
        return False
    
    # Verificar que el dominio no sea sospechoso (solo los más obvios)
    suspicious_domains = [
        'cancilleria.gov.co',  # Colombia
        'minjusticia.gov.co',  # Colombia
        'vanguardia.com.co',   # Colombia
        'example.com',
        'test.com'
    ]
    
    if any(suspicious in domain.lower() for suspicious in suspicious_domains):
        return False
    
    # RELAJADO: Permitir dominios más largos
    if len(local) > 64 or len(domain) > 253:
        return False
    
    # RELAJADO: Permitir emails con caracteres especiales comunes
    if len(local) < 1 or len(domain) < 3:
        return False
    
    return True

def clean_text(text: str) -> str:
    """Limpiar texto de HTML, CSS y datos corruptos."""
    if not text:
        return ""
    
    # Remover HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    
    # Remover CSS
    text = re.sub(r'\{[^}]*\}', '', text)
    text = re.sub(r'\.\w+\s*\{[^}]*\}', '', text)
    
    # Remover JavaScript
    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.DOTALL)
    
    # Remover datos corruptos comunes
    corrupt_patterns = [
        r'undefined',
        r'null',
        r'void\s*0',
        r'typeof\s+\w+',
        r'function\s*\([^)]*\)',
        r'var\s+\w+',
        r'let\s+\w+',
        r'const\s+\w+',
        r'console\.log',
        r'window\.',
        r'document\.',
        r'jQuery',
        r'\$\([^)]*\)',
        r'\.css\([^)]*\)',
        r'\.html\([^)]*\)',
        r'\.text\([^)]*\)',
        r'data-ad-',
        r'ca-pub-',
        r'google_ad',
        r'adsbygoogle',
        r'analytics',
        r'tracking',
        r'pixel',
        r'beacon'
    ]
    
    for pattern in corrupt_patterns:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    # Limpiar espacios extra
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    
    return text

def is_relevant_protectora(text: str, url: str) -> bool:
    """Verificar si el contenido es de una protectora real de Cataluña."""
    text_lower = text.lower()
    url_lower = url.lower()
    
    # Excluir sitios claramente no relevantes
    exclude_patterns = [
        'colombia',
        'cancilleria.gov.co',
        'minjusticia.gov.co',
        'vanguardia.com.co',
        'example.com',
        'test.com',
        'demo.com',
        'sample.com',
        'john@doe.com',
        'undefined',
        'null',
        'void',
        'css',
        'javascript',
        'jquery',
        'bootstrap',
        'wordpress',
        'wp-',
        'theme-',
        'plugin',
        'widget',
        'shortcode',
        'adsbygoogle',
        'analytics',
        'tracking'
    ]
    
    if any(pattern in text_lower or pattern in url_lower for pattern in exclude_patterns):
        return False
    
    # Verificar que contenga palabras relevantes de protectoras
    relevant_words = [
        'protectora', 'protectoras', 'refugio', 'refugios',
        'adopción', 'adopcion', 'animales', 'mascotas',
        'perros', 'gatos', 'voluntariado', 'acogida',
        'asociación', 'asociacion', 'ong', 'fundación'
    ]
    
    has_relevant_words = any(word in text_lower for word in relevant_words)
    
    # Verificar ubicación de Cataluña
    catalonia_words = [
        'cataluña', 'catalunya', 'cataluna',
        'barcelona', 'girona', 'tarragona', 'lleida',
        'barcelonès', 'barcelones', 'maresme', 'vallès'
    ]
    
    has_catalonia_location = any(word in text_lower for word in catalonia_words)
    
    # ESTRICTO: Debe tener AMBAS condiciones para ser una protectora de Cataluña
    return has_relevant_words and has_catalonia_location

def normalize_email(raw: str) -> str:
    s = raw.strip()
    for pat, rep in OBFUSCATIONS:
        s = pat.sub(rep, s)
    s = re.sub(r"^mailto:", "", s, flags=re.IGNORECASE)
    s = re.sub(r"[<>(),;\s]+$", "", s)
    s = re.sub(r"\s+", "", s)
    s = s.replace(" dot ", ".")
    return s.lower()

def extract_domain(url: str) -> str:
    ext = tldextract.extract(url)
    if not ext.top_domain_under_public_suffix:
        return urlparse(url).netloc
    return ext.top_domain_under_public_suffix

def is_catalonia_site(url: str, html: str = "") -> bool:
    """Verificar si el sitio es específicamente una protectora de animales en Cataluña."""
    url_l = url.lower()
    
    # Excluir sitios que claramente NO son protectoras
    exclude_patterns = [
        "fox.com", "fox7austin.com", "pbs.org", "news", "politics", 
        "ayuntamiento", "gobierno", "cancilleria", "dle.rae.es",
        "thefreedictionary", "significadosweb", "eacnur.org",
        "vanguardia.com", "colombia", "madrid", "valencia", "sevilla",
        "bilbao", "zaragoza", "malaga", "murcia", "alicante", "cordoba"
    ]
    
    if any(pattern in url_l for pattern in exclude_patterns):
        return False
    
    # Verificar si tiene ubicación de Cataluña
    has_catalonia_location = any(loc in url_l for loc in CATALONIA_LOCATIONS)
    
    # Verificar si tiene palabras clave específicas de protectoras
    protectora_keywords = [
        "protectora", "protectoras", "refugio", "refugios", 
        "adopcion", "adopción", "animales", "mascotas",
        "faada", "sircan", "proanimales", "protectorabcn"
    ]
    
    has_protectora_keywords = any(k in url_l for k in protectora_keywords)
    
    # ESTRICTO: Debe tener ubicación de Cataluña Y palabras clave de protectoras
    if has_catalonia_location and has_protectora_keywords:
        return True
    
    # Verificar contenido HTML si es necesario
    if html:
        soup = BeautifulSoup(html, "html.parser")
        title = soup.title.string.lower() if soup.title and soup.title.string else ""
        text_content = soup.get_text().lower()
        
        # ESTRICTO: Debe mencionar AMBAS cosas en el contenido
        has_catalonia_in_content = any(loc in title or loc in text_content for loc in CATALONIA_LOCATIONS)
        has_protectora_in_content = any(k in title or k in text_content for k in protectora_keywords)
        
        if has_catalonia_in_content and has_protectora_in_content:
            return True
    
    return False

async def discover_catalonia_sites(max_results: int = 50) -> Set[str]:
    """Descubrir sitios específicos de Cataluña."""
    seeds: Set[str] = set()
    
    try:
        with DDGS() as ddgs:
            for query in CATALONIA_QUERIES:
                if len(seeds) >= max_results:
                    break
                    
                try:
                    for r in ddgs.text(query, max_results=10):
                        url = r.get("href") or r.get("url")
                        if url and is_catalonia_site(url):
                            seeds.add(url)
                            logger.info(f"Found Catalonia site: {url}")
                except Exception as e:
                    logger.warning(f"Search failed for '{query}': {e}")
    except Exception as e:
        logger.error(f"DDG discovery failed: {e}")
    
    logger.info(f"Found {len(seeds)} Catalonia-specific sites")
    return seeds

async def polite_get(session: aiohttp.ClientSession, url: str) -> Tuple[int, str, str]:
    """Get URL with polite delays."""
    host = urlparse(url).netloc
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

def extract_emails_from_text(text: str) -> Set[str]:
    """Extraer emails del texto."""
    found = set()
    for match in EMAIL_REGEX.findall(text):
        normalized = normalize_email(match)
        if is_valid_email(normalized):
            found.add(normalized)
    
    # También buscar en mailto links
    mailto_pattern = re.compile(r'mailto:([^\s"\'<>]+)', re.IGNORECASE)
    for match in mailto_pattern.findall(text):
        email = match.split('?')[0]
        normalized = normalize_email(email)
        if is_valid_email(normalized):
            found.add(normalized)
    
    return found

def extract_contact_info_from_text(text: str, url: str) -> Dict[str, str]:
    """Extraer información de contacto del texto."""
    info = {
        "email": "",
        "phone": "",
        "address": "",
        "protectora_name": "",
        "description": ""
    }
    
    # Limpiar el texto de HTML, CSS y datos corruptos
    clean_content = clean_text(text)
    
    # NO verificar si es relevante - capturar TODO
    # if not is_relevant_protectora(clean_content, url):
    #     return info
    
    # Extraer emails
    emails = extract_emails_from_text(clean_content)
    if emails:
        valid_emails = [email for email in emails if is_valid_email(email)]
        if valid_emails:
            info["email"] = valid_emails[0]  # Primer email válido encontrado
    
    # Extraer teléfonos (patrones españoles)
    phone_patterns = [
        r'\+34\s*\d{9}',  # +34 123456789
        r'\+34\s*\d{3}\s*\d{3}\s*\d{3}',  # +34 123 456 789
        r'\d{9}',  # 123456789
        r'\d{3}\s*\d{3}\s*\d{3}',  # 123 456 789
        r'\(\d{3}\)\s*\d{3}\s*\d{3}',  # (123) 456 789
        r'Tel[éf]fono[:\s]*([+\d\s\(\)\-]+)',
        r'Tel[:\s]*([+\d\s\(\)\-]+)',
        r'Phone[:\s]*([+\d\s\(\)\-]+)',
        r'Contacto[:\s]*([+\d\s\(\)\-]+)'
    ]
    
    for pattern in phone_patterns:
        matches = re.findall(pattern, clean_content, re.IGNORECASE)
        if matches:
            phone = matches[0].strip()
            # Limpiar el teléfono
            phone = re.sub(r'[^\d\+\(\)\s\-]', '', phone)
            if len(phone) >= 9 and len(phone) <= 15:  # Teléfono válido
                info["phone"] = phone
                break
    
    # Extraer direcciones (patrones básicos)
    address_patterns = [
        r'Dirección[:\s]*([^.\n]+)',
        r'Address[:\s]*([^.\n]+)',
        r'Ubicación[:\s]*([^.\n]+)',
        r'Calle[:\s]*([^.\n]+)',
        r'Carrer[:\s]*([^.\n]+)',
        r'Av[enida]*[:\s]*([^.\n]+)',
        r'Plaça[:\s]*([^.\n]+)',
        r'Paseo[:\s]*([^.\n]+)'
    ]
    
    for pattern in address_patterns:
        matches = re.findall(pattern, clean_content, re.IGNORECASE)
        if matches:
            address = matches[0].strip()
            # Limpiar la dirección
            address = re.sub(r'[^\w\s,\.\-\(\)]', '', address)
            if len(address) > 10 and len(address) < 200:  # Dirección válida
                info["address"] = address
                break
    
    # Extraer nombre de la protectora
    name_patterns = [
        r'Protectora[:\s]*([^.\n]+)',
        r'Asociación[:\s]*([^.\n]+)',
        r'Refugio[:\s]*([^.\n]+)',
        r'ONG[:\s]*([^.\n]+)',
        r'<title>([^<]+)</title>',
        r'<h1[^>]*>([^<]+)</h1>',
        r'<h2[^>]*>([^<]+)</h2>'
    ]
    
    for pattern in name_patterns:
        matches = re.findall(pattern, clean_content, re.IGNORECASE)
        if matches:
            name = matches[0].strip()
            # Limpiar el nombre
            name = re.sub(r'[^\w\s\-]', '', name)
            if len(name) > 3 and len(name) < 100:  # Nombre válido
                info["protectora_name"] = name
                break
    
    # Extraer descripción (primer párrafo relevante)
    paragraphs = re.split(r'\n\s*\n', clean_content)
    for p in paragraphs:
        p = p.strip()
        if len(p) > 50 and len(p) < 500:  # Párrafo de longitud razonable
            # Verificar que contiene palabras relevantes
            relevant_words = ['protectora', 'animales', 'adopción', 'refugio', 'asociación', 'voluntariado']
            if any(word in p.lower() for word in relevant_words):
                info["description"] = p[:200] + "..." if len(p) > 200 else p
                break
    
    return info

async def crawl_catalonia_site(session: aiohttp.ClientSession, url: str) -> List[Dict[str, str]]:
    """Crawlear un sitio específico de Cataluña y extraer información completa."""
    results = []
    
    try:
        status, content, final_url = await polite_get(session, url)
        if status != 200:
            return results
        
        # NO verificar si es sitio de Cataluña - procesar TODO
        # if not is_catalonia_site(url, content):
        #     logger.info(f"Skipping non-Catalonia site: {url}")
        #     return results
        
        # Extraer información de contacto
        contact_info = extract_contact_info_from_text(content, url)
        contact_info["source"] = url
        
        # Agregar SIEMPRE, sin importar qué datos tenga
        results.append(contact_info)
        if contact_info["email"]:
            logger.info(f"Found contact info at {url}: {contact_info['email']}")
        else:
            logger.info(f"Found data at {url}: {contact_info['protectora_name'] or 'No name'}")
        
        # Buscar más páginas en el mismo dominio (limitado)
        soup = BeautifulSoup(content, "html.parser")
        domain = extract_domain(url)
        
        for a in soup.find_all('a', href=True):
            if len(results) >= 50:  # Límite muy alto de resultados por sitio
                break
                
            href = a["href"]
            abs_url = urljoin(url, href)
            
            if extract_domain(abs_url) == domain:  # Procesar TODAS las páginas del dominio
                try:
                    status, sub_content, _ = await polite_get(session, abs_url)
                    if status == 200:
                        sub_contact_info = extract_contact_info_from_text(sub_content, abs_url)
                        sub_contact_info["source"] = abs_url
                        
                        # Agregar SIEMPRE, sin verificar duplicados
                        results.append(sub_contact_info)
                        if sub_contact_info["email"]:
                            logger.info(f"Found additional contact info at {abs_url}: {sub_contact_info['email']}")
                        else:
                            logger.info(f"Found additional data at {abs_url}: {sub_contact_info['protectora_name'] or 'No name'}")
                except:
                    continue
    
    except Exception as e:
        logger.warning(f"Error crawling {url}: {e}")
    
    return results

async def main():
    """Función principal del crawler rápido de Cataluña."""
    print("🚀 Iniciando Crawler Rápido de Protectoras de Cataluña")
    print("=" * 60)
    
    # Descubrir sitios de Cataluña - intentar múltiples veces
    print("🔍 Buscando sitios específicos de Cataluña...")
    catalonia_sites = set()
    max_attempts = 3
    
    for attempt in range(max_attempts):
        print(f"   Intento {attempt + 1}/{max_attempts}...")
        sites = await discover_catalonia_sites(max_results=100)
        catalonia_sites.update(sites)
        
        if len(catalonia_sites) >= 20:  # Si encontramos suficientes sitios, continuar
            break
        elif attempt < max_attempts - 1:  # Si no es el último intento, esperar y continuar
            print(f"   Encontrados {len(catalonia_sites)} sitios, continuando búsqueda...")
            await asyncio.sleep(2)
    
    if not catalonia_sites:
        print("⚠️ No se encontraron sitios específicos de Cataluña, pero continuaremos...")
        # Crear archivos vacíos para que el usuario sepa que el crawler funcionó
        with open("emails_cat.csv", "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["email", "phone", "address", "protectora_name", "description", "source"])
        
        with open("emails_cat.jsonl", "w", encoding="utf-8") as f:
            pass  # Archivo vacío
        
        print("✅ Archivos creados (vacíos)")
        print("   📄 emails_cat.csv")
        print("   📄 emails_cat.jsonl")
        print("💡 Sugerencia: Intenta ejecutar el crawler principal con 'crawl' en lugar de 'rapido'")
        return
    
    print(f"✅ Encontrados {len(catalonia_sites)} sitios de Cataluña")
    
    # Crawlear sitios encontrados
    print("🕷️ Crawleando sitios de Cataluña...")
    all_results = []
    
    connector = aiohttp.TCPConnector(limit=CONNECT_LIMIT)
    async with aiohttp.ClientSession(connector=connector) as session:
        for i, site in enumerate(catalonia_sites, 1):
            print(f"📄 Procesando {i}/{len(catalonia_sites)}: {site}")
            results = await crawl_catalonia_site(session, site)
            all_results.extend(results)
            
            # Detener si tenemos suficientes resultados
            if len(all_results) >= 200:
                print(f"🎯 Objetivo alcanzado: {len(all_results)} contactos encontrados")
                break
    
    # Guardar resultados - SIEMPRE crear archivos
    print(f"💾 Guardando resultados...")
    
    # Eliminar duplicados basados en email
    unique_results = []
    seen_emails = set()
    for result in all_results:
        if result["email"] and result["email"] not in seen_emails:
            unique_results.append(result)
            seen_emails.add(result["email"])
    
    # Guardar CSV
    with open("emails_cat.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["email", "phone", "address", "protectora_name", "description", "source"])
        if unique_results:
            for result in unique_results:
                writer.writerow([
                    result.get("email", ""),
                    result.get("phone", ""),
                    result.get("address", ""),
                    result.get("protectora_name", ""),
                    result.get("description", ""),
                    result.get("source", "")
                ])
    
    # Guardar JSONL
    with open("emails_cat.jsonl", "w", encoding="utf-8") as f:
        if unique_results:
            for result in unique_results:
                json.dump(result, f, ensure_ascii=False)
                f.write("\n")
    
    print(f"✅ Resultados guardados:")
    print(f"   📄 emails_cat.csv")
    print(f"   📄 emails_cat.jsonl")
    print(f"   📊 {len(unique_results)} contactos únicos de {len(catalonia_sites)} sitios")
    
    if unique_results:
        # Mostrar algunos ejemplos
        print("\n📋 Ejemplos de contactos encontrados:")
        for result in unique_results[:5]:
            print(f"   📧 {result.get('email', 'N/A')}")
            print(f"      📞 {result.get('phone', 'N/A')}")
            print(f"      📍 {result.get('address', 'N/A')}")
            print(f"      🏢 {result.get('protectora_name', 'N/A')}")
            print(f"      🌐 {result.get('source', 'N/A')}")
            print()
    else:
        print("⚠️ No se encontraron contactos, pero los archivos fueron creados")
        print("💡 Sugerencia: Intenta ejecutar el crawler principal con 'crawl' en lugar de 'rapido'")

if __name__ == "__main__":
    asyncio.run(main())
