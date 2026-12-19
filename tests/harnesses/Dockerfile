ARG PROBE_SOURCE=build

FROM rust:1.100-bookworm@sha256:e8e9a26557403bec5a37ba8b0c3f57ec0992f984ade7dee820071ab418a86b85 AS probe-build
WORKDIR /build
COPY Cargo.toml Cargo.lock ./
COPY src ./src
COPY examples ./examples
COPY tests/harnesses/probe.rs tests/harnesses/probe.rs
# Register the lab-only probe in this disposable build, never in the crate.
RUN printf '\n[[example]]\nname = "probe"\npath = "tests/harnesses/probe.rs"\n' >> Cargo.toml \
    && cargo build --locked --release --example probe \
    && cp /build/target/release/examples/probe /probe

FROM scratch AS probe-prebuilt
COPY prebuilt/agent-probe /probe

FROM probe-${PROBE_SOURCE} AS probe

FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
ARG HARNESS_PACKAGE
ARG HARNESS_VERSION
COPY tests/harnesses/install.mjs tests/harnesses/harnesses.json /opt/
RUN node /opt/install.mjs ${HARNESS_PACKAGE} ${HARNESS_VERSION}
COPY --from=probe --chmod=0755 /probe /usr/local/bin/agent-probe
COPY tests/harnesses/entrypoint.mjs /opt/entrypoint.mjs
COPY tests/harnesses/discover.mjs /opt/discover.mjs
USER node
WORKDIR /work
ENTRYPOINT ["node", "/opt/entrypoint.mjs"]
