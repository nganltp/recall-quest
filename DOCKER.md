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

Open http://localhost:5173 before running the last command, which stops and
removes both containers while keeping the database. Rebuild after code changes.

PostgreSQL loads backend/db/schema.sql only on an empty volume. The app
applies incremental migrations on startup. The database starts empty and
does not import Mac data. Keep the original password for existing volumes.
Avoid `docker compose down -v` because it deletes the database volume.

## Google sign-in

Before starting the app, create a Web application client in Google Auth Platform.
Register `http://localhost:5173` as an authorized JavaScript origin and use the
same address in the browser. For a testing audience, add the intended testers.
The Google Identity Services popup returns an ID token to the JavaScript callback.
No redirect URI or client secret is needed for this flow.

Set these values in the private .env file and recreate the app container.

- `APP_ORIGIN` must match the browser origin exactly. Use HTTPS outside localhost.
- `GOOGLE_CLIENT_ID` is the Web client ID ending in .apps.googleusercontent.com.
- `GOOGLE_ADMIN_EMAIL` is the verified Gmail or Google Workspace address to grant
  admin access on first registration. Set it before that account signs in.
  Existing roles persist. Remove this bootstrap setting after setup.

Other accounts start as users. Both roles can study and save answers. Admins
can generate, review and delete content and change other accounts through Users.
Role changes and disabling an account revoke its sessions. Subjects with practice
history retain the existing deletion safeguard.

Check `/healthz` for database readiness. A healthy response does not validate
Google configuration. Verify sign-in with both roles before public deployment.
Keep the app bound to loopback until HTTPS and deployment controls are ready.
