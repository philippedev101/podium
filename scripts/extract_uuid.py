#!/usr/bin/env python3
import json
import sys
from pathlib import Path

if len(sys.argv) < 2:
    print("Usage: python extract_uuid.py <path_to_metadata.json>", file=sys.stderr)
    sys.exit(1)

metadata_file = Path(sys.argv[1])
try:
    with metadata_file.open('r', encoding='utf-8') as f:
        data = json.load(f)
    uuid = data.get('uuid')
    if not uuid:
        raise ValueError("'uuid' field not found in metadata.json")
    print(uuid, end='')
except Exception as e:
    print(f"Error reading UUID: {e}", file=sys.stderr)
    sys.exit(1)
