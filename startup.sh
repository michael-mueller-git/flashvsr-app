#!/bin/bash

# ComfyUI-FlashVSR_Stable - Docker Startup Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Function to print colored messages
print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

# Check if Docker is installed
check_docker() {
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    print_info "Docker is installed: $(docker --version)"
}

# Check if Docker Compose is installed
check_docker_compose() {
    if ! command -v docker-compose &> /dev/null; then
        print_warning "Docker Compose is not installed. Using standalone Docker command."
    else
        print_info "Docker Compose is installed: $(docker-compose --version)"
    fi
}

# Check if NVIDIA drivers are installed
check_nvidia() {
    if ! command -v nvidia-smi &> /dev/null; then
        print_warning "NVIDIA drivers are not detected. Some GPU features may not work."
    else
        print_info "NVIDIA drivers are installed:"
        nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
    fi
}

# Create output directory if it doesn't exist
create_output_dir() {
    if [ ! -d "$SCRIPT_DIR/output" ]; then
        mkdir -p "$SCRIPT_DIR/output"
        print_info "Created output directory: $SCRIPT_DIR/output"
    fi
}

# Create models directory if it doesn't exist
create_models_dir() {
    if [ ! -d "$SCRIPT_DIR/models" ]; then
        mkdir -p "$SCRIPT_DIR/models"
        print_info "Created models directory: $SCRIPT_DIR/models"
    fi
}

# Build Docker image
build_image() {
    print_info "Building Docker image..."
    
    if docker build -t flashvsr-webui:latest "$SCRIPT_DIR"; then
        print_info "Docker image built successfully"
    else
        print_error "Failed to build Docker image"
        exit 1
    fi
}

# Run container using Docker Compose
run_with_compose() {
    print_info "Starting container with Docker Compose..."
    
    cd "$SCRIPT_DIR"
    
    if docker-compose up -d; then
        print_info "Container started successfully"
        print_info "Access the web interface at: http://localhost:7860"
    else
        print_error "Failed to start container"
        exit 1
    fi
}

# Run container using standalone Docker
run_standalone() {
    print_info "Starting container with standalone Docker..."
    
    cd "$SCRIPT_DIR"
    
    if docker run -d \
        --name flashvsr-webui \
        --gpus all \
        -p 7860:7860 \
        -v "$SCRIPT_DIR/models:/workspace/models" \
        -v "$SCRIPT_DIR/output:/output" \
        -v "$SCRIPT_DIR/src:/workspace/src" \
        flashvsr-webui:latest; then
        print_info "Container started successfully"
        print_info "Access the web interface at: http://localhost:7860"
    else
        print_error "Failed to start container"
        exit 1
    fi
}

# Stop container
stop_container() {
    print_info "Stopping container..."
    
    cd "$SCRIPT_DIR"
    
    if command -v docker-compose &> /dev/null; then
        docker-compose down
    else
        docker stop flashvsr-webui
        docker rm flashvsr-webui
    fi
    
    print_info "Container stopped"
}

# View container logs
view_logs() {
    print_info "Viewing container logs (Ctrl+C to exit)..."
    
    cd "$SCRIPT_DIR"
    
    if command -v docker-compose &> /dev/null; then
        docker-compose logs -f
    else
        docker logs -f flashvsr-webui
    fi
}

# Clean up
cleanup() {
    print_info "Cleaning up containers and images..."
    
    cd "$SCRIPT_DIR"
    
    if command -v docker-compose &> /dev/null; then
        docker-compose down
    else
        docker stop flashvsr-webui 2>/dev/null || true
        docker rm flashvsr-webui 2>/dev/null || true
    fi
    
    docker rmi flashvsr-webui:latest 2>/dev/null || true
    
    print_info "Cleanup completed"
}

# Display usage information
usage() {
    echo "Usage: $0 [COMMAND]"
    echo ""
    echo "Commands:"
    echo "  build              Build the Docker image"
    echo "  start              Start the container (builds if needed)"
    echo "  stop               Stop the container"
    echo "  logs               View container logs"
    echo "  cleanup            Remove container and image"
    echo "  check              Check prerequisites"
    echo "  help               Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 start           # Start the container"
    echo "  $0 logs            # View logs"
    echo "  $0 cleanup         # Clean up everything"
}

# Main script
main() {
    local command="${1:-start}"
    
    case "$command" in
        check)
            check_docker
            check_docker_compose
            check_nvidia
            create_output_dir
            create_models_dir
            ;;
        build)
            build_image
            ;;
        start)
            check_docker
            check_docker_compose
            check_nvidia
            create_output_dir
            create_models_dir
            build_image
            if command -v docker-compose &> /dev/null; then
                run_with_compose
            else
                run_standalone
            fi
            ;;
        stop)
            check_docker
            stop_container
            ;;
        logs)
            check_docker
            view_logs
            ;;
        cleanup)
            cleanup
            ;;
        help|--help|-h)
            usage
            ;;
        *)
            print_error "Unknown command: $command"
            echo ""
            usage
            exit 1
            ;;
    esac
}

# Run main function with arguments
main "$@"
