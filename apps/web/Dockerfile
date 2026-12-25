FROM node:24.24.0-bookworm-slim AS base

ENV PNPM_HOME=/pnpm
ENV PATH=$PNPM_HOME:$PATH
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm install --global pnpm@11.22.0
WORKDIR /workspace

FROM base AS development
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml tsconfig.base.json ./
COPY apps/web/package.json apps/web/package.json
COPY packages/contracts/package.json packages/contracts/package.json
RUN pnpm install --frozen-lockfile
COPY apps/web apps/web
COPY packages/contracts packages/contracts
EXPOSE 3000
CMD ["pnpm", "--filter", "@resolvelab/web", "dev"]

FROM development AS builder
ARG RESOLVELAB_BROWSER_UPLOAD_ORIGIN
ENV RESOLVELAB_BROWSER_UPLOAD_ORIGIN=$RESOLVELAB_BROWSER_UPLOAD_ORIGIN
RUN pnpm --filter @resolvelab/web build

FROM node:24.24.0-bookworm-slim AS runner
# Security fixes Debian has published since this base image was built.
RUN apt-get update && apt-get upgrade --yes --no-install-recommends && rm -rf /var/lib/apt/lists/*
ENV HOSTNAME=0.0.0.0
ENV NEXT_TELEMETRY_DISABLED=1
ENV NODE_ENV=production
ENV PORT=3000
RUN rm -rf \
    /opt/yarn-* \
    /usr/local/bin/corepack \
    /usr/local/bin/npm \
    /usr/local/bin/npx \
    /usr/local/bin/yarn \
    /usr/local/bin/yarnpkg \
    /usr/local/lib/node_modules/corepack \
    /usr/local/lib/node_modules/npm \
    && groupadd --system --gid 1001 nodejs \
    && useradd --system --uid 1001 --gid nodejs nextjs
WORKDIR /app
COPY --from=builder --chown=nextjs:nodejs /workspace/apps/web/.next/standalone ./
USER nextjs
EXPOSE 3000
CMD ["node", "apps/web/server.js"]
