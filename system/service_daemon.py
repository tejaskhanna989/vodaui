#!/usr/bin/env python3
"""VodaUI local service daemon (Unix socket JSON IPC)."""
from __future__ import annotations
import argparse, json, os, signal, socket, threading, traceback
from pathlib import Path
from system.vodaui_core import SettingsStore, ButtonMapService
from system.services.notifications import NotificationService
from system.services.power import PowerService
from system.services.apps import AppLifecycleService
from apps.catalog import BUILTIN_APPS

class Daemon:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.settings = SettingsStore(data_dir / 'settings.json')
        self.buttons = ButtonMapService(self.settings)
        self.notifications = NotificationService()
        self.power = PowerService()
        self.apps = AppLifecycleService()
        for m in BUILTIN_APPS: self.apps.install_builtin(m)

    def handle(self, req: dict) -> dict:
        m = req.get('method')
        p = req.get('params') or {}
        if m == 'health': return {'ok': True, 'result': {'status':'ok'}}
        if m == 'settings.get': return {'ok': True, 'result': self.settings.get(p['section'], p.get('key'))}
        if m == 'settings.set': self.settings.set(p['section'], p['key'], p['value']); return {'ok': True, 'result': True}
        if m == 'settings.all': return {'ok': True, 'result': self.settings.data}
        if m == 'buttons.mapping': return {'ok': True, 'result': self.buttons.mapping()}
        if m == 'buttons.remap': self.buttons.remap(p['button'], p['action']); return {'ok': True, 'result': self.buttons.mapping()}
        if m == 'buttons.reset': self.buttons.reset_defaults(); return {'ok': True, 'result': self.buttons.mapping()}
        if m == 'buttons.inventory': return {'ok': True, 'result': self.buttons.inventory()}
        if m == 'notifications.push': n=self.notifications.push(p['app_id'],p['title'],p.get('body','')); return {'ok':True,'result':n.__dict__}
        if m == 'notifications.list': return {'ok':True,'result':[n.__dict__ for n in self.notifications.list()]}
        if m == 'notifications.dismiss': return {'ok':True,'result':self.notifications.dismiss(int(p['id']))}
        if m == 'notifications.clear': self.notifications.clear(); return {'ok':True,'result':True}
        if m == 'power.menu': return {'ok':True,'result':self.power.menu_actions()}
        if m == 'power.action': return {'ok':True,'result':self.power.perform(p['action'])}
        if m == 'power.state': return {'ok':True,'result':{'screen_on':self.power.screen_on,'last_action':self.power.last_action}}
        if m == 'apps.list': return {'ok':True,'result':[a.__dict__ for a in self.apps.list_apps()]}
        if m == 'apps.launch': a=self.apps.launch(p['app_id']); return {'ok':True,'result':a.__dict__}
        if m == 'apps.recent': return {'ok':True,'result':[a.__dict__ for a in self.apps.recent()]}
        if m == 'apps.close': self.apps.close(p['app_id']); return {'ok':True,'result':True}
        raise ValueError(f"Unknown method: {m}")


def serve(sock_path: Path, data_dir: Path):
    daemon = Daemon(data_dir)
    if sock_path.exists(): sock_path.unlink()
    sock_path.parent.mkdir(parents=True, exist_ok=True)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(sock_path))
    os.chmod(sock_path, 0o600)
    srv.listen(16)
    srv.settimeout(1.0)
    stop = {'v': False}
    def handler(sig,frm): stop['v']=True
    signal.signal(signal.SIGTERM, handler)
    signal.signal(signal.SIGINT, handler)
    print(json.dumps({'status':'listening','socket':str(sock_path)}), flush=True)
    while not stop['v']:
        try:
            conn, _ = srv.accept()
        except socket.timeout:
            continue
        with conn:
            conn.settimeout(2.0)
            try:
                data = b''
                while not data.endswith(b'\n'):
                    chunk = conn.recv(65536)
                    if not chunk: break
                    data += chunk
                    if len(data) > 1024*1024: break
                req = json.loads(data.decode('utf-8'))
                res = daemon.handle(req)
            except Exception as e:
                res = {'ok': False, 'error': str(e)}
            conn.sendall((json.dumps(res) + '\n').encode('utf-8'))
    srv.close()
    try: sock_path.unlink()
    except FileNotFoundError: pass

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--socket', required=True)
    ap.add_argument('--data-dir', required=True)
    args = ap.parse_args()
    serve(Path(args.socket), Path(args.data_dir))
