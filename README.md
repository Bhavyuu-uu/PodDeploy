# PodDeploy

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

Automated container image builds triggered by GitHub webhooks. Cross-platform system for building and pushing Podman images to container registries.

## Features

- GitHub webhook integration for automatic builds
- Cross-platform support (macOS, Linux, Windows)
- Build queue management with retry logic
- Push to Docker Hub, Quay.io, or private registries
- Web dashboard with real-time build status
- Prometheus metrics and health checks
- REST API and CLI interface
- SQLite/PostgreSQL database support

## Requirements

- Python 3.9+
- Podman 4.0+
- Optional: PostgreSQL (production), Redis (distributed builds)

## Quick Start

### Automated Installation

```bash
git clone https://github.com/yourusername/poddeploy.git
cd PodDeploy
chmod +x quickstart.sh
./quickstart.sh
```

### Manual Installation

```bash
# Clone and setup
git clone https://github.com/yourusername/poddeploy.git
cd PodDeploy
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install
pip install -e .

# Configure
cp .env.example .env
# Edit .env with your settings

# Initialize
poddeploy init
```

### Platform-Specific Podman Setup

**macOS:**
```bash
brew install podman
podman machine init && podman machine start
export PODMAN_SOCKET_PATH="unix:///Users/$USER/.local/share/containers/podman/machine/podman-machine-default/podman.sock"
```

**Linux:**
```bash
sudo apt-get install podman  # or: sudo dnf install podman
systemctl --user enable --now podman.socket
export PODMAN_SOCKET_PATH="unix:///run/user/$(id -u)/podman/podman.sock"
```

## Usage

### Start Server

```bash
# Development
poddeploy server --reload

# Production
poddeploy server --host 0.0.0.0 --port 8080

# With Docker Compose
docker-compose up -d
```

Access:
- Dashboard: http://localhost:8080/
- API Docs: http://localhost:8080/docs
- Metrics: http://localhost:8080/metrics

### CLI Commands

```bash
# System status
poddeploy status

# List builds
poddeploy build list

# Trigger build
poddeploy build trigger --repository myorg/myrepo --branch main

# Manage repositories
poddeploy repo add --name myorg/myrepo --url https://github.com/myorg/myrepo.git
```

## Configuration

### Key Environment Variables

```bash
# Database
DATABASE_URL=sqlite+aiosqlite:///./poddeploy.db  # or PostgreSQL URL

# Podman socket (platform-specific)
PODMAN_SOCKET_PATH=unix:///run/user/$(id -u)/podman/podman.sock

# GitHub
GITHUB_WEBHOOK_SECRET=your-webhook-secret
GITHUB_ACCESS_TOKEN=ghp_your_token

# Security (generate with: openssl rand -hex 32)
SECRET_KEY=your-secret-key
API_KEY=your-api-key

# Registry
REGISTRY_URL=docker.io
REGISTRY_USERNAME=your-username
REGISTRY_PASSWORD=your-password

# Build settings
MAX_CONCURRENT_BUILDS=3
BUILD_TIMEOUT=3600
```

See `.env.example` for all options.

## GitHub Webhook Setup

1. Go to repository Settings → Webhooks → Add webhook
2. Configure:
   - Payload URL: `https://your-domain.com/api/v1/webhooks/github`
   - Content type: `application/json`
   - Secret: Your `GITHUB_WEBHOOK_SECRET`
   - Events: Push events, Tag events

## API Reference

Authentication: Include API key in headers: `X-API-Key: your-api-key`

### Key Endpoints

- `GET /api/v1/builds` - List builds
- `POST /api/v1/builds` - Trigger build
- `GET /api/v1/builds/{id}` - Build details
- `GET /api/v1/repositories` - List repositories
- `POST /api/v1/repositories` - Add repository
- `POST /api/v1/webhooks/github` - GitHub webhook receiver
- `GET /health` - Health check
- `GET /metrics` - Prometheus metrics

Full API docs: http://localhost:8080/docs

## Development

### Running Tests

```bash
pytest                           # Run all tests
pytest --cov=src/poddeploy      # With coverage
make test                        # Using Makefile
```

### Code Quality

```bash
black src/ tests/               # Format
ruff check src/ tests/          # Lint
mypy src/                       # Type check
```

## Troubleshooting

### Podman Connection Issues

```bash
# Check Podman status
podman info
podman machine list          # macOS/Windows

# Verify socket path
ls -la ~/.local/share/containers/podman/machine/*/podman.sock  # macOS
ls -la /run/user/$(id -u)/podman/podman.sock                   # Linux

# Test connection
poddeploy status
```

### Build Issues

```bash
# View build logs
poddeploy build show <build-id>

# Check worker
docker-compose logs worker

# Restart services
docker-compose restart
```

### Database Issues

```bash
# Reinitialize database
poddeploy init

# Reset (deletes all data)
docker-compose down -v
docker-compose up -d
poddeploy init
```

### Common Errors

- `ModuleNotFoundError`: Activate venv and run `pip install -e .`
- `Database not initialized`: Run `poddeploy init`
- `Redis connection refused`: Start Redis with `docker-compose up -d redis`
- `Port 8080 in use`: Find process with `lsof -i :8080` or change `PODDEPLOY_PORT` in `.env`

## Documentation

- [API Documentation](docs/API.md) - Complete API reference
- [Deployment Guide](docs/DEPLOYMENT.md) - Production deployment
- [Testing Guide](TESTING.md) - Testing and QA
- [Project Summary](SUMMARY.md) - Overview and architecture

## Deployment

### Production Checklist

- [ ] Change all default secrets in `.env`
- [ ] Use PostgreSQL instead of SQLite
- [ ] Set `PODDEPLOY_DEBUG=false`
- [ ] Configure SSL/TLS certificates
- [ ] Set up monitoring and alerting
- [ ] Configure backup strategy
- [ ] Set up log rotation

### Deployment Options

**Docker Compose (Recommended):**
```bash
docker-compose up -d --build
```

**Systemd Service (Linux):**
```bash
# See docs/DEPLOYMENT.md for systemd service files
sudo systemctl enable poddeploy
sudo systemctl start poddeploy
```

## Security Best Practices

1. **Secrets Management:**
   - Never commit `.env` files
   - Use strong, randomly generated secrets
   - Rotate secrets regularly

2. **Network Security:**
   - Use HTTPS in production
   - Restrict API access with firewall rules

3. **Access Control:**
   - Use API keys for authentication
   - Implement rate limiting
   - Monitor failed authentication attempts

4. **Container Security:**
   - Keep Podman and images updated
   - Scan images for vulnerabilities

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Run tests (`make test`)
4. Format code (`make format`)
5. Commit your changes
6. Push to the branch
7. Open a Pull Request

## Support

- **Documentation:** Check the [docs/](docs/) directory
- **Issues:** [GitHub Issues](https://github.com/yourusername/poddeploy/issues)
- **Discussions:** [GitHub Discussions](https://github.com/yourusername/poddeploy/discussions)

---

Made with ❤️ for the DevOps community
