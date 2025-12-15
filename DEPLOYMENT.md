# Production Deployment Guide

## Overview

This guide covers deploying the File Download System to production environments with a cloud-hosted server and multiple on-premise clients.

## Architecture

```
                           Internet
                              |
                    [Cloud Server: 8080]
                              |
                    +---------+---------+
                    |         |         |
              [Restaurant 1] [Restaurant 2] [Restaurant N]
              (On-Premise)   (On-Premise)   (On-Premise)
              Private Network Private Network Private Network
```

## Prerequisites

- Cloud server with public IP
- Python 3.11+ on all machines
- Open port 8080 (or your chosen port) on server firewall
- Network connectivity from clients to server

---

## Part 1: Server Deployment (Cloud)

### Option A: Docker Deployment (Recommended)

#### 1. Prepare Server

```bash
# Install Docker and Docker Compose
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo apt-get install docker-compose-plugin

# Clone/upload project files
cd /opt
sudo mkdir file-download-system
cd file-download-system
# Upload all files
```

#### 2. Configure

```bash
# Create production docker-compose override
cat > docker-compose.prod.yml << 'EOF'
version: '3.8'

services:
  server:
    build:
      context: .
      dockerfile: Dockerfile.server
    ports:
      - "8080:8080"
    volumes:
      - /opt/downloads:/app/downloads
    environment:
      - PYTHONUNBUFFERED=1
    restart: unless-stopped
    command: python server.py start-server --host 0.0.0.0 --port 8080
EOF
```

#### 3. Deploy

```bash
# Build and start
sudo docker-compose -f docker-compose.prod.yml up -d

# Check logs
sudo docker-compose logs -f server

# Verify
curl http://localhost:8080/health
```

#### 4. Configure Firewall

```bash
# Ubuntu/Debian with ufw
sudo ufw allow 8080/tcp
sudo ufw reload

# CentOS/RHEL with firewalld
sudo firewall-cmd --permanent --add-port=8080/tcp
sudo firewall-cmd --reload
```

### Option B: Systemd Service Deployment

#### 1. Install Dependencies

```bash
# Install Python 3.11+
sudo apt-get update
sudo apt-get install python3.11 python3.11-venv python3-pip

# Create application directory
sudo mkdir -p /opt/file-download-system
cd /opt/file-download-system

# Upload project files
# scp server.py requirements.txt user@server:/opt/file-download-system/

# Create virtual environment
sudo python3.11 -m venv venv
sudo venv/bin/pip install -r requirements.txt
```

#### 2. Create System User

```bash
sudo useradd -r -s /bin/false -d /opt/file-download-system filedownload
sudo chown -R filedownload:filedownload /opt/file-download-system
sudo mkdir -p /var/lib/filedownload/downloads
sudo chown filedownload:filedownload /var/lib/filedownload/downloads
```

#### 3. Create Systemd Service

```bash
sudo cat > /etc/systemd/system/file-download-server.service << 'EOF'
[Unit]
Description=File Download Server
After=network.target

[Service]
Type=simple
User=filedownload
Group=filedownload
WorkingDirectory=/opt/file-download-system
Environment="PATH=/opt/file-download-system/venv/bin"
ExecStart=/opt/file-download-system/venv/bin/python server.py start-server --host 0.0.0.0 --port 8080 --download-dir /var/lib/filedownload/downloads
Restart=always
RestartSec=10

# Security
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/filedownload
ProtectHome=true

[Install]
WantedBy=multi-user.target
EOF
```

#### 4. Enable and Start

```bash
sudo systemctl daemon-reload
sudo systemctl enable file-download-server
sudo systemctl start file-download-server

# Check status
sudo systemctl status file-download-server

# View logs
sudo journalctl -u file-download-server -f
```

### Option C: Nginx Reverse Proxy with SSL

For production, deploy behind Nginx with SSL:

#### 1. Install Nginx and Certbot

```bash
sudo apt-get install nginx certbot python3-certbot-nginx
```

#### 2. Configure Nginx

```bash
sudo cat > /etc/nginx/sites-available/file-download << 'EOF'
upstream file_download_server {
    server localhost:8080;
}

server {
    listen 80;
    server_name your-domain.com;

    # Redirect to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    # SSL certificates (will be configured by certbot)
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # WebSocket upgrade
    location /ws {
        proxy_pass http://file_download_server;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }

    # HTTP API
    location / {
        proxy_pass http://file_download_server;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

# Enable site
sudo ln -s /etc/nginx/sites-available/file-download /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

#### 3. Get SSL Certificate

```bash
sudo certbot --nginx -d your-domain.com
```

---

## Part 2: Client Deployment (On-Premise)

### Option A: Systemd Service (Recommended for Linux)

#### 1. Install on Client Machine

```bash
# Install Python 3.11+
sudo apt-get update
sudo apt-get install python3.11 python3.11-venv python3-pip

# Create application directory
sudo mkdir -p /opt/file-download-client
cd /opt/file-download-client

# Upload client files
# scp client.py requirements.txt user@client:/opt/file-download-client/

# Install dependencies
sudo python3.11 -m venv venv
sudo venv/bin/pip install -r requirements.txt
```

#### 2. Create Test File

```bash
# As the user who will run the client
dd if=/dev/urandom of=$HOME/file_to_download.txt bs=1M count=100
```

#### 3. Create Systemd Service

```bash
# Replace with your actual values
SERVER_URL="https://your-server.com"
CLIENT_ID="restaurant_downtown"
USER="restaurant"

