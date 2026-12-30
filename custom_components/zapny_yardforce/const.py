"""Constants of the Zapny Yardforce integration."""

from datetime import timedelta

DOMAIN = "zapny_yardforce"
UPDATE_INTERVAL = timedelta(seconds=30)
CLOUD_UPDATE_INTERVAL = timedelta(minutes=1)
SETTINGS_INTERVAL = timedelta(minutes=10)

SIGNAL_SCHEDULES_CHANGED = f"{DOMAIN}_schedules_changed"

CONF_ALIAS = "alias"
CONF_LOCAL_HOST = "local_host"
CONF_MAC = "mac"
CONF_MODEL = "model"
CONF_PASSWORD_HASH = "password_hash"
CONF_DRYING_TIME = "drying_time"
CONF_RAIN_SENSOR = "rain_sensor"
CONF_WEATHER = "weather"
