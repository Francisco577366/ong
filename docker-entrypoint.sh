#!/bin/bash
set -e

# Function to print usage
print_usage() {
    echo "Usage: $0 [COMMAND] [OPTIONS]"
    echo ""
    echo "Commands:"
    echo "  crawl             Run the main crawler"
    echo "  rapido            Run fast Catalonia-specific crawler (RECOMMENDED)"
    echo "  custom            Run crawler with custom queries"
    echo "  seed              Run crawler with seed file"
    echo "  dev               Start development shell"
    echo ""
    echo "Examples:"
    echo "  $0 rapido"
    echo "  $0 crawl --pages-per-domain 20"
    echo "  $0 custom --queries 'protectora animales Barcelona'"
    echo "  $0 seed --seed-file seeds.txt"
}



# Function to run crawler
run_crawler() {
    echo "Running main crawler..."
    python crawler_emails_cataluna.py --use-cse "$@"
}



# Function to run fast Catalonia crawler
run_rapido() {
    echo "Running fast Catalonia-specific crawler..."
    python crawler_rapido_cataluna.py
}

# Function to run custom crawler
run_custom() {
    echo "Running custom crawler..."
    python crawler_emails_cataluna.py --use-cse "$@"
}

# Function to run seed crawler
run_seed() {
    echo "Running seed crawler..."
    python crawler_emails_cataluna.py "$@"
}

# Function to start development shell
start_dev() {
    echo "Starting development shell..."
    exec /bin/bash
}

# Main script logic
case "${1:-}" in

    crawl)
        shift
        run_crawler "$@"
        ;;
    rapido)
        run_rapido
        ;;

    custom)
        shift
        run_custom "$@"
        ;;
    seed)
        shift
        run_seed "$@"
        ;;
    dev)
        start_dev
        ;;
    --help|-h)
        print_usage
        ;;
    *)
        if [ $# -eq 0 ]; then
            # Default: run rapido crawler
            run_rapido
        else
            echo "Unknown command: $1"
            print_usage
            exit 1
        fi
        ;;
esac
