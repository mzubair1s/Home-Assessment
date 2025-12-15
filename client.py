#!/usr/bin/env python3
"""
On-premise client that maintains a WebSocket connection to the server
and responds to file download requests.
"""

import asyncio
import base64
import json
import logging
import os
import socket
from pathlib import Path

import aiofiles
import aiohttp
import click

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Chunk size for file transfer (1MB)
CHUNK_SIZE = 1024 * 1024


class FileDownloadClient:
    def __init__(self, server_url, client_id=None):
        self.server_url = server_url
        self.client_id = client_id or self._generate_client_id()
        self.ws = None
        self.session = None
        self.running = False
    
    def _generate_client_id(self):
        """Generate a unique client ID based on hostname"""
        hostname = socket.gethostname()
        return f"client_{hostname}"
    
    async def connect(self):
        """Establish WebSocket connection to server"""
        ws_url = self.server_url.replace('http://', 'ws://').replace('https://', 'wss://')
        ws_url = f"{ws_url}/ws"
        
        self.session = aiohttp.ClientSession()
        
        try:
            self.ws = await self.session.ws_connect(ws_url)
            logger.info(f"Connected to server at {ws_url}")
            
            # Register with server
            await self.ws.send_json({
                'type': 'register',
                'client_id': self.client_id
            })
            
            # Wait for registration confirmation
            msg = await self.ws.receive()
            if msg.type == aiohttp.WSMsgType.TEXT:
                data = json.loads(msg.data)
                if data.get('type') == 'registered':
                    logger.info(f"Successfully registered as {self.client_id}")
                    return True
                else:
                    logger.error(f"Registration failed: {data.get('message')}")
                    return False
            
        except Exception as e:
            logger.error(f"Failed to connect to server: {str(e)}")
            if self.session:
                await self.session.close()
            return False
    
    async def handle_download_request(self, data):
        """Handle file download request from server"""
        download_id = data.get('download_id')
        file_path = data.get('file_path')
        
        logger.info(f"Received download request for {file_path} (ID: {download_id})")
        
        # Expand environment variables in path
        file_path = os.path.expandvars(file_path)
        file_path = os.path.expanduser(file_path)
        
        try:
            # Check if file exists
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File not found: {file_path}")
            
            # Get file size
            file_size = os.path.getsize(file_path)
            logger.info(f"File size: {file_size} bytes")
            
            # Send file in chunks
            chunk_number = 0
            bytes_sent = 0
            
            async with aiofiles.open(file_path, 'rb') as f:
                while True:
                    chunk = await f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    
                    # Encode chunk in base64 for JSON transmission
                    chunk_b64 = base64.b64encode(chunk).decode('utf-8')
                    
                    await self.ws.send_json({
                        'type': 'file_chunk',
                        'download_id': download_id,
                        'chunk_number': chunk_number,
                        'data': chunk_b64
                    })
                    
                    chunk_number += 1
                    bytes_sent += len(chunk)
                    
                    # Log progress
                    progress = (bytes_sent / file_size) * 100
                    logger.info(f"Progress: {progress:.1f}% ({bytes_sent}/{file_size} bytes)")
            
            # Send completion message
            await self.ws.send_json({
                'type': 'file_complete',
                'download_id': download_id,
                'total_size': file_size,
                'total_chunks': chunk_number
            })
            
            logger.info(f"File transfer completed: {file_path}")
        
        except Exception as e:
            logger.error(f"Error during file transfer: {str(e)}")
            await self.ws.send_json({
                'type': 'error',
                'download_id': download_id,
                'message': str(e)
            })
    
    async def listen(self):
        """Listen for messages from server"""
        self.running = True
        
        try:
            async for msg in self.ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                        msg_type = data.get('type')
                        
                        if msg_type == 'download_request':
                            # Handle download request in background
                            asyncio.create_task(self.handle_download_request(data))
                        
                        elif msg_type == 'pong':
                            logger.debug("Received pong from server")
                        
                        else:
                            logger.warning(f"Unknown message type: {msg_type}")
                    
                    except json.JSONDecodeError:
                        logger.error("Received invalid JSON from server")
                
                elif msg.type == aiohttp.WSMsgType.CLOSED:
                    logger.warning("WebSocket connection closed by server")
                    break
                
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    logger.error(f"WebSocket error: {self.ws.exception()}")
                    break
        
        except Exception as e:
            logger.error(f"Error in message loop: {str(e)}")
        
        finally:
            self.running = False
    
    async def send_heartbeat(self):
        """Send periodic heartbeat to server"""
        while self.running:
            try:
                await asyncio.sleep(30)
                if self.ws and not self.ws.closed:
                    await self.ws.send_json({'type': 'ping'})
            except Exception as e:
                logger.error(f"Error sending heartbeat: {str(e)}")
                break
    
    async def run(self):
        """Run the client"""
        while True:
            try:
                if await self.connect():
                    # Start heartbeat task
                    heartbeat_task = asyncio.create_task(self.send_heartbeat())
                    
                    # Listen for messages
                    await self.listen()
                    
                    # Cancel heartbeat task
                    heartbeat_task.cancel()
                    try:
                        await heartbeat_task
                    except asyncio.CancelledError:
                        pass
                
                logger.info("Disconnected from server. Reconnecting in 5 seconds...")
                await asyncio.sleep(5)
            
            except KeyboardInterrupt:
                logger.info("Shutting down client...")
                break
            
            except Exception as e:
                logger.error(f"Unexpected error: {str(e)}")
                await asyncio.sleep(5)
            
            finally:
                if self.ws and not self.ws.closed:
                    await self.ws.close()
                if self.session and not self.session.closed:
                    await self.session.close()


@click.command()
@click.option('--server', default='http://localhost:8080', help='Server URL')
@click.option('--client-id', default=None, help='Client ID (auto-generated if not provided)')
def main(server, client_id):
    """Start the file download client"""
    client = FileDownloadClient(server_url=server, client_id=client_id)
    
    try:
        asyncio.run(client.run())
    except KeyboardInterrupt:
        logger.info("Client stopped by user")


if __name__ == '__main__':
    main()
