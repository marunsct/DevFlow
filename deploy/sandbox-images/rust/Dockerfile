# The sandbox image of the Rust packs (LR.30, `app.stacks.packs._sandbox`): Rust and cargo-nextest beside Node and
# the browsers, for container mode, where every agent command runs in a container of its own - the packs' unit and
# acceptance runner is `cargo nextest`, which no plain Rust image has, and the service's suite runs under Playwright
# and starts the Rust service from inside the same container.
# Built by `scripts/loop/build_sandbox_images.sh`, which passes `_sandbox.RUST_RELEASE` as TOOLCHAIN_RELEASE and names
# it in the tag. Rust is the worker image's release, installed the same way: Rust's own standalone installer, checked
# against its published checksum, into /usr/local - real `rustc` and `cargo`, not rustup's proxies, so a command finds
# them with nothing but PATH. nextest is the worker image's pin.
ARG PLAYWRIGHT_VERSION=1.64.0
FROM mcr.microsoft.com/playwright:v${PLAYWRIGHT_VERSION}-noble

ARG TOOLCHAIN_RELEASE=1.100.1
ARG NEXTEST_VERSION=0.9.104

# The toolchain is system-wide and read-only; CARGO_HOME is left unset at run time, so the registry a build
# downloads lands under the command's own HOME rather than in the image.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git build-essential pkg-config \
    && rm -rf /var/lib/apt/lists/* \
    && target="$(uname -m)-unknown-linux-gnu" && name="rust-${TOOLCHAIN_RELEASE}-${target}" \
    && curl --proto '=https' --tlsv1.2 -fsSL "https://static.rust-lang.org/dist/${name}.tar.gz" -o /tmp/rust.tar.gz \
    && echo "$(curl --proto '=https' --tlsv1.2 -fsSL "https://static.rust-lang.org/dist/${name}.tar.gz.sha256" | cut -d' ' -f1)  /tmp/rust.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/rust.tar.gz -C /tmp \
    && "/tmp/${name}/install.sh" --prefix=/usr/local --components="rustc,cargo,rust-std-${target}" --disable-ldconfig \
    && rm -rf /tmp/rust.tar.gz "/tmp/${name}" \
    && curl -fsSL "https://get.nexte.st/${NEXTEST_VERSION}/linux" | tar -xz -C /usr/local/bin \
    && rustc --version && cargo --version && cargo nextest --version && node --version
