# Docker Deployment - Quick Reference

## Files Created

| File | Purpose | Lines |
|------|---------|-------|
| `docker-compose.yml` | Docker orchestration with GPU support, volumes, and networking | 83 |
| `.dockerignore` | Docker build optimization (excludes unnecessary files) | 58 |
| `README.md` | Comprehensive project documentation with Docker usage | 302 |
| `startup.sh` | Convenient startup script for Docker operations | 225 |
| `DEPLOYMENT_CHECKLIST.md` | Step-by-step deployment checklist | 267 |

## Quick Start

### Option 1: Using Startup Script (Recommended)

```bash
# Make executable
chmod +x startup.sh

# Start everything
./startup.sh start

# Check status
./startup.sh check

# View logs
./startup.sh logs

# Stop
./startup.sh stop

# Cleanup
./startup.sh cleanup
```

### Option 2: Using Docker Compose

```bash
# Start
docker-compose up -d

# Stop
docker-compose down

# View logs
docker-compose logs -f

# Stop and remove volumes
docker-compose down -v
```

### Option 3: Manual Docker

```bash
# Build
docker build -t flashvsr-webui:latest .

# Run
docker run -d \
  --name flashvsr-webui \
  --gpus all \
  -p 7860:7860 \
  -v $(pwd)/models:/workspace/models \
  -v $(pwd)/output:/output \
  flashvsr-webui:latest

# Check logs
docker logs -f flashvsr-webui
```

## Container Details

- **Image**: flashvsr-webui:latest
- **Container Name**: flashvsr-webui
- **Port**: 7860
- **Base Image**: nvidia/cuda:12.6.3-cudnn-devel-ubuntu24.04
- **GPU Support**: Full NVIDIA GPU access
- **Volumes**:
  - `/workspace/models` → `./models`
  - `/workspace/src` → `./src`
  - `/output` → `./output`

## Common Commands

```bash
# Build image
docker build -t flashvsr-webui:latest .

# Start container
./startup.sh start

# Stop container
./startup.sh stop

# View logs
./startup.sh logs

# Check container status
docker ps | grep flashvsr-webui

# Check GPU inside container
docker exec flashvsr-webui nvidia-smi

# View container stats
docker stats flashvsr-webui

# Rebuild (without cache)
docker build --no-cache -t flashvsr-webui:latest .
```

## File Structure After Deployment

```
/workspace/
├── docker-compose.yml          # Docker orchestration
├── .dockerignore               # Docker build optimization
├── Dockerfile                  # Docker image definition
├── gradio_webui.py             # Web interface
├── cli_main.py                 # CLI
├── README.md                   # Project documentation
├── AGENTS.md                   # Agent guidelines
├── startup.sh                  # Deployment script
├── DEPLOYMENT_CHECKLIST.md     # Deployment guide
├── requirements.txt            # Python dependencies
├── nodes.py                    # ComfyUI nodes
├── test_mock.py                # Tests
├── output/                     # Output videos
└── models/                     # Model files
```

## Access Points

- **Web UI**: http://localhost:7860
- **Container Logs**: `docker logs flashvsr-webui`
- **Container Stats**: `docker stats flashvsr-webui`
- **GPU Info**: `docker exec flashvsr-webui nvidia-smi`

## Key Features

✅ Full GPU support via NVIDIA runtime
✅ Automatic volume mounts for models and output
✅ Health check configured
✅ Logging with log rotation
✅ Automatic restart policy
✅ Easy deployment with single command
✅ Comprehensive documentation
✅ Troubleshooting guides

## Next Steps

1. **Build and Test**: Run `./startup.sh start`
2. **Verify GPU Access**: `docker exec flashvsr-webui nvidia-smi`
3. **Test Web UI**: Access http://localhost:7860
4. **Process Video**: Upload and test video processing
5. **Review Logs**: Check `./startup.sh logs` for any issues

## Troubleshooting Quick Fix

```bash
# If container won't start
./startup.sh check

# If GPU not detected
docker exec flashvsr-webui nvidia-smi

# If out of memory
# Edit docker-compose.yml to use LightVAE_W2.1 model
# or reduce VRAM limit

# If port conflict
# Edit docker-compose.yml to change port mapping
```

## Documentation Files

- **README.md**: Full project documentation
- **AGENTS.md**: Code style and guidelines
- **DEPLOYMENT_CHECKLIST.md**: Detailed deployment steps
- **startup.sh**: Usage and help (`./startup.sh help`)

## Support

Check logs first: `./startup.sh logs`

Review checklist: `DEPLOYMENT_CHECKLIST.md`

Read documentation: `README.md`

## Security Notes

- Always run Docker with `--gpus all` for GPU access
- Use appropriate volume permissions
- Keep NVIDIA drivers updated
- Monitor GPU usage with `docker stats`
- Review logs regularly for issues

## Performance Tips

- Use `LightVAE_W2.1` for low VRAM
- Use `tiny` operation mode for long videos
- Enable `--video_codec h264_nvenc` for GPU encoding
- Monitor GPU memory usage
- Use SSD for faster I/O

## Success Indicators

✅ Container starts without errors
✅ Web UI accessible at http://localhost:7860
✅ GPU visible inside container (`nvidia-smi`)
✅ Video processing completes
✅ Output video created in `output/` directory
