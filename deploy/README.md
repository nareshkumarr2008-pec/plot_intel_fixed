# Deploy the demo on EC2

1. **Instance:** Ubuntu 22.04, region `ap-south-1` (Mumbai), t3.xlarge (4 vCPU / 16 GB), 30 GB disk.
   Security group: open 80 (and 443 later) only. Never open 8000 / 8001.
2. **Install:** `sudo apt update && sudo apt install -y docker.io docker-compose-v2 apache2-utils`
3. **Code:** `git clone <repo>` and `git checkout feature/code-conversion`.
4. **Map data (not in git):** fastest is to copy it from your laptop:
   `rsync -az backend/data/ ubuntu@<ec2-ip>:~/gl-viewer/backend/data/`
   (or on the server: `cd backend && python tools/build_all.py`, 1-2 h).
5. **Secrets:** `cp backend/fetcher/.env.example backend/fetcher/.env` and fill in the keys on the server only.
6. **Login for the demo:** `htpasswd -c deploy/htpasswd demo` (share this user/password with the officials).
7. **Start:** `docker compose -f deploy/docker-compose.yml up -d --build`, then open `http://<ec2-ip>`.
8. **Check first:** from the server, confirm the portals open: `curl -I https://tnreginet.gov.in` and `curl -kI https://eservices.tn.gov.in`.
   Then run one real EC search through the UI before the demo.
9. **HTTPS (recommended):** point a domain at the instance and put Caddy or certbot in front of nginx.
10. **After the demo:** `docker compose -f deploy/docker-compose.yml down`, stop the instance, and rotate any key that was on it.
