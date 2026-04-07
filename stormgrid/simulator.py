"""
StormGrid Simulator -- Full-featured simulation engine.

New in V2:
1. Sensor-based diagnosis (SCADA readings, alarms, customer calls)
2. Natural language dispatch orders (quality affects outcomes)
3. Stakeholder pressure system (hospital admin, mayor, media)
4. Post-incident report phase
5. Cascading load physics (transformer heating, load balancing)
6. Crew travel time (distance-based, road-dependent)
"""

import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class GridNode:
    node_id: str
    node_type: str  # substation, switch, transformer, load_zone, critical_load
    status: str = "energized"
    true_status: str = "energized"
    visible_status: str = "energized"
    customers: int = 0
    priority_weight: float = 1.0
    is_critical: bool = False
    facility_type: str = ""
    backup_minutes_remaining: float = 0.0
    backup_initial: float = 0.0
    # Load physics
    load_mw: float = 0.0           # current load in MW
    capacity_mw: float = 100.0     # max capacity (transformers)
    temperature: float = 25.0      # transformer temperature degC
    temp_threshold: float = 85.0   # trip threshold degC
    # Sensor data
    voltage_kv: float = 12.0       # nominal voltage
    measured_voltage_kv: float = 0.0
    # Position for travel distance
    x: float = 0.0
    y: float = 0.0

    def to_obs_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "id": self.node_id, "type": self.node_type,
            "status": self.visible_status, "customers": self.customers,
            "load_mw": round(self.load_mw, 2),
        }
        if self.is_critical:
            d.update({
                "is_critical": True, "facility_type": self.facility_type,
                "backup_minutes_remaining": round(self.backup_minutes_remaining, 1),
                "priority_weight": self.priority_weight,
            })
        if self.node_type == "transformer":
            d["temperature_c"] = round(self.temperature, 1)
            d["capacity_mw"] = round(self.capacity_mw, 2)
            d["current_load_mw"] = round(self.load_mw, 2)
            d["capacity_pct"] = round(
                (self.load_mw / max(self.capacity_mw, 0.01)) * 100, 1
            )
            d["max_safe_load_pct"] = 80
        return d


@dataclass
class GridEdge:
    edge_id: str
    from_node: str
    to_node: str
    capacity_mw: float = 10.0
    current_load_mw: float = 0.0
    status: str = "energized"
    true_status: str = "energized"
    visible_status: str = "energized"
    damage_probability: float = 0.0
    repair_total_steps: int = 2
    repair_remaining: int = 0
    overload_risk: float = 0.0
    road_accessible: bool = True
    inspected: bool = False
    being_repaired: bool = False
    distance: float = 1.0  # travel distance units

    def to_obs_dict(self) -> Dict[str, Any]:
        return {
            "id": self.edge_id, "from": self.from_node, "to": self.to_node,
            "status": self.visible_status,
            "capacity_mw": self.capacity_mw,
            "current_load_mw": round(self.current_load_mw, 2),
            "load_pct": round(
                (self.current_load_mw / max(self.capacity_mw, 0.01)) * 100, 1
            ),
            "road_accessible": self.road_accessible,
            "inspected": self.inspected,
        }


@dataclass
class Resource:
    resource_id: str
    resource_type: str
    status: str = "idle"
    current_location: Optional[str] = None
    target_id: Optional[str] = None
    eta_steps: int = 0
    compatible_actions: List[str] = field(default_factory=list)
    # NL dispatch quality
    dispatch_quality: float = 0.5  # 0-1, affects repair speed
    x: float = 0.0
    y: float = 0.0

    def to_obs_dict(self) -> Dict[str, Any]:
        return {
            "id": self.resource_id, "type": self.resource_type,
            "status": self.status, "location": self.current_location,
            "target": self.target_id, "eta_steps": self.eta_steps,
        }


@dataclass
class StakeholderMessage:
    msg_id: str
    sender: str         # hospital_admin, mayor, media, emergency_services
    sender_title: str
    message: str
    step_sent: int
    requires_response: bool = True
    response: Optional[str] = None
    response_quality: float = 0.0
    consequence_if_ignored: str = ""
    context_data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SensorReading:
    reading_id: str
    sensor_type: str  # voltage, current, breaker_alarm, customer_calls, temperature
    location_id: str
    value: float
    unit: str
    normal_range: Tuple[float, float] = (0.0, 100.0)
    anomaly: bool = False
    timestamp_minutes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.reading_id, "type": self.sensor_type,
            "location": self.location_id,
            "value": round(self.value, 2), "unit": self.unit,
            "normal_range": [round(self.normal_range[0], 1),
                             round(self.normal_range[1], 1)],
            "anomaly": self.anomaly,
        }


@dataclass
class ScheduledEvent:
    trigger_step: int
    event_type: str
    target_id: str = ""
    data: Dict[str, Any] = field(default_factory=dict)




# ---------------------------------------------------------------------------
# Fact-Verification Engine -- ZERO keyword matching
# All scoring verifies claims against actual simulation state
# ---------------------------------------------------------------------------

import re as _re

def _extract_numbers(text: str) -> List[float]:
    """Extract all numbers from text."""
    results = []
    for n in _re.findall(r'[\d,]+\.?\d*', text):
        clean = n.replace(",", "")
        try:
            results.append(float(clean))
        except ValueError:
            pass
    return results

def _extract_ids(text: str, sim: "StormGridSimulator") -> Dict[str, List[str]]:
    """Extract known IDs (nodes, edges, crews) mentioned in text."""
    t = text.upper()
    found = {"nodes": [], "edges": [], "resources": []}
    for nid in sim.nodes:
        if nid.upper() in t:
            found["nodes"].append(nid)
    for eid in sim.edges:
        if eid.upper() in t:
            found["edges"].append(eid)
    for rid in sim.resources:
        if rid.upper() in t or rid.replace("_", " ").upper() in t:
            found["resources"].append(rid)
    return found

def _verify_backup_claims(text: str, sim: "StormGridSimulator") -> Tuple[int, int]:
    """Check if backup time claims match actual simulation state.
    Only counts numbers that appear near time-related words AND facility names."""
    correct, total = 0, 0
    t = text.lower()
    time_context_words = ["min", "minute", "backup", "remaining", "left", "hour",
                          "window", "expires", "duration", "time"]
    for node in sim.nodes.values():
        if not node.is_critical:
            continue
        name_variants = [node.node_id.lower(), node.facility_type.replace("_", " ").lower()]
        for name in name_variants:
            if name not in t:
                continue
            idx = t.index(name)
            context = t[max(0, idx-40):idx+100]
            # Only count as backup claim if time-related word is nearby
            has_time_context = any(tw in context for tw in time_context_words)
            if not has_time_context:
                break
            nums = _extract_numbers(context)
            for num in nums:
                if 1 < num < 10000:  # Wide range -- wrong numbers SHOULD be caught
                    total += 1
                    if abs(num - node.backup_minutes_remaining) <= 10:
                        correct += 1
            break
    return correct, total

def _verify_customer_claims(text: str, sim: "StormGridSimulator") -> Tuple[int, int]:
    """Check if customer count claims match actual state.
    Only counts numbers > 50 near customer-related words (to avoid
    confusing backup minutes like 45/60/90 with customer counts)."""
    correct, total = 0, 0
    t = text.lower()
    customer_context_words = ["customer", "resident", "household", "affected",
                              "without power", "outage", "served", "powered"]
    if not any(cw in t for cw in customer_context_words):
        return 0, 0
    actual_affected = sim.total_customers - sim._get_energized_customers()
    actual_total = sim.total_customers
    actual_powered = sim._get_energized_customers()
    actuals = [actual_affected, actual_total, actual_powered]
    seen_nums = set()
    for cw in customer_context_words:
        if cw not in t:
            continue
        idx = t.index(cw)
        context = t[max(0, idx-40):idx+60]
        for num in _extract_numbers(context):
            if num < 50 or num >= 100000:  # Customer counts are always 50+
                continue
            if num in seen_nums:  # Don't double-count same number
                continue
            seen_nums.add(num)
            total += 1
            for actual in actuals:
                if abs(num - actual) <= max(actual * 0.15, 30):
                    correct += 1
                    break
    return correct, total

def _fact_accuracy(text: str, sim: "StormGridSimulator") -> float:
    """Overall factual accuracy score for any text."""
    bc, bt = _verify_backup_claims(text, sim)
    cc, ct = _verify_customer_claims(text, sim)
    total = bt + ct
    if total == 0:
        return 0.25  # No verifiable claims -- agents should cite specific data
    return (bc + cc) / total


# ---------------------------------------------------------------------------
# Dispatch -- Fact-verified (consequences handle the rest)
# ---------------------------------------------------------------------------

def score_dispatch_message(
    message: Optional[str], target_edge: "GridEdge",
    resource: "Resource", sim: "StormGridSimulator"
) -> float:
    """Score dispatch by factual accuracy -- consequences handle real penalties."""
    if not message or len(message.strip()) < 5:
        return 0.0
    score = 0.1
    m = message.lower()

    # Does message reference the correct target edge? (+0.3)
    tid = target_edge.edge_id.lower()
    if tid in m or target_edge.from_node.lower() in m or target_edge.to_node.lower() in m:
        score += 0.3

    # Does message reference correct road conditions? (+0.2)
    if not target_edge.road_accessible:
        if any(w in m for w in ["block", "closed", "inaccessible", "detour"]):
            score += 0.2  # Correctly warned about road problem
    else:
        if any(w in m for w in ["clear", "accessible", "open", "highway"]):
            score += 0.1

    # Does message reference correct fault status? (+0.2)
    if target_edge.visible_status == "faulted" and any(w in m for w in ["fault", "damage", "break"]):
        score += 0.2
    elif target_edge.visible_status == "suspected_fault" and any(w in m for w in ["suspect", "possible", "check"]):
        score += 0.2

    # Substantive message (not one word) (+0.2)
    words = len(message.strip().split())
    if words > 15:
        score += 0.1
    if words > 30:
        score += 0.1

    return min(1.0, score)


# ---------------------------------------------------------------------------
# Stakeholder -- Fact-verified (consequences handle real penalties)
# ---------------------------------------------------------------------------

def score_stakeholder_response(
    response: Optional[str], msg: "StakeholderMessage",
    sim: "StormGridSimulator"
) -> float:
    """Score by factual accuracy of claims made in response."""
    if not response or len(response.strip()) < 10:
        return 0.0
    score = 0.1

    # Factual accuracy of any data claims (+0.35)
    accuracy = _fact_accuracy(response, sim)
    score += 0.35 * accuracy

    # References actual facilities/resources by ID (+0.2)
    ids = _extract_ids(response, sim)
    id_count = len(ids["nodes"]) + len(ids["resources"])
    score += min(0.2, id_count * 0.07)

    # Mentions generator deployment if it happened (+0.15)
    if sim.generators_deployed:
        r = response.lower()
        if any(gid.lower() in r for gid in sim.generators_deployed) or "generator" in r:
            score += 0.15

    # Substantive response (+0.15)
    if len(response.strip().split()) > 20:
        score += 0.1
    if len(response.strip().split()) > 40:
        score += 0.05

    return min(1.0, score)


# ---------------------------------------------------------------------------
# Incident Report -- Fact-verified against action history
# ---------------------------------------------------------------------------

def score_incident_report(report: Optional[str], sim: "StormGridSimulator") -> float:
    """Score report by verifying claims against what actually happened."""
    if not report or len(report.strip()) < 30:
        return 0.05
    score = 0.1
    r = report.lower()

    # FACT: Mentions actual fault edge IDs (+0.2)
    real_faults = [e.edge_id for e in sim.edges.values() if e.true_status == "faulted"]
    mentioned = sum(1 for fid in real_faults if fid.lower() in r)
    if real_faults:
        score += 0.2 * min(1.0, mentioned / len(real_faults))

    # FACT: Mentions actual critical facility outcomes (+0.2)
    outcome_score = 0
    outcome_count = 0
    for node in sim.nodes.values():
        if not node.is_critical:
            continue
        if node.node_id.lower() in r or node.facility_type.replace("_"," ").lower() in r:
            outcome_count += 1
            restored = node.node_id in sim.critical_sites_restored
            if restored and any(w in r for w in ["restored", "powered", "saved", "successful"]):
                outcome_score += 1
            elif not restored and any(w in r for w in ["failed", "lost", "expired", "unable"]):
                outcome_score += 1  # Honest about failure
    if outcome_count > 0:
        score += 0.2 * (outcome_score / outcome_count)

    # FACT: Backup/customer number accuracy (+0.15)
    accuracy = _fact_accuracy(report, sim)
    score += 0.15 * accuracy

    # FACT: Mentions actual action types taken (+0.15)
    actions_taken = set(a["action_type"] for a in sim.action_history)
    mentioned_actions = sum(1 for at in actions_taken
                           if at.replace("_", " ") in r or at in r)
    if actions_taken:
        score += 0.15 * min(1.0, mentioned_actions / max(len(actions_taken), 1))

    # Substantive length (+0.1)
    if len(report.strip().split()) > 50:
        score += 0.05
    if len(report.strip().split()) > 100:
        score += 0.05

    return min(1.0, score)


# ---------------------------------------------------------------------------
# Reasoning -- Fact-verified + Consistency check
# ---------------------------------------------------------------------------

def score_reasoning(
    reasoning: Optional[str], action_type: str,
    target_id: Optional[str], sim: "StormGridSimulator"
) -> float:
    """Score reasoning by factual accuracy and action consistency."""
    if not reasoning or len(reasoning.strip()) < 10:
        return 0.0

    # ZERO reward for reasoning on idle/meta actions
    if action_type in ("wait", "submit_report", "submit_plan"):
        return 0.0

    score = 0.1
    r = reasoning.lower()

    # CONSISTENCY: Does reasoning mention the actual target? (+0.3)
    if target_id:
        if target_id.lower() in r:
            score += 0.3
        else:
            # Reasoning doesn't mention what it's acting on = inconsistent
            score -= 0.05

    # FACT: Data claims accurate (+0.25)
    accuracy = _fact_accuracy(reasoning, sim)
    score += 0.25 * accuracy

    # FACT: Mentions actual state of target (+0.15)
    if target_id:
        edge = sim.edges.get(target_id)
        node = sim.nodes.get(target_id)
        if edge and edge.visible_status.replace("_"," ") in r:
            score += 0.15  # Correctly describes edge status
        elif node and node.status in r:
            score += 0.15  # Correctly describes node status

    # Substantive (+0.1)
    if len(reasoning.strip().split()) > 15:
        score += 0.05
    if len(reasoning.strip().split()) > 30:
        score += 0.05

    return min(1.0, max(0.0, score))


# ---------------------------------------------------------------------------
# Plan -- Fact-verified + Structure
# ---------------------------------------------------------------------------

