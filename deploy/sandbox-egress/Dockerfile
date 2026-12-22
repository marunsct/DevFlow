# The sandbox's egress proxy (plan U2): HTTPS tunnels to the listed package registries only (see egress.py).
# Standard library only; runs as an unprivileged user with a read-only root (docker-compose.sandbox.yml).
FROM python:3.12-slim

WORKDIR /egress
COPY egress.py allowed-hosts.txt ./

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65534:65534
EXPOSE 3128
CMD ["python", "-I", "/egress/egress.py"]
