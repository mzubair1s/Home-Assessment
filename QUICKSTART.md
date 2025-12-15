# Quick Start Guide

## 🚀 5-Minute Setup

### 1. Install Dependencies

```bash
cd file-download-system
pip install -r requirements.txt
```

### 2. Start the Server

**Terminal 1:**
```bash
python server.py start-server
```

You should see:
```
INFO - Starting server on 0.0.0.0:8080
```

### 3. Start a Client

**Terminal 2:**
```bash
# First, create the test file
bash generate_test_file.sh

# Then start the client
python client.py --server http://localhost:8080 --client-id test_restaurant
```

You should see:
```
INFO - Connected to server at ws://localhost:8080/ws
INFO - Successfully registered as test_restaurant
```

### 4. Trigger a Download

**Terminal 3 - Using CLI:**
```bash
# List connected clients
python server.py list-clients

# Download the file
python server.py download test_restaurant

# Check status
python server.py list-downloads
```

**OR using API:**
```bash
# List connected clients
curl http://localhost:8080/api/clients

# Download the file
curl -X POST http://localhost:8080/api/download \
  -H "Content-Type: application/json" \
  -d '{"client_id": "test_restaurant"}'

# Check downloads
curl http://localhost:8080/api/downloads
```

### 5. Verify the Download

```bash
ls -lh downloads/
```

You should see a file named `test_restaurant_YYYYMMDD_HHMMSS_file_to_download.txt`

## 🐳 Docker Quick Start

### Using Docker Compose

```bash
# Start both server and test client
docker-compose up

# In another terminal, trigger a download
python server.py download client_example_1

# Check downloads
docker-compose exec server ls -lh /app/downloads/
```

## 📝 Testing

Run the automated test suite:

```bash
# In Terminal 1: Start server
python server.py start-server

# In Terminal 2: Start client  
bash generate_test_file.sh
python client.py --server http://localhost:8080

# In Terminal 3: Run tests
python test_system.py http://localhost:8080
```

## 🌐 Production Deployment

### Server (Cloud)

1. Deploy to your cloud provider
2. Update firewall to allow port 8080
3. Run: `python server.py start-server --host 0.0.0.0 --port 8080`

### Client (On-Premise/Restaurant)

1. Install Python 3.11+
2. Copy `client.py` and `requirements.txt`
3. Install dependencies: `pip install -r requirements.txt`
4. Run: `python client.py --server http://YOUR_SERVER_IP:8080 --client-id restaurant_01`

## 🔧 Common Commands

```bash
# Server
python server.py start-server                    # Start server
python server.py list-clients                    # List connected clients
python server.py download CLIENT_ID              # Download from client
python server.py status DOWNLOAD_ID              # Check download status
python server.py list-downloads                  # List all downloads

# Client
python client.py --server URL --client-id ID     # Start client

# Testing
bash generate_test_file.sh                       # Create test file
python test_system.py http://localhost:8080      # Run tests
```

## 📊 API Examples

```bash
# Health check
curl http://localhost:8080/health

# List clients
curl http://localhost:8080/api/clients

# Request download
curl -X POST http://localhost:8080/api/download \
  -H "Content-Type: application/json" \
  -d '{"client_id": "test_restaurant", "file_path": "$HOME/file_to_download.txt"}'

# Check download status
curl http://localhost:8080/api/download/DOWNLOAD_ID

# List all downloads
curl http://localhost:8080/api/downloads
```

## ❓ Troubleshooting

**Client can't connect?**
- Check server is running: `curl http://localhost:8080/health`
- Verify server URL is correct
- Check firewall settings

**Download not starting?**
- Verify client is connected: `python server.py list-clients`
- Check file exists on client: `ls -lh $HOME/file_to_download.txt`
- Review client logs for errors

**Need help?**
- Check `README.md` for detailed documentation
- Review server and client logs
- Ensure all dependencies are installed