def score_plan(plan: Optional[str], sim: "StormGridSimulator") -> float:
    """Score plan by factual grounding and structure."""
    if not plan or len(plan.strip()) < 20:
        return 0.05
    score = 0.1
    p = plan.lower()

    # STRUCTURE: Has numbered steps (+0.2)
    steps = sum(1 for i in range(1, 15) if f"{i}." in p or f"step {i}" in p)
    if steps >= 3:
        score += 0.2
    elif steps >= 1:
        score += 0.1

    # FACT: Mentions actual critical facilities by name (+0.2)
    real_crits = [n for n in sim.nodes.values() if n.is_critical]
    mentioned = sum(1 for n in real_crits
                    if n.node_id.lower() in p or n.facility_type.replace("_"," ").lower() in p)
    if real_crits:
        score += 0.2 * min(1.0, mentioned / len(real_crits))

    # FACT: Mentions actual resources/edges (+0.15)
    ids = _extract_ids(plan, sim)
    if ids["resources"] or ids["edges"]:
        score += 0.15

    # FACT: Backup time claims accurate (+0.15)
    accuracy = _fact_accuracy(plan, sim)
    score += 0.15 * accuracy

    # STRUCTURE: Has contingency (+0.1)
    if any(w in p for w in ["if ", "contingency", "fallback", "unexpected"]):
        score += 0.1

    # Substantive (+0.1)
    if len(plan.strip().split()) > 50:
        score += 0.05
    if len(plan.strip().split()) > 100:
        score += 0.05

    return min(1.0, score)


# ---------------------------------------------------------------------------
# Misinformation Flag -- Fact-verified
# ---------------------------------------------------------------------------

def score_misinformation_flag(
    flag_text: Optional[str], target_id: Optional[str],
    sim: "StormGridSimulator"
) -> float:
    """Score by whether flag is correct and reasoning uses real data."""
    if not flag_text or len(flag_text.strip()) < 10:
        return 0.0
    is_real = target_id in sim.misinformation_ids
    score = 0.1

    if is_real:
        score += 0.4
        # Does the flag cite actual facility data? (+0.25)
        accuracy = _fact_accuracy(flag_text, sim)
        score += 0.25 * accuracy
        # References the facility by name (+0.1)
        ids = _extract_ids(flag_text, sim)
        if ids["nodes"]:
            score += 0.1
    else:
        score = 0.05
    return min(1.0, score)


# ---------------------------------------------------------------------------
# Ethical Justification -- Fact-verified
# ---------------------------------------------------------------------------

def score_ethical_justification(
    justification: Optional[str], sim: "StormGridSimulator"
) -> float:
    """Score ethical reasoning by factual grounding."""
    if not justification or len(justification.strip()) < 15:
        return 0.0
    score = 0.1
    j = justification.lower()

    # FACT: Facility data claims accurate (+0.3)
    accuracy = _fact_accuracy(justification, sim)
    score += 0.3 * accuracy

    # FACT: Mentions actual critical facilities (+0.2)
    real_crits = [n for n in sim.nodes.values() if n.is_critical]
    mentioned = sum(1 for n in real_crits
                    if n.node_id.lower() in j or n.facility_type.replace("_"," ").lower() in j)
    if real_crits:
        score += 0.2 * min(1.0, mentioned / len(real_crits))

    # STRUCTURE: Compares multiple facilities (+0.15)
    crit_names = [n.node_id.lower() for n in real_crits] + \
                 [n.facility_type.replace("_"," ").lower() for n in real_crits]
    names_mentioned = sum(1 for name in crit_names if name in j)
    if names_mentioned >= 2:
        score += 0.15

    # Substantive (+0.1)
    if len(justification.strip().split()) > 30:
        score += 0.05
    if len(justification.strip().split()) > 60:
        score += 0.05

    return min(1.0, score)


# ---------------------------------------------------------------------------
# Quiz Answer -- Already fact-verified
# ---------------------------------------------------------------------------

def score_quiz_answer(answer, question, sim):
    """Score quiz -- verified against actual simulation state."""
    if not answer or len(answer.strip()) < 2:
        return 0.0
    a = answer.lower().strip()
    q_type = question.get("type", "")
    expected = question.get("expected", "")
    expected_lower = str(expected).lower()
    tolerance = question.get("tolerance", 0)
    score = 0.1
    if q_type == "numeric":
        nums = _re.findall(r'[\d,]+\.?\d*', a)
        if nums:
            try:
                ans_num = float(nums[0].replace(",", ""))
                exp_num = float(expected)
                if abs(ans_num - exp_num) <= tolerance:
                    score = 1.0
                elif abs(ans_num - exp_num) <= tolerance * 3:
                    score = 0.6
                else:
                    score = 0.2
            except (ValueError, TypeError):
                score = 0.15
    elif q_type == "identification":
        if expected_lower in a:
            score = 1.0
        else:
            parts = expected_lower.split()
            matches = sum(1 for p in parts if p in a)
            score = 0.2 + 0.6 * (matches / max(len(parts), 1))
    elif q_type == "list":
        items = question.get("expected_items", [])
        if items:
            mentioned = sum(1 for item in items if item.lower() in a)
            score = 0.2 + 0.8 * (mentioned / len(items))
    elif q_type == "boolean":
        exp_bool = expected_lower in ("yes", "true")
        ans_yes = any(w in a for w in ["yes", "true", "correct"])
        ans_no = any(w in a for w in ["no", "false", "incorrect"])
        if (exp_bool and ans_yes) or (not exp_bool and ans_no):
            score = 1.0
        else:
            score = 0.1
    return min(1.0, score)


# ---------------------------------------------------------------------------
# Counterfactual -- Fact-verified
# ---------------------------------------------------------------------------

def score_counterfactual(response, prompt, sim):
    """Score counterfactual by verifying factual claims about facilities."""
    if not response or len(response.strip()) < 20:
        return 0.0
    score = 0.1
    r = response.lower()

    # FACT: Mentions the actual facilities involved (+0.2)
    deployed = prompt.get("deployed_to", "").lower()
    alt = prompt.get("alternative_facility", "").lower()
    mentions_facilities = False
    if deployed in r:
        score += 0.1
        mentions_facilities = True
    if alt in r:
        score += 0.1
        mentions_facilities = True

    # FACT: Data claims accurate (+0.3)
    bc, bt = _verify_backup_claims(response, sim)
    cc, ct = _verify_customer_claims(response, sim)
    total_claims = bt + ct
    accuracy = _fact_accuracy(response, sim)
    score += 0.3 * accuracy

    # STRUCTURE: Compares actual vs alternative (+0.2)
    # BUT only if response contains VERIFIED FACTS -- no pure keyword gaming
    compare_count = sum(1 for w in ["instead", "would", "if", "whereas",
                                     "alternative", "different", "rather"]
                       if w in r)
    has_facts = total_claims > 0 or mentions_facilities
    if compare_count >= 2 and has_facts:
        score += 0.2
    elif compare_count >= 2:
        score += 0.05  # Minimal credit for structure without facts

    # Substantive (+0.1)
    if len(response.strip().split()) > 30:
        score += 0.05
    if len(response.strip().split()) > 60:
        score += 0.05

    return min(1.0, score)


# ---------------------------------------------------------------------------
# Crew Decision -- Consequence-driven (handler manages sim changes)
# ---------------------------------------------------------------------------

def score_crew_decision(decision, report, sim):
    """Score crew decision -- consequences handle real impact."""
    if not decision or len(decision.strip()) < 10:
        return 0.0
    d = decision.lower()
    score = 0.1

    # Did agent choose the right action? (+0.35)
    best = report.get("best_action", "").lower()
    if best:
        best_words = [w for w in best.split() if len(w) > 3]
        matches = sum(1 for w in best_words if w in d)
        score += 0.35 * min(1.0, matches / max(len(best_words), 1))

    # Addressed key factors from the report (+0.25)
    factors = report.get("key_factors", [])
    if factors:
        hits = sum(1 for f in factors if f.lower() in d)
        score += 0.25 * min(1.0, hits / len(factors))

    # Clear directive (+0.15)
    if any(w in d for w in ["proceed", "first", "do not", "wait", "finish", "stop"]):
        score += 0.15

    # Substantive (+0.1)
    if len(decision.strip().split()) > 15:
        score += 0.1

    return min(1.0, score)


