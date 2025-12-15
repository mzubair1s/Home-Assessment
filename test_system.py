#!/usr/bin/env python3
"""
Quick test script to verify the file download system
"""

import asyncio
import sys
import time
import requests


def test_server_health(server_url):
    """Test if server is healthy"""
    print(f"🔍 Checking server health at {server_url}...")
    try:
        response = requests.get(f"{server_url}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✓ Server is healthy")
            print(f"  Connected clients: {data['connected_clients']}")
            print(f"  Active downloads: {data['active_downloads']}")
            return True
        else:
            print(f"✗ Server returned status {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Failed to connect: {str(e)}")
        return False


def test_list_clients(server_url):
    """Test listing connected clients"""
    print(f"\n🔍 Listing connected clients...")
    try:
        response = requests.get(f"{server_url}/api/clients", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✓ Found {data['total']} connected client(s)")
            for client in data['clients']:
                print(f"  • {client['client_id']}")
            return data['clients']
        else:
            print(f"✗ Failed to list clients: {response.text}")
            return []
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return []


def test_download_file(server_url, client_id):
    """Test downloading a file from a client"""
    print(f"\n🔍 Requesting file download from {client_id}...")
    try:
        response = requests.post(
            f"{server_url}/api/download",
            json={
                'client_id': client_id,
                'file_path': '$HOME/file_to_download.txt'
            },
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            download_id = data['download_id']
            print(f"✓ Download initiated")
            print(f"  Download ID: {download_id}")
            
            # Monitor progress
            print(f"\n🔍 Monitoring download progress...")
            for i in range(30):  # Monitor for up to 30 seconds
                time.sleep(1)
                status_response = requests.get(
                    f"{server_url}/api/download/{download_id}",
                    timeout=5
                )
                
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    status = status_data['status']
                    bytes_received = status_data['bytes_received']
                    
                    print(f"  Status: {status}, Bytes: {bytes_received:,}", end='\r')
                    
                    if status == 'completed':
                        print(f"\n✓ Download completed!")
                        print(f"  Total size: {bytes_received:,} bytes")
                        print(f"  File saved to: {status_data['file_path']}")
                        return True
                    elif status == 'failed':
                        print(f"\n✗ Download failed: {status_data.get('error')}")
                        return False
            
            print(f"\n⚠ Download still in progress after 30 seconds")
            return False
        else:
            print(f"✗ Failed to initiate download: {response.json().get('error')}")
            return False
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def main():
    server_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
    
    print("=" * 60)
    print("File Download System - Test Suite")
    print("=" * 60)
    
    # Test 1: Server health
    if not test_server_health(server_url):
        print("\n❌ Server health check failed. Is the server running?")
        return 1
    
    # Test 2: List clients
    clients = test_list_clients(server_url)
    if not clients:
        print("\n⚠ No clients connected. Start a client with:")
        print(f"  python client.py --server {server_url}")
        return 1
    
    # Test 3: Download file
    client_id = clients[0]['client_id']
    if test_download_file(server_url, client_id):
        print("\n" + "=" * 60)
        print("✅ All tests passed!")
        print("=" * 60)
        return 0
    else:
        print("\n" + "=" * 60)
        print("❌ Some tests failed")
        print("=" * 60)
        return 1


if __name__ == '__main__':
    sys.exit(main())
