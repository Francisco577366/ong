# Instrucciones para usar el Crawler con Docker

## Configuración Inicial

### 1. Verificar que Docker esté instalado
```bash
docker --version
docker-compose --version
```

### 2. Crear directorios necesarios (si no existen)
```bash
# En Windows PowerShell
.\run.ps1 setup

# O manualmente
mkdir data
mkdir logs
```

## Uso del Crawler

### Comandos Básicos (Windows PowerShell)

```powershell
# Ver ayuda
.\run.ps1 help

# Construir la imagen Docker
.\run.ps1 build

# Ejecutar tests básicos
.\run.ps1 test

# Ejecutar crawler principal
.\run.ps1 crawl

# Ejecutar con queries personalizadas
.\run.ps1 custom

# Ejecutar con archivo de seeds
.\run.ps1 seed

# Iniciar shell de desarrollo
.\run.ps1 dev
```

### Comandos Básicos (Linux/Mac)

```bash
# Ver ayuda
make help

# Construir la imagen Docker
make build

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

## Docker Compose Directo

Si prefieres usar docker-compose directamente:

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

## Configuración Personalizada

### Modificar queries personalizadas

Edita el archivo `docker-compose.yml` y modifica la línea del servicio `crawler-custom`:

```yaml
command: python crawler_emails_cataluna.py --use-cse --queries "tu query aquí" "otra query" --pages-per-domain 10
```

### Usar archivo de seeds personalizado

1. Crea tu archivo de seeds (ej: `mis_seeds.txt`)
2. Modifica el archivo `docker-compose.yml`:

```yaml
volumes:
  - ./data:/app/data
  - ./logs:/app/logs
  - ./mis_seeds.txt:/app/seeds.txt  # Cambia el nombre del archivo
```

### Modificar parámetros del crawler

Edita el archivo `docker-compose.yml` y modifica los parámetros en el comando:

```yaml
command: python crawler_emails_cataluna.py --use-cse --pages-per-domain 50 --out mis_resultados.csv
```

## Archivos de Salida

Los resultados se guardarán en el directorio `data/`:

- `emails_cat.csv` - Lista de emails en formato CSV
- `emails_cat.jsonl` - Resultados detallados en formato JSONL
- `test_results.json` - Resultados de tests

## Logs

Los logs se guardarán en el directorio `logs/` y también se pueden ver con:

```bash
# Ver logs en tiempo real
.\run.ps1 logs

# Ver estado de contenedores
.\run.ps1 status
```

## Solución de Problemas

### Error de permisos en Windows
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Error de Docker
```bash
# Limpiar contenedores e imágenes
.\run.ps1 clean

# Reconstruir imagen
.\run.ps1 build
```

### Error de memoria
Si el crawler consume mucha memoria, reduce el número de páginas por dominio:

```yaml
command: python crawler_emails_cataluna.py --use-cse --pages-per-domain 10
```

### Error de red
Si hay problemas de conectividad, aumenta los timeouts en el código o verifica tu conexión a internet.

## Comandos Útiles

```bash
# Ver ayuda
.\run.ps1 help

# Limpiar todo
.\run.ps1 clean

# Ver logs
.\run.ps1 logs

# Ver estado
.\run.ps1 status

# Reconstruir imagen
.\run.ps1 build
```

## Ejemplos de Uso

### Ejemplo 1: Crawling básico
```bash
.\run.ps1 crawl
```

### Ejemplo 2: Crawling con queries específicas
```bash
# Modifica docker-compose.yml para cambiar las queries
.\run.ps1 custom
```

### Ejemplo 3: Crawling con archivo de seeds
```bash
# Asegúrate de que seeds.txt existe
.\run.ps1 seed
```

### Ejemplo 4: Desarrollo y debugging
```bash
.\run.ps1 dev
# Dentro del contenedor:
python test_crawler.py
```

## Notas Importantes

1. **Respeto por robots.txt**: El crawler respeta las reglas de robots.txt
2. **Rate limiting**: Implementa delays entre requests para no sobrecargar servidores
3. **Uso responsable**: Diseñado para recopilar emails públicos para contacto relacionado con adopción
4. **Evitar spam**: No usar para envío masivo de emails no solicitados

## Estructura de Archivos

```
crawler-project/
├── data/                    # Archivos de salida
├── logs/                    # Logs del sistema
├── crawler_emails_cataluna.py  # Script principal
├── test_crawler.py          # Script de tests
├── seeds.txt               # Archivo de seeds de ejemplo
├── Dockerfile              # Configuración de Docker
├── docker-compose.yml      # Configuración de servicios
├── docker-entrypoint.sh    # Script de entrada
├── run.ps1                 # Script para Windows
├── Makefile                # Script para Linux/Mac
├── requirements.txt        # Dependencias Python
└── README.md              # Documentación completa
```
