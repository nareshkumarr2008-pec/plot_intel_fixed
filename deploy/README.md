# Deploying re-legal-demo (PlotChoice land-check map) to AWS

Same pattern as `ocr-legal-app` and `RE-Backend` / `RE-FrontEnd`: one EC2 box running Docker.
GitHub Actions builds the image, pushes it to GHCR, then SSHes in and runs `deploy/deploy.sh`.
No ECS/ALB: the box's existing shared `nginx` container does TLS and routing.

## What runs

One image (`ghcr.io/realestate192/re-legal-demo`), two containers:

| Container | What | Port |
|---|---|---|
| `re-legal-map` | `server.py`: map UI + API, forwards `/api/docs/*` to the fetcher | `127.0.0.1:8010` on the host (8000 is taken by ocr-legal-app) |
| `re-legal-fetcher` | `fetcher/` FastAPI + headless Playwright Chromium (Patta, FMB, EC) | internal only (`fetcher:8001`) |

**Map data is built inside the image.** `data/parcels.parquet` is gitignored, so the Docker
build runs `tools/add_district.py --only $DISTRICTS`. That downloads the ~850 MB TNGIS
snapshot during the build, not on the server. The default districts are
`Coimbatore Pudukkottai Chennai`, matching the committed `data/names.json`. To change
them, set the repo variable `MAP_DISTRICTS`, and keep `data/names.json` in step by running
`add_district.py --only ...` locally and committing the result.

| File | Purpose |
|---|---|
| `Dockerfile` | Two stages: build the map data, then the runtime with both servers and Chromium |
| `docker-compose.yml` | The `map` and `fetcher` services |
| `.dockerignore` | Keeps `.env`, downloads, tests and caches out of the image |
| `deploy/deploy.sh` | Runs on EC2: pull, `compose up`, health check, nginx sync |
| `deploy/nginx/re-legal-demo.conf.template` | Server block that `deploy.sh` renders and merges into the shared nginx config |
| `.github/workflows/deploy.yml` | Build, push to GHCR, SSH deploy on every push to `main` |

## One-time EC2 setup

1. **Size.** All three districts load into memory: about 3 MB of RAM per 1,000 parcels, so
   roughly 1.5–2.5 GB for the map. Each fetcher search starts a Chromium (150–300 MB,
   `MAX_SESSIONS=6`). On the same box as ocr-legal-app (Torch + PaddleOCR), plan on at least
   16 GB of RAM (e.g. `t3.xlarge`) and about 10 GB more disk.
2. **DNS.** Point the domain (default `landdev.plotchoice.com`; change it with the `MAP_DOMAIN`
   repo variable or `DOMAIN=...`) at the instance.
3. **Checkout.** `git clone https://github.com/realestate192/re-legal-demo.git ~/re-legal-demo`
4. **Settings (optional).** `cp fetcher/.env.example fetcher/.env` and add AI keys if wanted
   (see the main README, section 6). If this step is skipped, `deploy.sh` creates the file
   with no keys.
5. **TLS cert.** Issue `/etc/letsencrypt/live/<domain>/` the same way the other plotchoice
   vhosts were issued (certbot). Until the cert exists, `deploy.sh` skips the nginx step,
   because nginx would refuse a config that points to a missing cert.
6. **TASMAC (optional).** Build the shop list on any machine (`python tools/build_tasmac.py`)
   and copy it to `~/re-legal-demo/runtime_data/tasmac_shops.json`. It is never committed or
   baked into the image (licensing, see `docs/tasmac_findings.md`).
7. **First deploy.** `cd ~/re-legal-demo && bash deploy/deploy.sh`

## How the nginx step works

- It finds the host file that is bind-mounted as the `nginx` container's
  `/etc/nginx/nginx.conf`, using `docker inspect` rather than a guessed path. If the config
  isn't bind-mounted, the step warns and skips.
- The block goes between `BEGIN/END re-legal-demo` markers, so later template changes
  replace the old copy on the next deploy.
- If nginx runs on a **bridge** network, which is how RE-Backend's compose file defines it
  (`app-network`), the map container is attached to that network and proxied as
  `re-legal-map:8000`. With `--network host` it proxies to `127.0.0.1:8010` instead.
- It takes a timestamped backup, runs `nginx -t` inside the live container, and reloads with
  no downtime. If validation fails, it restores the backup.

**Watch out:** if the mounted file is `~/RE-Backend/nginx.conf` (tracked in git), the block
deploy.sh adds is a local change. RE-Backend's `git pull` will then fail if someone changes
nginx.conf upstream. Either commit the block into RE-Backend's nginx.conf, or move the shared
config to a path outside any repo.

## GitHub Actions setup

Secrets (same names as the other realestate192 repos, so they may already exist at org level):

- `EC2_HOST`: the box's hostname or IP
- `EC2_SSH_KEY`: private key for `ec2-user`
- `GHCR_READ_TOKEN`: PAT with `read:packages`, used on the box to pull the image

Optional repo **variables**: `MAP_DISTRICTS`, `MAP_DOMAIN`.

Each deploy runs the exact commit SHA it built (`IMAGE_TAG`).

## Day-to-day

```bash
cd ~/re-legal-demo
bash deploy/deploy.sh                       # redeploy :latest
IMAGE_TAG=<commit-sha> bash deploy/deploy.sh   # roll back to an earlier build
SKIP_NGINX=1 bash deploy/deploy.sh          # containers only
docker compose logs -f map                  # or: fetcher
```

## Before making it public

The app has no login. Anyone with the URL can start Chromium sessions against the
government portals, and the AI features (EC reading, uploads, report summary) are billed
to your API keys. Before sharing the domain widely, add nginx basic auth or an IP allow-list
to the server block, or put it behind your existing auth.
