# Deployment

The live app runs on one Ubuntu server with Docker Compose. Caddy receives all traffic on ports 80
and 443 and gets the HTTPS certificate by itself. The database, API and web app ports stay closed.

| Address | Goes to |
|---|---|
| `https://<address>/api/...` | FastAPI (`backend`), without the `/api` prefix |
| `https://<address>/...` | Next.js (`frontend`) |

| File | Purpose |
|---|---|
| `docker-compose.prod.yml` | Adds Caddy and closes the other ports |
| `deploy/Caddyfile` | The two routes above |
| `deploy/deploy.sh` | Builds, starts, updates the catalog, cleans up old images |
| `.github/workflows/deploy.yml` | Runs `deploy.sh` after CI passes on `main` |

## First launch

The server needs 2 CPUs, 4 GB of memory, and ports 22, 80 and 443 open. Port 22 stays open to
everyone because GitHub Actions connects from changing addresses; sign-in is by key only.

**1. Install Docker and add swap** (building needs more than 4 GB for a moment):

```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 docker-buildx git
sudo usermod -aG docker "$USER"
echo '{"log-driver": "json-file", "log-opts": {"max-size": "10m", "max-file": "3"}}' | sudo tee /etc/docker/daemon.json
sudo systemctl restart docker
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Sign out and in again, so the `docker` group applies.

**2. Get the code and create the settings file:**

```bash
git clone https://github.com/wekalop/Nu-UniMind.git ~/unimind && cd ~/unimind
cp .env.production.example .env.production && chmod 600 .env.production
nano .env.production
```

| Setting | Value |
|---|---|
| `SITE_ADDRESS` | The address only, without `https://` |
| `NEXT_PUBLIC_API_URL` | `https://<address>/api` |
| `CORS_ORIGINS` | `https://<address>` |
| `POSTGRES_PASSWORD` | New: `openssl rand -hex 24`. Put the same value inside `DATABASE_URL` |
| `JWT_SECRET` | New: `openssl rand -hex 48` |
| `ADMIN_PASSWORD` | New and long, or empty to turn the admin pages off. Sign-in attempts are not limited |
| `SMTP_*` | Required: without them nobody can register |
| `LLM_API_KEY` | The Gemini key |
| `VECTOR_DB_URL`, `VECTOR_DB_API_KEY`, `VECTOR_DB_COLLECTION` | The hosted Vector DB. Left empty, the assistants find no documents |

Set the database password before the first start. PostgreSQL keeps the first one it was given.

**3. Start it:**

```bash
bash deploy/deploy.sh
```

Then open `https://<address>`. The first build takes several minutes.

## Automatic deployment

Each merge to `main` runs CI. When CI passes, the Deploy workflow updates the server to that commit.
It is skipped until the settings below exist.

Use a key made only for this, not your own server key:

```bash
ssh-keygen -t ed25519 -N "" -C unimind-deploy -f unimind-deploy
```

Add the line in `unimind-deploy.pub` to `~/.ssh/authorized_keys` on the server. Then in GitHub, under
**Settings → Secrets and variables → Actions**:

| Kind | Name | Value |
|---|---|---|
| Secret | `DEPLOY_SSH_KEY` | The whole `unimind-deploy` file |
| Variable | `DEPLOY_HOST_KEY` | Output of `cut -d' ' -f1,2 /etc/ssh/ssh_host_ed25519_key.pub` on the server |
| Variable | `DEPLOY_HOST` | The address only. Add this last: it turns deployment on |

Delete both key files afterwards. The deploy key can control the server, so only add people you trust
as repository collaborators.

## Everyday tasks

Run these on the server in `~/unimind`. To save typing:

```bash
alias dc='docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production'
```

| Task | Command |
|---|---|
| See what is running | `dc ps` |
| Follow the API logs | `dc logs -f backend` |
| Apply a changed setting | `bash deploy/deploy.sh` |
| Go back to an older version | `git checkout --detach <commit> && bash deploy/deploy.sh` (does not undo database migrations) |
| Back up the database | `dc exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > unimind.backup` |

Never run `dc down -v`: it deletes the database.

**Saving credit:** press **Stop** on the server's page in Azure and check that it says "Stopped
(deallocated)". After **Start**, the app comes back by itself. Deployments fail while the server is
stopped; use **Run workflow** on the Deploy workflow once it is running again.
