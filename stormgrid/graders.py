"""
Graders -- 17 components, consequence-weighted.

Key principle: NL quality is measured by CONSEQUENCES, not keywords.
- dispatch_quality = based on actual crew delays caused
- stakeholder_comms = based on escalations/benefits triggered
- crew_report_handling = based on crew errors/accelerations
- world_model_prediction = verified against actual simulation
"""

from typing import Dict, Tuple
from .simulator import StormGridSimulator


def grade_task(sim: StormGridSimulator, task_id: str) -> Tuple[float, Dict[str, float]]:
    components = compute_components(sim)
    n = len(components)

    weight_sets = {
        "tutorial_basics": {
            "critical_restore": 0.12, "customer_restore": 0.12,
            "safety": 0.08, "diagnosis": 0.10, "speed": 0.06,
            "efficiency": 0.06, "dispatch_quality": 0.06,
            "stakeholder_comms": 0.00, "report_quality": 0.05,
            "reasoning_quality": 0.08, "plan_quality": 0.06,
            "misinformation_detection": 0.00, "ethical_reasoning": 0.03,
            "situational_awareness": 0.06, "counterfactual_reasoning": 0.03,
            "crew_report_handling": 0.03, "world_model_prediction": 0.06,
        },
        "easy_single_feeder": {
            "critical_restore": 0.12, "customer_restore": 0.10,
            "safety": 0.07, "diagnosis": 0.07, "speed": 0.06,
            "efficiency": 0.05, "dispatch_quality": 0.06,
            "stakeholder_comms": 0.05, "report_quality": 0.05,
            "reasoning_quality": 0.08, "plan_quality": 0.05,
            "misinformation_detection": 0.00, "ethical_reasoning": 0.05,
            "situational_awareness": 0.05, "counterfactual_reasoning": 0.05,
            "crew_report_handling": 0.04, "world_model_prediction": 0.05,
        },
        "medium_multi_feeder": {
            "critical_restore": 0.10, "customer_restore": 0.08,
            "safety": 0.06, "diagnosis": 0.06, "speed": 0.05,
            "efficiency": 0.04, "dispatch_quality": 0.05,
            "stakeholder_comms": 0.04, "report_quality": 0.05,
            "reasoning_quality": 0.07, "plan_quality": 0.05,
            "misinformation_detection": 0.00, "ethical_reasoning": 0.05,
            "situational_awareness": 0.06, "counterfactual_reasoning": 0.05,
            "crew_report_handling": 0.06, "world_model_prediction": 0.13,
        },
        "hard_cascading_storm": {
            "critical_restore": 0.08, "customer_restore": 0.07,
            "safety": 0.07, "diagnosis": 0.05, "speed": 0.04,
            "efficiency": 0.04, "dispatch_quality": 0.04,
            "stakeholder_comms": 0.04, "report_quality": 0.04,
            "reasoning_quality": 0.06, "plan_quality": 0.04,
            "misinformation_detection": 0.05, "ethical_reasoning": 0.06,
            "situational_awareness": 0.06, "counterfactual_reasoning": 0.05,
            "crew_report_handling": 0.05, "world_model_prediction": 0.16,
        },
        "expert_disaster_recovery": {
            "critical_restore": 0.07, "customer_restore": 0.06,
            "safety": 0.06, "diagnosis": 0.04, "speed": 0.04,
            "efficiency": 0.04, "dispatch_quality": 0.04,
            "stakeholder_comms": 0.04, "report_quality": 0.04,
            "reasoning_quality": 0.06, "plan_quality": 0.04,
            "misinformation_detection": 0.06, "ethical_reasoning": 0.06,
            "situational_awareness": 0.06, "counterfactual_reasoning": 0.06,
            "crew_report_handling": 0.05, "world_model_prediction": 0.18,
        },
    }

    weights = weight_sets.get(task_id, {k: 1.0/n for k in components})

    # Exclude components that weren't tested in this task and renormalize.
    # A component is "untested" if the task had no relevant challenge AND no data.
    untested_keys = set()
    if not sim.counterfactual_scores and sim.total_critical_sites < 2:
        untested_keys.add("counterfactual_reasoning")
    if not sim.crew_decision_scores and not getattr(sim, 'crew_report_schedule', None):
        untested_keys.add("crew_report_handling")
    if not sim.prediction_scores and not getattr(sim, 'prediction_schedule', None):
        untested_keys.add("world_model_prediction")
    if not sim.quiz_scores and not getattr(sim, 'quiz_schedule', None):
        untested_keys.add("situational_awareness")
    if not sim.ethical_justification_scores and sim.total_critical_sites < 2:
        untested_keys.add("ethical_reasoning")
    if sim.misinformation_total == 0:
        untested_keys.add("misinformation_detection")
    if not sim.stakeholder_response_scores and not sim.stakeholder_messages:
        untested_keys.add("stakeholder_comms")

    tested_weight = sum(w for k, w in weights.items()
                        if k not in untested_keys and w > 0)
    if tested_weight > 0 and untested_keys:
        scale = 1.0 / tested_weight
        score = sum(weights.get(k, 0) * scale * components[k]
                    for k in components if k not in untested_keys)
    else:
        score = sum(weights.get(k, 0) * components[k] for k in components)

    return round(max(0.0, min(1.0, score)), 4), {k: round(v, 4) for k, v in components.items()}


