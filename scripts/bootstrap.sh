#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker info >/dev/null
mkdir -p .state config
chmod 700 .state
docker compose -f compose.yaml up -d
ready=false
for attempt in $(seq 1 180); do
  if curl --fail --silent --max-time 3 http://127.0.0.1:8081/service/rest/v1/status >/dev/null; then
    ready=true
    break
  fi
  if (( attempt % 10 == 0 )); then
    printf 'Waiting for Nexus: attempt %s/180\n' "$attempt"
  fi
  sleep 3
done
if [[ "$ready" != true ]]; then
  echo 'Nexus is not ready. Check docker compose logs nexus.' >&2
  exit 1
fi

if [[ ! -s .state/nexus-private.asc ]]; then
  docker run --rm -i --volume "$PWD:/work" --workdir /work ubuntu:22.04 bash -s <<'SH'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get -o APT::Update::Error-Mode=any update
apt-get install -y --no-install-recommends gnupg
install -d -m 700 .state/gnupg
gpg --homedir .state/gnupg --batch --pinentry-mode loopback --passphrase '' \
  --quick-generate-key 'SysPulse APT <devops@example.com>' rsa3072 sign 2y
gpg --homedir .state/gnupg --batch --armor --export-secret-keys \
  'SysPulse APT <devops@example.com>' > .state/nexus-private.asc
gpg --homedir .state/gnupg --batch --armor --export \
  'SysPulse APT <devops@example.com>' > config/nexus-public.asc
chmod 600 .state/nexus-private.asc
chmod 644 config/nexus-public.asc
SH
fi
if [[ -z "${NEXUS_ADMIN_PASSWORD:-}" ]]; then
  NEXUS_ADMIN_PASSWORD=$(docker compose -f compose.yaml exec -T nexus cat /nexus-data/admin.password)
fi
export NEXUS_ADMIN_PASSWORD
python3 scripts/setup_nexus.py
echo 'Nexus setup completed. Public key: config/nexus-public.asc'
echo 'Deployment credentials: .state/nexus.env (excluded from Git)'
