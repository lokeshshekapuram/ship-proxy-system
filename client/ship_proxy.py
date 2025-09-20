import socket
import threading
import queue
from http.server import BaseHTTPRequestHandler, HTTPServer
import sys

def recv_all(sock, n):
    buf = b''
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("socket closed")
        buf += chunk
    return buf

def send_message(sock, msg_type, stream_id, payload: bytes):
    header = len(payload).to_bytes(4, 'big') + bytes([msg_type]) + stream_id.to_bytes(4, 'big')
    sock.sendall(header + payload)

def read_message(sock):
    hdr = recv_all(sock, 9)
    length = int.from_bytes(hdr[:4], 'big')
    msg_type = hdr[4]
    stream_id = int.from_bytes(hdr[5:9], 'big')
    payload = recv_all(sock, length) if length > 0 else b''
    return msg_type, stream_id, payload

task_queue = queue.Queue()
responses = {}
tcp_sock = None
stream_counter = 1
lock = threading.Lock()

def tcp_worker(offshore_host, offshore_port):
    global tcp_sock
    tcp_sock = socket.create_connection((offshore_host, offshore_port))
    print("Connected to offshore proxy")
    while True:
        stream_id, req_bytes = task_queue.get()
        send_message(tcp_sock, 0, stream_id, req_bytes)
        msg_type, sid, resp_bytes = read_message(tcp_sock)
        responses[sid] = resp_bytes

class ProxyHandler(BaseHTTPRequestHandler):
    def _handle_request(self):
        global stream_counter
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b""
        raw = f"{self.command} {self.path} {self.request_version}\r\n".encode()
        for k, v in self.headers.items():
            raw += f"{k}: {v}\r\n".encode()
        raw += b"\r\n" + body
        with lock:
            stream_id = stream_counter
            stream_counter += 1
        task_queue.put((stream_id, raw))
        while stream_id not in responses:
            pass
        resp = responses.pop(stream_id)
        self.connection.sendall(resp)

    def do_GET(self): self._handle_request()
    def do_POST(self): self._handle_request()
    def do_PUT(self): self._handle_request()
    def do_DELETE(self): self._handle_request()
    def do_CONNECT(self): self._handle_request()

def run(listen_port, offshore_host, offshore_port):
    threading.Thread(target=tcp_worker, args=(offshore_host, offshore_port), daemon=True).start()
    srv = HTTPServer(("0.0.0.0", listen_port), ProxyHandler)
    print(f"Ship proxy listening on {listen_port}")
    srv.serve_forever()

if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "localhost"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9999
    listen = int(sys.argv[3]) if len(sys.argv) > 3 else 8080
    run(listen, host, port)