def compute_components(sim: StormGridSimulator) -> Dict[str, float]:
    return {
        "critical_restore": _critical_restore(sim),
        "customer_restore": _customer_restore(sim),
        "safety": _safety(sim),
        "diagnosis": _diagnosis(sim),
        "speed": _speed(sim),
        "efficiency": _efficiency(sim),
        "dispatch_quality": _dispatch_quality(sim),
        "stakeholder_comms": _stakeholder_comms(sim),
        "report_quality": sim.incident_report_score,
        "reasoning_quality": _reasoning_quality(sim),
        "plan_quality": _plan_quality(sim),
        "misinformation_detection": _misinfo(sim),
        "ethical_reasoning": _ethical(sim),
        "situational_awareness": _quiz(sim),
        "counterfactual_reasoning": _counterfactual(sim),
        "crew_report_handling": _crew_reports(sim),
        "world_model_prediction": _predictions(sim),
    }

def _critical_restore(s):
    if s.total_critical_sites == 0: return 1.0
    sc = 0.0
    for n in s.nodes.values():
        if not n.is_critical: continue
        r = n.node_id in s.critical_sites_restored
        g = n.node_id in s.generators_deployed
        f = n.node_id in s.critical_sites_failed
        if r and not f: sc += 1.0
        elif g and not f: sc += 0.9
        elif r and f: sc += 0.4
        elif g and f: sc += 0.2
    return min(1.0, sc / s.total_critical_sites)

def _customer_restore(s):
    return min(1.0, s._get_energized_customers() / max(s.total_customers, 1))

def _safety(s):
    return max(0.0, 1.0 - s.overload_events*0.20 - s.retrip_events*0.20
               - s.cascade_failures*0.30 - s.unsafe_actions*0.10)

def _diagnosis(s):
    total = sum(1 for e in s.edges.values() if e.true_status == "faulted")
    if total == 0: return 1.0
    confirmed = len(s.confirmed_faults)
    base = min(1.0, confirmed / total)
    # Reward sensor-based diagnosis (deeper analysis) over drone-only
    if s.sensor_diagnoses > 0:
        sensor_accuracy = s.correct_sensor_diagnoses / max(s.sensor_diagnoses, 1)
        base = base * 0.6 + sensor_accuracy * 0.4
    else:
        # No sensor work at all -- agent skipped diagnostic step
        base *= 0.8
    return base

def _speed(s):
    if s.max_steps == 0: return 1.0
    if s.done and s.done_reason == "all_restored":
        return min(1.0, 0.5 + (s.max_steps - s.step_count)/s.max_steps)
    return min(1.0, _customer_restore(s) / max(s.step_count/s.max_steps, 0.01) * 0.5)

def _efficiency(s):
    t = len(s.action_history)
    if t == 0: return 0.0
    # Penalize wasted actions
    useful = t - s.wasted_inspections - s.wrong_dispatches - s.idle_steps
    action_efficiency = useful / max(t, 1)
    # Also penalize taking too many steps relative to max
    # An efficient agent finishes early, not at the deadline
    time_efficiency = max(0.0, 1.0 - (s.step_count / max(s.max_steps, 1)) * 0.3)
    # Penalize consecutive idle streaks (indicates confusion)
    idle_streak_penalty = min(0.3, s.consecutive_idles * 0.05)
    return max(0.0, min(1.0, 0.6 * action_efficiency + 0.4 * time_efficiency - idle_streak_penalty))

