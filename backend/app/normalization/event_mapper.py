"""Source-to-canonical event type mapping and weapon/ability resolution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.schemas.events import CanonicalEventType

# Verified fallback GUID dictionary observed in VCT 2024 Patch 8.07 snapshots.
VERIFIED_WEAPON_GUIDS: dict[str, str] = {
    "29A0CFAB-485B-F5D5-779A-B59F85E204A8": "Classic",
    "42DA8CCC-40D5-AFFC-BEEC-15AA47B42EDA": "Shorty",
    "44D4E95C-4157-0037-81B2-17841BF2E8E3": "Frenzy",
    "1BAA85B4-4C70-1284-64BB-6481DFC3BB4E": "Ghost",
    "E336C6B8-418D-9340-D77F-7A9E4CFE0702": "Sheriff",
    "462080D1-4035-2937-7C09-27AA2A5C27A7": "Spectre",
    "EC845BF4-4F79-DDDA-A3DA-0DB3774B2794": "Judge",
    "AE3DE142-4D85-2547-DD26-4E90BED35CF7": "Bulldog",
    "4ADE7FAA-4CF1-8376-95EF-39884480959B": "Guardian",
    "EE8E8D15-496B-07AC-E5F6-8FAE5D4C7B1A": "Phantom",
    "9C82E19D-4575-0200-1A81-3EACF00CF872": "Vandal",
    "C4883E50-4494-202C-3EC3-6B8A9284F00B": "Marshal",
    "5F0AAF7A-4289-3998-D5FF-EB9A5CF7EF5C": "Outlaw",
    "A03B24D3-4319-996D-0F8C-94BBFBA1DFC7": "Operator",
    "63E6C2B6-4A8E-869C-3D4C-E38355226584": "Odin",
    "2F59173C-4BED-B6C3-2191-DEA9B58BE9C7": "Melee",
}

# Raw high-frequency / non-state-transition payloads excluded from canonical event stream.
NON_COMPETITIVE_RAW_KEYS: frozenset[str] = frozenset(
    {
        "snapshot",
        "observerTarget",
        "configuration",
        "damageEvent",
        "abilityUsed",
        "inventoryTransaction",
        "playerSpawn",
        "roundCeremony",
        "gameDecided",
    }
)


@dataclass(frozen=True)
class MappedEventSemantics:
    """Result of mapping a raw source event key and payload to canonical semantics."""

    canonical_type: CanonicalEventType
    source_event_type: str
    is_cleanup: bool = False
    spike_site: str | None = None
    extra_metadata: dict[str, Any] | None = None


def map_vct_hackathon_event(raw_event: dict[str, Any]) -> MappedEventSemantics:
    """Map one VCT Hackathon telemetry event without conflating checkpoints or attempts."""
    payload_keys = [k for k in raw_event if k not in ("metadata", "platformGameId")]
    if not payload_keys:
        return MappedEventSemantics(CanonicalEventType.UNKNOWN, "EMPTY_PAYLOAD")

    key = payload_keys[0]
    payload = raw_event.get(key) or {}

    if key in NON_COMPETITIVE_RAW_KEYS:
        return MappedEventSemantics(CanonicalEventType.UNKNOWN, key, is_cleanup=True)

    if key == "roundStarted":
        return MappedEventSemantics(CanonicalEventType.ROUND_START, key)
    if key == "gamePhase":
        phase = str(payload.get("phase") or "")
        if phase == "IN_ROUND":
            return MappedEventSemantics(
                CanonicalEventType.ROUND_ACTIVE_START,
                f"gamePhase:{phase}",
                extra_metadata={"phase": phase},
            )
        return MappedEventSemantics(
            CanonicalEventType.PHASE_CHANGE,
            f"gamePhase:{phase}",
            extra_metadata={"phase": phase},
        )
    if key == "playerDied":
        return MappedEventSemantics(CanonicalEventType.KILL, key)
    if key == "playerDowned":
        return MappedEventSemantics(CanonicalEventType.PLAYER_DOWNED, key)
    if key == "playerRecovered":
        return MappedEventSemantics(CanonicalEventType.PLAYER_RECOVERED, key)
    if key == "playerRevived":
        return MappedEventSemantics(CanonicalEventType.PLAYER_REVIVED, key)
    if key == "spikePlantStarted":
        return MappedEventSemantics(CanonicalEventType.SPIKE_PLANT_STARTED, key)
    if key == "spikePlantStopped":
        return MappedEventSemantics(CanonicalEventType.SPIKE_PLANT_STOPPED, key)
    if key == "spikePlantCompleted":
        loc = payload.get("plantLocation")
        return MappedEventSemantics(
            CanonicalEventType.SPIKE_PLANTED,
            key,
            extra_metadata={"plant_location": loc} if isinstance(loc, dict) else None,
        )
    if key == "spikeDefuseStarted":
        return MappedEventSemantics(CanonicalEventType.SPIKE_DEFUSE_STARTED, key)
    if key == "spikeDefuseStopped":
        return MappedEventSemantics(CanonicalEventType.SPIKE_DEFUSE_STOPPED, key)
    if key == "spikeDefuseCheckpointReached":
        return MappedEventSemantics(
            CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT,
            key,
            extra_metadata={"progress": payload.get("progress")},
        )
    if key == "spikeStatus":
        status = str(payload.get("status") or "")
        if status == "EXPLODED":
            return MappedEventSemantics(CanonicalEventType.SPIKE_DETONATED, f"spikeStatus:{status}")
        return MappedEventSemantics(CanonicalEventType.UNKNOWN, f"spikeStatus:{status}", is_cleanup=True)
    if key == "roundDecided":
        result = payload.get("result", {})
        cause = result.get("spikeModeResult", {}).get("cause")
        winner = result.get("winningTeam", {}).get("value")
        return MappedEventSemantics(
            CanonicalEventType.ROUND_DECIDED,
            key,
            extra_metadata={"cause": cause, "winning_team_source_id": winner},
        )
    if key == "roundEnded":
        return MappedEventSemantics(CanonicalEventType.ROUND_END, key)

    return MappedEventSemantics(CanonicalEventType.UNKNOWN, key)


def resolve_kill_weapon(
    player_died_payload: dict[str, Any],
    guid_lookup: dict[str, str],
) -> tuple[str | None, str | None, str]:
    """Resolve weapon, ability, or spike hazard attribution for a playerDied record.

    Returns (weapon_id, weapon_name, attribution_kind). Never guesses from prior inventory.
    """
    hazard = player_died_payload.get("hazard")
    if isinstance(hazard, dict) and hazard:
        htype = str(hazard.get("type") or "HAZARD")
        hname = str(hazard.get("displayName") or htype)
        return f"hazard:{htype}", f"Spike Explosion" if htype == "SPIKE" else hname, "HAZARD"

    ability = player_died_payload.get("ability")
    if isinstance(ability, dict) and ability:
        fb = ability.get("fallback") or {}
        aguid = str(fb.get("guid") or "")
        slot = str((fb.get("inventorySlot") or {}).get("slot") or "ABILITY")
        display = str(fb.get("displayName") or "").strip()
        if display:
            return aguid or None, display, "ABILITY"
        return aguid or None, f"Ability ({slot})", "ABILITY"

    weapon = player_died_payload.get("weapon")
    if isinstance(weapon, dict) and weapon:
        fb = weapon.get("fallback") or {}
        wguid = str(fb.get("guid") or "").strip()
        display = str(fb.get("displayName") or "").strip()
        if display:
            return wguid or None, display, "WEAPON"
        if wguid:
            resolved = guid_lookup.get(wguid) or VERIFIED_WEAPON_GUIDS.get(wguid)
            return wguid, resolved, "WEAPON" if resolved else "UNKNOWN_WEAPON"

    return None, None, "UNKNOWN"