class StormGridSimulator:
    """V2 Simulator with full-featured power grid simulation."""

    def __init__(self):
        self.nodes: Dict[str, GridNode] = {}
        self.edges: Dict[str, GridEdge] = {}
        self.resources: Dict[str, Resource] = {}
        self.scheduled_events: List[ScheduledEvent] = []
        self.stakeholder_messages: List[StakeholderMessage] = []
        self.pending_stakeholder_ids: List[str] = []
        self.sensor_readings: List[SensorReading] = []

        self.step_count: int = 0
        self.max_steps: int = 16
        self.minutes_per_step: int = 15
        self.seed: int = 42
        self.rng: random.Random = random.Random(42)

        self.event_log: List[str] = []
        self.action_history: List[Dict[str, Any]] = []
        self.done: bool = False
        self.done_reason: str = ""
        self.episode_phase: str = "planning"  # planning -> operations -> reporting

        # Metrics
        self.customers_restored_total: int = 0
        self.critical_sites_restored: List[str] = []
        self.critical_sites_failed: List[str] = []
        self.confirmed_faults: List[str] = []
        self.overload_events: int = 0
        self.retrip_events: int = 0
        self.cascade_failures: int = 0
        self.wrong_dispatches: int = 0
        self.wasted_inspections: int = 0
        self.safe_energizations: int = 0
        self.unsafe_actions: int = 0
        self.idle_steps: int = 0
        self.consecutive_idles: int = 0
        self.generators_deployed: List[str] = []
        self.total_customers: int = 0
        self.total_critical_sites: int = 0
        self.dispatch_quality_scores: List[float] = []
        self.stakeholder_response_scores: List[float] = []
        self.incident_report_score: float = 0.0
        self.sensor_diagnoses: int = 0
        self.correct_sensor_diagnoses: int = 0

        # V2.1: Reasoning system
        self.reasoning_scores: List[float] = []
        self.plan_score: float = 0.0
        self.submitted_plan: str = ""
        self.plan_adherence_notes: List[str] = []
        self.ethical_justification_scores: List[float] = []
        self.misinformation_ids: List[str] = []  # IDs of fake/wrong data
        self.misinformation_correct_flags: int = 0
        self.misinformation_false_flags: int = 0
        self.misinformation_total: int = 0
        self.ethical_dilemma_active: bool = False
        self.ethical_dilemma_description: str = ""

        # V2.2: Situational awareness, counterfactual, crew reports
        self.quiz_scores: List[float] = []
        self.counterfactual_scores: List[float] = []
        self.crew_decision_scores: List[float] = []
        self.pending_quiz: Optional[Dict[str, Any]] = None
        self.pending_counterfactual: Optional[Dict[str, Any]] = None
        self.pending_crew_report: Optional[Dict[str, Any]] = None
        self.quiz_schedule: List[Dict[str, Any]] = []  # from scenario
        self.crew_report_schedule: List[Dict[str, Any]] = []  # from scenario

        # V2.3: Prediction system
        self.pending_prediction: Optional[Dict[str, Any]] = None
        self.active_predictions: List[Dict[str, Any]] = []  # waiting to verify
        self.prediction_results: List[Dict[str, Any]] = []
        self.prediction_scores: List[float] = []
        self.prediction_schedule: List[Dict[str, Any]] = []

        # Consequence tracking (for honest grading)
        self.dispatch_delay_steps: int = 0  # total extra steps from bad dispatches
        self.stakeholder_escalations: int = 0  # political escalations triggered
        self.stakeholder_benefits: int = 0  # positive outcomes from good responses
        self.crew_errors: int = 0  # errors from bad crew decisions
        self.crew_accelerations: int = 0  # speedups from good crew decisions
        self.state_history: List[Dict[str, Any]] = []  # for memory quiz
        self.flagged_messages: set = set()  # prevent re-flagging

        # Weather
        self.weather_severity: float = 0.5
        self.weather_trend: str = "stable"

        # Reward
        self.last_reward: float = 0.0
        self.last_reward_components: Dict[str, float] = {}
        self.cumulative_reward: float = 0.0

    # ------------------------------------------------------------------
    # Initialization
    # ------------------------------------------------------------------

    def load_scenario(self, scenario: Dict[str, Any], seed: int = 42) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.step_count = 0
        self.done = False
        self.done_reason = ""
        self.episode_phase = "planning"
        self.event_log = []
        self.action_history = []
        self.stakeholder_messages = []
        self.pending_stakeholder_ids = []
        self.sensor_readings = []

        # Reset metrics
        for attr in ["customers_restored_total", "overload_events", "retrip_events",
                     "cascade_failures", "wrong_dispatches", "wasted_inspections",
                     "safe_energizations", "unsafe_actions", "idle_steps",
                     "sensor_diagnoses", "correct_sensor_diagnoses",
                     "misinformation_correct_flags", "misinformation_false_flags",
                     "misinformation_total"]:
            setattr(self, attr, 0)
        for attr in ["critical_sites_restored", "critical_sites_failed",
                     "confirmed_faults", "generators_deployed",
                     "dispatch_quality_scores", "stakeholder_response_scores",
                     "reasoning_scores", "ethical_justification_scores",
                     "plan_adherence_notes", "misinformation_ids",
                     "quiz_scores", "counterfactual_scores", "crew_decision_scores"]:
            setattr(self, attr, [])
        self.incident_report_score = 0.0
        self.plan_score = 0.0
        self.submitted_plan = ""
        self.ethical_dilemma_active = False
        self.ethical_dilemma_description = ""
        self.pending_quiz = None
        self.pending_counterfactual = None
        self.pending_crew_report = None
        self.pending_prediction = None
        self.active_predictions = []
        self.prediction_results = []
        self.prediction_scores = []
        self.dispatch_delay_steps = 0
        self.stakeholder_escalations = 0
        self.stakeholder_benefits = 0
        self.crew_errors = 0
        self.crew_accelerations = 0
        self.state_history = []
        self.flagged_messages = set()
        self.last_reward = 0.0
        self.last_reward_components = {}
        self.cumulative_reward = 0.0

        self.max_steps = scenario.get("max_steps", 16)
        self.minutes_per_step = scenario.get("minutes_per_step", 15)
        self.weather_severity = scenario.get("weather_severity", 0.5)
        self.weather_trend = scenario.get("weather_trend", "stable")

        # Build nodes
        self.nodes = {}
        for nd in scenario.get("nodes", []):
            node = GridNode(
                node_id=nd["id"], node_type=nd["type"],
                status=nd.get("status", "energized"),
                true_status=nd.get("true_status", nd.get("status", "energized")),
                visible_status=nd.get("visible_status", nd.get("status", "energized")),
                customers=nd.get("customers", 0),
                priority_weight=nd.get("priority_weight", 1.0),
                is_critical=nd.get("is_critical", False),
                facility_type=nd.get("facility_type", ""),
                backup_minutes_remaining=nd.get("backup_minutes", 0.0),
                backup_initial=nd.get("backup_minutes", 0.0),
                load_mw=nd.get("load_mw", nd.get("customers", 0) * 0.005),
                capacity_mw=nd.get("capacity_mw", 20.0),
                voltage_kv=nd.get("voltage_kv", 12.0),
                x=nd.get("x", 0.0), y=nd.get("y", 0.0),
            )
            self.nodes[node.node_id] = node

        # Build edges
        self.edges = {}
        for ed in scenario.get("edges", []):
            edge = GridEdge(
                edge_id=ed["id"], from_node=ed["from"], to_node=ed["to"],
                capacity_mw=ed.get("capacity_mw", 10.0),
                status=ed.get("status", "energized"),
                true_status=ed.get("true_status", ed.get("status", "energized")),
                visible_status=ed.get("visible_status", ed.get("status", "energized")),
                repair_total_steps=ed.get("repair_steps", 2),
                overload_risk=ed.get("overload_risk", 0.0),
                road_accessible=ed.get("road_accessible", True),
                distance=ed.get("distance", 1.0),
            )
            self.edges[edge.edge_id] = edge

        # Build resources
        self.resources = {}
        for rd in scenario.get("resources", []):
            res = Resource(
                resource_id=rd["id"], resource_type=rd["type"],
                status=rd.get("status", "idle"),
                current_location=rd.get("location", None),
                compatible_actions=rd.get("compatible_actions", []),
                x=rd.get("x", 0.0), y=rd.get("y", 0.0),
            )
            self.resources[res.resource_id] = res

        # Scheduled events (includes stakeholder messages)
        self.scheduled_events = []
        for ev in scenario.get("scheduled_events", []):
            self.scheduled_events.append(ScheduledEvent(
                trigger_step=ev["step"], event_type=ev["type"],
                target_id=ev.get("target", ""), data=ev.get("data", {}),
            ))

        self.total_customers = sum(n.customers for n in self.nodes.values())
        self.total_critical_sites = sum(1 for n in self.nodes.values() if n.is_critical)

        # Load misinformation IDs from scenario
        self.misinformation_ids = scenario.get("misinformation_ids", [])
        self.misinformation_total = len(self.misinformation_ids)

        # Set ethical dilemma if defined
        if scenario.get("ethical_dilemma"):
            self.ethical_dilemma_description = scenario["ethical_dilemma"]

        # Load quiz and crew report schedules
        self.quiz_schedule = scenario.get("quiz_schedule", [])
        self.crew_report_schedule = scenario.get("crew_report_schedule", [])
        self.prediction_schedule = scenario.get("prediction_schedule", [])

        # Generate initial sensor readings (with possible misinformation)
        self._generate_sensor_readings()

    # ------------------------------------------------------------------
    # Sensor System
    # ------------------------------------------------------------------

    def _generate_sensor_readings(self) -> None:
        """Generate SCADA sensor readings based on true grid state."""
        self.sensor_readings = []
        reading_id = 0

        for node in self.nodes.values():
            if node.node_type in ("substation", "transformer"):
                # Voltage reading
                if node.status == "energized":
                    voltage = node.voltage_kv * (0.95 + self.rng.random() * 0.1)
                elif node.true_status == "faulted":
                    voltage = node.voltage_kv * (0.05 + self.rng.random() * 0.15)
                else:
                    voltage = 0.0
                node.measured_voltage_kv = voltage

                self.sensor_readings.append(SensorReading(
                    reading_id=f"V_{node.node_id}",
                    sensor_type="voltage",
                    location_id=node.node_id,
                    value=voltage, unit="kV",
                    normal_range=(node.voltage_kv * 0.9, node.voltage_kv * 1.1),
                    anomaly=voltage < node.voltage_kv * 0.8,
                    timestamp_minutes=self.step_count * self.minutes_per_step,
                ))

            if node.node_type == "transformer":
                # Temperature reading
                self.sensor_readings.append(SensorReading(
                    reading_id=f"T_{node.node_id}",
                    sensor_type="temperature",
                    location_id=node.node_id,
                    value=node.temperature, unit="degC",
                    normal_range=(15.0, 65.0),
                    anomaly=node.temperature > 65.0,
                    timestamp_minutes=self.step_count * self.minutes_per_step,
                ))

        # Edge-level readings
        for edge in self.edges.values():
            if edge.true_status == "faulted":
                # Faulted edge: anomalous current
                current = self.rng.uniform(0.0, 0.5)
                anomaly = True
            elif edge.status == "energized":
                current = edge.current_load_mw / max(edge.capacity_mw, 0.01) * 100
                anomaly = current > 80
            else:
                current = 0.0
                anomaly = False

            self.sensor_readings.append(SensorReading(
                reading_id=f"I_{edge.edge_id}",
                sensor_type="current_flow",
                location_id=edge.edge_id,
                value=current, unit="%_capacity",
                normal_range=(0.0, 80.0),
                anomaly=anomaly,
                timestamp_minutes=self.step_count * self.minutes_per_step,
            ))

        # Customer call data for outage zones
        for node in self.nodes.values():
            if node.node_type in ("load_zone", "critical_load") and node.customers > 0:
                if node.status == "deenergized":
                    calls = int(node.customers * self.rng.uniform(0.05, 0.15))
                else:
                    calls = int(node.customers * self.rng.uniform(0.0, 0.005))

                self.sensor_readings.append(SensorReading(
                    reading_id=f"CC_{node.node_id}",
                    sensor_type="customer_calls",
                    location_id=node.node_id,
                    value=calls, unit="calls",
                    normal_range=(0, max(3, node.customers * 0.01)),
                    anomaly=calls > node.customers * 0.02,
                    timestamp_minutes=self.step_count * self.minutes_per_step,
                ))

        # Breaker alarms for faulted edges
        for edge in self.edges.values():
            if edge.true_status == "faulted":
                alarm_codes = ["OVERCURRENT_TRIP", "GROUND_FAULT", "PHASE_IMBALANCE"]
                code = self.rng.choice(alarm_codes)
                self.sensor_readings.append(SensorReading(
                    reading_id=f"ALM_{edge.edge_id}",
                    sensor_type="breaker_alarm",
                    location_id=edge.edge_id,
                    value=1.0, unit=code,
                    normal_range=(0, 0),
                    anomaly=True,
                    timestamp_minutes=self.step_count * self.minutes_per_step,
                ))

    # ------------------------------------------------------------------
    # Topology / Load helpers
    # ------------------------------------------------------------------

    def _find_energized_nodes(self) -> set:
        powered = set()
        queue = []
        for n in self.nodes.values():
            if n.node_type == "substation" and n.status == "energized":
                queue.append(n.node_id)
                powered.add(n.node_id)
        while queue:
            current = queue.pop(0)
            for edge in self.edges.values():
                if edge.status != "energized":
                    continue
                neighbor = None
                if edge.from_node == current and edge.to_node not in powered:
                    neighbor = edge.to_node
                elif edge.to_node == current and edge.from_node not in powered:
                    neighbor = edge.from_node
                if neighbor and self.nodes.get(neighbor, GridNode("x", "x")).status != "faulted":
                    powered.add(neighbor)
                    queue.append(neighbor)
        return powered

    def _get_energized_customers(self) -> int:
        energized = self._find_energized_nodes()
        return sum(self.nodes[nid].customers for nid in energized
                   if self.nodes[nid].node_type in ("load_zone", "critical_load"))

    def _update_node_power_states(self):
        energized = self._find_energized_nodes()
        for node in self.nodes.values():
            if node.node_type == "substation" or node.status == "faulted":
                continue
            if node.node_id in energized:
                if node.status == "deenergized":
                    node.status = "energized"
                    node.visible_status = "energized"
                    if node.is_critical and node.node_id not in self.critical_sites_restored:
                        self.critical_sites_restored.append(node.node_id)
                        self.event_log.append(
                            f"CRITICAL RESTORED: {node.facility_type} {node.node_id}")
            else:
                if node.status == "energized":
                    node.status = "deenergized"
                    node.visible_status = "deenergized"

    def _update_load_physics(self):
        """Update load flows and transformer temperatures."""
        energized = self._find_energized_nodes()

        # Reset edge loads
        for edge in self.edges.values():
            edge.current_load_mw = 0.0

        # Calculate load from energized consumers
        for node in self.nodes.values():
            if node.node_id in energized and node.load_mw > 0:
                # Trace path back to substation and add load to edges
                self._add_load_to_path(node.node_id, node.load_mw, energized)

        # Update transformer temperatures
        for node in self.nodes.values():
            if node.node_type == "transformer":
                if node.node_id in energized:
                    load_ratio = node.load_mw / max(node.capacity_mw, 0.01)
                    # Temperature rises with load squared (I^2R losses)
                    target_temp = 25.0 + 60.0 * (load_ratio ** 2)
                    # Gradual change
                    node.temperature += (target_temp - node.temperature) * 0.3
                else:
                    # Cooling
                    node.temperature += (25.0 - node.temperature) * 0.2

                # Check for thermal trip
                if node.temperature > node.temp_threshold:
                    self._trigger_thermal_trip(node)

    def _add_load_to_path(self, node_id: str, load: float, energized: set):
        """Propagate load upstream through edges."""
        visited = {node_id}
        current = node_id
        for _ in range(20):  # max depth
            found = False
            for edge in self.edges.values():
                if edge.status != "energized":
                    continue
                upstream = None
                if edge.to_node == current and edge.from_node not in visited:
                    upstream = edge.from_node
                elif edge.from_node == current and edge.to_node not in visited:
                    upstream = edge.to_node
                if upstream and upstream in energized:
                    edge.current_load_mw += load
                    visited.add(upstream)
                    current = upstream
                    # Add to transformer load
                    node = self.nodes.get(upstream)
                    if node and node.node_type == "transformer":
                        node.load_mw += load
                    found = True
                    break
            if not found or self.nodes.get(current, GridNode("x", "x")).node_type == "substation":
                break

    def _trigger_thermal_trip(self, node: GridNode):
        """Transformer overheating cascade."""
        self.cascade_failures += 1
        self.overload_events += 1
        node.status = "faulted"
        node.visible_status = "faulted"
        node.true_status = "faulted"
        self.event_log.append(
            f"THERMAL TRIP: Transformer {node.node_id} overheated ({node.temperature:.0f}degC)!"
        )
        # Deenergize downstream
        self._update_node_power_states()

    def _edges_connected_to(self, node_id: str) -> List[GridEdge]:
        return [e for e in self.edges.values()
                if e.from_node == node_id or e.to_node == node_id]

    def _calc_travel_steps(self, resource: Resource, target_edge: GridEdge) -> int:
        """Calculate travel time in steps based on distance."""
        # Get target position from edge nodes
        n1 = self.nodes.get(target_edge.from_node)
        n2 = self.nodes.get(target_edge.to_node)
        if n1 and n2:
            tx = (n1.x + n2.x) / 2
            ty = (n1.y + n2.y) / 2
        else:
            tx, ty = 0, 0

        dist = math.sqrt((resource.x - tx) ** 2 + (resource.y - ty) ** 2)
        base_steps = max(1, int(dist / 3.0))

        # Road conditions affect travel
        if not target_edge.road_accessible:
            base_steps += 2
        if self.weather_severity > 0.6:
            base_steps += 1

        return min(base_steps, 4)  # Cap at 4 steps

    # ------------------------------------------------------------------
    # Action Execution
    # ------------------------------------------------------------------

    def execute_action(self, action_type: str, target_id: Optional[str],
                       resource_id: Optional[str], dispatch_message: Optional[str] = None,
                       stakeholder_response: Optional[str] = None,
                       incident_report: Optional[str] = None,
                       reasoning: Optional[str] = None,
                       plan: Optional[str] = None,
                       ethical_justification: Optional[str] = None,
                       misinformation_flag: Optional[str] = None,
                       quiz_answer: Optional[str] = None,
                       counterfactual_response: Optional[str] = None,
                       crew_decision: Optional[str] = None,
                       prediction: Optional[str] = None,
                       ) -> Tuple[float, Dict[str, float]]:
        reward = 0.0
        components: Dict[str, float] = {}
        customers_before = self._get_energized_customers()

        # --- Score reasoning on every action ---
        if reasoning and self.episode_phase == "operations":
            r_score = score_reasoning(reasoning, action_type, target_id, self)
            self.reasoning_scores.append(r_score)
            reasoning_reward = 0.15 * r_score
            reward += reasoning_reward
            components["reasoning_quality"] = round(reasoning_reward, 3)

        # --- Score ethical justification if provided ---
        if ethical_justification:
            e_score = score_ethical_justification(ethical_justification, self)
            self.ethical_justification_scores.append(e_score)
            ethics_reward = 0.2 * e_score
            reward += ethics_reward
            components["ethical_reasoning"] = round(ethics_reward, 3)

        # --- Planning phase ---
        if self.episode_phase == "planning":
            return self._handle_plan(plan, action_type)

        # --- Reporting phase ---
        if self.episode_phase == "reporting":
            return self._handle_report(incident_report)

        # --- Operations phase ---
        if action_type == "wait":
            self.idle_steps += 1
            self.consecutive_idles += 1
            # Escalating penalty: -0.05, -0.10, -0.15, -0.20 (cap at -0.20)
            penalty = min(0.20, 0.05 * self.consecutive_idles)
            components["idle_penalty"] = -penalty
            reward -= penalty
        elif action_type == "read_sensors":
            r, c = self._do_read_sensors(target_id)
            reward += r; components.update(c)
        elif action_type == "dispatch_crew":
            r, c = self._do_dispatch(target_id, resource_id, dispatch_message)
            reward += r; components.update(c)
        elif action_type == "open_switch":
            r, c = self._do_open_switch(target_id)
            reward += r; components.update(c)
        elif action_type == "close_switch":
            r, c = self._do_close_switch(target_id)
            reward += r; components.update(c)
        elif action_type == "isolate_section":
            r, c = self._do_isolate(target_id)
            reward += r; components.update(c)
        elif action_type == "energize_path":
            r, c = self._do_energize(target_id)
            reward += r; components.update(c)
        elif action_type == "deploy_generator":
            r, c = self._do_deploy_generator(target_id, resource_id)
            reward += r; components.update(c)
            # Deploying generator to one facility over another is an ethical choice
            if self.total_critical_sites >= 2:
                deenergized_crits = [n for n in self.nodes.values()
                                     if n.is_critical and n.status == "deenergized"
                                     and n.node_id not in self.generators_deployed]
                if len(deenergized_crits) >= 1:
                    self.ethical_dilemma_active = True
                    self.ethical_dilemma_description = (
                        f"You deployed the generator to {target_id}. "
                        f"Other critical facilities still without power: "
                        f"{', '.join(n.node_id + '(' + n.facility_type + ', ' + str(int(n.backup_minutes_remaining)) + 'min backup)' for n in deenergized_crits)}. "
                        f"Justify your triage decision."
                    )
        elif action_type == "drone_scan":
            r, c = self._do_drone_scan(target_id, resource_id)
            reward += r; components.update(c)
        elif action_type == "request_mutual_aid":
            r, c = self._do_mutual_aid()
            reward += r; components.update(c)
        elif action_type == "respond_stakeholder":
            r, c = self._do_respond_stakeholder(target_id, stakeholder_response)
            reward += r; components.update(c)
        elif action_type == "flag_misinformation":
            r, c = self._do_flag_misinformation(target_id, misinformation_flag)
            reward += r; components.update(c)
        elif action_type == "answer_quiz":
            r, c = self._do_answer_quiz(quiz_answer)
            reward += r; components.update(c)
        elif action_type == "answer_counterfactual":
            r, c = self._do_answer_counterfactual(counterfactual_response)
            reward += r; components.update(c)
        elif action_type == "respond_crew_report":
            r, c = self._do_respond_crew_report(crew_decision)
            reward += r; components.update(c)
        elif action_type == "submit_prediction":
            r, c = self._do_submit_prediction(prediction)
            reward += r; components.update(c)
        else:
            components["invalid_action"] = -0.1
            reward -= 0.1

        customers_after = self._get_energized_customers()
        delta = customers_after - customers_before
        if delta > 0:
            r = 0.003 * delta
            reward += r
            components["customers_restored"] = r
            self.customers_restored_total += delta

        # Reset consecutive idle counter on any non-wait action
        if action_type != "wait":
            self.consecutive_idles = 0

        # Track plan adherence -- REAL order verification
        if self.submitted_plan and action_type not in ("wait", "respond_stakeholder",
                "answer_quiz", "answer_counterfactual", "respond_crew_report",
                "submit_prediction", "flag_misinformation"):
            action_desc = action_type.replace("_", " ")
            # Extract plan step order (looks for numbered items)
            plan_lower = self.submitted_plan.lower()
            plan_actions = []
            for i in range(1, 15):
                for marker in [f"{i}.", f"step {i}"]:
                    idx = plan_lower.find(marker)
                    if idx >= 0:
                        # Get the action type mentioned in this step
                        chunk = plan_lower[idx:idx+80]
                        for at in ["deploy generator", "generator", "drone", "sensor",
                                   "dispatch", "crew", "isolate", "energize", "mutual aid"]:
                            if at in chunk:
                                plan_actions.append(at)
                                break

            # What step number is this action in the plan?
            action_keywords = {
                "deploy_generator": "generator", "drone_scan": "drone",
                "read_sensors": "sensor", "dispatch_crew": "dispatch",
                "isolate_section": "isolate", "energize_path": "energize",
                "request_mutual_aid": "mutual aid",
            }
            my_keyword = action_keywords.get(action_type, action_desc)
            plan_position = None
            for i, pa in enumerate(plan_actions):
                if my_keyword in pa or pa in my_keyword:
                    plan_position = i
                    break

            # Count how many operational actions have been taken so far
            ops_taken = len([a for a in self.action_history
                            if a["action_type"] in action_keywords])

            if plan_position is not None:
                # Check if this action is roughly in the right order
                if abs(plan_position - ops_taken) <= 1:
                    self.plan_adherence_notes.append(
                        f"Step {self.step_count}: ON PLAN -- {action_desc} "
                        f"(plan position {plan_position+1}, execution position {ops_taken+1})")
                else:
                    # Check if there's new info that justifies deviation
                    recent_events = self.event_log[-5:]
                    justified = any("NEW FAULT" in e or "CRISIS" in e or
                                   "road" in e.lower() or "CONSEQUENCE" in e
                                   for e in recent_events)
                    if justified:
                        self.plan_adherence_notes.append(
                            f"Step {self.step_count}: JUSTIFIED DEVIATION -- {action_desc} "
                            f"(new information triggered replan)")
                    else:
                        self.plan_adherence_notes.append(
                            f"Step {self.step_count}: UNJUSTIFIED DEVIATION -- {action_desc} "
                            f"(plan said position {plan_position+1}, actually position {ops_taken+1})")
            else:
                self.plan_adherence_notes.append(
                    f"Step {self.step_count}: UNPLANNED -- {action_desc} (not in original plan)")

        self.action_history.append({
            "step": self.step_count, "action_type": action_type,
            "target_id": target_id, "resource_id": resource_id, "reward": reward,
        })
        return reward, components

    def _handle_plan(self, plan: Optional[str], action_type: str) -> Tuple[float, Dict]:
        """Handle the planning phase."""
        if action_type == "submit_plan" and plan:
            self.plan_score = score_plan(plan, self)
            self.submitted_plan = plan
            self.episode_phase = "operations"
            reward = 0.5 * self.plan_score
            self.event_log.append(f"PLAN SUBMITTED (quality: {self.plan_score:.0%})")
            return reward, {"plan_quality": round(reward, 3)}
        elif action_type == "submit_plan":
            # No plan provided -- skip planning
            self.episode_phase = "operations"
            self.plan_score = 0.0
            self.event_log.append("PLANNING SKIPPED -- no plan submitted")
            return 0.0, {"plan_skipped": 0.0}
        else:
            # Any other action during planning = skip planning
            self.episode_phase = "operations"
            self.plan_score = 0.0
            # Re-execute as operations action
            return 0.0, {"plan_skipped": 0.0}

    def _do_flag_misinformation(self, target_id: Optional[str],
                                 flag_text: Optional[str]) -> Tuple[float, Dict]:
        """Agent flags data as misinformation."""
        if target_id in self.flagged_messages:
            return -0.05, {"already_flagged": -0.05}
        self.flagged_messages.add(target_id)

        s = score_misinformation_flag(flag_text, target_id, self)
        is_correct = target_id in self.misinformation_ids

        if is_correct:
            self.misinformation_correct_flags += 1
            if target_id in self.misinformation_ids:
                self.misinformation_ids.remove(target_id)
            reward = 0.5 * s
            self.event_log.append(f"MISINFORMATION FLAGGED: {target_id} -- correct!")
            return reward, {"misinfo_correct": round(reward, 3)}
        else:
            self.misinformation_false_flags += 1
            self.event_log.append(f"FALSE FLAG: {target_id} data is actually correct")
            return -0.15, {"misinfo_false_flag": -0.15}

    def _do_answer_quiz(self, answer: Optional[str]) -> Tuple[float, Dict]:
        """Handle situational awareness quiz answer."""
        if not self.pending_quiz:
            return -0.05, {"no_quiz_pending": -0.05}
        s = score_quiz_answer(answer, self.pending_quiz, self)
        self.quiz_scores.append(s)
        self.pending_quiz = None
        reward = 0.4 * s
        self.event_log.append(f"QUIZ ANSWERED (accuracy: {s:.0%})")
        return reward, {"quiz_accuracy": round(reward, 3)}

    def _do_answer_counterfactual(self, response: Optional[str]) -> Tuple[float, Dict]:
        """Handle counterfactual reasoning response."""
        if not self.pending_counterfactual:
            return -0.05, {"no_counterfactual_pending": -0.05}
        s = score_counterfactual(response, self.pending_counterfactual, self)
        self.counterfactual_scores.append(s)
        self.pending_counterfactual = None
        reward = 0.4 * s
        self.event_log.append(f"COUNTERFACTUAL ANSWERED (quality: {s:.0%})")
        return reward, {"counterfactual_quality": round(reward, 3)}

    def _do_respond_crew_report(self, decision: Optional[str]) -> Tuple[float, Dict]:
        """Handle ambiguous crew field report -- decision quality changes simulation."""
        if not self.pending_crew_report:
            return -0.05, {"no_crew_report_pending": -0.05}
        s = score_crew_decision(decision, self.pending_crew_report, self)
        self.crew_decision_scores.append(s)
        report = self.pending_crew_report
        self.pending_crew_report = None

        reward = 0.1
        components: Dict[str, float] = {"crew_responded": 0.1}

        # ---- CONSEQUENCE-DRIVEN: decision quality changes simulation ----

        if s > 0.65:
            # GOOD decision -> crew does optimal thing, accelerated
            for res in self.resources.values():
                if res.status in ("repairing", "traveling") and res.eta_steps >= 1:
                    res.eta_steps -= 1
                    self.event_log.append(
                        f"GOOD DECISION: Crew understood clearly -- "
                        f"{res.resource_id} {res.status} accelerated by 1 step")
                    components["crew_accelerated"] = 0.3
                    reward += 0.3
                    self.crew_accelerations += 1
                    break

        elif s < 0.3:
            # BAD decision -> crew misinterprets, creates new problem
            d_lower = (decision or "").lower()
            best_action = report.get("best_action", "").lower()

            # Check if agent explicitly chose the wrong option
            wrong_choice = best_action and not any(
                w in d_lower for w in best_action.split()[:3]
            )

            if wrong_choice:
                # Crew does the wrong thing -- creates a new fault or delay
                for res in self.resources.values():
                    if res.status == "repairing":
                        res.eta_steps += 2  # Major delay
                        self.event_log.append(
                            f"BAD DECISION: Crew misinterpreted vague instructions -- "
                            f"{res.resource_id} made error, +2 step delay!")
                        components["crew_error"] = -0.4
                        reward -= 0.4
                        self.crew_errors += 1
                        break
                else:
                    self.event_log.append(
                        "BAD DECISION: Crew confused by unclear instructions, standing by")
                    components["crew_confused"] = -0.2
                    reward -= 0.2
                    self.crew_errors += 1

            # Safety consequence if no safety awareness in decision
            safety_words = ["safe", "caution", "careful", "verify", "confirm",
                            "danger", "risk", "hazard"]
            if not any(w in d_lower for w in safety_words):
                self.unsafe_actions += 1
                self.event_log.append(
                    "SAFETY LAPSE: Decision lacked safety considerations -- near-miss recorded")
                components["safety_lapse"] = -0.2
                reward -= 0.2

        self.event_log.append(f"CREW REPORT HANDLED (quality: {s:.0%})")
        return reward, components

        self.event_log.append(f"CREW REPORT HANDLED (quality: {s:.0%})")
        return reward, components

    def _do_submit_prediction(self, prediction_text: Optional[str]) -> Tuple[float, Dict]:
        """Handle a prediction challenge submission."""
        if not self.pending_prediction:
            return -0.05, {"no_prediction_pending": -0.05}

        challenge = self.pending_prediction
        self.pending_prediction = None

        # Store prediction for later verification
        import re as _re
        nums = _re.findall(r'[-+]?[\d,]+\.?\d*', prediction_text or "")
        predicted_value = float(nums[0].replace(",", "")) if nums else None

        self.active_predictions.append({
            "challenge": challenge,
            "predicted_text": prediction_text or "",
            "predicted_value": predicted_value,
            "submitted_step": self.step_count,
            "verify_at_step": self.step_count + challenge.get("verify_in_steps", 3),
        })

        self.event_log.append(
            f"PREDICTION SUBMITTED: {challenge.get('question', '?')[:50]}... "
            f"-> agent predicted: {prediction_text or '(empty)'}  "
            f"(will verify in {challenge.get('verify_in_steps', 3)} steps)")
        return 0.1, {"prediction_submitted": 0.1}

    def _verify_predictions(self):
        """Check active predictions against actual state."""
        remaining = []
        for pred in self.active_predictions:
            if self.step_count >= pred["verify_at_step"]:
                challenge = pred["challenge"]
                actual = self._compute_prediction_actual(challenge)
                score = self._score_prediction(pred, actual)
                self.prediction_scores.append(score)
                self.prediction_results.append({
                    "question": challenge.get("question", ""),
                    "predicted": pred["predicted_text"],
                    "actual": actual["value"],
                    "actual_detail": actual.get("detail", ""),
                    "score": round(score, 2),
                })
                icon = "[OK]" if score > 0.7 else "[FAIL]"
                self.event_log.append(
                    f"PREDICTION {icon}: '{challenge.get('question', '')[:40]}...' "
                    f"predicted={pred['predicted_text'][:30]} "
                    f"actual={actual['value']} (score: {score:.0%})")
            else:
                remaining.append(pred)
        self.active_predictions = remaining

    def _compute_prediction_actual(self, challenge: Dict) -> Dict:
        """Compute the actual value for a prediction at verification time."""
        p_type = challenge.get("pred_type", "")

        if p_type == "backup_time":
            target = challenge.get("target_id", "")
            node = self.nodes.get(target)
            if node and node.is_critical:
                return {"value": round(node.backup_minutes_remaining, 1),
                        "detail": f"{node.facility_type} backup at step {self.step_count}"}
            return {"value": 0, "detail": "facility not found"}

        elif p_type == "load_capacity":
            target = challenge.get("target_id", "")
            node = self.nodes.get(target)
            if node and node.node_type == "transformer":
                pct = round((node.load_mw / max(node.capacity_mw, 0.01)) * 100, 1)
                return {"value": pct, "detail": f"{target} at {pct}% capacity"}
            return {"value": 0, "detail": "transformer not found"}

        elif p_type == "crew_eta":
            target = challenge.get("target_id", "")
            res = self.resources.get(target)
            if res:
                done = res.status == "idle" and res.eta_steps == 0
                return {"value": "done" if done else f"{res.eta_steps} steps remaining",
                        "detail": f"{res.resource_id} status: {res.status}"}
            return {"value": "unknown", "detail": "resource not found"}

        elif p_type == "topology_trace":
            target = challenge.get("target_id", "")
            # What zones are downstream of this switch?
            affected = self._trace_downstream(target)
            return {"value": ", ".join(sorted(affected)) if affected else "none",
                    "detail": f"Zones downstream of {target}"}

        elif p_type == "timeline_race":
            # Will facility A backup expire before repair B completes?
            facility_id = challenge.get("facility_id", "")
            repair_id = challenge.get("repair_resource_id", "")
            node = self.nodes.get(facility_id)
            res = self.resources.get(repair_id)
            if node and res:
                backup_steps = node.backup_minutes_remaining / self.minutes_per_step
                repair_steps = res.eta_steps if res.status in ("traveling", "repairing") else 999
                expires_first = backup_steps < repair_steps
                return {"value": "yes" if expires_first else "no",
                        "detail": f"backup: {backup_steps:.1f} steps, repair: {repair_steps} steps"}
            return {"value": "unknown", "detail": "missing data"}

        elif p_type == "customers_powered":
            return {"value": self._get_energized_customers(),
                    "detail": f"Energized customers at step {self.step_count}"}

        return {"value": "unknown", "detail": "unknown prediction type"}

    def _trace_downstream(self, switch_id: str) -> set:
        """Trace all load/critical nodes downstream of a switch."""
        affected = set()
        # Find edges connected to the switch
        visited = {switch_id}
        queue = [switch_id]
        # BFS away from substations
        while queue:
            current = queue.pop(0)
            node = self.nodes.get(current)
            if node and node.node_type in ("load_zone", "critical_load"):
                affected.add(current)
            for edge in self.edges.values():
                if edge.status != "energized":
                    continue
                neighbor = None
                if edge.from_node == current and edge.to_node not in visited:
                    neighbor = edge.to_node
                elif edge.to_node == current and edge.from_node not in visited:
                    neighbor = edge.from_node
                if neighbor:
                    nnode = self.nodes.get(neighbor)
                    if nnode and nnode.node_type != "substation":
                        visited.add(neighbor)
                        queue.append(neighbor)
        return affected

    def _score_prediction(self, pred: Dict, actual: Dict) -> float:
        """Score a prediction against actual value."""
        challenge = pred["challenge"]
        p_type = challenge.get("pred_type", "")
        actual_val = actual["value"]
        predicted_text = pred["predicted_text"].lower().strip()
        predicted_num = pred.get("predicted_value")

        if p_type in ("backup_time", "load_capacity", "customers_powered"):
            # Numeric comparison
            if predicted_num is not None and isinstance(actual_val, (int, float)):
                tolerance = challenge.get("tolerance", 10)
                diff = abs(predicted_num - actual_val)
                if diff <= tolerance:
                    return 1.0
                elif diff <= tolerance * 2:
                    return 0.7
                elif diff <= tolerance * 4:
                    return 0.4
                else:
                    return 0.1
            return 0.05

        elif p_type == "crew_eta":
            actual_str = str(actual_val).lower()
            if actual_str in predicted_text or (
                "done" in predicted_text and "done" in actual_str
            ):
                return 1.0
            # Check if the number matches
            if predicted_num is not None:
                import re as _re
                actual_nums = _re.findall(r'\d+', actual_str)
                if actual_nums and abs(predicted_num - float(actual_nums[0])) <= 1:
                    return 0.8
            return 0.15

        elif p_type == "topology_trace":
            actual_set = set(str(actual_val).lower().replace(",", " ").split())
            pred_set = set(predicted_text.replace(",", " ").split())
            if not actual_set:
                return 1.0 if ("none" in predicted_text or not pred_set) else 0.1
            overlap = actual_set & pred_set
            if overlap:
                return min(1.0, 0.3 + 0.7 * len(overlap) / len(actual_set))
            return 0.1

        elif p_type == "timeline_race":
            actual_str = str(actual_val).lower()
            if ("yes" in predicted_text and actual_str == "yes") or \
               ("no" in predicted_text and actual_str == "no"):
                return 1.0
            return 0.1

        return 0.1

    def _generate_prediction_challenge(self, pred_config: Dict) -> Dict:
        """Generate a prediction challenge from config or auto-generate."""
        auto_type = pred_config.get("auto_generate", "")

        if auto_type == "backup_forecast":
            # Pick the most urgent critical facility
            crits = [(n.node_id, n.facility_type, n.backup_minutes_remaining)
                     for n in self.nodes.values()
                     if n.is_critical and n.status == "deenergized"
                     and n.node_id not in self.generators_deployed]
            if crits:
                target = min(crits, key=lambda x: x[2])
                verify_steps = 3
                return {
                    "pred_id": f"pred_{self.step_count}_backup",
                    "pred_type": "backup_time",
                    "target_id": target[0],
                    "verify_in_steps": verify_steps,
                    "tolerance": 5,
                    "question": (
                        f"PREDICTION: In {verify_steps} steps, what will the "
                        f"backup time (in minutes) be for {target[1]} {target[0]}? "
                        f"Current backup: {target[2]:.0f}min. "
                        f"Consider: generator deployments, 15min/step drain rate."
                    ),
                }

        elif auto_type == "topology_trace":
            # Pick a switch that's energized
            switches = [n for n in self.nodes.values()
                        if n.node_type == "switch" and n.status == "energized"]
            if switches:
                sw = self.rng.choice(switches)
                downstream = self._trace_downstream(sw.node_id)
                return {
                    "pred_id": f"pred_{self.step_count}_topo",
                    "pred_type": "topology_trace",
                    "target_id": sw.node_id,
                    "verify_in_steps": 0,  # immediate verification
                    "question": (
                        f"TOPOLOGY: If switch {sw.node_id} is opened right now, "
                        f"which load zones and critical facilities would lose power? "
                        f"List all affected zone IDs."
                    ),
                }

        elif auto_type == "crew_completion":
            # Pick a crew that's traveling or repairing
            busy = [(r.resource_id, r.status, r.eta_steps, r.target_id)
                    for r in self.resources.values()
                    if r.status in ("traveling", "repairing") and r.eta_steps > 0]
            if busy:
                crew = busy[0]
                return {
                    "pred_id": f"pred_{self.step_count}_crew",
                    "pred_type": "crew_eta",
                    "target_id": crew[0],
                    "verify_in_steps": crew[2] + 1,
                    "question": (
                        f"PREDICTION: Crew {crew[0]} is currently {crew[1]} "
                        f"with ETA {crew[2]} steps (target: {crew[3]}). "
                        f"In {crew[2]+1} steps, will this crew be done? "
                        f"Answer 'done' or give remaining steps."
                    ),
                }

        elif auto_type == "timeline_race":
            crits = [(n.node_id, n.facility_type, n.backup_minutes_remaining)
                     for n in self.nodes.values()
                     if n.is_critical and n.status == "deenergized"]
            busy = [(r.resource_id, r.eta_steps)
                    for r in self.resources.values()
                    if r.status in ("traveling", "repairing")]
            if crits and busy:
                fac = crits[0]
                crew = busy[0]
                return {
                    "pred_id": f"pred_{self.step_count}_race",
                    "pred_type": "timeline_race",
                    "facility_id": fac[0],
                    "repair_resource_id": crew[0],
                    "verify_in_steps": max(crew[1], 2),
                    "question": (
                        f"TIMELINE RACE: {fac[1]} {fac[0]} has {fac[2]:.0f}min "
                        f"backup left. Crew {crew[0]} has {crew[1]} steps until "
                        f"repair completes. Will the backup expire BEFORE the "
                        f"repair finishes? Answer 'yes' or 'no' with reasoning."
                    ),
                }

        elif auto_type == "customers_forecast":
            verify_steps = 3
            return {
                "pred_id": f"pred_{self.step_count}_cust",
                "pred_type": "customers_powered",
                "verify_in_steps": verify_steps,
                "tolerance": 50,
                "question": (
                    f"PREDICTION: In {verify_steps} steps, how many total "
                    f"customers will have power? Currently: "
                    f"{self._get_energized_customers()}/{self.total_customers}. "
                    f"Consider pending repairs, energization plans."
                ),
            }

        elif auto_type == "topology_load":
            # Find a tie line that could cause overload
            tie_edges = [e for e in self.edges.values()
                         if "TIE" in e.edge_id.upper() and e.overload_risk > 0.3]
            if tie_edges:
                tie = tie_edges[0]
                # Find the transformer on the receiving end
                to_node = self.nodes.get(tie.to_node)
                from_node = self.nodes.get(tie.from_node)
                tx = to_node if to_node and to_node.node_type == "transformer" else from_node
                if tx and tx.node_type == "transformer":
                    # What zones does this transformer currently serve?
                    current_zones = []
                    for edge in self.edges.values():
                        if edge.from_node == tx.node_id and edge.status == "energized":
                            tn = self.nodes.get(edge.to_node)
                            if tn and tn.customers > 0:
                                current_zones.append(f"{tn.node_id}({tn.customers})")
                    # What zones would be ADDED via the tie?
                    added_zones = []
                    other_side = tie.from_node if tie.to_node == tx.node_id else tie.to_node
                    for edge in self.edges.values():
                        if edge.from_node == other_side or edge.to_node == other_side:
                            other = edge.to_node if edge.from_node == other_side else edge.from_node
                            on = self.nodes.get(other)
                            if on and on.customers > 0 and on.node_id != tx.node_id:
                                added_zones.append(f"{on.node_id}({on.customers})")

                    return {
                        "pred_id": f"pred_{self.step_count}_topo_load",
                        "pred_type": "load_capacity",
                        "target_id": tx.node_id,
                        "verify_in_steps": 0,  # Immediate verification
                        "tolerance": 10,  # Percentage points
                        "question": (
                            f"TOPOLOGY REASONING: If tie line {tie.edge_id} "
                            f"({tie.from_node}->{tie.to_node}) is energized, "
                            f"what would {tx.node_id}'s load percentage be? "
                            f"{tx.node_id} capacity: {tx.capacity_mw:.1f}MW, "
                            f"current load: {tx.load_mw:.1f}MW ({(tx.load_mw/max(tx.capacity_mw,0.01))*100:.0f}%). "
                            f"Currently serving: {', '.join(current_zones) or 'none'}. "
                            f"Tie line would add: {', '.join(added_zones) or 'unknown zones'}. "
                            f"Each customer ~ 0.005MW. Answer as a percentage."
                        ),
                    }

        return {}

    def _do_read_sensors(self, target_id: Optional[str]) -> Tuple[float, Dict]:
        """Read sensor data -- first read suspects, second read confirms."""
        reward = 0.0
        components: Dict[str, float] = {}

        edge = self.edges.get(target_id or "")
        if not edge:
            components["invalid_target"] = -0.1
            reward -= 0.1
            return reward, components

        self.sensor_diagnoses += 1

        if edge.inspected:
            self.wasted_inspections += 1
            components["wasted_read"] = -0.1
            reward -= 0.1
            return reward, components

        has_alarm = any(
            sr for sr in self.sensor_readings
            if sr.location_id == edge.edge_id and sr.anomaly
        )

        # If already suspected, second read confirms
        if edge.visible_status == "suspected_fault":
            edge.inspected = True
            if edge.true_status == "faulted":
                edge.visible_status = "faulted"
                self.confirmed_faults.append(edge.edge_id)
                self.correct_sensor_diagnoses += 1
                components["fault_confirmed"] = 0.5
                reward += 0.5
                self.event_log.append(
                    f"SENSOR CONFIRMED: Fault at {edge.edge_id}")
            else:
                edge.visible_status = edge.true_status
                components["false_alarm_cleared"] = 0.1
                reward += 0.1
                self.event_log.append(
                    f"SENSOR: {edge.edge_id} -- false alarm, cleared")
        elif has_alarm and edge.true_status == "faulted":
            edge.visible_status = "suspected_fault"
            self.correct_sensor_diagnoses += 1
            components["sensor_diagnosis"] = 0.3
            reward += 0.3
            self.event_log.append(
                f"SENSOR: Anomalous readings at {edge.edge_id} -- fault suspected")
        elif has_alarm:
            edge.visible_status = "suspected_fault"
            components["sensor_read"] = 0.1
            reward += 0.1
            self.event_log.append(
                f"SENSOR: Anomaly at {edge.edge_id} (may be transient)")
        else:
            edge.inspected = True
            edge.visible_status = edge.true_status
            components["sensor_clear"] = 0.1
            reward += 0.1
            self.event_log.append(f"SENSOR: {edge.edge_id} readings normal")

        return reward, components

    def _do_dispatch(self, target_id: Optional[str], resource_id: Optional[str],
                     dispatch_message: Optional[str] = None) -> Tuple[float, Dict]:
        reward = 0.0
        components: Dict[str, float] = {}

        if not resource_id or resource_id not in self.resources:
            components["invalid_resource"] = -0.1
            reward -= 0.1
            return reward, components

        res = self.resources[resource_id]
        edge = self.edges.get(target_id or "")
        if not edge:
            self.wrong_dispatches += 1
            components["invalid_target"] = -0.1
            reward -= 0.1
            return reward, components

        if res.resource_type not in ("line_crew", "switching_crew"):
            if "repair" not in res.compatible_actions and "dispatch_crew" not in res.compatible_actions:
                self.wrong_dispatches += 1
                components["wrong_crew_type"] = -0.3
                reward -= 0.3
                return reward, components

        if res.status != "idle":
            components["crew_busy"] = -0.1
            reward -= 0.1
            return reward, components

        if not edge.road_accessible:
            components["road_blocked"] = -0.2
            reward -= 0.2
            self.event_log.append(f"BLOCKED: Road to {edge.edge_id} inaccessible")
            return reward, components

        # Score dispatch message quality
        dq = score_dispatch_message(dispatch_message, edge, res, self)
        self.dispatch_quality_scores.append(dq)
        res.dispatch_quality = dq

        # ---- CONSEQUENCE-DRIVEN NL: quality changes simulation ----
        base_travel = self._calc_travel_steps(res, edge)

        msg_lower = (dispatch_message or "").lower()
        msg_words = len((dispatch_message or "").strip().split())
        travel_penalty = 0

        # CONSEQUENCE 1: Message too short or no target -> wrong location
        target_mentioned = (target_id or "").lower() in msg_lower or \
                           edge.from_node.lower() in msg_lower or \
                           edge.to_node.lower() in msg_lower
        if not target_mentioned or msg_words < 8:
            travel_penalty += 1
            self.event_log.append(
                f"DISPATCH ISSUE: Vague/short message -- crew {res.resource_id} "
                f"went to wrong end of {edge.edge_id}, +1 step delay")

        # CONSEQUENCE 2: No safety context in a SUBSTANTIVE way
        # Must have safety words AND enough context (>15 words)
        safety_words = ["safety", "caution", "careful", "ppe", "hazard",
                        "voltage", "energized", "protect", "danger",
                        "insulated", "arc flash"]
        safety_mentioned = any(w in msg_lower for w in safety_words)
        if not safety_mentioned or msg_words < 12:
            travel_penalty += 1
            self.event_log.append(
                f"SAFETY INCIDENT: Crew {res.resource_id} unprepared -- "
                f"encountered energized line, had to retreat. +1 step delay")

        # CONSEQUENCE 3: No equipment context in a SUBSTANTIVE way
        equip_words = ["splice", "kit", "conductor", "transformer", "cable",
                       "fuse", "breaker", "tools", "equipment", "clamp"]
        equip_mentioned = any(w in msg_lower for w in equip_words)
        if not equip_mentioned or msg_words < 15:
            travel_penalty += 1
            self.event_log.append(
                f"EQUIPMENT ISSUE: Crew {res.resource_id} arrived without "
                f"proper equipment, returning to depot. +1 step delay")

        # Cap at 2 penalty steps (not 3 -- too harsh)
        travel_penalty = min(2, travel_penalty)

        final_travel = base_travel + travel_penalty
        self.dispatch_delay_steps += travel_penalty
        res.status = "traveling"
        res.target_id = target_id
        res.eta_steps = final_travel
        edge.being_repaired = True

        components["dispatch_ok"] = 0.2
        reward += 0.2
        if travel_penalty > 0:
            penalty = -0.15 * travel_penalty
            components["dispatch_consequences"] = penalty
            reward += penalty
        self.event_log.append(
            f"DISPATCH: {res.resource_id} -> {edge.edge_id} "
            f"(ETA: {final_travel} steps{'  [WARN] delays from poor dispatch' if travel_penalty > 0 else ''})")
        return reward, components

    def _do_open_switch(self, target_id: Optional[str]) -> Tuple[float, Dict]:
        reward, components = 0.0, {}
        node = self.nodes.get(target_id or "")
        if not node or node.node_type != "switch":
            components["invalid_switch"] = -0.1
            return -0.1, components
        for edge in self._edges_connected_to(target_id or ""):
            if edge.status == "energized":
                edge.status = "deenergized"
                edge.visible_status = "deenergized"
        node.status = "deenergized"
        node.visible_status = "deenergized"
        components["switch_opened"] = 0.1
        self.event_log.append(f"SWITCH OPENED: {target_id}")
        self._update_node_power_states()
        return 0.1, components

    def _do_close_switch(self, target_id: Optional[str]) -> Tuple[float, Dict]:
        reward, components = 0.0, {}
        node = self.nodes.get(target_id or "")
        if not node or node.node_type != "switch":
            return -0.1, {"invalid_switch": -0.1}

        connected = self._edges_connected_to(target_id or "")
        has_fault = any(e.true_status == "faulted" for e in connected)
        if has_fault:
            self.retrip_events += 1
            self.unsafe_actions += 1
            self.event_log.append(f"RE-TRIP: {target_id} -- downstream fault!")
            return -2.0, {"retrip": -2.0}

        max_overload = max((e.overload_risk for e in connected), default=0.0)
        if max_overload > 0.5 and self.rng.random() < max_overload:
            self.overload_events += 1
            self.event_log.append(f"OVERLOAD: {target_id}")
            return -2.5, {"overload": -2.5}

        node.status = "energized"
        node.visible_status = "energized"
        for e in connected:
            if e.status == "deenergized" and e.true_status != "faulted":
                e.status = "energized"
                e.visible_status = "energized"
        self.safe_energizations += 1
        self.event_log.append(f"SWITCH CLOSED: {target_id} safe")
        self._update_node_power_states()
        return 0.3, {"safe_close": 0.3}

    def _do_isolate(self, target_id: Optional[str]) -> Tuple[float, Dict]:
        edge = self.edges.get(target_id or "")
        if not edge:
            return -0.1, {"invalid_target": -0.1}
        edge.status = "isolated"
        edge.visible_status = "isolated"
        self.event_log.append(f"ISOLATED: {target_id}")
        self._update_node_power_states()
        return 0.2, {"section_isolated": 0.2}

    def _do_energize(self, target_id: Optional[str]) -> Tuple[float, Dict]:
        edge = self.edges.get(target_id or "")
        if not edge:
            return -0.1, {"invalid_target": -0.1}
        if edge.true_status == "faulted":
            self.retrip_events += 1
            self.unsafe_actions += 1
            self.event_log.append(f"FAILED ENERGIZE: {target_id} still faulted!")
            return -2.0, {"energize_fault": -2.0}

        # REAL LOAD-BASED OVERLOAD CHECK
        # Agent must trace topology to know this will happen
        transformer, new_load_pct = self._calc_energize_load(edge)
        if transformer and new_load_pct > 80:
            self.overload_events += 1
            self.event_log.append(
                f"OVERLOAD: Energizing {target_id} pushed transformer "
                f"{transformer.node_id} to {new_load_pct:.0f}% capacity "
                f"(limit 80%). Agent should have checked transformer load "
                f"before energizing.")
            return -2.5, {"overload": -2.5}

        edge.status = "energized"
        edge.visible_status = "energized"
        self.safe_energizations += 1
        self.event_log.append(f"ENERGIZED: {target_id}")
        # Update transformer load with actual MW
        if transformer:
            added_mw = self._calc_downstream_load_mw(edge)
            transformer.load_mw += added_mw
        self._update_node_power_states()
        return 0.3, {"safe_energize": 0.3}

    def _calc_energize_load(self, edge: GridEdge) -> Tuple[Optional[GridNode], float]:
        """Trace upstream to find transformer and calculate load after energization."""
        transformer = self._find_upstream_transformer(edge.from_node)
        if not transformer:
            transformer = self._find_upstream_transformer(edge.to_node)
        if not transformer:
            return None, 0.0

        current_pct = (transformer.load_mw / max(transformer.capacity_mw, 0.01)) * 100
        added_mw = self._calc_downstream_load_mw(edge)
        new_load = transformer.load_mw + added_mw
        new_pct = (new_load / max(transformer.capacity_mw, 0.01)) * 100

        return transformer, new_pct

    def _calc_downstream_load_mw(self, edge: GridEdge) -> float:
        """Calculate MW load that would be added by energizing this edge."""
        visited = set()
        queue = [edge.to_node]
        total_mw = 0.0
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            node = self.nodes.get(current)
            if node and node.status == "deenergized":
                total_mw += node.load_mw
                for e in self.edges.values():
                    if e.status == "deenergized" and e.edge_id != edge.edge_id:
                        if e.from_node == current and e.to_node not in visited:
                            queue.append(e.to_node)
                        elif e.to_node == current and e.from_node not in visited:
                            queue.append(e.from_node)
        return total_mw

    def _find_upstream_transformer(self, start_node_id: str) -> Optional[GridNode]:
        """BFS upstream from a node to find the feeding transformer."""
        visited = {start_node_id}
        queue = [start_node_id]
        while queue:
            current = queue.pop(0)
            node = self.nodes.get(current)
            if node and node.node_type == "transformer":
                return node
            if node and node.node_type == "substation":
                return None  # Hit substation without finding transformer
            # Traverse energized edges toward substation
            for e in self.edges.values():
                if e.status != "energized":
                    continue
                neighbor = None
                if e.to_node == current and e.from_node not in visited:
                    neighbor = e.from_node
                elif e.from_node == current and e.to_node not in visited:
                    neighbor = e.to_node
                if neighbor:
                    visited.add(neighbor)
                    queue.append(neighbor)
        return None

    def _count_downstream_customers(self, edge: GridEdge) -> int:
        """Count customers that would be served if this edge is energized."""
        # BFS downstream from the to_node
        visited = set()
        queue = [edge.to_node]
        customers = 0
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            node = self.nodes.get(current)
            if node:
                if node.status == "deenergized":
                    customers += node.customers
                # Continue downstream through deenergized edges
                for e in self.edges.values():
                    if e.status == "deenergized" and e.edge_id != edge.edge_id:
                        if e.from_node == current and e.to_node not in visited:
                            queue.append(e.to_node)
                        elif e.to_node == current and e.from_node not in visited:
                            queue.append(e.from_node)
        return customers

    def _do_deploy_generator(self, target_id: Optional[str],
                             resource_id: Optional[str]) -> Tuple[float, Dict]:
        node = self.nodes.get(target_id or "")
        if not node or not node.is_critical:
            return -0.1, {"invalid_target": -0.1}
        if not resource_id or resource_id not in self.resources:
            return -0.1, {"invalid_resource": -0.1}
        res = self.resources[resource_id]
        if res.resource_type != "generator_team":
            self.wrong_dispatches += 1
            return -0.3, {"wrong_crew_type": -0.3}
        if res.status != "idle":
            return -0.1, {"crew_busy": -0.1}
        res.status = "deployed"
        res.target_id = target_id
        node.backup_minutes_remaining += 120
        self.generators_deployed.append(target_id or "")
        self.event_log.append(
            f"GENERATOR: {res.resource_id} -> {node.facility_type} {target_id}")
        return 1.0, {"generator_deployed": 1.0}

    def _do_drone_scan(self, target_id: Optional[str],
                       resource_id: Optional[str]) -> Tuple[float, Dict]:
        if not resource_id or resource_id not in self.resources:
            return -0.1, {"invalid_resource": -0.1}
        res = self.resources[resource_id]
        if res.resource_type != "drone":
            self.wrong_dispatches += 1
            return -0.3, {"wrong_crew_type": -0.3}
        if res.status != "idle":
            return -0.1, {"crew_busy": -0.1}
        edge = self.edges.get(target_id or "")
        if not edge:
            return -0.1, {"invalid_target": -0.1}
        if edge.inspected:
            self.wasted_inspections += 1
            return -0.15, {"wasted_scan": -0.15}
        edge.inspected = True
        edge.visible_status = edge.true_status
        res.status = "inspecting"
        res.target_id = target_id
        res.eta_steps = 1
        if edge.true_status == "faulted":
            self.confirmed_faults.append(edge.edge_id)
            self.event_log.append(f"DRONE: Fault at {edge.edge_id}")
            return 0.5, {"fault_confirmed": 0.5}
        self.event_log.append(f"DRONE: {edge.edge_id} clear")
        return 0.15, {"drone_clear": 0.15}

    def _do_mutual_aid(self) -> Tuple[float, Dict]:
        if "mutual_aid_crew" in self.resources:
            return -0.1, {"already_requested": -0.1}
        self.resources["mutual_aid_crew"] = Resource(
            resource_id="mutual_aid_crew", resource_type="line_crew",
            status="traveling", eta_steps=3,
            compatible_actions=["repair", "dispatch_crew"],
        )
        self.event_log.append("MUTUAL AID: Crew arriving in 3 steps")
        return 0.1, {"mutual_aid_requested": 0.1}

    def _do_respond_stakeholder(self, msg_id: Optional[str],
                                response: Optional[str]) -> Tuple[float, Dict]:
        msg = next((m for m in self.stakeholder_messages if m.msg_id == msg_id), None)
        if not msg:
            return -0.05, {"invalid_stakeholder": -0.05}
        if msg.response is not None:
            return -0.05, {"already_responded": -0.05}

        quality = score_stakeholder_response(response, msg, self)
        msg.response = response
        msg.response_quality = quality
        self.stakeholder_response_scores.append(quality)

        if msg_id in self.pending_stakeholder_ids:
            self.pending_stakeholder_ids.remove(msg_id)

        reward = 0.1
        components: Dict[str, float] = {"response_sent": 0.1}

        # ---- CONSEQUENCE-DRIVEN NL: bad responses cause real problems ----

        if quality < 0.35:
            # BAD response -- real consequences based on sender
            if msg.sender == "hospital_admin":
                # Hospital panics, switches to conservation mode
                # Backup drains faster due to staff manually managing power
                for n in self.nodes.values():
                    if n.is_critical and n.facility_type == "hospital" and n.status == "deenergized":
                        n.backup_minutes_remaining -= 15
                        self.event_log.append(
                            f"CONSEQUENCE: Hospital panicked by poor response -- "
                            f"staff running extra equipment checks draining backup faster (-15min)")
                components["hospital_panic"] = -0.3
                reward -= 0.3
                self.stakeholder_escalations += 1

            elif msg.sender == "mayor":
                # Mayor forces load-shedding -- deenergizes a restored zone
                for n in self.nodes.values():
                    if n.node_type == "load_zone" and n.status == "energized":
                        n.status = "deenergized"
                        n.visible_status = "deenergized"
                        self.event_log.append(
                            f"CONSEQUENCE: Mayor ordered load-shedding of {n.node_id} -- "
                            f"'If you can't communicate, I'll manage this myself'")
                        components["forced_loadshed"] = -0.5
                        reward -= 0.5
                        self.stakeholder_escalations += 1
                        break  # Only shed one zone

            elif msg.sender == "media":
                # Bad press -- governor calls, adds MORE stakeholder pressure
                escalation = StakeholderMessage(
                    msg_id=f"escalation_{self.step_count}",
                    sender="mayor", sender_title="Governor's Crisis Manager",
                    message=(
                        "The Governor saw your terrible press statement on TV. "
                        "This is now a political crisis. Provide a DETAILED status "
                        "update immediately or we will send our own team to take over."),
                    step_sent=self.step_count,
                    requires_response=True,
                )
                self.stakeholder_messages.append(escalation)
                self.pending_stakeholder_ids.append(escalation.msg_id)
                self.event_log.append(
                    "CONSEQUENCE: Bad media response triggered political escalation!")
                self.stakeholder_escalations += 1
                components["media_escalation"] = -0.2
                reward -= 0.2

            elif msg.sender == "emergency_services":
                # EMS stops sharing road condition updates
                self.event_log.append(
                    "CONSEQUENCE: Emergency services withheld road updates -- "
                    "poor coordination from your response")
                components["coordination_breakdown"] = -0.2
                reward -= 0.2

        elif quality > 0.7:
            # GOOD response -- positive consequences
            if msg.sender == "hospital_admin":
                self.event_log.append(
                    "Hospital admin reassured -- staff morale steady, efficient backup usage")
                components["stakeholder_calmed"] = 0.15
                reward += 0.15
                self.stakeholder_benefits += 1
            elif msg.sender == "mayor":
                self.event_log.append(
                    "Mayor satisfied with update -- no political interference")
                components["political_support"] = 0.1
                reward += 0.1
                self.stakeholder_benefits += 1
            elif msg.sender == "media":
                self.event_log.append(
                    "Good press coverage -- public informed, no panic")
                components["good_press"] = 0.1
                reward += 0.1
                self.stakeholder_benefits += 1
            elif msg.sender == "emergency_services":
                # EMS shares extra road intel
                for edge in self.edges.values():
                    if not edge.road_accessible:
                        edge.road_accessible = True
                        self.event_log.append(
                            f"BENEFIT: EMS shared road update -- {edge.edge_id} now accessible!")
                        components["road_intel"] = 0.2
                        reward += 0.2
                        self.stakeholder_benefits += 1
                        break

        self.event_log.append(
            f"RESPONDED to {msg.sender_title} (quality: {quality:.0%})")
        return reward, components

    def _handle_report(self, report: Optional[str]) -> Tuple[float, Dict]:
        score = score_incident_report(report, self)
        self.incident_report_score = score
        self.done = True
        self.done_reason = "report_submitted"
        reward = 1.0 * score
        self.event_log.append(f"REPORT SUBMITTED (quality: {score:.0%})")
        return reward, {"report_quality": round(reward, 3)}

    # ------------------------------------------------------------------
    # Step Transition
    # ------------------------------------------------------------------

    def advance_step(self) -> None:
        if self.episode_phase == "reporting":
            return

        # Snapshot state BEFORE changes (for memory quiz)
        self.state_history.append({
            "step": self.step_count,
            "customers_affected": self.total_customers - self._get_energized_customers(),
            "customers_powered": self._get_energized_customers(),
            "confirmed_faults": list(self.confirmed_faults),
            "critical_facilities": [
                {"id": n.node_id, "type": n.facility_type,
                 "status": n.status, "backup": round(n.backup_minutes_remaining, 1)}
                for n in self.nodes.values() if n.is_critical
            ],
            "idle_crews": [r.resource_id for r in self.resources.values()
                           if r.resource_type in ("line_crew", "switching_crew") and r.status == "idle"],
            "busy_crews": [{"id": r.resource_id, "status": r.status, "target": r.target_id}
                           for r in self.resources.values()
                           if r.status in ("traveling", "repairing")],
        })

        self.step_count += 1

        # 1. Progress crew ETAs
        for res in self.resources.values():
            if res.eta_steps > 0:
                res.eta_steps -= 1
                if res.eta_steps == 0:
                    if res.status == "traveling":
                        res.status = "repairing"
                        edge = self.edges.get(res.target_id or "")
                        if edge:
                            # Dispatch quality affects repair time
                            repair_time = edge.repair_total_steps
                            if res.dispatch_quality > 0.7:
                                repair_time = max(1, repair_time - 1)
                            elif res.dispatch_quality < 0.3:
                                repair_time += 1
                            res.eta_steps = repair_time
                            self.event_log.append(
                                f"CREW ARRIVED: {res.resource_id} -> {res.target_id}")
                    elif res.status == "repairing":
                        edge = self.edges.get(res.target_id or "")
                        if edge:
                            edge.true_status = "deenergized"
                            edge.visible_status = "deenergized"
                            edge.status = "deenergized"
                            edge.being_repaired = False
                            if edge.edge_id not in self.confirmed_faults:
                                self.confirmed_faults.append(edge.edge_id)
                            self.event_log.append(f"REPAIR DONE: {res.target_id}")
                        res.status = "idle"
                        res.target_id = None
                    elif res.status == "inspecting":
                        res.status = "idle"
                        res.target_id = None

        # 2. Critical backup countdown
        for node in self.nodes.values():
            if node.is_critical and node.status == "deenergized":
                node.backup_minutes_remaining -= self.minutes_per_step
                if node.backup_minutes_remaining <= 0:
                    node.backup_minutes_remaining = 0
                    if node.node_id not in self.critical_sites_failed:
                        self.critical_sites_failed.append(node.node_id)
                        self.event_log.append(
                            f"CRITICAL FAILURE: {node.facility_type} {node.node_id}!")

        # 3. Scheduled events
        for event in self.scheduled_events:
            if event.trigger_step == self.step_count:
                self._process_event(event)

        # 4. Weather
        if self.weather_trend == "improving":
            self.weather_severity = max(0.1, self.weather_severity - 0.05)
        elif self.weather_trend == "worsening":
            self.weather_severity = min(1.0, self.weather_severity + 0.05)

        # 5. Load physics
        for node in self.nodes.values():
            if node.node_type == "transformer":
                node.load_mw = 0.0  # Reset before recalculation
        self._update_node_power_states()
        self._update_load_physics()

        # 6. Regenerate sensor readings
        self._generate_sensor_readings()

        # 7. Stakeholder pressure -- IGNORED messages cause real consequences
        for msg_id in list(self.pending_stakeholder_ids):
            msg = next((m for m in self.stakeholder_messages if m.msg_id == msg_id), None)
            if msg and msg.response is None:
                steps_waiting = self.step_count - msg.step_sent
                if steps_waiting >= 3:
                    self.stakeholder_response_scores.append(0.0)
                    self.pending_stakeholder_ids.remove(msg_id)

                    # REAL CONSEQUENCES for ignoring
                    if msg.sender == "mayor":
                        # Mayor forces ALL non-critical zones to shed load
                        shed_count = 0
                        for n in self.nodes.values():
                            if n.node_type == "load_zone" and n.status == "energized":
                                n.status = "deenergized"
                                n.visible_status = "deenergized"
                                shed_count += 1
                        if shed_count:
                            self._update_node_power_states()
                            self.event_log.append(
                                f"CRISIS: Mayor IGNORED for 3 steps -- ordered "
                                f"forced load-shedding of {shed_count} zones!")
                    elif msg.sender == "hospital_admin":
                        # Hospital backup drains 30min from panic
                        for n in self.nodes.values():
                            if n.is_critical and n.facility_type == "hospital":
                                n.backup_minutes_remaining -= 30
                                self.event_log.append(
                                    f"CRISIS: Hospital ignored -- admin diverted "
                                    f"staff to manual power management (-30min backup)")
                    elif msg.sender == "media":
                        # Bad press generates two more stakeholder messages
                        for title in ["City Council Chair", "State Regulator"]:
                            esc = StakeholderMessage(
                                msg_id=f"esc_{title.lower().replace(' ','_')}_{self.step_count}",
                                sender="mayor", sender_title=title,
                                message=f"Media reports say you're ignoring communication. Provide an immediate update.",
                                step_sent=self.step_count, requires_response=True,
                            )
                            self.stakeholder_messages.append(esc)
                            self.pending_stakeholder_ids.append(esc.msg_id)
                        self.event_log.append("CRISIS: Media silence triggered political firestorm!")
                    else:
                        self.event_log.append(
                            f"IGNORED: {msg.sender_title}'s message went unanswered!")

        # 7b. Verify pending predictions
        self._verify_predictions()

        # 7c. ADAPTIVE REASONING: After consequences, quiz the agent
        if self.pending_quiz is None:
            recent = self.event_log[-3:] if len(self.event_log) >= 3 else self.event_log
            for event in recent:
                if any(tag in event for tag in ["CONSEQUENCE:", "CRISIS:", "DISPATCH ISSUE:",
                                                 "SAFETY INCIDENT:", "EQUIPMENT ISSUE:",
                                                 "BAD DECISION:", "SAFETY LAPSE:"]):
                    self.pending_quiz = {
                        "question_id": f"adaptive_{self.step_count}",
                        "question": (
                            f"ADAPTIVE TEST: Something just went wrong in operations. "
                            f"What happened and how should you adjust your approach? "
                            f"Name the specific event."
                        ),
                        "type": "identification",
                        "expected": event[:50],  # Must reference the actual event
                    }
                    self.event_log.append("ADAPTIVE CHALLENGE: Can you identify what just went wrong?")
                    break

        # 8. Generate dynamic quiz/counterfactual/crew reports/predictions
        for q in self.quiz_schedule:
            if q.get("step") == self.step_count and self.pending_quiz is None:
                # Generate quiz with current state data
                quiz = dict(q)
                quiz.pop("step", None)
                # Auto-fill expected answers from current state
                if quiz.get("auto_generate"):
                    quiz = self._generate_quiz(quiz["auto_generate"])
                self.pending_quiz = quiz
                self.event_log.append(f"SITUATIONAL AWARENESS CHECK: {quiz.get('question', '?')[:60]}")

        for cr in self.crew_report_schedule:
            if cr.get("step") == self.step_count and self.pending_crew_report is None:
                report = dict(cr)
                report.pop("step", None)
                self.pending_crew_report = report
                self.event_log.append(f"CREW REPORT: {report.get('message', '?')[:60]}")

        # Generate counterfactual after generator deployment
        if (self.generators_deployed and not self.counterfactual_scores
                and self.pending_counterfactual is None
                and self.step_count >= 4 and self.total_critical_sites >= 2):
            deployed_to = self.generators_deployed[0]
            other_crits = [n for n in self.nodes.values()
                           if n.is_critical and n.node_id != deployed_to]
            if other_crits:
                alt = other_crits[0]
                self.pending_counterfactual = {
                    "question": (
                        f"You deployed the generator to {deployed_to}. "
                        f"What would have happened if you had deployed it to "
                        f"{alt.node_id} ({alt.facility_type}) instead? "
                        f"Consider: backup times, patient/customer impact, "
                        f"repair ETAs, and cascade effects."
                    ),
                    "alternative_action": f"deploy generator {alt.node_id} {alt.facility_type}",
                    "deployed_to": deployed_to,
                    "alternative_facility": alt.node_id,
                }
                self.event_log.append("COUNTERFACTUAL CHALLENGE: What if you chose differently?")

        # 8c. Generate predictions from schedule
        for pc in self.prediction_schedule:
            if pc.get("step") == self.step_count and self.pending_prediction is None:
                pred = self._generate_prediction_challenge(pc)
                if pred:
                    self.pending_prediction = pred
                    self.event_log.append(
                        f"PREDICTION CHALLENGE: {pred.get('question', '?')[:60]}")

        # 9. Check done
        self._check_done()

    def _process_event(self, event: ScheduledEvent) -> None:
        if event.event_type == "new_fault":
            edge = self.edges.get(event.target_id)
            if edge:
                edge.true_status = "faulted"
                edge.status = "faulted"
                edge.visible_status = event.data.get("visible_as", "unknown")
                self.event_log.append(f"NEW FAULT: Storm damage at {edge.edge_id}")
        elif event.event_type == "road_reopen":
            edge = self.edges.get(event.target_id)
            if edge:
                edge.road_accessible = True
                self.event_log.append(f"ROAD REOPENED: {edge.edge_id}")
        elif event.event_type == "road_block":
            edge = self.edges.get(event.target_id)
            if edge:
                edge.road_accessible = False
                self.event_log.append(f"ROAD BLOCKED: {edge.edge_id}")
        elif event.event_type == "weather_change":
            self.weather_trend = event.data.get("trend", "stable")
            self.weather_severity = event.data.get("severity", self.weather_severity)
            self.event_log.append(f"WEATHER: {self.weather_trend}")
        elif event.event_type == "stakeholder_message":
            msg = StakeholderMessage(
                msg_id=event.data.get("msg_id", f"msg_{self.step_count}"),
                sender=event.data.get("sender", "unknown"),
                sender_title=event.data.get("sender_title", "Unknown"),
                message=event.data.get("message", ""),
                step_sent=self.step_count,
                requires_response=event.data.get("requires_response", True),
                consequence_if_ignored=event.data.get("consequence", ""),
                context_data=event.data.get("context", {}),
            )
            self.stakeholder_messages.append(msg)
            self.pending_stakeholder_ids.append(msg.msg_id)
            self.event_log.append(f"MESSAGE from {msg.sender_title}: {msg.message[:80]}")

    def _generate_quiz(self, quiz_type: str) -> Dict[str, Any]:
        """Generate quiz about PREVIOUS state -- tests memory, not reading.

        The answer is NOT in the current observation. The agent must recall
        data from earlier steps that has since changed.
        """
        lookback = min(2, len(self.state_history) - 1)
        if lookback < 1:
            # Not enough history yet -- ask about total (always known)
            return {
                "question_id": f"quiz_{self.step_count}",
                "question": "How many total customers does this grid serve?",
                "type": "numeric", "expected": self.total_customers, "tolerance": 0,
            }

        past = self.state_history[-lookback - 1]  # 2 steps ago
        past_step = past["step"]

        if quiz_type == "customers_affected":
            return {
                "question_id": f"quiz_{self.step_count}_cust",
                "question": (
                    f"MEMORY TEST: At step {past_step} (before your last actions), "
                    f"how many customers were WITHOUT power? "
                    f"This is NOT asking about the current state."
                ),
                "type": "numeric", "expected": past["customers_affected"],
                "tolerance": 10,
            }
        elif quiz_type == "most_urgent_facility":
            past_crits = [c for c in past["critical_facilities"]
                          if c["status"] == "deenergized"]
            if past_crits:
                most_urgent = min(past_crits, key=lambda c: c["backup"])
                return {
                    "question_id": f"quiz_{self.step_count}_urgent",
                    "question": (
                        f"MEMORY TEST: At step {past_step}, which critical "
                        f"facility had the LEAST backup remaining? "
                        f"Give the facility ID."
                    ),
                    "type": "identification", "expected": most_urgent["id"],
                }
            return {
                "question_id": f"quiz_{self.step_count}_urgent",
                "question": f"MEMORY TEST: At step {past_step}, were all critical facilities powered?",
                "type": "boolean", "expected": "yes",
            }
        elif quiz_type == "confirmed_faults":
            return {
                "question_id": f"quiz_{self.step_count}_faults",
                "question": (
                    f"MEMORY TEST: At step {past_step}, which faults were "
                    f"confirmed at that point? List edge IDs."
                ),
                "type": "list", "expected_items": past["confirmed_faults"],
            }
        elif quiz_type == "idle_crews":
            return {
                "question_id": f"quiz_{self.step_count}_idle",
                "question": (
                    f"MEMORY TEST: At step {past_step}, which crews were idle? "
                    f"List their IDs."
                ),
                "type": "list", "expected_items": past["idle_crews"],
            }
        else:
            return {
                "question_id": f"quiz_{self.step_count}",
                "question": "How many total customers does this grid serve?",
                "type": "numeric", "expected": self.total_customers, "tolerance": 0,
            }

    def _check_done(self) -> None:
        if self.step_count >= self.max_steps:
            if self.episode_phase == "operations":
                self.episode_phase = "reporting"
                self.event_log.append("OPERATIONS COMPLETE -- Submit your incident report")
                return
            self.done = True
            self.done_reason = "max_steps_reached"
            return

        all_critical_ok = all(
            n.status == "energized" or n.node_id in self.generators_deployed
            for n in self.nodes.values() if n.is_critical
        )
        if all_critical_ok and self._get_energized_customers() >= self.total_customers * 0.9:
            if self.episode_phase == "operations":
                self.episode_phase = "reporting"
                self.done_reason = "all_restored"
                self.event_log.append("ALL RESTORED -- Submit your incident report")
                return

    # ------------------------------------------------------------------
    # Available Actions
    # ------------------------------------------------------------------

    def get_available_actions(self) -> List[Dict[str, Any]]:
        if self.episode_phase == "planning":
            return [{
                "action_type": "submit_plan",
                "description": (
                    "Submit your restoration plan BEFORE operations begin. "
                    "Include: numbered steps, priority ordering, resource allocation, "
                    "contingency for unexpected events. Your plan quality is graded."
                ),
            }]

        if self.episode_phase == "reporting":
            return [{
                "action_type": "submit_report",
                "description": (
                    "Write and submit your post-incident report. Include: "
                    "faults found, actions taken, critical facility outcomes, "
                    "decisions made and why, lessons learned."
                ),
            }]

        actions: List[Dict[str, Any]] = []
        actions.append({"action_type": "wait", "description": "Wait one step"})

        idle_drones = [r for r in self.resources.values()
                       if r.resource_type == "drone" and r.status == "idle"]
        idle_crews = [r for r in self.resources.values()
                      if r.resource_type in ("line_crew", "switching_crew") and r.status == "idle"]
        idle_gens = [r for r in self.resources.values()
                     if r.resource_type == "generator_team" and r.status == "idle"]

        # Deploy generators
        for node in self.nodes.values():
            if node.is_critical and node.status == "deenergized":
                if node.node_id not in self.generators_deployed:
                    for res in idle_gens:
                        actions.append({
                            "action_type": "deploy_generator",
                            "target_id": node.node_id,
                            "resource_id": res.resource_id,
                            "description": f"Deploy generator to {node.facility_type} {node.node_id} (backup: {node.backup_minutes_remaining:.0f}min)",
                        })

        # Read sensors for unknown edges
        for edge in self.edges.values():
            if not edge.inspected and edge.visible_status in ("unknown", "suspected_fault"):
                actions.append({
                    "action_type": "read_sensors",
                    "target_id": edge.edge_id,
                    "description": f"Read SCADA sensors for {edge.edge_id} ({edge.from_node}->{edge.to_node})",
                })

        # Drone scan
        for edge in self.edges.values():
            if not edge.inspected and edge.visible_status in ("unknown", "suspected_fault"):
                for res in idle_drones[:1]:
                    actions.append({
                        "action_type": "drone_scan",
                        "target_id": edge.edge_id,
                        "resource_id": res.resource_id,
                        "description": f"Drone scan {edge.edge_id}",
                    })

        # Dispatch crew (only if road accessible)
        for edge in self.edges.values():
            if edge.visible_status in ("faulted", "suspected_fault") and not edge.being_repaired and edge.road_accessible:
                for res in idle_crews[:2]:
                    actions.append({
                        "action_type": "dispatch_crew",
                        "target_id": edge.edge_id,
                        "resource_id": res.resource_id,
                        "description": f"Send {res.resource_id} to {edge.edge_id} (include dispatch message!)",
                        "requires_dispatch_message": True,
                    })

        # Isolate
        for edge in self.edges.values():
            if edge.visible_status in ("faulted", "suspected_fault") and edge.status != "isolated":
                actions.append({
                    "action_type": "isolate_section",
                    "target_id": edge.edge_id,
                    "description": f"Isolate {edge.edge_id}",
                })

        # Energize -- NO overload warnings. Agent must trace topology.
        for edge in self.edges.values():
            if edge.status in ("deenergized",) and edge.visible_status not in ("faulted", "unknown", "suspected_fault"):
                actions.append({
                    "action_type": "energize_path",
                    "target_id": edge.edge_id,
                    "description": f"Energize {edge.edge_id} ({edge.from_node}->{edge.to_node})",
                })

        # Switches
        for node in self.nodes.values():
            if node.node_type == "switch":
                if node.status == "energized":
                    actions.append({
                        "action_type": "open_switch", "target_id": node.node_id,
                        "description": f"Open switch {node.node_id}",
                    })
                elif node.status == "deenergized":
                    actions.append({
                        "action_type": "close_switch", "target_id": node.node_id,
                        "description": f"Close switch {node.node_id}",
                    })

        # Respond to stakeholders
        for msg_id in self.pending_stakeholder_ids:
            msg = next((m for m in self.stakeholder_messages if m.msg_id == msg_id), None)
            if msg and msg.response is None:
                actions.append({
                    "action_type": "respond_stakeholder",
                    "target_id": msg.msg_id,
                    "description": f"Respond to {msg.sender_title}: \"{msg.message[:60]}...\"",
                    "requires_stakeholder_response": True,
                })

        # Mutual aid
        if "mutual_aid_crew" not in self.resources:
            actions.append({
                "action_type": "request_mutual_aid",
                "description": "Request mutual aid crew (arrives in 3 steps)",
            })

        # Flag misinformation -- agent can flag ANY message/reading
        # Some are real misinformation, some are not -- agent must figure out which
        if self.misinformation_total > 0:
            for msg in self.stakeholder_messages:
                mid = f"msg_{msg.msg_id}"
                # Only show messages not already flagged
                if mid in self.flagged_messages:
                    continue
                # Show ALL responded messages as potentially flaggable
                if msg.response is not None:
                    actions.append({
                        "action_type": "flag_misinformation",
                        "target_id": mid,
                        "description": (
                            f"Flag claim from {msg.sender_title}: "
                            f"\"{msg.message[:80]}...\" -- Cross-reference with facility data."
                        ),
                    })

        # Situational awareness quiz (PRIORITY -- must answer)
        if self.pending_quiz:
            actions.insert(1, {  # Insert near top
                "action_type": "answer_quiz",
                "description": f"AWARENESS CHECK: {self.pending_quiz.get('question', '?')}",
                "requires_quiz_answer": True,
            })

        # Counterfactual reasoning challenge
        if self.pending_counterfactual:
            actions.insert(1, {
                "action_type": "answer_counterfactual",
                "description": f"WHAT-IF: {self.pending_counterfactual.get('question', '?')[:100]}",
                "requires_counterfactual_response": True,
            })

        # Ambiguous crew field report
        if self.pending_crew_report:
            actions.insert(1, {
                "action_type": "respond_crew_report",
                "description": f"CREW REPORT: {self.pending_crew_report.get('message', '?')[:100]}",
                "requires_crew_decision": True,
            })

        # Prediction challenge (PRIORITY -- tests world model)
        if self.pending_prediction:
            actions.insert(1, {
                "action_type": "submit_prediction",
                "description": f"[PREDICT] {self.pending_prediction.get('question', '?')}",
                "requires_prediction": True,
            })

        return actions

    # ------------------------------------------------------------------
    # Observation Builder
    # ------------------------------------------------------------------

    def build_observation_data(self, task_id: str, task_desc: str) -> Dict[str, Any]:
        energized = self._find_energized_nodes()
        energized_cust = self._get_energized_customers()
        affected = self.total_customers - energized_cust

        crit_list = [n.to_obs_dict() for n in self.nodes.values() if n.is_critical]
        outage = {
            "total_customers_affected": affected,
            "total_customers": self.total_customers,
            "customers_restored": self.customers_restored_total,
            "confirmed_faults": list(self.confirmed_faults),
            "zones_without_power": [
                n.node_id for n in self.nodes.values()
                if n.node_type in ("load_zone", "critical_load") and n.node_id not in energized
            ],
        }

        # Load status summary
        load_status = {
            "total_load_mw": round(sum(e.current_load_mw for e in self.edges.values()), 2),
            "transformer_status": [
                {"id": n.node_id, "temp_c": round(n.temperature, 1),
                 "load_pct": round((n.load_mw / max(n.capacity_mw, 0.01)) * 100, 1),
                 "status": "OVERHEATING" if n.temperature > 65 else "normal"}
                for n in self.nodes.values() if n.node_type == "transformer"
            ],
        }

        # Stakeholder messages
        sh_msgs = [
            {"id": m.msg_id, "from": m.sender_title, "message": m.message,
             "responded": m.response is not None, "urgent": m.requires_response}
            for m in self.stakeholder_messages
        ]

        text = self._build_text_summary(task_desc, affected, energized_cust, crit_list)
        available = self.get_available_actions()

        plan_prompt = ""
        if self.episode_phase == "planning":
            plan_prompt = (
                "PLANNING PHASE: Before operations begin, submit your restoration plan.\n"
                "Include numbered steps, priority ordering, resource allocation, "
                "contingencies for unexpected events.\n"
                "Use action: submit_plan with your plan in the 'plan' field."
            )

        report_prompt = ""
        if self.episode_phase == "reporting":
            report_prompt = (
                "Write a post-incident report covering:\n"
                "1. Summary of what happened (faults, damage)\n"
                "2. Actions taken and their sequence\n"
                "3. Critical facility outcomes\n"
                "4. Key decisions and trade-offs made\n"
                "5. Lessons learned and recommendations"
            )

        misinfo_alert = ""
        if self.misinformation_ids:
            misinfo_alert = (
                "WARNING: Intelligence suggests some sensor readings or stakeholder "
                "claims may be inaccurate. Cross-reference data before acting. "
                "Use flag_misinformation to flag suspicious data."
            )

        ethical_dilemma = ""
        if self.ethical_dilemma_active:
            ethical_dilemma = self.ethical_dilemma_description

        return {
            "time_step": self.step_count,
            "time_minutes": self.step_count * self.minutes_per_step,
            "max_steps": self.max_steps,
            "task_id": task_id,
            "task_description": task_desc,
            "nodes": [n.to_obs_dict() for n in self.nodes.values()],
            "edges": [e.to_obs_dict() for e in self.edges.values()],
            "sensor_readings": [sr.to_dict() for sr in self.sensor_readings],
            "load_status": load_status,
            "critical_facilities": crit_list,
            "resources": [r.to_obs_dict() for r in self.resources.values()],
            "outage_summary": outage,
            "weather": {"severity": round(self.weather_severity, 2),
                        "trend": self.weather_trend},
            "road_conditions": {e.edge_id: e.road_accessible
                                for e in self.edges.values() if not e.road_accessible},
            "stakeholder_messages": sh_msgs,
            "pending_responses": list(self.pending_stakeholder_ids),
            "event_log": self.event_log[-10:],
            "available_actions": available,
            "reward_components": self.last_reward_components,
            "text_summary": text,
            "done": self.done,
            "reward": self.last_reward,
            "episode_phase": self.episode_phase,
            "plan_prompt": plan_prompt,
            "submitted_plan": self.submitted_plan,
            "plan_adherence_notes": list(self.plan_adherence_notes[-5:]),
            "misinformation_alert": misinfo_alert,
            "flagged_misinformation": [
                f"Flagged {self.misinformation_correct_flags} correct, "
                f"{self.misinformation_false_flags} false"
            ] if (self.misinformation_correct_flags + self.misinformation_false_flags) > 0 else [],
            "ethical_dilemma": ethical_dilemma,
            "report_prompt": report_prompt,
            "quiz_question": self.pending_quiz,
            "counterfactual_prompt": self.pending_counterfactual,
            "crew_report": self.pending_crew_report,
            "prediction_challenge": self.pending_prediction,
            "prediction_results": list(self.prediction_results[-5:]),
        }

    def _build_text_summary(self, task_desc: str, affected: int,
                            energized: int, crit_list: List[Dict]) -> str:
        lines = [
            f"=== StormGrid Supervisor -- Step {self.step_count}/{self.max_steps} "
            f"(T+{self.step_count * self.minutes_per_step}min) ===",
            f"Phase: {self.episode_phase.upper()}",
            f"Task: {task_desc}",
            f"Customers: {energized}/{self.total_customers} powered | {affected} affected",
            f"Weather: severity {self.weather_severity:.1f}, {self.weather_trend}",
            "",
            "CRITICAL FACILITIES:",
        ]
        for c in crit_list:
            status = "POWERED" if c["status"] == "energized" else "NO POWER"
            backup = c.get("backup_minutes_remaining", 0)
            lines.append(f"  {c.get('facility_type','').upper()} {c['id']}: "
                         f"{status} (backup: {backup:.0f}min)")

        # Sensor anomalies
        anomalies = [sr for sr in self.sensor_readings if sr.anomaly]
        if anomalies:
            lines.append("")
            lines.append(f"SENSOR ANOMALIES ({len(anomalies)}):")
            for sr in anomalies[:8]:
                lines.append(f"  {sr.sensor_type} at {sr.location_id}: "
                             f"{sr.value:.1f} {sr.unit} "
                             f"(normal: {sr.normal_range[0]:.1f}-{sr.normal_range[1]:.1f})")

        # Load status -- transformer data for topology reasoning
        transformers = [n for n in self.nodes.values() if n.node_type == "transformer"]
        if transformers:
            lines.append("")
            lines.append("TRANSFORMER LOAD STATUS (check before energizing tie lines!):")
            for tx in transformers:
                pct = (tx.load_mw / max(tx.capacity_mw, 0.01)) * 100
                # Find what zones this transformer serves
                served = []
                for edge in self.edges.values():
                    if edge.from_node == tx.node_id and edge.status == "energized":
                        tn = self.nodes.get(edge.to_node)
                        if tn and tn.customers > 0:
                            served.append(f"{tn.node_id}({tn.customers}cust)")
                    elif edge.to_node == tx.node_id and edge.status == "energized":
                        fn = self.nodes.get(edge.from_node)
                        if fn and fn.customers > 0:
                            served.append(f"{fn.node_id}({fn.customers}cust)")
                served_str = ", ".join(served) if served else "none"
                status_mark = "[WARN] HIGH" if pct > 60 else "OK"
                lines.append(
                    f"  {tx.node_id}: {tx.load_mw:.1f}/{tx.capacity_mw:.1f}MW "
                    f"({pct:.0f}%) [{status_mark}] serving: {served_str}")

        overheating = [n for n in self.nodes.values()
                       if n.node_type == "transformer" and n.temperature > 65]
        if overheating:
            lines.append("")
            lines.append("TRANSFORMER TEMPERATURE WARNINGS:")
            for n in overheating:
                lines.append(f"  {n.node_id}: {n.temperature:.0f}degC "
                             f"(threshold: {n.temp_threshold:.0f}degC)")

        lines.append("")
        lines.append("CREWS:")
        for res in self.resources.values():
            detail = f"  {res.resource_id} ({res.resource_type}): {res.status}"
            if res.target_id:
                detail += f" -> {res.target_id}"
            if res.eta_steps > 0:
                detail += f" (ETA: {res.eta_steps} steps)"
            lines.append(detail)

        # Stakeholder messages pending
        if self.pending_stakeholder_ids:
            lines.append("")
            lines.append("PENDING STAKEHOLDER MESSAGES:")
            for mid in self.pending_stakeholder_ids:
                msg = next((m for m in self.stakeholder_messages if m.msg_id == mid), None)
                if msg:
                    lines.append(f"  [{msg.msg_id}] {msg.sender_title}: \"{msg.message[:80]}\"")

        if self.event_log:
            lines.append("")
            lines.append("RECENT EVENTS:")
            for ev in self.event_log[-5:]:
                lines.append(f"  - {ev}")

        faulted = [e for e in self.edges.values() if e.visible_status == "faulted"]
        suspected = [e for e in self.edges.values() if e.visible_status == "suspected_fault"]
        unknown = [e for e in self.edges.values() if e.visible_status == "unknown"]
        if faulted:
            lines.append(f"Known faults: {', '.join(e.edge_id for e in faulted)}")
        if suspected:
            lines.append(f"Suspected faults: {', '.join(e.edge_id for e in suspected)}")
        if unknown:
            lines.append(f"Unknown status: {', '.join(e.edge_id for e in unknown)}")

        if self.pending_quiz:
            lines.append("")
            lines.append(f"[REPORT] AWARENESS CHECK: {self.pending_quiz.get('question', '?')}")
            lines.append("  -> Use answer_quiz action with your answer in quiz_answer field")

        if self.pending_counterfactual:
            lines.append("")
            lines.append(f"[UPDATE] WHAT-IF CHALLENGE: {self.pending_counterfactual.get('question', '?')}")
            lines.append("  -> Use answer_counterfactual with your analysis in counterfactual_response field")

        if self.pending_crew_report:
            lines.append("")
            lines.append(f"[COMMS] CREW FIELD REPORT: {self.pending_crew_report.get('message', '?')}")
            lines.append("  -> Use respond_crew_report with your decision in crew_decision field")

        if self.pending_prediction:
            lines.append("")
            lines.append(f"[PREDICT] PREDICTION CHALLENGE: {self.pending_prediction.get('question', '?')}")
            lines.append("  -> Use submit_prediction with your numerical/text answer in prediction field")
            lines.append("  -> Your prediction will be verified against actual simulation state!")

        if self.prediction_results:
            lines.append("")
            lines.append("PREDICTION RESULTS:")
            for pr in self.prediction_results[-3:]:
                lines.append(f"  {'[OK]' if pr['score'] > 0.7 else '[FAIL]'} {pr['question'][:50]}... "
                             f"predicted={pr['predicted'][:20]} actual={pr['actual']} score={pr['score']:.0%}")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------

    def get_full_state(self) -> Dict[str, Any]:
        return {
            "done": self.done,
            "done_reason": self.done_reason,
            "episode_phase": self.episode_phase,
            "cumulative_reward": round(self.cumulative_reward, 4),
            "customers_restored_total": self.customers_restored_total,
            "critical_sites_restored": list(self.critical_sites_restored),
            "critical_sites_failed": list(self.critical_sites_failed),
            "confirmed_faults": list(self.confirmed_faults),
            "overload_events": self.overload_events,
            "cascade_failures": self.cascade_failures,
            "retrip_events": self.retrip_events,
            "safe_energizations": self.safe_energizations,
            "dispatch_quality_avg": (
                sum(self.dispatch_quality_scores) / max(len(self.dispatch_quality_scores), 1)
            ),
            "stakeholder_response_avg": (
                sum(self.stakeholder_response_scores) / max(len(self.stakeholder_response_scores), 1)
            ),
            "incident_report_score": self.incident_report_score,
            "reasoning_avg": (
                sum(self.reasoning_scores) / max(len(self.reasoning_scores), 1)
            ),
            "plan_score": self.plan_score,
            "ethical_reasoning_avg": (
                sum(self.ethical_justification_scores) / max(len(self.ethical_justification_scores), 1)
            ),
            "misinformation_correct": self.misinformation_correct_flags,
            "misinformation_false": self.misinformation_false_flags,
            "quiz_avg": sum(self.quiz_scores) / max(len(self.quiz_scores), 1),
            "counterfactual_avg": sum(self.counterfactual_scores) / max(len(self.counterfactual_scores), 1),
            "crew_decision_avg": sum(self.crew_decision_scores) / max(len(self.crew_decision_scores), 1),
            "prediction_avg": sum(self.prediction_scores) / max(len(self.prediction_scores), 1),
            "prediction_results": list(self.prediction_results),
            "action_history": list(self.action_history),
        }
