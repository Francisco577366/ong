# Makefile for Catalonia Email Crawler

.PHONY: help build test crawl custom seed dev clean logs

# Default target
help:
	@echo "Catalonia Email Crawler - Available commands:"
	@echo ""
	@echo "  build    - Build the Docker image"
	@echo "  test     - Run basic functionality tests"
	@echo "  crawl    - Run the main crawler"
	@echo "  custom   - Run crawler with custom queries"
	@echo "  seed     - Run crawler with seed file"
	@echo "  dev      - Start development shell"
	@echo "  clean    - Clean up containers and images"
	@echo "  logs     - Show logs from running containers"
	@echo ""

# Build the Docker image
build:
	docker-compose build

# Run tests
test:
	docker-compose --profile test up --build crawler-test

# Run main crawler
crawl:
	docker-compose --profile production up --build crawler

# Run custom crawler
custom:
	docker-compose --profile custom up --build crawler-custom

# Run seed crawler
seed:
	docker-compose --profile seed up --build crawler-seed

# Start development shell
dev:
	docker-compose --profile development up --build crawler-dev

# Clean up
clean:
	docker-compose down --rmi all --volumes --remove-orphans
	docker system prune -f

# Show logs
logs:
	docker-compose logs -f

# Run with custom parameters
# Usage: make run-crawl PAGES=10
run-crawl:
	docker run --rm -v $(PWD)/data:/app/data -v $(PWD)/logs:/app/logs catalonia_crawler crawl --pages-per-domain $(PAGES)

# Run with custom queries
# Usage: make run-custom QUERIES="protectora animales Barcelona"
run-custom:
	docker run --rm -v $(PWD)/data:/app/data -v $(PWD)/logs:/app/logs catalonia_crawler custom --queries $(QUERIES)

# Run with seed file
# Usage: make run-seed SEEDFILE=myseeds.txt
run-seed:
	docker run --rm -v $(PWD)/data:/app/data -v $(PWD)/logs:/app/logs -v $(PWD)/$(SEEDFILE):/app/seeds.txt catalonia_crawler seed --seed-file seeds.txt

# Create necessary directories
setup:
	mkdir -p data logs
	@echo "Created data and logs directories"

# Show container status
status:
	docker-compose ps

# Restart all services
restart:
	docker-compose restart
