# Ship ⇄ Offshore Proxy System (with HTTPS tunneling)

## Run locally

### Offshore server
```bash
cd server
python offshore_server.py
```

### Ship proxy
```bash
cd client
python ship_proxy.py localhost 9999 8080
```

### Test with curl
```bash
curl -x http://localhost:8080 http://httpforever.com/
curl -x http://localhost:8080 https://example.com/
```

## Run with Docker

### Build images
```bash
docker build -t offshore-proxy ./server
docker build -t ship-proxy ./client
```

### Run containers
```bash
docker run -p 9999:9999 offshore-proxy
docker run -p 8080:8080 ship-proxy
```

### Test again with curl
```bash
curl -x http://localhost:8080 http://httpforever.com/
curl -x http://localhost:8080 https://example.com/
```
