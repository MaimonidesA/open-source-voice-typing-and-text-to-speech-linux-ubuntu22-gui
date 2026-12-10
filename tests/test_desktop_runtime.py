import json
from pathlib import Path
import socket
import subprocess
import sys
import threading

import pytest
from desktop_runtime import AudioProcess, LocalSocket, lock_file


def test_local_ipc_requires_token_and_recovers(tmp_path):
    endpoint = tmp_path / "app.sock"
    server = LocalSocket()
    server.bind(endpoint)
    server.listen(3)
    server.settimeout(2)
    data = json.loads(endpoint.read_text())
    received = []

    def serve():
        try:
            server.accept()
        except socket.timeout:
            received.append("rejected")
        connection, _ = server.accept()
        with connection:
            received.append(connection.recv(1024))
            connection.sendall(b'{"ok": true}')

    thread = threading.Thread(target=serve)
    thread.start()
    try:
        with socket.create_connection(("127.0.0.1", data["port"]), timeout=2) as unauthorized:
            unauthorized.sendall(b"0" * 64)
            assert unauthorized.recv(2) == b""
        client = LocalSocket()
        client.settimeout(2)
        client.connect(endpoint)
        client.sendall(b'{"cmd": "status"}')
        assert json.loads(client.recv(1024))["ok"]
        client.close()
        thread.join(3)
        assert received == ["rejected", b'{"cmd": "status"}']
    finally:
        server.close()


def test_spawn_lock_excludes_another_process(tmp_path):
    filename = tmp_path / "spawn.lock"
    code = "from desktop_runtime import lock_file; import sys; f=open(sys.argv[1], 'a+'); lock_file(f)"
    with filename.open("a+") as held:
        lock_file(held)
        assert subprocess.run([sys.executable, "-c", code, str(filename)], capture_output=True).returncode != 0
        lock_file(held, unlock=True)
    assert subprocess.run([sys.executable, "-c", code, str(filename)], capture_output=True).returncode == 0


def test_audio_process_stop_uses_control_pipe():
    code = "import sys; command=sys.stdin.readline(); sys.stderr.write(command); sys.exit(0 if command == 'stop\\n' else 1)"
    process = AudioProcess([sys.executable, "-c", code], stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        process.terminate()
        _, error = process.communicate(timeout=3)
        assert process.returncode == 0
        assert error == "stop\n"
    finally:
        if process.poll() is None:
            process.kill()
