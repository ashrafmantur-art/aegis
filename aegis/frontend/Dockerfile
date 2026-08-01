FROM node:20-slim

WORKDIR /app

# Disables the "Attention: Next.js now collects..." telemetry notice/ping
# on first run -- purely cosmetic (removes a startup-log warning) but
# harmless and matches CI (see .github/workflows/ci.yml).
ENV NEXT_TELEMETRY_DISABLED=1

# The trailing `*` makes this glob-optional: it copies package-lock.json
# if present, but doesn't fail the build if it isn't (no lockfile is
# committed yet -- see .gitignore). Copying package.json (+ lockfile)
# before the rest of the source lets Docker cache the `npm install`
# layer across rebuilds where only app code changed.
COPY package.json package-lock.json* ./
RUN npm install

COPY . .

EXPOSE 3000

# Dev server with hot reload, matching backend's `--reload` pattern in
# docker-compose.yml. Swap for `npm run build && npm run start` in a
# production image (see frontend/Dockerfile.prod, used by
# docker-compose.prod.yml instead).
CMD ["npm", "run", "dev"]
