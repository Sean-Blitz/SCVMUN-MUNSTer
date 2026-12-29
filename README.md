# SCVMUN-MUNSTer

**Status: Deployed at scvmun.esuhsd.org**

An easily deployable, full-stack monolith web application using FastAPI and Vue, designed to serve MUN conferences for position papers
and final grading.

## Features
- **Easy admin interface:** powerful and intuitive control over the data.
- **Cross-platform:** works on almost any server deployments using Docker.
- **High maintainability:** detailed documentation, a full testing suite, and simple design by nature.

## Getting Started

For regular/non-technical end users, this project can be deployed onto a server computer easily using Docker containers. These are essentially "mini operating systems" that run on the computer. There are three of them:
   - **Caddy:** a container that serves the website UI (Frontend) and handles public web traffic to your computer.
   - **API:** the container which handles logic and connects the Frontend with permanent data storage.
   - **Postgres:** a data storage container which has all your conference information from the current session.
See below and other files referenced in this document for further instructions. Any questions should be directed to the contact listed below.

For more technical users, MUNSTer is designed using Javascript's Vue, Python's FastAPI + SQLAlchemy, and PostgreSQL. 

### Prerequisites

**Minimum requirements** for local build:
- Docker engine installed
- 2 CPU cores
- 4 GB of RAM
- 16 GB of free storage
- Ports 80 and 443 open

**Recommended** for production:
- Linux OS
- Port 22 open on local network / constant physical access
- An SSL certificate and domain name
- DNS entry for your domain name + static IP (or another method of public access)

### Testing Installation
For local builds, not deployment.

1. Clone the repository:
   ```bash
   git clone https://github.com/Sean-Blitz/SCVMUN-MUNSTer.git
   ```
2. Navigate to the Frontend directory:
   ```bash
   cd SCVMUN-MUNSTer/Frontend
   ```
3. Install dependencies:
   ```bash
   npm install
   ```
4. Navigate to the Backend directory:
   ```bash
   cd ../Backend
   ```
5. Create a venv and install dependencies:
   ```bash
   python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
   ```
6. Start a database for development - its own data, throwaway, no PostgreSQL install needed:
   ```bash
   docker compose -f compose.dev.yaml up -d
   ```
   This runs PostgreSQL 18.6 on `127.0.0.1:55432` with a database called `scvmun_dev`. It uses its own container and volume, so it never touches a deployment's data. Delete it with `docker compose -f compose.dev.yaml down -v` when done.
7. Point the API at it: copy `crud/.env.example` to `crud/.env`. Its `DATABASE_URL` already matches the database above; change it only if you are using your own PostgreSQL. Set `WAIVER_MASTER_KEY` there as well (the file has the one-line generation command); waiver signatures cannot be signed or read without it.
8. Point Frontend to the local running backend: copy `Frontend/.env.example` to `Frontend/.env` and set `VITE_API_BASE_URL=http://localhost:8000/api`.
9. Run the uvicorn app, loading `crud/.env` explicitly:
   ```bash
   uvicorn main:app --reload --env-file crud/.env
   ```
   The `--env-file` is not optional: a dotenv search starting in `Backend/` finds the repository's root `.env` first and would never read `crud/.env`, so the API exits with "DATABASE_URL is not set".

Now start the frontend dev server in a second terminal (`cd Frontend && npm run dev`) and open the link Vite prints to test the website!

If the database is new, apply the migrations and create an admin account once.
`bootstrap.py` has no `--env-file` flag, so export the URL first (the same reason as
above); Alembic reads `crud/.env` itself and also honours the exported value:

```bash
export DATABASE_URL="$(.venv/bin/python -c 'from dotenv import dotenv_values; print(dotenv_values("crud/.env")["DATABASE_URL"].strip())')"
.venv/bin/alembic upgrade head
python -m crud.bootstrap --admin-name "Your Name"
```

`alembic upgrade head` creates or updates the schema; `bootstrap.py` then creates the first
admin, prints its access code, and is safe to re-run. Claim the code with "First-Time
Register" on the login page.

## Docker Usage

The whole platform runs as four services — Caddy serving the built SPA, terminating TLS
and balancing across one or more FastAPI containers, PostgreSQL, and the availability
monitor that records downtime when the published HTTP/HTTPS entrypoints stop reaching a
healthy API and database — plus a one-shot migration job that runs before the API:

```bash
cp .env.example .env          # set POSTGRES_PASSWORD at minimum
# put fullchain.pem and privkey.pem in tls/  (see deploy/TLS.md)
docker compose up -d --build
# ^ applies the migrations first through the one-shot migrate service
docker compose run --rm api python crud/seed.py
docker compose run --rm api python -m crud.bootstrap --admin-name "Your Name"
```

`bootstrap.py` prints the admin access code once; claim it with "First-Time Register" on the
login page.

- **Full self-hosting guide:** [`deploy/README.md`](deploy/README.md)
- **Certificate setup, renewal and troubleshooting:** [`deploy/TLS.md`](deploy/TLS.md)
- **Automatic deployment with a systemd timer:** [`deploy/DEPLOY.md`](deploy/DEPLOY.md)

For frontend development without containers:

```bash
cd Frontend
npm install
npm run dev
```

## Roadmap
- [X] First release and conference use at SCVMUN LVI
- [X] Alembic migrations, applied by the test suite and before every production start
- [ ] Server hosting and expansion to other conferences

## Contributing
Contributions are welcome! Please follow these steps:
1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Contact us with a link to your fork. We do not open pull requests to the public due to CI pipelines and security. Don't be discouraged though, still show us your amazing features!

## License
Distributed under the MIT License. See `LICENSE.txt` for more information.

Note: the folder Frontend/src/components/soap-bubble is not covered by this MIT license and is not owned by the repository owners. See files for its own specific ReactDrops Component License 1.0.

## Contact
This project is maintained by the Santa Teresa High School Model United Nations tech team. We are a small group of part-time student developers. If you have any questions, we will try to respond as soon as possible, but please be aware of our student schedules.


Siyan Mu - Project Lead - sg@scvmun.com
