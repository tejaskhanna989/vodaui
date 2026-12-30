#!/usr/bin/env python3
import argparse, json, socket
from pathlib import Path

def call(sock_path, method, params=None, timeout=2.0):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    s.connect(str(sock_path))
    s.sendall((json.dumps({'method': method, 'params': params or {}}) + '\n').encode())
    data=b''
    while not data.endswith(b'\n'):
        chunk=s.recv(65536)
        if not chunk: break
        data += chunk
    s.close()
    return json.loads(data.decode())

if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--socket', required=True)
    ap.add_argument('--method', required=True)
    ap.add_argument('--params', default='{}')
    args=ap.parse_args()
    print(json.dumps(call(args.socket, args.method, json.loads(args.params))))
