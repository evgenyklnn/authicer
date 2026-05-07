import ipaddress
import logging
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.user_ip import UserIpAddress

logger = logging.getLogger(__name__)


def get_ip_address(db: Session, user_id: UUID) -> str | None:
    ip_record = db.query(UserIpAddress).filter(UserIpAddress.user_id == user_id).first()
    if ip_record is None:
        return None
    return ip_record.ip


def _lookup_ip_payload(ip: str) -> dict | None:
    try:
        parsed_ip = ipaddress.ip_address(ip)
    except ValueError:
        logger.warning("ip_lookup_invalid_ip: %s", ip)
        return None

    if parsed_ip.is_private or parsed_ip.is_loopback or parsed_ip.is_reserved or parsed_ip.is_link_local:
        return None

    url = f"{settings.ip_lookup_base_url.rstrip('/')}/{ip}"
    try:
        with httpx.Client(timeout=settings.ip_lookup_timeout_seconds) as client:
            response = client.get(url)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("ip_lookup_failed ip=%s error=%s", ip, type(exc).__name__)
        return None

    success = payload.get("success")
    if success is False:
        logger.warning("ip_lookup_unsuccessful ip=%s", ip)
        return None

    return payload


def lookup_ip_details(ip: str) -> tuple[str | None, float | None, float | None]:
    payload = _lookup_ip_payload(ip)
    if payload is None:
        return None, None, None

    country = payload.get("country")
    latitude = payload.get("latitude")
    longitude = payload.get("longitude")
    if isinstance(country, str) and country.strip():
        country_value = country.strip()
    else:
        country_value = None

    latitude_value = float(latitude) if isinstance(latitude, (int, float)) else None
    longitude_value = float(longitude) if isinstance(longitude, (int, float)) else None
    return country_value, latitude_value, longitude_value


def save_user_ip(db: Session, user_id: UUID | None, ip: str) -> None:
    if user_id is None:
        return

    country, latitude, longitude = lookup_ip_details(ip)
    ip_record = db.query(UserIpAddress).filter(UserIpAddress.user_id == user_id).first()
    if ip_record is None:
        ip_record = UserIpAddress(
            user_id=user_id,
            ip=ip,
            country=country,
            latitude=latitude,
            longitude=longitude,
        )
    else:
        ip_record.ip = ip
        ip_record.country = country
        ip_record.latitude = latitude
        ip_record.longitude = longitude

    db.add(ip_record)
    db.commit()


def ensure_ip_coordinates(db: Session, ip_record: UserIpAddress) -> UserIpAddress:
    if ip_record.latitude is not None and ip_record.longitude is not None:
        return ip_record

    country, latitude, longitude = lookup_ip_details(ip_record.ip)
    if country is not None and not ip_record.country:
        ip_record.country = country
    ip_record.latitude = latitude
    ip_record.longitude = longitude
    db.add(ip_record)
    db.commit()
    db.refresh(ip_record)
    return ip_record


def get_all_ip_records(db: Session) -> list[UserIpAddress]:
    return list(db.scalars(select(UserIpAddress)).all())
