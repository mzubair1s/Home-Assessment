#!/usr/bin/env python3
"""
Cloud-hosted server that manages WebSocket connections from on-premise clients
and handles file download requests via API or CLI.
"""

import asyncio
import json
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

import aiofiles
from aiohttp import web
from aiohttp import WSMsgType
import click

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Storage for connected clients and ongoing downloads
connected_clients: Dict[str, web.WebSocketResponse] = {}
download_tasks: Dict[str, dict] = {}


class FileDownloadServer:
    def __init__(self, host='0.0.0.0', port=8080, download_dir='downloads'):
        self.host = host
        self.port = port
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(exist_ok=True)
        self.app = web.Application()
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup HTTP and WebSocket routes"""
        self.app.router.add_get('/ws', self.websocket_handler)
        self.app.router.add_get('/api/clients', self.list_clients)
        self.app.router.add_post('/api/download', self.request_download)
        self.app.router.add_get('/api/downloads', self.list_downloads)
        self.app.router.add_get('/api/download/{download_id}', self.get_download_status)
        self.app.router.add_get('/health', self.health_check)
    
    async def health_check(self, request):
        """Health check endpoint"""
        return web.json_response({
            'status': 'healthy',
            'connected_clients': len(connected_clients),
            'active_downloads': len(download_tasks)
        })
    
    async def websocket_handler(self, request):
        """Handle WebSocket connections from clients"""
        ws = web.WebSocketResponse(heartbeat=30)
        await ws.prepare(request)
        
        client_id = None
        
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                        msg_type = data.get('type')
                        
                        if msg_type == 'register':
                            client_id = data.get('client_id')
                            if not client_id:
                                await ws.send_json({
                                    'type': 'error',
                                    'message': 'client_id is required'
                                })
                                continue
                            
                            connected_clients[client_id] = ws
                            logger.info(f"Client {client_id} connected. Total clients: {len(connected_clients)}")
                            
                            await ws.send_json({
                                'type': 'registered',
                                'client_id': client_id,
                                'message': 'Successfully registered'
                            })
                        
                        elif msg_type == 'file_chunk':
                            await self._handle_file_chunk(data)
                        
                        elif msg_type == 'file_complete':
                            await self._handle_file_complete(data)
                        
                        elif msg_type == 'error':
                            await self._handle_client_error(data)
                        
                        elif msg_type == 'ping':
                            await ws.send_json({'type': 'pong'})
                    
                    except json.JSONDecodeError:
                        logger.error(f"Invalid JSON received from client {client_id}")
                        await ws.send_json({
                            'type': 'error',
                            'message': 'Invalid JSON format'
                        })
                
                elif msg.type == WSMsgType.ERROR:
                    logger.error(f'WebSocket error: {ws.exception()}')
        
        finally:
            if client_id and client_id in connected_clients:
                del connected_clients[client_id]
                logger.info(f"Client {client_id} disconnected. Total clients: {len(connected_clients)}")
        
        return ws
    
    async def _handle_file_chunk(self, data):
        """Handle incoming file chunk from client"""
        download_id = data.get('download_id')
        chunk_data = data.get('data')
        chunk_number = data.get('chunk_number')
        
        if not download_id or download_id not in download_tasks:
            logger.error(f"Invalid download_id: {download_id}")
            return
        
        task = download_tasks[download_id]
        task['received_chunks'] += 1
        task['bytes_received'] += len(chunk_data)
        
        # Write chunk to file
        file_path = task['file_path']
        async with aiofiles.open(file_path, 'ab') as f:
            # Decode base64 chunk
            import base64
            chunk_bytes = base64.b64decode(chunk_data)
            await f.write(chunk_bytes)
        
        logger.info(f"Download {download_id}: Received chunk {chunk_number}, "
                   f"Total: {task['bytes_received']} bytes")
    
    async def _handle_file_complete(self, data):
        """Handle file download completion"""
        download_id = data.get('download_id')
        total_size = data.get('total_size')
        
        if download_id not in download_tasks:
            logger.error(f"Invalid download_id: {download_id}")
            return
        
        task = download_tasks[download_id]
        task['status'] = 'completed'
        task['completed_at'] = datetime.now().isoformat()
        task['total_size'] = total_size
        
        logger.info(f"Download {download_id} completed. Size: {total_size} bytes")
    
    async def _handle_client_error(self, data):
        """Handle error reported by client"""
        download_id = data.get('download_id')
        error_message = data.get('message')
        
        if download_id and download_id in download_tasks:
            task = download_tasks[download_id]
            task['status'] = 'failed'
            task['error'] = error_message
            task['completed_at'] = datetime.now().isoformat()
        
        logger.error(f"Client error for download {download_id}: {error_message}")
    
    async def list_clients(self, request):
        """API endpoint to list connected clients"""
        clients = [
            {
                'client_id': client_id,
                'connected': True
            }
            for client_id in connected_clients.keys()
        ]
        
        return web.json_response({
            'clients': clients,
            'total': len(clients)
        })
    
    async def request_download(self, request):
        """API endpoint to request file download from a client"""
        try:
            data = await request.json()
            client_id = data.get('client_id')
            file_path = data.get('file_path', '$HOME/file_to_download.txt')
            
            if not client_id:
                return web.json_response(
                    {'error': 'client_id is required'},
                    status=400
                )
            
            if client_id not in connected_clients:
                return web.json_response(
                    {'error': f'Client {client_id} is not connected'},
                    status=404
                )
            
            # Generate unique download ID
            download_id = str(uuid.uuid4())
            
            # Create download task
            local_filename = f"{client_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_file_to_download.txt"
            local_path = self.download_dir / local_filename
            
            download_tasks[download_id] = {
                'download_id': download_id,
                'client_id': client_id,
                'file_path': str(local_path),
                'remote_path': file_path,
                'status': 'pending',
                'received_chunks': 0,
                'bytes_received': 0,
                'started_at': datetime.now().isoformat(),
                'completed_at': None
            }
            
            # Send download request to client
            ws = connected_clients[client_id]
            await ws.send_json({
                'type': 'download_request',
                'download_id': download_id,
                'file_path': file_path
            })
            
            download_tasks[download_id]['status'] = 'in_progress'
            
            logger.info(f"Download request sent to client {client_id}, download_id: {download_id}")
            
            return web.json_response({
                'download_id': download_id,
                'client_id': client_id,
                'status': 'in_progress',
                'message': 'Download request sent to client'
            })
        
        except Exception as e:
            logger.error(f"Error processing download request: {str(e)}")
            return web.json_response(
                {'error': str(e)},
                status=500
            )
    
    async def list_downloads(self, request):
        """API endpoint to list all downloads"""
        downloads = list(download_tasks.values())
        return web.json_response({
            'downloads': downloads,
            'total': len(downloads)
        })
    
    async def get_download_status(self, request):
        """API endpoint to get status of a specific download"""
        download_id = request.match_info['download_id']
        
        if download_id not in download_tasks:
            return web.json_response(
                {'error': 'Download not found'},
                status=404
            )
        
        return web.json_response(download_tasks[download_id])
    
    def run(self):
        """Start the server"""
        logger.info(f"Starting server on {self.host}:{self.port}")
        web.run_app(self.app, host=self.host, port=self.port)


# CLI Commands
@click.group()
def cli():
    """File Download System CLI"""
    pass


@cli.command()
@click.option('--host', default='0.0.0.0', help='Server host')
@click.option('--port', default=8080, help='Server port')
@click.option('--download-dir', default='downloads', help='Directory to store downloads')
def start_server(host, port, download_dir):
    """Start the file download server"""
    server = FileDownloadServer(host=host, port=port, download_dir=download_dir)
    server.run()


@cli.command()
@click.argument('client_id')
@click.option('--server', default='http://localhost:8080', help='Server URL')
@click.option('--file-path', default='$HOME/file_to_download.txt', help='Remote file path')
def download(client_id, server, file_path):
    """Request a file download from a client"""
    import requests
    
    try:
        response = requests.post(
            f'{server}/api/download',
            json={
                'client_id': client_id,
                'file_path': file_path
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            click.echo(f"✓ Download initiated successfully")
            click.echo(f"  Download ID: {data['download_id']}")
            click.echo(f"  Client ID: {data['client_id']}")
            click.echo(f"  Status: {data['status']}")
        else:
            click.echo(f"✗ Error: {response.json().get('error', 'Unknown error')}", err=True)
            
    except Exception as e:
        click.echo(f"✗ Failed to connect to server: {str(e)}", err=True)


@cli.command()
@click.option('--server', default='http://localhost:8080', help='Server URL')
def list_clients(server):
    """List all connected clients"""
    import requests
    
    try:
        response = requests.get(f'{server}/api/clients')
        
        if response.status_code == 200:
            data = response.json()
            click.echo(f"Connected Clients ({data['total']}):")
            for client in data['clients']:
                click.echo(f"  • {client['client_id']}")
        else:
            click.echo(f"✗ Error: {response.text}", err=True)
            
    except Exception as e:
        click.echo(f"✗ Failed to connect to server: {str(e)}", err=True)


@cli.command()
@click.argument('download_id')
@click.option('--server', default='http://localhost:8080', help='Server URL')
def status(download_id, server):
    """Check status of a download"""
    import requests
    
    try:
        response = requests.get(f'{server}/api/download/{download_id}')
        
        if response.status_code == 200:
            data = response.json()
            click.echo(f"Download Status:")
            click.echo(f"  ID: {data['download_id']}")
            click.echo(f"  Client: {data['client_id']}")
            click.echo(f"  Status: {data['status']}")
            click.echo(f"  Bytes Received: {data['bytes_received']}")
            click.echo(f"  Chunks Received: {data['received_chunks']}")
            click.echo(f"  Started: {data['started_at']}")
            if data['completed_at']:
                click.echo(f"  Completed: {data['completed_at']}")
        else:
            click.echo(f"✗ Error: {response.json().get('error', 'Unknown error')}", err=True)
            
    except Exception as e:
        click.echo(f"✗ Failed to connect to server: {str(e)}", err=True)


@cli.command()
@click.option('--server', default='http://localhost:8080', help='Server URL')
def list_downloads(server):
    """List all downloads"""
    import requests
    
    try:
        response = requests.get(f'{server}/api/downloads')
        
        if response.status_code == 200:
            data = response.json()
            click.echo(f"Downloads ({data['total']}):")
            for download in data['downloads']:
                click.echo(f"\n  ID: {download['download_id']}")
                click.echo(f"  Client: {download['client_id']}")
                click.echo(f"  Status: {download['status']}")
                click.echo(f"  Bytes: {download['bytes_received']}")
        else:
            click.echo(f"✗ Error: {response.text}", err=True)
            
    except Exception as e:
        click.echo(f"✗ Failed to connect to server: {str(e)}", err=True)


if __name__ == '__main__':
    cli()
