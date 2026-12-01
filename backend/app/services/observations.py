from dataclasses import dataclass
from datetime import datetime

from app.models import PriceSnapshot
from app.services.collector import _snapshot_observation_key, _source_time_is_fresh


@dataclass
class ObservationGroup:
    snapshot: PriceSnapshot
    seen_count: int
    last_seen_at: datetime


def group_observations(snapshots: list[PriceSnapshot]) -> list[ObservationGroup]:
    groups: dict[str, ObservationGroup] = {}
    for snapshot in sorted(snapshots, key=lambda s: (s.collected_at, s.id)):
        if snapshot.is_demo:
            continue
        try:
            key = _snapshot_observation_key(snapshot)
        except ValueError:
            continue
        last_seen = max(snapshot.collected_at, snapshot.last_seen_at or snapshot.collected_at)
        count = snapshot.seen_count or 1
        group = groups.get(key)
        if group is None:
            groups[key] = ObservationGroup(snapshot, count, last_seen)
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
