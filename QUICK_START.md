# 🚀 Quick Start Guide - Catalonia Email Crawler

## ⚡ Inicio Rápido (Windows)

### Opción 1: Script Automático
```bash
# Doble clic en start.bat o ejecutar:
start.bat
```

### Opción 2: PowerShell
```powershell
# Ver comandos disponibles
.\run.ps1 help

# Construir y ejecutar tests
.\run.ps1 build
.\run.ps1 test

# Ejecutar crawler
.\run.ps1 crawl
```

## ⚡ Inicio Rápido (Linux/Mac)

```bash
# Ver comandos disponibles
make help

# Construir y ejecutar tests
make build
make test

# Ejecutar crawler
make crawl
```

## 📁 Estructura de Archivos

```
crawler-project/
├── 📄 crawler_emails_cataluna.py  # Script principal (arreglado)
├── 📄 test_crawler.py             # Tests
├── 📄 seeds.txt                   # URLs de ejemplo
├── 📄 Dockerfile                  # Configuración Docker
├── 📄 docker-compose.yml          # Servicios Docker
├── 📄 run.ps1                     # Script Windows
├── 📄 start.bat                   # Inicio rápido Windows
├── 📄 Makefile                    # Script Linux/Mac
├── 📄 requirements.txt            # Dependencias
├── 📁 data/                       # Resultados
└── 📁 logs/                       # Logs
```

## 🎯 Comandos Principales

| Comando | Descripción |
|---------|-------------|
| `test` | Ejecutar tests básicos |
| `crawl` | Crawler principal |
| `custom` | Con queries personalizadas |
| `seed` | Con archivo de seeds |
| `dev` | Shell de desarrollo |
| `build` | Construir imagen Docker |
| `clean` | Limpiar contenedores |

## 📊 Resultados

Los archivos se guardarán en `data/`:
- `emails_cat.csv` - Lista de emails
- `emails_cat.jsonl` - Resultados detallados
- `test_results.json` - Resultados de tests

## 🔧 Configuración

### Modificar queries
Edita `docker-compose.yml` en el servicio `crawler-custom`:
```yaml
command: python crawler_emails_cataluna.py --use-cse --queries "tu query" --pages-per-domain 10
```

### Modificar seeds
Edita `seeds.txt` o crea tu propio archivo y modifica `docker-compose.yml`.

## 🚨 Solución de Problemas

### Error de permisos (Windows)
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Error de Docker
```bash
.\run.ps1 clean
.\run.ps1 build
```

### Error de memoria
Reduce `--pages-per-domain` en el comando.

## 📝 Ejemplo de Uso Completo

```powershell
# 1. Verificar Docker
docker --version

# 2. Construir imagen
.\run.ps1 build

# 3. Ejecutar tests
.\run.ps1 test

# 4. Ejecutar crawler
.\run.ps1 crawl

# 5. Ver resultados
dir data\
```

## 🎉 ¡Listo!

Tu crawler está configurado y listo para usar. Los resultados aparecerán en el directorio `data/`.

---

**Nota**: El crawler respeta robots.txt y implementa rate limiting para un uso responsable.
