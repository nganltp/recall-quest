# Local Docker setup

Use Docker with Compose and Buildx. The startup script starts Colima when installed and uses a separate Buildx directory.

From the project root, create .env from .env.example only if missing. Set
DOCKER_DB_PASSWORD once with the output of `openssl rand -hex 24`.
Set OPENAI_API_KEY for AI generation. Keep .env private. Compose ignores
the native PG* settings and connects to db:5432.

```sh
./start-local.sh
docker compose ps
docker compose logs --tail 50 app
docker compose down
```

Open http://127.0.0.1:5173 before running the last command, which stops and
removes both containers while keeping the database. Rebuild after code changes.

PostgreSQL loads backend/db/schema.sql only on an empty volume. The app
applies incremental migrations on startup. The database starts empty and
does not import Mac data. Keep the original password for existing volumes.
Avoid `docker compose down -v` because it deletes the database volume.
