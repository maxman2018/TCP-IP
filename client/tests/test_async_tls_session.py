"""Exercise the teammate's asyncio.start_server architecture with owned TLS."""
import asyncio
import json
from pathlib import Path
import tempfile
import unittest

from client.persistent_transport import PersistentTLSConnection
from security_transport.dev_certificates import generate
from security_transport.tls_server import server_context


class AsyncSessionIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_login_state_belongs_to_one_real_tcp_tls_connection(self):
        done = asyncio.Queue()
        with tempfile.TemporaryDirectory() as tmp:
            ca, cert, key = generate(Path(tmp) / "certs")

            async def handle(reader, writer):
                authenticated = False
                try:
                    while line := await asyncio.wait_for(reader.readline(), 3):
                        req = json.loads(line)
                        if req.get("type") == 1:
                            authenticated = True  # fixture only; not real credentials
                        writer.write(json.dumps({"type": req["type"], "ok": authenticated})
                                     .encode("utf-8") + b"\n")
                        await writer.drain()
                finally:
                    writer.close()
                    try:
                        await writer.wait_closed()
                    except (OSError, ConnectionError):
                        pass
                    done.put_nowait(True)

            listener = await asyncio.start_server(
                handle, "127.0.0.1", 0, ssl=server_context(cert, key),
                ssl_handshake_timeout=3, limit=8192)
            async with listener:
                address = listener.sockets[0].getsockname()
                a = await asyncio.to_thread(PersistentTLSConnection.connect, *address,
                                            ca_file=str(ca), timeout=2)
                try:
                    b = await asyncio.to_thread(PersistentTLSConnection.connect, *address,
                                                ca_file=str(ca), timeout=2)
                    try:
                        self.assertEqual(await asyncio.to_thread(a.request, {"type": 1}),
                                         {"type": 1, "ok": True})
                        self.assertEqual(await asyncio.to_thread(a.request, {"type": 4}),
                                         {"type": 4, "ok": True})
                        self.assertEqual(await asyncio.to_thread(b.request, {"type": 4}),
                                         {"type": 4, "ok": False})
                    finally:
                        b.close()
                finally:
                    a.close()
                await asyncio.wait_for(done.get(), 3)
                await asyncio.wait_for(done.get(), 3)


if __name__ == "__main__":
    unittest.main()