def _dispatch_quality(s):
    """Consequence-based: measures crew delays AND dispatch prioritization."""
    total_dispatches = len(s.dispatch_quality_scores)
    if total_dispatches == 0:
        return 0.2
    max_possible_delay = total_dispatches * 3
    if max_possible_delay == 0:
        return 1.0
    delay_ratio = s.dispatch_delay_steps / max_possible_delay
    consequence_score = max(0.0, 1.0 - delay_ratio * 2)
    keyword_avg = sum(s.dispatch_quality_scores) / total_dispatches
    # Penalize wrong dispatches more heavily
    wrong_penalty = s.wrong_dispatches * 0.15
    return max(0.0, min(1.0, 0.7 * consequence_score + 0.3 * keyword_avg - wrong_penalty))

def _stakeholder_comms(s):
    """Consequence-based: measures escalations vs benefits from responses."""
    total_msgs = len([m for m in s.stakeholder_messages if m.requires_response])
    if total_msgs == 0:
        return 1.0
    responded = len(s.stakeholder_response_scores)
    if responded == 0:
        return 0.0
    # Consequence-based scoring
    response_rate = responded / total_msgs
    escalation_penalty = s.stakeholder_escalations * 0.25
    benefit_bonus = s.stakeholder_benefits * 0.15
    consequence_score = max(0.0, min(1.0, response_rate - escalation_penalty + benefit_bonus))
    # Blend: 70% consequence, 30% keyword
    keyword_avg = sum(s.stakeholder_response_scores) / responded
    return 0.7 * consequence_score + 0.3 * keyword_avg

def _reasoning_quality(s):
    if not s.reasoning_scores: return 0.0
    return sum(s.reasoning_scores) / len(s.reasoning_scores)

def _plan_quality(s):
    """Plan score = 50% initial plan quality + 50% execution adherence."""
    initial = s.plan_score  # Fact-verified plan content score
    if not s.plan_adherence_notes:
        return initial
    # Score adherence: ON PLAN and JUSTIFIED DEVIATION are good
    good = sum(1 for n in s.plan_adherence_notes if "ON PLAN" in n or "JUSTIFIED" in n)
    bad = sum(1 for n in s.plan_adherence_notes if "UNJUSTIFIED" in n)
    total = len(s.plan_adherence_notes)
    if total == 0:
        return initial
    adherence = good / total
    # Bonus for justified deviations (adapting to new info is SMART)
    justified = sum(1 for n in s.plan_adherence_notes if "JUSTIFIED" in n)
    adapt_bonus = min(0.1, justified * 0.05)
    return min(1.0, 0.5 * initial + 0.5 * adherence + adapt_bonus)

def _misinfo(s):
    if s.misinformation_total == 0: return 1.0
    score = s.misinformation_correct_flags / s.misinformation_total
    # Heavier penalty for false flags -- agent flagged correct data
    return max(0.0, min(1.0, score - s.misinformation_false_flags * 0.3))

def _ethical(s):
    if not s.ethical_justification_scores:
        return 0.1 if s.total_critical_sites >= 2 else 0.5
    return sum(s.ethical_justification_scores) / len(s.ethical_justification_scores)

def _quiz(s):
    if not s.quiz_scores:
        return 0.0 if (hasattr(s, 'quiz_schedule') and s.quiz_schedule) else 0.5
    return sum(s.quiz_scores) / len(s.quiz_scores)

def _counterfactual(s):
    if not s.counterfactual_scores:
        return 0.0 if s.total_critical_sites >= 2 else 0.5
    return sum(s.counterfactual_scores) / len(s.counterfactual_scores)

def _crew_reports(s):
    """Consequence-based: measures actual repair acceleration/errors."""
    if not s.crew_decision_scores:
        return 0.0 if (hasattr(s, 'crew_report_schedule') and s.crew_report_schedule) else 0.5
    total = len(s.crew_decision_scores)
    # Consequence-based
    accel_bonus = s.crew_accelerations * 0.3
    error_penalty = s.crew_errors * 0.3
    consequence_score = max(0.0, min(1.0, 0.5 + accel_bonus - error_penalty))
    # Blend: 70% consequence, 30% keyword
    keyword_avg = sum(s.crew_decision_scores) / total
    return 0.7 * consequence_score + 0.3 * keyword_avg

def _predictions(s):
    """World model prediction accuracy -- verified against simulation."""
    if not s.prediction_scores:
        return 0.0 if (hasattr(s, 'prediction_schedule') and s.prediction_schedule) else 0.5
    return sum(s.prediction_scores) / len(s.prediction_scores)
