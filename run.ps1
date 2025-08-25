# PowerShell script for Catalonia Email Crawler
# Usage: .\run.ps1 [COMMAND] [OPTIONS]

param(
    [Parameter(Position=0)]
    [string]$Command = "help",
    
    [Parameter(Position=1)]
    [string]$Options = ""
)

function Show-Help {
    Write-Host "Catalonia Email Crawler - Available commands:" -ForegroundColor Green
    Write-Host ""
    Write-Host "  test     - Run basic functionality tests"
    Write-Host "  crawl    - Run the main crawler"
    Write-Host "  rapido   - Run fast Catalonia-specific crawler (RECOMMENDED)"
    Write-Host "  custom   - Run crawler with custom queries"
    Write-Host "  seed     - Run crawler with seed file"
    Write-Host "  dev      - Start development shell"
    Write-Host "  build    - Build the Docker image"
    Write-Host "  clean    - Clean up containers and images"
    Write-Host "  logs     - Show logs from running containers"
    Write-Host "  status   - Show container status"
    Write-Host ""
    Write-Host "Examples:" -ForegroundColor Yellow
    Write-Host "  .\run.ps1 test"
    Write-Host "  .\run.ps1 rapido    # RECOMMENDED - Fast and Catalonia-specific"
    Write-Host "  .\run.ps1 crawl"
    Write-Host "  .\run.ps1 custom"
    Write-Host "  .\run.ps1 seed"
    Write-Host "  .\run.ps1 dev"
    Write-Host ""
}

function Invoke-Test {
    Write-Host "Running crawler tests..." -ForegroundColor Green
    docker-compose --profile test up --build crawler-test
}

function Invoke-Crawl {
    Write-Host "Running main crawler..." -ForegroundColor Green
    docker-compose --profile production up --build crawler
}

function Invoke-Rapido {
    Write-Host "Running fast Catalonia-specific crawler..." -ForegroundColor Green
    Write-Host "This crawler is optimized for Catalonia and stops when it finds enough results." -ForegroundColor Yellow
    docker-compose --profile rapido up --build crawler-rapido
}

function Invoke-Custom {
    Write-Host "Running custom crawler..." -ForegroundColor Green
    docker-compose --profile custom up --build crawler-custom
}

function Invoke-Seed {
    Write-Host "Running seed crawler..." -ForegroundColor Green
    docker-compose --profile seed up --build crawler-seed
}

function Invoke-Dev {
    Write-Host "Starting development shell..." -ForegroundColor Green
    docker-compose --profile development up --build crawler-dev
}

function Invoke-Build {
    Write-Host "Building Docker image..." -ForegroundColor Green
    docker-compose build
}

function Invoke-Clean {
    Write-Host "Cleaning up containers and images..." -ForegroundColor Green
    docker-compose down --rmi all --volumes --remove-orphans
    docker system prune -f
}

function Invoke-Logs {
    Write-Host "Showing logs..." -ForegroundColor Green
    docker-compose logs -f
}

function Invoke-Status {
    Write-Host "Container status:" -ForegroundColor Green
    docker-compose ps
}

function Invoke-Setup {
    Write-Host "Creating necessary directories..." -ForegroundColor Green
    if (!(Test-Path "data")) {
        New-Item -ItemType Directory -Name "data"
    }
    if (!(Test-Path "logs")) {
        New-Item -ItemType Directory -Name "logs"
    }
    Write-Host "Directories created successfully!" -ForegroundColor Green
}

# Main script logic
switch ($Command.ToLower()) {
    "test" { Invoke-Test }
    "crawl" { Invoke-Crawl }
    "rapido" { Invoke-Rapido }
    "custom" { Invoke-Custom }
    "seed" { Invoke-Seed }
    "dev" { Invoke-Dev }
    "build" { Invoke-Build }
    "clean" { Invoke-Clean }
    "logs" { Invoke-Logs }
    "status" { Invoke-Status }
    "setup" { Invoke-Setup }
    "help" { Show-Help }
    default {
        Write-Host "Unknown command: $Command" -ForegroundColor Red
        Show-Help
        exit 1
    }
}