sudo cat > /etc/systemd/system/file-download-client.service << EOF
[Unit]
Description=File Download Client
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${USER}
Group=${USER}
WorkingDirectory=/opt/file-download-client
Environment="PATH=/opt/file-download-client/venv/bin"
ExecStart=/opt/file-download-client/venv/bin/python client.py --server ${SERVER_URL} --client-id ${CLIENT_ID}
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

#### 4. Enable and Start

```bash
sudo systemctl daemon-reload
sudo systemctl enable file-download-client
sudo systemctl start file-download-client

# Check status
sudo systemctl status file-download-client

# View logs
sudo journalctl -u file-download-client -f
```

### Option B: Docker Deployment

```bash
# Build image
docker build -f Dockerfile.client -t file-download-client .

# Run container
docker run -d \
  --name file-download-client \
  --restart unless-stopped \
  -e SERVER_URL=https://your-server.com \
  -e CLIENT_ID=restaurant_downtown \
  -v $HOME:/home/clientuser \
  file-download-client
```

### Option C: Windows Service (via NSSM)

#### 1. Install Python and Dependencies

Download and install Python 3.11+ from python.org

```powershell
# Install dependencies
pip install -r requirements.txt
```

#### 2. Install NSSM

Download NSSM from nssm.cc

#### 3. Create Service

```powershell
# Install service
nssm install FileDownloadClient "C:\Python311\python.exe" ^
  "C:\file-download-client\client.py" ^
  --server https://your-server.com ^
  --client-id restaurant_downtown

# Configure
nssm set FileDownloadClient AppDirectory C:\file-download-client
nssm set FileDownloadClient AppStdout C:\file-download-client\logs\stdout.log
nssm set FileDownloadClient AppStderr C:\file-download-client\logs\stderr.log

# Start service
nssm start FileDownloadClient
```

---

## Part 3: Verification and Testing

### 1. Verify Server

```bash
# Health check
curl https://your-server.com/health

# Expected output:
# {"status": "healthy", "connected_clients": 0, "active_downloads": 0}
```

### 2. Verify Client Connection

```bash
# On server, list clients
curl https://your-server.com/api/clients

# Or use CLI
python server.py list-clients --server https://your-server.com

# Expected output: Should show your client IDs
```

### 3. Test File Download

```bash
# Request download
curl -X POST https://your-server.com/api/download \
  -H "Content-Type: application/json" \
  -d '{"client_id": "restaurant_downtown"}'

# Monitor progress
# Note the download_id from previous response
curl https://your-server.com/api/download/<download_id>
```

---

## Part 4: Monitoring and Maintenance

### Server Monitoring

```bash
# Check logs (systemd)
sudo journalctl -u file-download-server -f

# Check logs (docker)
sudo docker-compose logs -f server

# Monitor downloads directory
du -sh /var/lib/filedownload/downloads/
ls -lh /var/lib/filedownload/downloads/
```

### Client Monitoring

```bash
# Check logs (systemd)
sudo journalctl -u file-download-client -f

# Check if client is connected
# From server
curl https://your-server.com/api/clients | grep client_id
```

### Log Rotation

```bash
# Create logrotate config for systemd services
sudo cat > /etc/logrotate.d/file-download << 'EOF'
/var/log/file-download/*.log {
    daily
    rotate 14
    compress
    delaycompress
    notifempty
    create 0640 filedownload filedownload
    sharedscripts
    postrotate
        systemctl reload file-download-server > /dev/null 2>&1 || true
    endscript
}
EOF
```

---

## Part 5: Scaling and High Availability

### Multiple Server Instances

Use a load balancer (e.g., HAProxy, AWS ALB) with sticky sessions:

```
[Load Balancer]
       |
   +---+---+
   |       |
[Server1] [Server2]
```

### Database for State Management

For production, consider using Redis or PostgreSQL to share state between server instances.

---

## Part 6: Security Hardening

### 1. Enable Authentication

Add authentication tokens to WebSocket and API:

```python
# In server.py, add token validation
# In client.py, add token to connections
```

### 2. Rate Limiting

Use nginx or implement in application:

```nginx
limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;

location /api/ {
    limit_req zone=api burst=20;
}
```

### 3. File Path Validation

Ensure clients can only access authorized files:

```python
# Whitelist specific paths
ALLOWED_PATHS = ['/home/*/file_to_download.txt']
```

---

## Part 7: Backup and Recovery

### Backup Downloaded Files

```bash
# Cron job for daily backups
0 2 * * * rsync -av /var/lib/filedownload/downloads/ /backup/downloads/
```

### Disaster Recovery

- Keep configuration files in version control
- Document all deployment steps
- Test recovery procedures regularly

---

## Troubleshooting

### Server Not Accessible

```bash
# Check if service is running
sudo systemctl status file-download-server

# Check if port is listening
sudo netstat -tlnp | grep 8080

# Check firewall
sudo ufw status
```

### Clients Can't Connect

```bash
# Test connectivity from client
curl https://your-server.com/health

# Check client logs
sudo journalctl -u file-download-client -n 50
```

### Downloads Failing

```bash
# Check disk space
df -h

# Check permissions
ls -la /var/lib/filedownload/downloads/

# Check server logs for errors
sudo journalctl -u file-download-server -n 100 | grep ERROR
```

---

## Support and Maintenance

### Regular Maintenance Tasks

- Monitor disk space on server
- Review logs for errors
- Update dependencies: `pip install --upgrade -r requirements.txt`
- Test backup and recovery procedures
- Monitor client connection status

### Performance Tuning

- Adjust chunk size for network conditions
- Implement connection pooling
- Use compression for transfers
- Optimize file I/O operations

---

## Additional Resources

- README.md - Comprehensive documentation
- QUICKSTART.md - Quick testing guide
- PROJECT_SUMMARY.md - Architecture overview
