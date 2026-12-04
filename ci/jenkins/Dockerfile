FROM jenkins/jenkins:2.580.3-lts-jdk21
USER root
# Client Docker : Jenkins pilote le moteur Docker de la machine.
COPY --from=docker:29-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker:29-cli /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*
# Client Kubernetes : même version que le cluster, empreinte vérifiée.
RUN cd /tmp \
    && curl -fsSLO https://dl.k8s.io/release/v1.36.1/bin/linux/amd64/kubectl \
    && echo "$(curl -fsSL https://dl.k8s.io/release/v1.36.1/bin/linux/amd64/kubectl.sha256)  kubectl" | sha256sum -c - \
    && install -m 755 kubectl /usr/local/bin/kubectl \
    && rm kubectl
USER jenkins