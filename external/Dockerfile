# Builds programs from this directory for a receiver that has no room to build them itself.
# Not meant to be used by hand: `external/manage.py package --docker` puts together what this needs.
ARG BASE=debian:trixie
FROM ${BASE} AS build
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update -q && apt-get install -y -q --no-install-recommends python3 git ca-certificates
COPY manage.py manifest.toml sources.lock.json /external/
ARG NAMES
RUN python3 /external/manage.py package --lock /external/sources.lock.json -o /out ${NAMES}

FROM scratch
COPY --from=build /out /
