"""Launch isolated acceptance services without replacing production ports or data."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import urllib.request
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-root', type=Path, default=Path('var/refinement-acceptance'))
    parser.add_argument('--allow-model-calls', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    data = args.data_root.resolve()
    if not (data / 'registry.sqlite3').exists():
        parser.error('Create an isolated SQLite backup and copy its assets first')
    if data == (root / 'cook-code-v2/var/graph-demo').resolve():
        parser.error('This launcher is only for isolated copies')
    logs = root / 'var/refinement-acceptance-logs'
    logs.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(COOKING_DATA_ROOT=str(data), CKBMS_DATA_ROOT=str(data), COOKING_PROJECT_ROOT=str(root / 'cook-code-v2'),
               PYTHONPATH=os.pathsep.join(str(root / p) for p in ('cook-data-core/src', 'cook-code-v2/src', 'cook-database')))
    commands = [
        ('expert-api', 19003, [sys.executable, '-m', 'uvicorn', 'apps.api.main:app', '--host', '127.0.0.1', '--port', '19003'], root / 'cook-code-v2', {}),
        ('management-api', 19004, [sys.executable, '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', '19004'], root / 'cook-database', {}),
        ('expert-ui', 15273, ['npm.cmd', 'run', 'dev', '--', '--host', '127.0.0.1', '--port', '15273', '--strictPort', '--bypass-lock'], root / 'cook-code-v2/frontend', {'VITE_API_TARGET': 'http://127.0.0.1:19003'}),
        ('management-ui', 15274, ['npm.cmd', 'run', 'dev', '--', '--host', '127.0.0.1', '--port', '15274', '--strictPort'], root / 'cook-database', {'CKBMS_BACKEND_URL': 'http://127.0.0.1:19004'}),
        ('refinement-worker', None, [sys.executable, '-m', 'cooking.recipes.refinement_worker', '--data-root', str(data), '--allow-model-calls' if args.allow_model_calls else '--watch-only'], root, {}),
    ]
    previous = json.loads((logs / 'processes.json').read_text('utf-8'))['services'] if (logs / 'processes.json').exists() else []
    running = list(previous)
    for name, port, command, cwd, additions in commands:
        if port is None:
            active = False
            for item in previous:
                if item['service'] == name:
                    try:
                        check = subprocess.run(['tasklist', '/FI', f"PID eq {item['pid']}", '/FO', 'CSV', '/NH'], capture_output=True, text=True)
                        active = str(item['pid']) in check.stdout
                    except (OSError, subprocess.SubprocessError):
                        pass
            if active:
                print(name + ': keeping existing owned worker')
                continue
        if port:
            import socket
            with socket.socket() as sock:
                if sock.connect_ex(('127.0.0.1', port)) == 0:
                    print(f'{name}: port {port} already in use; leaving existing process untouched')
                    continue
        stdout = (logs / (name + '.stdout.log')).open('a', encoding='utf-8')
        stderr = (logs / (name + '.stderr.log')).open('a', encoding='utf-8')
        process = subprocess.Popen(command, cwd=cwd, env={**env, **additions}, stdout=stdout, stderr=stderr,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        running.append({'service': name, 'pid': process.pid, 'port': port})
    (logs / 'processes.json').write_text(json.dumps({'data_root': str(data), 'model_calls_enabled': args.allow_model_calls, 'services': running}, indent=2), 'utf-8')
    time.sleep(5)
    for port in (19003, 19004, 15273, 15274):
        url = f'http://127.0.0.1:{port}' + ('/api/health' if port < 20000 and port > 18000 else '/')
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                print(port, response.status)
        except Exception as exc:
            print(port, type(exc).__name__)
    print('Data:', data)
    print('Logs:', logs)


if __name__ == '__main__':
    main()
