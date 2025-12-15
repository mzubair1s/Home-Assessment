# File Download System - Server-to-Client File Transfer

A robust solution for downloading files from on-premise clients (e.g., deployed at restaurants) to a cloud-hosted server. The system uses WebSocket connections to enable the server to request files from clients that reside behind private networks and NAT.

## Architecture Overview

### Components

1. **Cloud-Hosted Server** (`server.py`)
   - Manages WebSocket connections from multiple clients
   - Provides REST API for triggering downloads
   - Includes CLI commands for easy management
   - Stores downloaded files locally

2. **On-Premise Client** (`client.py`)
   - Maintains persistent WebSocket connection to server
   - Responds to download requests automatically
   - Handles file chunking and transfer
   - Auto-reconnects on connection loss

### Key Features

- ✅ **NAT-Traversal**: Clients behind private networks can be reached via persistent WebSocket connections
- ✅ **Efficient Transfer**: Files are transferred in 1MB chunks with base64 encoding
- ✅ **Multiple Interfaces**: Server supports both REST API and CLI commands
- ✅ **Real-time Status**: Monitor download progress in real-time
- ✅ **Auto-Reconnection**: Clients automatically reconnect if connection drops
- ✅ **Scalable**: Supports multiple concurrent clients and downloads
- ✅ **Docker Support**: Easy deployment with Docker and docker-compose

## Prerequisites

- Python 3.11 or higher
- pip (Python package manager)
- Docker (optional, for containerized deployment)

## Installation

### Option 1: Local Installation

1. **Clone or extract the repository**

2. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

### Option 2: Docker Deployment

1. **Build and run with docker-compose**
   ```bash
   docker-compose up -d
   ```

## Usage

### Starting the Server

#### Method 1: Python Script
```bash
# Start server on default port (8080)
python server.py start-server

# Start server on custom port with custom download directory
python server.py start-server --host 0.0.0.0 --port 9000 --download-dir /path/to/downloads
```

#### Method 2: Docker
```bash
docker-compose up -d server
```

The server will start and listen for:
- WebSocket connections on `ws://HOST:PORT/ws`
- HTTP API requests on `http://HOST:PORT/api/*`

### Starting the Client (On-Premise)

#### Method 1: Python Script
```bash
# Connect to server (client ID auto-generated from hostname)
python client.py --server http://YOUR_SERVER_IP:8080

# Connect with custom client ID
python client.py --server http://YOUR_SERVER_IP:8080 --client-id restaurant_downtown
```

#### Method 2: Docker (for testing)
```bash
docker-compose up -d client-example
```

### Triggering File Downloads

#### Method 1: CLI Commands

**List connected clients:**
```bash
python server.py list-clients --server http://localhost:8080
```

**Download a file:**
```bash
python server.py download CLIENT_ID --server http://localhost:8080
```

**Check download status:**
```bash
python server.py status DOWNLOAD_ID --server http://localhost:8080
```

**List all downloads:**
```bash
python server.py list-downloads --server http://localhost:8080
```

#### Method 2: REST API

**List connected clients:**
```bash
curl http://localhost:8080/api/clients
```

**Request file download:**
```bash
curl -X POST http://localhost:8080/api/download \
  -H "Content-Type: application/json" \
  -d '{
    "client_id": "client_restaurant_01",
    "file_path": "$HOME/file_to_download.txt"
  }'
```

**Check download status:**
```bash
curl http://localhost:8080/api/download/DOWNLOAD_ID
```

**List all downloads:**
```bash
curl http://localhost:8080/api/downloads
```

**Health check:**
```bash
curl http://localhost:8080/health
```

## API Reference

### REST API Endpoints

#### `GET /health`
Health check endpoint
- **Response**: `{ "status": "healthy", "connected_clients": 2, "active_downloads": 1 }`

#### `GET /api/clients`
List all connected clients
- **Response**: 
  ```json
  {
    "clients": [
      {"client_id": "client_restaurant_01", "connected": true}
    ],
    "total": 1
  }
  ```

#### `POST /api/download`
Request file download from a client
- **Request Body**:
  ```json
  {
    "client_id": "client_restaurant_01",
    "file_path": "$HOME/file_to_download.txt"
  }
  ```
- **Response**:
  ```json
  {
    "download_id": "uuid-here",
    "client_id": "client_restaurant_01",
    "status": "in_progress",
    "message": "Download request sent to client"
  }
  ```

#### `GET /api/download/{download_id}`
Get status of a specific download
- **Response**:
  ```json
  {
    "download_id": "uuid-here",
    "client_id": "client_restaurant_01",
    "status": "completed",
    "bytes_received": 104857600,
    "received_chunks": 100,
    "started_at": "2025-12-15T10:30:00",
    "completed_at": "2025-12-15T10:32:30"
  }
  ```

#### `GET /api/downloads`
List all downloads
- **Response**:
  ```json
  {
    "downloads": [...],
    "total": 5
  }
  ```

### CLI Commands

```bash
# Server commands
python server.py start-server [OPTIONS]
python server.py list-clients [OPTIONS]
python server.py download CLIENT_ID [OPTIONS]
python server.py status DOWNLOAD_ID [OPTIONS]
python server.py list-downloads [OPTIONS]

# Client command
python client.py [OPTIONS]
```

## Configuration

### Environment Variables

Create a `.env` file based on `.env.example`:

```bash
# Server Configuration
SERVER_HOST=0.0.0.0
SERVER_PORT=8080
DOWNLOAD_DIR=downloads

# Client Configuration
SERVER_URL=http://localhost:8080
CLIENT_ID=client_restaurant_01
```

## Testing

### Generate Test File

On the client machine, create a 100MB test file:

```bash
bash generate_test_file.sh
```

