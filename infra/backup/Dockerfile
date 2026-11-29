# The database image, so pg_dump and pg_restore always match the server's version.
FROM pgvector/pgvector:pg16

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv /opt/backup \
    && /opt/backup/bin/pip install --no-cache-dir boto3==1.44.13

COPY backup.py /opt/backup/backup.py

USER postgres
ENTRYPOINT ["/opt/backup/bin/python", "/opt/backup/backup.py"]
CMD ["schedule"]
# Unhealthy when nothing has succeeded for 26 hours (the container's start counts as the first mark).
# The start interval lets a deploy see "healthy" within seconds instead of after the first interval.
HEALTHCHECK --interval=5m --timeout=10s --start-period=30s --start-interval=3s \
  CMD test -n "$(find /tmp/backup-ok -mmin -1560 2>/dev/null)" || exit 1
