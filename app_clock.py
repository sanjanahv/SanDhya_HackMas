"""Injectable Bengaluru clock; persisted legacy naive times use this zone."""
import datetime as dt
from contextvars import ContextVar
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
override=ContextVar('flowfiles_clock',default=None)
def now():return override.get() or dt.datetime.now(IST)
def local_now():return now().astimezone(IST).replace(tzinfo=None)
def today():return now().astimezone(IST).date()
