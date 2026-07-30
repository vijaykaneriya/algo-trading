# Development image — runs the Angular dev server (`ng serve`) against a
# bind-mounted copy of the source (see docker-compose.yml) for live
# reload. Not a production build — there's no separate prod Dockerfile
# yet since this project has no deployment step defined so far.
FROM node:22-slim

WORKDIR /app

# Installed as its own layer, cached separately from source code.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 4200

# --host 0.0.0.0 so the dev server accepts connections from outside the
# container; --poll because inotify file-change events don't reliably
# cross a bind mount on some Docker setups (macOS/WSL2 in particular).
CMD ["npm", "start", "--", "--host", "0.0.0.0", "--poll", "2000"]
