#!/bin/bash
# Script to generate test file on client machines

# Create 100MB test file
echo "Creating 100MB test file at $HOME/file_to_download.txt..."

# Generate random data
dd if=/dev/urandom of="$HOME/file_to_download.txt" bs=1M count=100

echo "Test file created successfully!"
echo "File location: $HOME/file_to_download.txt"
echo "File size: $(du -h $HOME/file_to_download.txt | cut -f1)"
