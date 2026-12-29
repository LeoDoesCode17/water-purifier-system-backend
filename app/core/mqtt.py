# app/core/mqtt.py

import asyncio
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Optional

import aiomqtt
from sqlmodel import Session, col, select

from app.core.config import settings
from app.core.database import engine  # adjust: wherever your sync engine lives
from app.models.purifier import (
    Purifier,
)  # adjust: your SQLModel table with mac_address / user_id

logger = logging.getLogger(__name__)

MQTT_HOST = settings.mqtt_host
MQTT_USERNAME = settings.mqtt_username
MQTT_PASSWORD = settings.mqtt_password
MQTT_PORT = settings.mqtt_port

WP_READING_TOPIC = (
    settings.wp_reading_topic
)  # must be a wildcard topic, e.g. "purifier/+/readings"
WP_SESSION_TOPIC = settings.wp_session_topic  # e.g. "purifier/+/session"

# ---- Topic parsing -------------------------------------------------------------

# Same format as in the database: uppercase hex, colon-separated
MAC_PATTERN = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


@dataclass(frozen=True)
class ParsedTopic:
    key1: str  # e.g. "purifier"
    mac: str  # normalized, e.g. "00:1A:2B:3C:4D:5E"
    key2: str  # e.g. "readings" or "session"


def parse_topic(topic: str) -> Optional[ParsedTopic]:
    """Split "<key1>/<mac>/<key2>" and validate the MAC. Returns None if the topic doesn't fit."""
    parts = topic.split("/")
    if len(parts) != 3:
        return None

    key1, raw_mac, key2 = parts
    mac = raw_mac.upper()  # the database stores uppercase
    if not MAC_PATTERN.fullmatch(mac):
        return None

    return ParsedTopic(key1=key1, mac=mac, key2=key2)


# ---- "Is this MAC registered?" with a small cache ------------------------------

REGISTERED_CACHE_TTL_S = 30
_registered_cache: dict[str, tuple[bool, float]] = (
    {}
)  # mac -> (is_registered, expires_at)


def invalidate_registered_cache(mac: Optional[str] = None) -> None:
    """Call this after a purifier is claimed/unclaimed so the change is seen immediately."""
    if mac is None:
        _registered_cache.clear()
    else:
        _registered_cache.pop(mac.upper(), None)


def is_registered_mac(mac: str) -> bool:
    now = time.monotonic()
    cached = _registered_cache.get(mac)
    if cached is not None and cached[1] > now:
        return cached[0]  # answered from memory, no database query

    with Session(engine) as session:
        statement = select(Purifier.id).where(Purifier.mac_address == mac)
        # "Registered" here = a row exists for this MAC. If you mean "claimed by a user", add:
        # statement = statement.where(col(Purifier.user_id).is_not(None))
        registered = session.exec(statement).first() is not None

    _registered_cache[mac] = (registered, now + REGISTERED_CACHE_TTL_S)
    return registered


# ---- Message handling (runs in a worker thread) --------------------------------


def handle_message(topic: ParsedTopic, payload: bytes | str) -> None:
    if not is_registered_mac(topic.mac):
        logger.debug(
            "Ignored %s/%s/%s: MAC not registered", topic.key1, topic.mac, topic.key2
        )
        return

    try:
        data = json.loads(payload)  # accepts bytes and str
    except ValueError:
        logger.warning("Invalid JSON from %s on %s", topic.mac, topic.key2)
        return

    # TODO: store the data. Route on topic.key2 ("readings" / "session")
    if topic.key2 == "session":
        print("The message received is from session topic")

    if topic.key2 == "readings":
        print("The message received is from readings topic")

    print(f"[{topic.mac}] {topic.key2}: {data}")


# ---- Listener --------------------------------------------------------------------


async def mqtt_listener():
    while True:
        try:
            async with aiomqtt.Client(
                hostname=MQTT_HOST,
                port=MQTT_PORT,
                username=MQTT_USERNAME,
                password=MQTT_PASSWORD,
            ) as client:
                await client.subscribe(WP_READING_TOPIC)
                await client.subscribe(WP_SESSION_TOPIC)

                async for message in client.messages:
                    # 1) Cheap checks first, in the event loop and without touching the database
                    topic = parse_topic(str(message.topic))
                    if topic is None:
                        logger.warning(
                            "Ignored topic with unexpected structure: %s", message.topic
                        )
                        continue

                    payload = message.payload
                    if not isinstance(payload, (bytes, bytearray, str)):
                        continue  # empty or non-text payload

                    # 2) The registered check and the processing use the sync SQLModel session,
                    #    so they run in a worker thread. One bad message must never stop the listener.
                    try:
                        await asyncio.to_thread(handle_message, topic, payload)
                    except Exception:
                        logger.exception(
                            "Error while handling a message from %s", topic.mac
                        )
        except aiomqtt.MqttError as error:
            logger.warning("MQTT connection lost (%s), retrying in 5 s", error)
            await asyncio.sleep(5)  # Backoff before reconnecting
