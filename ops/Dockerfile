FROM elixir:1.20-otp-29-alpine AS build

ARG WITH_EXTRA=0
ARG KEILA_CLOUD=0
ARG KEILA_CLOUD_LICENSE

ENV MIX_ENV=prod
WORKDIR /app

# hadolint ignore=DL3018
RUN apk add --no-cache git npm build-base openssl cmake

COPY mix.exs mix.lock ./
COPY config .
RUN mix local.hex --force && \
    mix local.rebar --force && \
    mix deps.get && \
    mix deps.compile

COPY assets/package.json assets/package-lock.json ./assets/
RUN npm ci --prefix ./assets --allow-git=root

COPY . .
RUN mix deps.clean mime --build && \
    mix assets.deploy && \
    mix release

FROM elixir:1.20-otp-29-alpine
ENV HOME=/opt/app

WORKDIR ${HOME}
COPY --from=build /app/_build/prod/rel/keila ${HOME}
# hadolint ignore=DL3018
RUN apk upgrade --no-cache && \
    apk add --no-cache openssl && \
    mkdir -p ${HOME} && \
    addgroup -S -g 1001 app && \
    adduser -S -D -u 1001 -G app -h ${HOME} -s /sbin/nologin app && \
    chown -R 1001:1001 ${HOME}
USER 1001:1001

ENTRYPOINT ["/opt/app/bin/keila"]
CMD ["start"]

ARG PORT=4000
ENV PORT=${PORT}
EXPOSE ${PORT}/tcp
