import socket
import threading
import http.client
import ssl
from urllib.parse import urlparse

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

def forward_http(request_bytes: bytes) -> bytes:
    try:
        headers, body = request_bytes.split(b"\r\n\r\n", 1)
    except ValueError:
        headers, body = request_bytes, b''

    lines = headers.split(b"\r\n")
    request_line = lines[0].decode()
    method, url, version = request_line.split(" ")

    parsed = urlparse(url if url.startswith("http") else "http://" + url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)

    if parsed.scheme == "https":
        conn = http.client.HTTPSConnection(parsed.hostname, port, context=ssl._create_unverified_context())
    else:
        conn = http.client.HTTPConnection(parsed.hostname, port)

    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query

    hdrs = {}
    for line in lines[1:]:
        if b":" in line:
            k, v = line.split(b":", 1)
            hdrs[k.decode().strip()] = v.decode().strip()

    conn.request(method, path, body=body, headers=hdrs)
    resp = conn.getresponse()
    resp_bytes = f"HTTP/1.1 {resp.status} {resp.reason}\r\n".encode()
    for k, v in resp.getheaders():
        resp_bytes += f"{k}: {v}\r\n".encode()
    resp_bytes += b"\r\n" + resp.read()
    conn.close()
    return resp_bytes

def handle_connect(sock, stream_id, payload):
    request_line = payload.split(b"\r\n", 1)[0].decode()
    _, target, _ = request_line.split(" ")
    host, port = target.split(":")
    port = int(port)
    try:
        remote_sock = socket.create_connection((host, port))
        response = b"HTTP/1.1 200 Connection Established\r\n\r\n"
        send_message(sock, 1, stream_id, response)

        def forward(src, dst):
            try:
                while True:
                    data = src.recv(4096)
                    if not data:
                        break
                    dst.sendall(data)
            except Exception:
                pass
            finally:
                src.close()
                dst.close()

        threading.Thread(target=forward, args=(sock, remote_sock), daemon=True).start()
        threading.Thread(target=forward, args=(remote_sock, sock), daemon=True).start()
    except Exception as e:
        resp = f"HTTP/1.1 502 Bad Gateway\r\n\r\n{e}".encode()
        send_message(sock, 1, stream_id, resp)

def handle_ship(sock):
    while True:
        try:
            msg_type, stream_id, payload = read_message(sock)
        except Exception:
            break

        if msg_type == 0:
            if payload.startswith(b"CONNECT"):
                handle_connect(sock, stream_id, payload)
            else:
                try:
                    resp_bytes = forward_http(payload)
                except Exception as e:
                    resp_bytes = f"HTTP/1.1 502 Bad Gateway\r\n\r\n{e}".encode()
                send_message(sock, 1, stream_id, resp_bytes)

def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("0.0.0.0", 9999))
    srv.listen(1)
    print("Offshore proxy listening on port 9999...")
    while True:
        conn, addr = srv.accept()
        print("Ship connected:", addr)
        threading.Thread(target=handle_ship, args=(conn,), daemon=True).start()

if __name__ == "__main__":
    main()