Or manually:
```bash
dd if=/dev/urandom of=$HOME/file_to_download.txt bs=1M count=100
```

### Run Automated Tests

```bash
# Make sure server is running
python server.py start-server &

# In another terminal, start a client
python client.py --server http://localhost:8080 &

# Run test suite
python test_system.py http://localhost:8080
```

### Manual Testing Steps

1. **Start the server:**
   ```bash
   python server.py start-server
   ```

2. **In another terminal, start a client:**
   ```bash
   python client.py --server http://localhost:8080 --client-id test_client
   ```

3. **Verify client connection:**
   ```bash
   python server.py list-clients
   ```

4. **Request a file download:**
   ```bash
   python server.py download test_client
   ```

5. **Monitor the download:**
   Watch the server and client logs for progress updates

6. **Check downloaded file:**
   ```bash
   ls -lh downloads/
   ```

## Production Deployment

### Server Deployment (Cloud)

1. **Deploy to cloud provider** (AWS, GCP, Azure, etc.)

2. **Configure firewall** to allow incoming connections on your chosen port (default: 8080)

3. **Use a process manager** (e.g., systemd, supervisor, or Docker)

4. **Example systemd service** (`/etc/systemd/system/file-download-server.service`):
   ```ini
   [Unit]
   Description=File Download Server
   After=network.target

   [Service]
   Type=simple
   User=www-data
   WorkingDirectory=/opt/file-download-system
   ExecStart=/usr/bin/python3 /opt/file-download-system/server.py start-server --host 0.0.0.0 --port 8080
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```

5. **Enable and start service:**
   ```bash
   sudo systemctl enable file-download-server
   sudo systemctl start file-download-server
   ```

### Client Deployment (On-Premise)

1. **Install Python and dependencies** on each client machine

2. **Create the file to be downloaded:**
   ```bash
   bash generate_test_file.sh
   ```

3. **Configure client** with server URL and unique client ID

4. **Run client as a service** (example systemd service):
   ```ini
   [Unit]
   Description=File Download Client
   After=network.target

   [Service]
   Type=simple
   User=restaurant
   ExecStart=/usr/bin/python3 /opt/file-download-client/client.py --server http://YOUR_SERVER_IP:8080 --client-id restaurant_location_01
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```

### Docker Production Deployment

1. **Update docker-compose.yml** with production settings

2. **Deploy server:**
   ```bash
   docker-compose up -d server
   ```

3. **On each client machine:**
   ```bash
   docker run -d \
     --name file-download-client \
     --restart unless-stopped \
     -e SERVER_URL=http://YOUR_SERVER_IP:8080 \
     -e CLIENT_ID=restaurant_01 \
     -v /home/user:/home/clientuser \
     file-download-client
   ```

## Security Considerations

1. **Use HTTPS/WSS in production**: Deploy behind a reverse proxy (nginx, Apache) with SSL/TLS certificates

2. **Authentication**: Add authentication tokens to WebSocket connections and API calls

3. **Authorization**: Implement access control to restrict which files can be downloaded

4. **Rate Limiting**: Add rate limiting to prevent abuse

5. **File Validation**: Validate file paths to prevent directory traversal attacks

6. **Network Security**: Use VPN or private networks for client-server communication

## Troubleshooting

### Client Can't Connect to Server

- Verify server is running: `curl http://SERVER_IP:8080/health`
- Check firewall rules on server
- Ensure correct server URL in client configuration
- Check server logs for connection attempts

### Download Fails or Stalls

- Check client logs for errors
- Verify file exists at specified path on client
- Ensure client has read permissions for the file
- Check network stability between client and server

### Server Shows No Connected Clients

- Verify client is running and connected
- Check WebSocket connection in server logs
- Ensure client successfully registered (check client logs)

## Architecture Details

### WebSocket Protocol

The system uses a simple JSON-based protocol over WebSocket:

**Client Registration:**
```json
Client -> Server: {"type": "register", "client_id": "restaurant_01"}
Server -> Client: {"type": "registered", "client_id": "restaurant_01", "message": "..."}
```

**Download Request:**
```json
Server -> Client: {"type": "download_request", "download_id": "uuid", "file_path": "..."}
```

**File Transfer:**
```json
Client -> Server: {"type": "file_chunk", "download_id": "uuid", "chunk_number": 0, "data": "base64..."}
Client -> Server: {"type": "file_complete", "download_id": "uuid", "total_size": 104857600}
```

**Error Handling:**
```json
Client -> Server: {"type": "error", "download_id": "uuid", "message": "..."}
```

### File Transfer Process

1. Server receives download request via API/CLI
2. Server sends download request to client via WebSocket
3. Client reads file and splits into 1MB chunks
4. Each chunk is base64-encoded and sent via WebSocket
5. Server reassembles chunks into complete file
6. Client sends completion message
7. Server updates download status

## Performance

- **Transfer Speed**: Limited by network bandwidth and WebSocket overhead (~25% due to base64 encoding)
- **File Size**: Tested with files up to 100MB; can handle larger files
- **Concurrent Downloads**: Supports multiple simultaneous downloads
- **Memory Usage**: Efficient chunking keeps memory usage low (~10-20MB per active download)

## License

This project is provided as-is for educational and commercial purposes.

## Support

For issues or questions, please check:
1. Server logs: Check terminal output or log files
2. Client logs: Check terminal output or log files
3. API responses: Use `curl` with `-v` flag for verbose output

## Future Enhancements

- [ ] Authentication and authorization
- [ ] SSL/TLS support
- [ ] Compression for faster transfers
- [ ] Resume capability for interrupted downloads
- [ ] Web dashboard for monitoring
- [ ] Metrics and monitoring integration
- [ ] Multi-file download support
- [ ] Scheduled downloads
