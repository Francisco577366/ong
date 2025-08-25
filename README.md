# Catalonia Email Crawler

Un crawler web especializado para encontrar emails de organizaciones de adopción de animales en Cataluña, España.

## Características

- **Descubrimiento automático**: Usa DuckDuckGo para encontrar sitios web relevantes
- **Crawling respetuoso**: Respeta robots.txt y implementa rate limiting
- **Extracción robusta**: Detecta emails con obfuscación común (`[at]`, `(at)`, `arroba`, etc.)
- **Información adicional**: Extrae direcciones físicas y genera enlaces a Google Maps
- **Múltiples formatos de salida**: CSV y JSONL con fuentes detalladas
- **Integración AWS Lambda**: Funciones preparadas para despliegue en Lambda
- **Docker support**: Contenedores Docker listos para usar

## Instalación

### Opción 1: Instalación Local

```bash
pip install -r requirements.txt
```

### Opción 2: Docker (Recomendado)

```bash
# Clonar el repositorio
git clone <repository-url>
cd crawler-project

# Crear directorios necesarios
make setup

# Construir la imagen Docker
make build
```

## Uso

### Uso con Docker (Recomendado)

#### Comandos Básicos

```bash
# Ejecutar tests básicos
make test

# Ejecutar crawler principal
make crawl

# Ejecutar con queries personalizadas
make custom

# Ejecutar con archivo de seeds
make seed

# Iniciar shell de desarrollo
make dev
```

#### Comandos Avanzados

```bash
# Ejecutar crawler con parámetros personalizados
make run-crawl PAGES=15

# Ejecutar con queries específicas
make run-custom QUERIES="protectora animales Barcelona"

# Ejecutar con archivo de seeds personalizado
make run-seed SEEDFILE=myseeds.txt
```

#### Docker Compose Directo

```bash
# Ejecutar tests
docker-compose --profile test up crawler-test

# Ejecutar crawler principal
docker-compose --profile production up crawler

# Ejecutar con queries personalizadas
docker-compose --profile custom up crawler-custom

# Ejecutar con archivo de seeds
docker-compose --profile seed up crawler-seed

# Desarrollo interactivo
docker-compose --profile development up crawler-dev
```

### Uso Local

#### Uso Básico

```bash
# Descubrimiento automático con DuckDuckGo
python crawler_emails_cataluna.py --use-cse --pages-per-domain 20

# Con queries personalizadas
python crawler_emails_cataluna.py --use-cse --queries "protectora animales Barcelona" "asociación gatos Cataluña"

# Con archivo de seeds
python crawler_emails_cataluna.py --seed-file seeds.txt --pages-per-domain 30
```

#### Parámetros Disponibles

- `--use-cse`: Activar descubrimiento automático con DuckDuckGo
- `--queries`: Lista de queries personalizadas para DuckDuckGo
- `--cse-pages`: Número de páginas por query (x10 resultados)
- `--seed-file`: Archivo con URLs/dominios iniciales (uno por línea)
- `--pages-per-domain`: Máximo páginas a crawlear por dominio (default: 40)
- `--out`: Archivo de salida CSV (default: emails_cat.csv)
- `--jsonl`: Archivo de salida JSONL con fuentes detalladas (default: emails_cat.jsonl)
- `--user-agent`: User-Agent personalizado

#### Ejemplos de Uso

```bash
# Crawling básico con 10 páginas por dominio
python crawler_emails_cataluna.py --use-cse --pages-per-domain 10

# Crawling intensivo con queries específicas
python crawler_emails_cataluna.py --use-cse \
  --queries "protectora animales Cataluña" \
           "adopción perros Barcelona" \
           "adopcio gats Catalunya" \
  --pages-per-domain 50 \
  --out resultados_intensivos.csv

# Usar archivo de seeds existente
python crawler_emails_cataluna.py --seed-file mis_sitios.txt --pages-per-domain 25
```

## Uso Programático

### Uso Básico en Python

```python
from crawler_emails_cataluna import run_scraper

# Ejecutar crawler
results = run_scraper(
    use_cse=True,
    pages_per_domain=20,
    custom_queries=["protectora animales Barcelona"]
)

print(f"Encontrados {len(results)} dominios con emails")
```

### Integración con AWS Lambda

