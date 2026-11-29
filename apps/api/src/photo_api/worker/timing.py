from datetime import timedelta

MAX_ATTEMPTS = 3
RETRY_DELAY = timedelta(seconds=30)
# A crashed worker's job becomes claimable again after this long. Long jobs renew it.
LEASE = timedelta(minutes=5)
