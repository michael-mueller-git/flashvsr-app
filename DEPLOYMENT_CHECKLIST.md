# Docker Deployment Checklist

This checklist helps you deploy ComfyUI-FlashVSR_Stable using Docker.

## Prerequisites

### Required Software

- [ ] **Docker** installed and running
- [ ] **Docker Compose** installed (optional, for easier deployment)
- [ ] **NVIDIA GPU** with drivers installed
- [ ] **FFmpeg** installed (for video processing)

### Check Docker Installation

```bash
docker --version
docker run --rm hello-world
```

### Check NVIDIA GPU Access

```bash
nvidia-smi
```

### Check Docker NVIDIA Runtime

```bash
docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu24.04 nvidia-smi
```

## Docker Build

### Build the Image

```bash
cd /workspace
docker build -t flashvsr-webui:latest .
```

**Expected output:**
- Image created successfully
- Layers built
- Container image size ~5-10GB (depends on CUDA version)

### Verify Image

```bash
docker images | grep flashvsr-webui
docker inspect flashvsr-webui:latest
```

## Container Setup

### Create Required Directories

```bash
# Create output directory
mkdir -p output

# Create models directory (if you have models)
mkdir -p models
```

### Start the Container

#### Option 1: Using Startup Script (Recommended)

```bash
# Make script executable (if not already)
chmod +x startup.sh

# Start the container
./startup.sh start

# Or check prerequisites
./startup.sh check

# View logs
./startup.sh logs

# Stop the container
./startup.sh stop

# Clean up
./startup.sh cleanup
```

#### Option 2: Using Docker Compose

```bash
docker-compose up -d
```

#### Option 3: Using Standalone Docker

```bash
docker run -d \
  --name flashvsr-webui \
  --gpus all \
  -p 7860:7860 \
  -v $(pwd)/models:/workspace/models \
  -v $(pwd)/output:/output \
  -v $(pwd)/src:/workspace/src \
  flashvsr-webui:latest
```

## Verification

### Check Container Status

```bash
docker ps | grep flashvsr-webui
```

### Check Container Logs

```bash
# Using startup script
./startup.sh logs

# Or manually
docker logs -f flashvsr-webui
```

### Check Health

```bash
curl http://localhost:7860
```

### Verify GPU Access

```bash
docker exec flashvsr-webui nvidia-smi
```

## First Use

### 1. Access Web Interface

Open your browser and navigate to: http://localhost:7860

### 2. Prepare Models (Optional)

If you have custom models, place them in the `models` directory:
- VAE models: `models/vae/`
- DiT models: `models/dit/`

### 3. Test Video Processing

1. Upload a test video (small file recommended)
2. Configure basic settings:
   - VAE model: LightVAE_W2.1 (low VRAM)
   - Model: FlashVSR_V1.1
   - Operation mode: tiny
   - Upscale factor: 2x
3. Click "Process Video"
4. Wait for completion
5. Check output in `output/` directory

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker logs flashvsr-webui

# Check if port is available
netstat -an | grep 7860

# Try building again
docker build -t flashvsr-webui:latest .
```

### GPU Not Detected

```bash
# Check NVIDIA drivers
nvidia-smi

# Verify Docker GPU access
docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu24.04 nvidia-smi

# Check Docker runtime
docker info | grep -i runtime
```

### Out of Memory

```bash
# Use lower VRAM model
--vae_model LightVAE_W2.1

# Reduce operation mode
--operation_mode tiny

# Increase VRAM limit
--vram_limit 15
```

### Video Processing Issues

```bash
# Check FFmpeg
docker exec flashvsr-webui ffmpeg -version

# Check output permissions
ls -la output/

# Check disk space
df -h

# Rebuild with debug
docker build --no-cache -t flashvsr-webui:debug .
```

## Advanced Configuration

### Environment Variables

Edit docker-compose.yml to modify environment variables:

```yaml
environment:
  - CUDA_VISIBLE_DEVICES=0,1  # Use multiple GPUs
  - GRADIO_SERVER_PORT=7860
  - GRADIO_SERVER_NAME=0.0.0.0
```

### Volume Mounts

Adjust volume mounts for different directories:

```yaml
volumes:
  - /path/to/your/models:/workspace/models
  - /path/to/your/output:/output
```

### Port Mapping

Change the port if needed:

```yaml
ports:
  - "8080:7860"  # Access at http://localhost:8080
```

## Maintenance

### Update Container

```bash
# Stop and remove old container
docker stop flashvsr-webui
docker rm flashvsr-webui

# Rebuild and start
./startup.sh start
```

### Backup Configuration

```bash
# Backup docker-compose.yml
cp docker-compose.yml docker-compose.yml.backup

# Backup models
tar -czf models-backup.tar.gz models/
```

### Performance Tuning

```bash
# Increase memory limit (in docker-compose.yml)
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

## Cleanup

### Stop Container

```bash
./startup.sh stop
# or
docker-compose down
# or
docker stop flashvsr-webui
```

### Remove Container and Image

```bash
./startup.sh cleanup
# or
docker-compose down -v
# or
docker stop flashvsr-webui
docker rm flashvsr-webui
docker rmi flashvsr-webui:latest
```

## Resources

- Docker Documentation: https://docs.docker.com/
- NVIDIA Docker Runtime: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html
- ComfyUI: https://github.com/comfyanonymous/ComfyUI

## Getting Help

If you encounter issues:

1. Check logs: `./startup.sh logs`
2. Verify prerequisites: `./startup.sh check`
3. Review troubleshooting section
4. Check Docker logs: `docker logs flashvsr-webui`
5. Review Dockerfile for dependencies

## Quick Commands Reference

```bash
# Build image
docker build -t flashvsr-webui:latest .

# Start container
./startup.sh start

# Stop container
./startup.sh stop

# View logs
./startup.sh logs

# Clean up
./startup.sh cleanup

# Check GPU
docker exec flashvsr-webui nvidia-smi

# Check memory
docker stats flashvsr-webui

# Restart container
./startup.sh stop
./startup.sh start
```

## Success Indicators

✅ Docker is installed and working
✅ NVIDIA GPU is detected
✅ Docker image built successfully
✅ Container starts without errors
✅ Web interface accessible at http://localhost:7860
✅ GPU is visible inside container
✅ Video processing completes without errors

## Notes

- The first container build may take 15-30 minutes depending on internet connection
- Make sure to allow sufficient disk space (at least 20GB for models and outputs)
- Keep NVIDIA drivers updated for best performance
- Use `tiny` operation mode for videos with long duration (better performance)
- Start with `LightVAE_W2.1` for videos with limited VRAM
