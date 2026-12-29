# Cookdev deployment

Target: cookdev@47.116.18.11, `/home/cookdev/projects/cook-code-v2`, Rootless Docker,
host port 18200 only. These files do not mean that the server has been deployed.
See the V2-23 delivery report for the actual execution status.

## Prepare

1. Verify the ED25519 host fingerprint before SSH:
   `SHA256:bAHKZdLIFcU7YoDvwNzoqJ66Il2sVtNd+XeqPz9JhMc`.
   Obtain the key with ssh-keyscan, verify with ssh-keygen -lf -E sha256, and save
   the verified public key to a dedicated UserKnownHostsFile. Use
   StrictHostKeyChecking=yes. Stop on mismatch; never disable checking.
2. Confirm whoami=cookdev, pwd=/home/cookdev, docker context=rootless,
   systemctl --user is-active docker=active, docker info includes rootless,
   docker compose is available and 18200 is free. Do not use sudo or touch other homes.
3. Make a fresh consistent snapshot on Windows:

   ```powershell
   py -3.12 deploy/snapshot.py --output .tmp/deploy-snapshot
   py -3.12 deploy/linux_seed.py .tmp/deploy-snapshot
   ```

   The second command changes only the deployment copy's blob_path separators in
   revisions and graph_projections; Blob contents and business counts do not change.
   Keep its manifest, including original and portable database SHA-256 values.
4. Transfer current source files, pyproject.toml, config, frontend source/public,
   lockfile, Dockerfile, .dockerignore, docker-compose.yml and deploy to the project.
   Exclude .git, .venv, node_modules, dist, var, .tmp, docs, tests, build, caches,
   .workbuddy, data, secrets, private keys and .env files. Include current uncommitted
   source changes. Do not use a tracked-files-only export.
5. Refuse to overwrite an existing server database. Transfer only registry.sqlite3
   and assets from the portable snapshot into storage/graph-demo. Keep manifest
   separately as a deployment record. Do not transfer local var backups or test data.
6. Transfer secrets.toml separately using SCP over the verified connection, never
   through an archive or build context. chmod 600. If it already exists, preserve
   and review it before replacing. Never print the contents or private key.
7. Validate transferred hashes and ownership. Remove only the exact local temporary
   snapshot after a verified transfer; preserve its manifest in deployment records.

## Build and verify

```sh
cd /home/cookdev/projects/cook-code-v2
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail=200
```

Run only one build at a time. The image uses Node 22 and Python 3.12; the app runs
from /app/src with one Uvicorn worker on 0.0.0.0:8003. Container root maps to cookdev
under Rootless Docker, so no Dockerfile USER override is used. No Neo4j is deployed.

Check /, /api/health, /api/agent/health, /api/config/status, /api/devices and
/api/recipes at http://127.0.0.1:18200. Check JS/CSS and both /videos/*.mp4 files.
Health must report compiler/asset_store/devices/llm REAL, neo4j EXPERIMENTAL,
neo4j_sync offline. Config paths must be /app/var/graph-demo and Neo4j unconfigured.
Configured LLM health is not evidence of an actual model request.

Compare all table counts with the seed manifest; integrity_check must be ok and
foreign_key_check empty. Check valid and legacy graph GETs without generation.
Use a create/delete temporary assets file and rollback-only SQLite DDL probe to
check writable mounts. Never compile or generate devices as a deployment probe.
Inspect mounts, single worker, only host port 18200 and read-only secrets/graph config.
Verify the bare image has no /app/secrets.toml:

```sh
docker run --rm --entrypoint sh cook-code-v2:deployment -c 'test ! -e /app/secrets.toml'
docker compose restart
docker compose ps
```

Wait for healthy and compare health, recipe identities and counts again. Production
deployment is incomplete until these server checks have actually passed.

## Access and operations

```sh
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/path/to/verified_hosts -L 18200:127.0.0.1:18200 cookdev@47.116.18.11
```

Open http://127.0.0.1:18200/. Direct public access, firewall, TLS, domain names and
Nginx are outside this deployment. Do not change other groups' ports.

Update: preserve storage and secrets, record current image ID, back up the live
SQLite through its backup API plus assets, transfer source, then up -d --build.
Logs: docker compose logs --tail=200. Stop: docker compose down (without -v).
Do not run down -v, prune -a --volumes, volume prune or delete data directories.
For rollback, preserve current data and secret files, use a recorded image and a
verified compatible backup during an agreed maintenance window. Do not blindly
overwrite a newer database. Host reboot/rootless Docker autostart is an administrator concern.
