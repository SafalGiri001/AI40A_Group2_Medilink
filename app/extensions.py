from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect

import config

csrf = CSRFProtect()
limiter = Limiter(get_remote_address, storage_uri=config.RATELIMIT_STORAGE_URI)
