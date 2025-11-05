# 🚀 Quick Test Guide for PodDeploy

This guide will help you test PodDeploy immediately after setup.

## Prerequisites Check

```bash
# Check Python version (3.9+ required)
python3 --version

# Check Podman installation
podman --version

# Start Podman (if not running)
# macOS/Windows:
podman machine start

# Linux: Podman should auto-start
```

## Quick Installation

```bash
# 1. Run quick start script
./quickstart.sh

# This will:
# - Create virtual environment
# - Install dependencies
# - Generate secure keys
# - Initialize database
```

## Test the System

### 1. Start the Server

```bash
# Terminal 1: Start server
source venv/bin/activate  # If not already activated
poddeploy server --reload

# Expected output:
# INFO:     Uvicorn running on http://0.0.0.0:8080
# INFO:     Application startup complete
```

### 2. Test Health Check

```bash
# Terminal 2: Test health endpoint
curl http://localhost:8080/health

# Expected response:
# {
#   "status": "healthy",
#   "checks": {
#     "database": {"status": "healthy", ...},
#     "podman": {"status": "healthy", ...},
#     "redis": {"status": "unhealthy", ...}  # OK if Redis not running
#   }
# }
```

### 3. Test Dashboard

Open your browser:
```
http://localhost:8080
```

You should see the PodDeploy dashboard with:
- System health indicator
- Build statistics (all zeros initially)
- Empty build list

### 4. Test API Documentation

Open your browser:
```
http://localhost:8080/docs
```

You should see interactive OpenAPI documentation.

### 5. Test CLI

```bash
# Check system status
poddeploy status

# List repositories (empty initially)
poddeploy repo list

# List builds (empty initially)
poddeploy build list
```

### 6. Add a Test Repository

```bash
# Add a repository
poddeploy repo add \
  --name test/demo \
  --url https://github.com/test/demo.git \
  --image testimage \
  --branch main

# Verify it was added
poddeploy repo list
```

Or via API:
```bash
curl -X POST http://localhost:8080/api/v1/repositories \
  -H "Content-Type: application/json" \
  -d '{
    "name": "test/demo",
    "url": "https://github.com/test/demo.git",
    "image_name": "testimage",
    "default_branch": "main",
    "auto_build": false,
    "auto_push": false
  }'
```

### 7. Trigger a Test Build (Manual)

```bash
# Note: This will try to clone and build. 
# For a real test, use an actual repository with a Dockerfile

poddeploy build trigger \
  --repository test/demo \
  --branch main \
  --commit abc123 \
  --tag testimage:latest

# Check build status
poddeploy build list
```

### 8. View Build Details

```bash
# Get build ID from previous command
BUILD_ID="<build-id-from-previous-command>"

# View build details
poddeploy build show $BUILD_ID

# Or via API
curl http://localhost:8080/api/v1/builds/$BUILD_ID
```

## Test with Docker Compose (Full Stack)

If you want to test the complete stack with PostgreSQL and Redis:

```bash
# Stop the server if running
# Press Ctrl+C in Terminal 1

# Start all services
docker-compose up -d

# Check services are running
docker-compose ps

# View logs
docker-compose logs -f server

# Test the API
curl http://localhost:8080/health

# Open dashboard
# http://localhost:8080
```

## Test Metrics

```bash
# View Prometheus metrics
curl http://localhost:8080/metrics

# You should see metrics like:
# poddeploy_builds_total
# poddeploy_webhooks_received_total
# etc.
```

## Test GitHub Webhook (Local Testing)

To test webhooks locally, you can use tools like ngrok:

```bash
# Install ngrok (if not installed)
brew install ngrok  # macOS
# or download from https://ngrok.com

# Start ngrok tunnel
ngrok http 8080

# Use the ngrok URL in GitHub webhook settings
# Example: https://abc123.ngrok.io/api/v1/webhooks/github
```

Or test webhook endpoint directly:

```bash
# Create a test webhook payload
cat > webhook-payload.json << 'EOF'
{
  "ref": "refs/heads/main",
  "repository": {
    "full_name": "test/demo",
    "url": "https://github.com/test/demo"
  },
  "head_commit": {
    "id": "abc123def456",
    "message": "Test commit",
    "author": {"name": "Test User"}
  },
  "commits": [{
    "id": "abc123def456",
    "message": "Test commit",
    "author": {"name": "Test User"}
  }]
}
EOF

# Send webhook (signature verification will fail without secret)
curl -X POST http://localhost:8080/api/v1/webhooks/github \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: push" \
  -d @webhook-payload.json
```

## Run Tests

```bash
# Activate virtual environment
source venv/bin/activate

# Run all tests
pytest

# Run with coverage
pytest --cov=src/poddeploy --cov-report=term-missing

# Run specific test file
pytest tests/test_api.py -v

# View coverage report
open htmlcov/index.html  # macOS
# or
xdg-open htmlcov/index.html  # Linux
```

## Common Issues & Solutions

### Issue: Podman connection failed

```bash
# Check Podman is running
podman info

# Start Podman machine (macOS/Windows)
podman machine start

# Check socket exists
ls -la $(podman machine inspect --format '{{.ConnectionInfo.PodmanSocket.Path}}')
```

### Issue: Database initialization failed

```bash
# Remove old database
rm poddeploy.db

# Reinitialize
poddeploy init
```

### Issue: Redis connection failed

This is OK for basic testing. Redis is only required for:
- Distributed builds with multiple workers
- Celery task queue

For single-server testing, you can ignore Redis errors.

### Issue: Port already in use

```bash
# Change port in .env
PODDEPLOY_PORT=8081

# Or specify when starting
poddeploy server --port 8081
```

## Verify Everything Works

```bash
# 1. System health
curl http://localhost:8080/health | jq

# 2. List repositories
curl http://localhost:8080/api/v1/repositories | jq

# 3. List builds
curl http://localhost:8080/api/v1/builds | jq

# 4. Check metrics
curl http://localhost:8080/metrics | grep poddeploy

# 5. View dashboard
# Open http://localhost:8080 in browser

# 6. CLI status
poddeploy status
```

## Next Steps

1. **Configure GitHub Webhook**
   - Set up webhook in your GitHub repository
   - Point to your PodDeploy instance
   - Configure secret in .env

2. **Add Real Repositories**
   - Add your actual repositories
   - Configure build settings
   - Test automatic builds

3. **Deploy to Production**
   - Follow docs/DEPLOYMENT.md
   - Set up monitoring
   - Configure backups

4. **Customize**
   - Adjust build timeouts
   - Configure retry logic
   - Set up notifications

## Success Criteria

✅ Server starts without errors
✅ Health check returns "healthy" status
✅ Dashboard loads in browser
✅ API documentation accessible
✅ CLI commands work
✅ Can add repositories
✅ Can trigger builds
✅ Metrics endpoint responds
✅ Tests pass

If all above work, your PodDeploy installation is successful! 🎉

## Get Help

- Check logs: `tail -f logs/poddeploy.log`
- View service status: `systemctl status poddeploy` (if using systemd)
- Docker logs: `docker-compose logs -f`
- Enable debug: Set `PODDEPLOY_DEBUG=true` in .env

---

**Happy building! 🚀**
