#!/bin/sh
set -eu
apk add --no-cache openrc docker docker-cli-compose
# Remove only lines inserted by older versions of this installer.
for rc in "$HOME/.profile" "$HOME/.zshrc"; do
  [ -f "$rc" ] || continue
  sed -i '\|^source .*/alpine\.docker\.service\.sh$|d;\|^source .*/alpine\.cgroup\.systemd\.sh$|d' "$rc"
done
if [ -e /run/openrc/softlevel ]; then
  rc-update add docker default
  rc-service docker start
elif grep -qi microsoft /proc/sys/kernel/osrelease; then
  cat > "$HOME/alpine.docker.service.sh" <<'SERVICE'
#!/bin/sh
set -eu
case ${1:-start} in
  start)
    if ! docker info >/dev/null 2>&1; then
      start-stop-daemon --start --background --exec /usr/bin/dockerd \
        --stdout /var/log/dockerd.log --stderr /var/log/dockerd.log
    fi ;;
  stop) start-stop-daemon --stop --exec /usr/bin/dockerd ;;
  *) echo "Usage: $0 start|stop" >&2; exit 2 ;;
esac
SERVICE
  sh "$HOME/alpine.docker.service.sh" start
  echo 'After WSL restarts, run sh ~/alpine.docker.service.sh start as root.'
else
  echo 'Start Docker with your init system.' >&2
  exit 1
fi
for i in $(seq 1 30); do
  if docker info >/dev/null 2>&1; then break; fi
  sleep 1
done
docker info
docker compose version
