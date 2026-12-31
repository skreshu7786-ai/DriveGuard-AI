"""Explainable preliminary rule-based accident severity triage (NOT medical diagnosis)."""
from __future__ import annotations

TRIAGE_DISCLAIMER = (
    "PRELIMINARY TRIAGE ONLY — NOT A MEDICAL DIAGNOSIS. Severity is calculated by "
    "explainable heuristic rules from sensor telemetry, vision confidence, and reported "
    "injuries. Authorized emergency responders must verify and update triage clinically."
)


def assess_preliminary_severity(
    *,
    peak_accel_g: float,
    peak_gyro_dps: float,
    speed_at_impact_kmh: float,
    vision_score: float,
    reported_injuries: int = 0,
    accident_confidence: float = 0.0,
) -> tuple[str, float, dict]:
    """
    Returns (severity_level: 'low'|'medium'|'high', severity_score: 0..100, explanation_dict).
    """
    factors: list[dict] = []
    score = 0.0

    # 1. Impact G-force (up to 35 points)
    if peak_accel_g >= 6.0:
        pts = 35.0
        reason = f"Severe peak acceleration ({peak_accel_g:.2f}g >= 6.0g)"
    elif peak_accel_g >= 4.0:
        pts = 24.0
        reason = f"Strong impact acceleration ({peak_accel_g:.2f}g >= 4.0g)"
    elif peak_accel_g >= 2.5:
        pts = 13.0
        reason = f"Moderate acceleration spike ({peak_accel_g:.2f}g >= 2.5g)"
    else:
        pts = 4.0
        reason = f"Low peak acceleration ({peak_accel_g:.2f}g < 2.5g)"
    score += pts
    factors.append({"factor": "peak_acceleration_g", "value": round(peak_accel_g, 2), "points": pts, "reason": reason})

    # 2. Angular velocity / rollover cue (up to 20 points)
    if peak_gyro_dps >= 220.0:
        pts = 20.0
        reason = f"High rotational velocity / rollover indicator ({peak_gyro_dps:.1f} dps >= 220)"
    elif peak_gyro_dps >= 120.0:
        pts = 11.0
        reason = f"Elevated rotational velocity ({peak_gyro_dps:.1f} dps >= 120)"
    else:
        pts = 2.0
        reason = f"Stable vehicle orientation ({peak_gyro_dps:.1f} dps < 120)"
    score += pts
    factors.append({"factor": "peak_gyro_dps", "value": round(peak_gyro_dps, 1), "points": pts, "reason": reason})

    # 3. Pre-impact speed (up to 15 points)
    if speed_at_impact_kmh >= 80:
        pts = 15.0
        reason = f"High speed near event ({speed_at_impact_kmh:.1f} km/h >= 80)"
    elif speed_at_impact_kmh >= 45:
        pts = 9.0
        reason = f"Moderate speed near event ({speed_at_impact_kmh:.1f} km/h >= 45)"
    else:
        pts = 3.0
        reason = f"Low speed near event ({speed_at_impact_kmh:.1f} km/h < 45)"
    score += pts
    factors.append({"factor": "speed_at_impact_kmh", "value": round(speed_at_impact_kmh, 1), "points": pts, "reason": reason})

    # 4. Vision / collision evidence score (up to 15 points)
    if vision_score >= 0.70:
        pts = 15.0
        reason = f"Strong visual collision evidence ({vision_score:.2f})"
    elif vision_score >= 0.45:
        pts = 9.0
        reason = f"Moderate visual anomaly evidence ({vision_score:.2f})"
    else:
        pts = 2.0 if vision_score > 0 else 0.0
        reason = "No strong camera collision evidence provided" if vision_score <= 0.1 else f"Low visual evidence ({vision_score:.2f})"
    score += pts
    factors.append({"factor": "vision_evidence_score", "value": round(vision_score, 3), "points": pts, "reason": reason})

    # 5. Reported injuries (up to 30 points)
    if reported_injuries >= 2:
        pts = 30.0
        reason = f"Multiple injuries reported ({reported_injuries})"
    elif reported_injuries == 1:
        pts = 20.0
        reason = "One injury reported"
    else:
        pts = 0.0
        reason = "No injuries reported at detection time"
    score += pts
    factors.append({"factor": "reported_injuries", "value": reported_injuries, "points": pts, "reason": reason})

    total_score = round(min(100.0, score), 2)
    if reported_injuries >= 1 or total_score >= 65.0 or (peak_accel_g >= 6.0 and peak_gyro_dps >= 220.0):
        level = "high"
    elif total_score >= 38.0 or accident_confidence >= 0.70:
        level = "medium"
    else:
        level = "low"

    explanation = {
        "disclaimer": TRIAGE_DISCLAIMER,
        "total_score": total_score,
        "max_score": 100.0,
        "rules_version": "1.0",
        "level": level,
        "factors": factors,
    }
    return level, total_score, explanation