```python
from crawler_emails_cataluna import run_scraper, results_to_lambda_response

def lambda_handler(event, context):
    # Extraer parámetros del evento
    use_cse = event.get("use_cse", True)
    pages_per_domain = event.get("pages_per_domain", 10)
    custom_queries = event.get("custom_queries", None)
    
    # Ejecutar crawler
    results = run_scraper(
        use_cse=use_cse,
        pages_per_domain=pages_per_domain,
        custom_queries=custom_queries
    )
    
    # Convertir a formato de respuesta Lambda
    return results_to_lambda_response(results)
```

## Estructura de Datos

### Resultados del Crawler

```python
{
    "domain.com": {
        "email@domain.com": {
            ("https://domain.com/contact", "Calle Example 123", "https://maps.google.com/..."),
            ("https://domain.com/about", "Calle Example 123", "https://maps.google.com/...")
        }
    }
}
```

### Formato CSV

```csv
email,domain,sources
info@protectora.com,protectora.com,https://protectora.com/contact;https://protectora.com/about
```

### Formato JSONL

```json
{"domain": "protectora.com", "email": "info@protectora.com", "source": "https://protectora.com/contact", "address": "Calle Example 123", "google_maps": "https://maps.google.com/..."}
```

## Testing

### Test Básico

```bash
# Con Docker
make test

# Local
python test_crawler.py

# Solo validación de emails
python crawler_emails_cataluna.py
```

### Test Completo

```bash
# Descomentar las líneas de test en test_crawler.py y ejecutar
python test_crawler.py
```

## Configuración

### Límites y Timeouts

```python
REQUEST_DELAY = 0.8        # segundos entre requests al mismo host
MAX_DEPTH = 2              # profundidad máxima de crawling
DEFAULT_PAGES_PER_DOMAIN = 40  # páginas por dominio por defecto
CONNECT_LIMIT = 8          # conexiones concurrentes globales
```

### Palabras Clave Relevantes

El crawler busca sitios que contengan estas palabras clave:

**Español**: adopcion, adopción, adoptar, protectora, asociacion, asociación, refugio, perro, perros, gato, gatos, voluntariado, acogida

**Catalán**: adopcio, adopció, refugi, associacio, associació, gos, gossos, gat, gats

**Geografía**: cataluna, cataluña, catalunya, barcelona, girona, tarragona, lleida

## Gestión de Docker

### Comandos Útiles

```bash
# Ver ayuda
make help

# Construir imagen
make build

# Limpiar contenedores e imágenes
make clean

# Ver logs
make logs

# Ver estado de contenedores
make status

# Reiniciar servicios
make restart
```

### Estructura de Directorios

```
crawler-project/
├── data/           # Directorio para archivos de salida
├── logs/           # Directorio para logs
├── crawler_emails_cataluna.py
├── test_crawler.py
├── seeds.txt
├── Dockerfile
├── docker-compose.yml
├── docker-entrypoint.sh
├── Makefile
└── requirements.txt
```

## Consideraciones Éticas y Legales

- **Respeto por robots.txt**: El crawler respeta las reglas de robots.txt
- **Rate limiting**: Implementa delays entre requests para no sobrecargar servidores
- **Uso responsable**: Diseñado para recopilar emails públicos para contacto relacionado con adopción
- **Evitar spam**: No usar para envío masivo de emails no solicitados

## Solución de Problemas

### Errores Comunes

1. **Error de conexión**: Verificar conexión a internet
2. **Rate limiting**: Aumentar `REQUEST_DELAY` si se reciben muchos errores 429
3. **Timeout**: Aumentar `DEFAULT_TIMEOUT` si hay problemas de conectividad
4. **Docker build error**: Verificar que Docker esté instalado y funcionando

### Logs

El crawler usa logging detallado. Para ver más información:

```bash
# Con Docker
make logs

# Local
import logging
logging.getLogger("crawler").setLevel(logging.DEBUG)
```

### Debugging

```bash
# Entrar al contenedor para debugging
make dev

# Dentro del contenedor
python -c "from crawler_emails_cataluna import test_crawler; test_crawler()"
```

## Contribuir

1. Fork el repositorio
2. Crear una rama para tu feature
3. Commit tus cambios
4. Push a la rama
5. Crear un Pull Request

## Licencia

Este proyecto está bajo la licencia MIT. Ver el archivo LICENSE para más detalles.
#   o n g  
 