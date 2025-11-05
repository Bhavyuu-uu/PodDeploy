# PodDeploy Deployment Guide

## Table of Contents
- [Production Deployment](#production-deployment)
- [Docker Deployment](#docker-deployment)
- [Kubernetes Deployment](#kubernetes-deployment)
- [Systemd Service](#systemd-service)
- [Security Hardening](#security-hardening)
- [Monitoring Setup](#monitoring-setup)

## Production Deployment

### Prerequisites

- Python 3.9+
- PostgreSQL 13+
- Redis 6+
- Podman 4.0+
- Nginx (recommended)

### Step 1: Server Preparation

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install dependencies
sudo apt install -y python3.11 python3.11-venv postgresql redis-server podman nginx

# Create application user
sudo useradd -m -s /bin/bash poddeploy
sudo usermod -aG podman poddeploy
```

### Step 2: Database Setup

```bash
# Create PostgreSQL database
sudo -u postgres psql << EOF
CREATE DATABASE poddeploy;
CREATE USER poddeploy WITH PASSWORD 'secure_password_here';
GRANT ALL PRIVILEGES ON DATABASE poddeploy TO poddeploy;
EOF
```

### Step 3: Application Installation

```bash
# Switch to application user
sudo su - poddeploy

# Clone repository
git clone https://github.com/yourusername/poddeploy.git
cd poddeploy

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install application
pip install -e .
```

### Step 4: Configuration

```bash
# Create production configuration
cat > .env << EOF
PODDEPLOY_ENV=production
PODDEPLOY_DEBUG=false
PODDEPLOY_HOST=127.0.0.1
PODDEPLOY_PORT=8080

DATABASE_URL=postgresql+asyncpg://poddeploy:secure_password_here@localhost/poddeploy
REDIS_URL=redis://localhost:6379/0

PODMAN_SOCKET_PATH=unix:///run/user/$(id -u)/podman/podman.sock

GITHUB_WEBHOOK_SECRET=$(openssl rand -hex 32)
GITHUB_ACCESS_TOKEN=ghp_your_token_here

SECRET_KEY=$(openssl rand -hex 32)
API_KEY=$(openssl rand -hex 32)

REGISTRY_URL=docker.io
REGISTRY_USERNAME=your_username
REGISTRY_PASSWORD=your_password

MAX_CONCURRENT_BUILDS=5
BUILD_TIMEOUT=3600
RETRY_ATTEMPTS=3

LOG_LEVEL=INFO
LOG_FORMAT=json
LOG_FILE=/var/log/poddeploy/poddeploy.log
EOF

# Set permissions
chmod 600 .env

# Create log directory
sudo mkdir -p /var/log/poddeploy
sudo chown poddeploy:poddeploy /var/log/poddeploy
```

### Step 5: Initialize Database

```bash
# Initialize database
poddeploy init
```

## Docker Deployment

### Using Docker Compose (Recommended)

```bash
# Clone repository
git clone https://github.com/yourusername/poddeploy.git
cd poddeploy

# Create .env file
cp .env.example .env
# Edit .env with your settings

# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Scale workers
docker-compose up -d --scale worker=4

# Stop services
docker-compose down
```

### Custom Docker Build

```bash
# Build image
docker build -t poddeploy:latest .

# Run server
docker run -d \
  --name poddeploy-server \
  -p 8080:8080 \
  -e DATABASE_URL=postgresql+asyncpg://user:pass@postgres/poddeploy \
  -e REDIS_URL=redis://redis:6379/0 \
  -v /var/run/podman/podman.sock:/var/run/podman/podman.sock \
  poddeploy:latest

# Run worker
docker run -d \
  --name poddeploy-worker \
  -e DATABASE_URL=postgresql+asyncpg://user:pass@postgres/poddeploy \
  -e REDIS_URL=redis://redis:6379/0 \
  -v /var/run/podman/podman.sock:/var/run/podman/podman.sock \
  poddeploy:latest poddeploy-worker
```

## Kubernetes Deployment

### Step 1: Create Namespace

```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: poddeploy
```

### Step 2: Create ConfigMap and Secrets

```yaml
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: poddeploy-config
  namespace: poddeploy
data:
  PODDEPLOY_ENV: "production"
  PODDEPLOY_HOST: "0.0.0.0"
  PODDEPLOY_PORT: "8080"
  MAX_CONCURRENT_BUILDS: "5"
  BUILD_TIMEOUT: "3600"
---
# secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: poddeploy-secrets
  namespace: poddeploy
type: Opaque
stringData:
  DATABASE_URL: "postgresql+asyncpg://user:pass@postgres:5432/poddeploy"
  REDIS_URL: "redis://redis:6379/0"
  GITHUB_WEBHOOK_SECRET: "your-webhook-secret"
  GITHUB_ACCESS_TOKEN: "ghp_your_token"
  SECRET_KEY: "your-secret-key"
  API_KEY: "your-api-key"
  REGISTRY_USERNAME: "your-username"
  REGISTRY_PASSWORD: "your-password"
```

### Step 3: Deploy PostgreSQL and Redis

```yaml
# postgres.yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-pvc
  namespace: poddeploy
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
  namespace: poddeploy
spec:
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
      - name: postgres
        image: postgres:15-alpine
        env:
        - name: POSTGRES_DB
          value: poddeploy
        - name: POSTGRES_USER
          value: poddeploy
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: poddeploy-secrets
              key: POSTGRES_PASSWORD
        ports:
        - containerPort: 5432
        volumeMounts:
        - name: postgres-storage
          mountPath: /var/lib/postgresql/data
      volumes:
      - name: postgres-storage
        persistentVolumeClaim:
          claimName: postgres-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: postgres
  namespace: poddeploy
spec:
  selector:
    app: postgres
  ports:
  - port: 5432
    targetPort: 5432
```

### Step 4: Deploy PodDeploy

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: poddeploy-server
  namespace: poddeploy
spec:
  replicas: 2
  selector:
    matchLabels:
      app: poddeploy-server
  template:
    metadata:
      labels:
        app: poddeploy-server
    spec:
      containers:
      - name: poddeploy
        image: poddeploy:latest
        ports:
        - containerPort: 8080
        - containerPort: 9090
        envFrom:
        - configMapRef:
            name: poddeploy-config
        - secretRef:
            name: poddeploy-secrets
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: poddeploy-server
  namespace: poddeploy
spec:
  selector:
    app: poddeploy-server
  ports:
  - name: http
    port: 80
    targetPort: 8080
  - name: metrics
    port: 9090
    targetPort: 9090
  type: LoadBalancer
---
# worker.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: poddeploy-worker
  namespace: poddeploy
spec:
  replicas: 4
  selector:
    matchLabels:
      app: poddeploy-worker
  template:
    metadata:
      labels:
        app: poddeploy-worker
    spec:
      containers:
      - name: worker
        image: poddeploy:latest
        command: ["poddeploy-worker"]
        envFrom:
        - configMapRef:
            name: poddeploy-config
        - secretRef:
            name: poddeploy-secrets
```

## Systemd Service

### Server Service

```ini
# /etc/systemd/system/poddeploy.service
[Unit]
Description=PodDeploy Server
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=poddeploy
Group=poddeploy
WorkingDirectory=/home/poddeploy/poddeploy
Environment="PATH=/home/poddeploy/poddeploy/venv/bin"
EnvironmentFile=/home/poddeploy/poddeploy/.env
ExecStart=/home/poddeploy/poddeploy/venv/bin/poddeploy-server
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Worker Service

```ini
# /etc/systemd/system/poddeploy-worker.service
[Unit]
Description=PodDeploy Worker
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=poddeploy
Group=poddeploy
WorkingDirectory=/home/poddeploy/poddeploy
Environment="PATH=/home/poddeploy/poddeploy/venv/bin"
EnvironmentFile=/home/poddeploy/poddeploy/.env
ExecStart=/home/poddeploy/poddeploy/venv/bin/poddeploy-worker
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Enable and Start Services

```bash
sudo systemctl daemon-reload
sudo systemctl enable poddeploy poddeploy-worker
sudo systemctl start poddeploy poddeploy-worker
sudo systemctl status poddeploy poddeploy-worker
```

## Nginx Configuration

```nginx
# /etc/nginx/sites-available/poddeploy
server {
    listen 80;
    server_name poddeploy.example.com;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket support
    location /ws {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

Enable configuration:
```bash
sudo ln -s /etc/nginx/sites-available/poddeploy /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### SSL with Let's Encrypt

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d poddeploy.example.com
```

## Security Hardening

### 1. Firewall Configuration

```bash
# Allow SSH, HTTP, HTTPS
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### 2. Secure Environment Variables

```bash
# Restrict .env file permissions
chmod 600 .env
chown poddeploy:poddeploy .env
```

### 3. Database Security

```postgresql
-- Limit database user privileges
REVOKE ALL ON DATABASE poddeploy FROM PUBLIC;
GRANT CONNECT ON DATABASE poddeploy TO poddeploy;
```

### 4. API Authentication

Always use API keys in production:
```bash
# Generate secure API key
openssl rand -hex 32
```

### 5. Rate Limiting

Add rate limiting in Nginx:
```nginx
limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;

location /api {
    limit_req zone=api burst=20 nodelay;
    proxy_pass http://127.0.0.1:8080;
}
```

## Monitoring Setup

### Prometheus Configuration

```yaml
# prometheus.yml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'poddeploy'
    static_configs:
      - targets: ['localhost:9090']
```

### Grafana Dashboard

Import the PodDeploy dashboard (JSON available in `/docs/grafana-dashboard.json`)

### Alerting Rules

```yaml
# alerts.yml
groups:
  - name: poddeploy
    rules:
      - alert: HighBuildFailureRate
        expr: rate(poddeploy_builds_total{status="failed"}[5m]) > 0.5
        for: 5m
        annotations:
          summary: "High build failure rate"
```

## Backup and Recovery

### Database Backup

```bash
# Daily backup script
#!/bin/bash
pg_dump poddeploy | gzip > /backup/poddeploy-$(date +%Y%m%d).sql.gz

# Keep only last 30 days
find /backup -name "poddeploy-*.sql.gz" -mtime +30 -delete
```

### Recovery

```bash
# Restore database
gunzip < /backup/poddeploy-20251102.sql.gz | psql poddeploy
```

## Troubleshooting

### Check Service Status

```bash
systemctl status poddeploy
systemctl status poddeploy-worker
journalctl -u poddeploy -f
```

### Check Logs

```bash
tail -f /var/log/poddeploy/poddeploy.log
```

### Test Podman Connection

```bash
sudo -u poddeploy podman info
```

### Database Connection

```bash
psql -U poddeploy -d poddeploy -h localhost
```
