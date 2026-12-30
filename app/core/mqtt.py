import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import re
import time
from typing import Any, Optional

import aiomqtt
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.core.config import settings
from app.core.database import engine
from app.exceptions.purifier import PurifierNotFoundError
from app.models.purifier import Purifier
from app.repositories import purifier_session
from app.repositories import purifier_session, reading as reading_repo

logger = logging.getLogger(__name__)

MQTT_HOST = settings.mqtt_host
MQTT_USERNAME = settings.mqtt_username
MQTT_PASSWORD = settings.mqtt_password
MQTT_PORT = settings.mqtt_port

WP_READING_TOPIC = settings.wp_reading_topic
WP_SESSION_TOPIC = settings.wp_session_topic

# ---- Topic parsing -------------------------------------------------------------

MAC_PATTERN = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")


@dataclass(frozen=True)
class ParsedTopic:
    key1: str
    mac: str
    key2: str


def parse_topic(topic: str) -> Optional[ParsedTopic]:
    """Split "<key1>/<mac>/<key2>" and validate the MAC. Returns None if the topic doesn't fit."""
    parts = topic.split("/")
    if len(parts) != 3:
        return None

    key1, raw_mac, key2 = parts
    mac = raw_mac.upper()
    if not MAC_PATTERN.fullmatch(mac):
        return None

    return ParsedTopic(key1=key1, mac=mac, key2=key2)


# ---- "Is this MAC registered?" with a small cache ------------------------------

REGISTERED_CACHE_TTL_S = 30
_registered_cache: dict[str, tuple[bool, float]] = {}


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
        return cached[0]

    with Session(engine) as session:
        statement = select(Purifier.id).where(Purifier.mac_address == mac)
        registered = session.exec(statement).first() is not None

    _registered_cache[mac] = (registered, now + REGISTERED_CACHE_TTL_S)
    return registered


# ---- Message handling (runs in a worker thread) --------------------------------


def _parse_iso_datetime(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _normalize_session_payload(data: dict[str, Any], mac: str) -> dict[str, Any]:
    is_finished = bool(data.get("is_finished", False))
    recorded_at = _parse_iso_datetime(data.get("recorded_at"))
    started_at = _parse_iso_datetime(data.get("started_at"))
    ended_at = _parse_iso_datetime(data.get("ended_at"))

    if is_finished:
        if ended_at is None and recorded_at is not None:
            ended_at = recorded_at
        status = data.get("status") or "completed"
    else:
        if started_at is None and recorded_at is not None:
            started_at = recorded_at
        status = data.get("status") or "running"

    mapped: dict[str, Any] = {
        "session_id": data.get("session_id"),
        "mac_address": data.get("mac_address") or mac,
        "status": status,
        "is_finished": is_finished,
        "started_at": started_at,
        "ended_at": ended_at,
        "predicted_dose_gram": data.get("predicted_dose_gram"),
        "mixing_duration_min": data.get("mixing_duration_min"),
        "settling_duration_min": data.get("settling_duration_min"),
        "volume_liter": data.get("volume_liter"),
        "initial_ph": data.get("initial_ph"),
        "initial_tds_ppm": data.get("initial_tds_ppm"),
        "initial_turbidity_voltage": data.get("initial_turbidity_voltage"),
        "initial_distance_cm": data.get("initial_distance_cm"),
        "initial_temperature_celcius": data.get("initial_temperature_celcius"),
        "final_ph": data.get("final_ph"),
        "final_tds_ppm": data.get("final_tds_ppm"),
        "final_turbidity_voltage": data.get("final_turbidity_voltage"),
        "final_distance_cm": data.get("final_distance_cm"),
        "final_temperature_celcius": data.get("final_temperature_celcius"),
    }
    return mapped


def handle_message(topic: ParsedTopic, payload: bytes | str) -> None:
    received_at = datetime.now(timezone.utc)

    if not is_registered_mac(topic.mac):
        logger.debug(
            "Ignored %s/%s/%s: MAC not registered", topic.key1, topic.mac, topic.key2
        )
        return

    try:
        data = json.loads(payload)
    except ValueError:
        logger.warning("Invalid JSON from %s on %s", topic.mac, topic.key2)
        return

    if not isinstance(data, dict):
        logger.warning("Expected JSON object from %s on %s", topic.mac, topic.key2)
        return

    with Session(engine) as db:
        if topic.key2 == "session":
            session_fields = _normalize_session_payload(data, topic.mac)
            try:
                record = purifier_session.upsert_purifier_session(
                    db=db,
                    fields=session_fields,
                    mac_address=topic.mac,
                )
                logger.info(
                    "Upserted purifier session %s (status=%s) for %s",
                    record.id,
                    record.status,
                    topic.mac,
                )
            except (PurifierNotFoundError, ValueError) as exc:
                logger.warning("Skipped session payload from %s: %s", topic.mac, exc)
                return

        elif topic.key2 == "readings":
            try:
                record = reading_repo.create_reading(
                    db=db,
                    fields=data,
                    received_at=received_at,
                )
                if record is None:
                    logger.debug(
                        "Duplicate reading ignored for session %s from %s",
                        data.get("session_id"),
                        topic.mac,
                    )
                else:
                    logger.debug(
                        "Inserted reading for session %s at %s",
                        record.session_id,
                        record.recorded_at.isoformat(),
                    )
            except IntegrityError as exc:
                logger.warning(
                    "Skipped reading from %s (missing session or constraint): %s",
                    topic.mac,
                    exc,
                )
            except ValueError as exc:
                logger.warning("Invalid reading payload from %s: %s", topic.mac, exc)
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
                    topic = parse_topic(str(message.topic))
                    if topic is None:
                        logger.warning(
                            "Ignored topic with unexpected structure: %s", message.topic
                        )
                        continue

                    payload = message.payload
                    if not isinstance(payload, (bytes, bytearray, str)):
                        continue

                    try:
                        await asyncio.to_thread(handle_message, topic, payload)
                    except Exception:
                        logger.exception(
                            "Error while handling a message from %s", topic.mac
                        )
        except aiomqtt.MqttError as error:
            logger.warning("MQTT connection lost (%s), retrying in 5 s", error)
            await asyncio.sleep(5)
