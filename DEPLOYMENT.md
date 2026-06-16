# Server Deployment with Docker

This guide deploys the full stack on a Linux server (Ubuntu 22.04/24.04 recommended).

## Architecture on the server

```
Internet / VPN
      │
      ▼
┌─────────────────────────────────────────┐
│  Server (Docker)                        │
│                                         │
│  frontend (nginx:80)  ──►  users       │
│       │ /api  /ws                       │
│       ▼                                 │
│  backend (FastAPI:8000)                │
│       │         │                       │
│       ▼         ▼                       │
│  postgres    redis                      │
│  (internal)  (internal)                 │
└─────────────────────────────────────────┘
      │
      ▼ (must be reachable from server)
  SAP HANA + EarthLink APIs (DEV/QAS)
```

Only the **frontend** port (default `80`) is exposed. Postgres and Redis stay on the internal Docker network.

---

## 1. Prepare the server

### Install Docker

```bash
# Ubuntu — official Docker install
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Allow your user to run docker without sudo (log out/in after)
sudo usermod -aG docker $USER
```

Verify:

```bash
docker --version
docker compose version
```

### Network access (important)

The server must reach:

| Target | Purpose |
|--------|---------|
| SAP HANA (`10.4.x.x`) | Contract lookup |
| EarthLink OAuth/APIs | Onboard, topup, plan operations |

Usually this means the server is on the **corporate VPN** or the same internal network as your laptop.

### Open firewall port

```bash
# If using ufw — allow HTTP (and HTTPS if you add TLS later)
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp   # optional, for HTTPS
sudo ufw enable
```

---

## 2. Copy the project to the server

From your PC:

```bash
# Option A: git clone (if repo is on GitHub/GitLab)
ssh user@YOUR_SERVER_IP
git clone <your-repo-url> earthlink-platform
cd earthlink-platform

# Option B: copy folder with scp
scp -r "EaLink Cusomer onboard" user@YOUR_SERVER_IP:~/earthlink-platform
```

---

## 3. Configure production environment

On the server:

```bash
cd ~/earthlink-platform
cp .env.production.example .env.production
nano .env.production   # or vim
```

Set at minimum:

```env
POSTGRES_PASSWORD=<strong-random-password>
JWT_SECRET=<long-random-string>
ADMIN_PASSWORD=<strong-admin-password>
CORS_ORIGINS=http://YOUR_SERVER_IP
HTTP_PORT=80
```

Generate secrets:

```bash
openssl rand -hex 32    # use for JWT_SECRET
openssl rand -hex 16    # use for POSTGRES_PASSWORD
```

---

## 4. Build and start

```bash
cd ~/earthlink-platform
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

First build takes a few minutes (downloads images, builds frontend + backend).

Check status:

```bash
docker compose -f docker-compose.prod.yml ps
```

All services should be **Up** and postgres/redis **healthy**.

View logs:

```bash
docker compose -f docker-compose.prod.yml logs -f backend
docker compose -f docker-compose.prod.yml logs -f frontend
```

---

## 5. Access the app

Open in browser:

```
http://YOUR_SERVER_IP
```

Login with `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `.env.production`.

API docs (if needed): backend is internal only; use nginx proxy at `/api` or temporarily expose backend port for debugging.

---

## 6. Common operations

```bash
# Stop everything
docker compose -f docker-compose.prod.yml down

# Stop but keep database data
docker compose -f docker-compose.prod.yml stop

# Restart after code update
git pull
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build

# View resource usage
docker stats

# Backup PostgreSQL
docker exec earthlink_postgres pg_dump -U earthlink earthlink_platform > backup_$(date +%Y%m%d).sql
```

---

## 7. HTTPS (recommended for production)

Put **nginx** or **Caddy** on the host in front of Docker, or use a reverse proxy container.

Simple option with Caddy on the host:

```bash
sudo apt install -y caddy
```

`/etc/caddy/Caddyfile`:

```
ealink.yourcompany.com {
    reverse_proxy localhost:80
}
```

Point DNS to the server IP, then `sudo systemctl reload caddy`.

Update `CORS_ORIGINS` in `.env.production` to `https://ealink.yourcompany.com` and rebuild backend.

---

## 8. Local dev vs server

| | Local (your PC) | Server (production) |
|--|-----------------|---------------------|
| Compose file | `docker-compose.yml` | `docker-compose.prod.yml` |
| Postgres | `localhost:5432` | internal `postgres:5432` |
| Redis | `localhost:6380` | internal `redis:6379` |
| Backend | `uvicorn --reload` | Docker container |
| Frontend | Vite dev `:5173` | nginx `:80` |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Connection refused` to Postgres | Wait for healthcheck; check `docker compose ps` |
| Frontend loads but API fails | `docker compose logs backend`; check `CORS_ORIGINS` |
| WebSocket disconnects | Ensure nginx `/ws/` proxy is used (production Dockerfile includes this) |
| HANA timeout | Server not on VPN / firewall blocking `10.4.x.x` |
| `REQUIRE_POSTGRES` error | Postgres container not healthy; check password in `.env.production` |

---

## Optional: SAP HANA driver on server

If HANA integration is required inside the backend container, uncomment `hdbcli` in `backend/requirements.txt` and rebuild. The SAP client may need extra system libraries — test on the target server OS first.
