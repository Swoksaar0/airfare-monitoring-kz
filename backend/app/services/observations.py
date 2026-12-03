from dataclasses import dataclass
from datetime import datetime

from app.models import PriceSnapshot
from app.services.collector import (
    _cache_slot, _same_cache_episode, _snapshot_fields,
    _snapshot_observation_key, _source_time_is_fresh, _unknown_cache,
)


@dataclass
class ObservationGroup:
    snapshot: PriceSnapshot
    seen_count: int
    last_seen_at: datetime


def group_observations(snapshots: list[PriceSnapshot]) -> list[ObservationGroup]:
    groups: dict[str, ObservationGroup] = {}
    latest_by_slot: dict[tuple, ObservationGroup] = {}
    for snapshot in sorted(snapshots, key=lambda s: (s.collected_at, s.id)):
        if snapshot.is_demo:
            continue
        try:
            key = _snapshot_observation_key(snapshot)
        except ValueError:
            continue
        last_seen = max(snapshot.collected_at, snapshot.last_seen_at or snapshot.collected_at)
        count = snapshot.seen_count or 1
        fields = _snapshot_fields(snapshot)
        slot = _cache_slot(snapshot.route_id, fields)
        group = groups.get(key)
        if group is None and _unknown_cache(fields):
            latest = latest_by_slot.get(slot)
            if latest is not None and _same_cache_episode(latest.snapshot, fields):
                group = latest
        if group is None:
            group = ObservationGroup(snapshot, count, last_seen)
            groups[key] = group
            latest_by_slot[slot] = group
        else:
            group.seen_count += count
            group.last_seen_at = max(group.last_seen_at, last_seen)
    return list(groups.values())


def is_current_observation(snapshot: PriceSnapshot, now: datetime) -> bool:
    return (
        snapshot.collected_at <= now
        and snapshot.is_fresh
        and _source_time_is_fresh(snapshot.source_found_at, snapshot.collected_at)
        and _source_time_is_fresh(snapshot.source_found_at, now)
    )
