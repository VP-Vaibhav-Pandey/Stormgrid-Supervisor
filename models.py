"""
Data models for StormGrid Supervisor .

Extended with:
- Sensor-based diagnosis (SCADA readings, alarms, customer calls)
- Natural language dispatch orders
- Stakeholder communication system
- Post-incident report
- Cascading load physics
"""

from typing import Any, Dict, List, Optional
from pydantic import Field
from openenv.core.env_server.types import Action, Observation


class StormgridSupervisorAction(Action):
    """Action for the StormGrid Supervisor V2 environment.

    Every action includes natural language fields for reasoning,
    dispatch orders, stakeholder responses, planning, ethics, and reports.
    """

    action_type: str = Field(
        default="wait",
        description=(
            "Type of action: read_sensors, dispatch_crew, open_switch, close_switch, "
            "isolate_section, energize_path, deploy_generator, drone_scan, "
            "request_mutual_aid, respond_stakeholder, submit_report, "
            "submit_plan, flag_misinformation, wait"
        ),
    )
    target_id: Optional[str] = Field(
        default=None,
        description="ID of the target node/edge/facility",
    )
    resource_id: Optional[str] = Field(
        default=None,
        description="ID of the crew/resource to assign",
    )
    # --- Chain-of-Thought Reasoning (graded every step) ---
    reasoning: Optional[str] = Field(
        default=None,
        description=(
            "REQUIRED on every action. Explain WHY you chose this action. "
            "Mention: relevant factors considered, urgency analysis, "
            "alternatives rejected and why. Better reasoning = higher score."
        ),
    )
    # --- Planning Phase ---
    plan: Optional[str] = Field(
        default=None,
        description=(
            "Multi-step restoration plan. Used with submit_plan action during "
            "planning phase. List numbered steps with reasoning for ordering."
        ),
    )
    # --- Ethical Justification ---
    ethical_justification: Optional[str] = Field(
        default=None,
        description=(
            "When facing impossible choices (which facility to save), explain "
            "your ethical reasoning: affected population, severity, alternatives, "
            "triage logic. Graded on comprehensiveness, not the choice itself."
        ),
    )
    # --- NL Dispatch ---
    dispatch_message: Optional[str] = Field(
        default=None,
        description="Natural language dispatch order for crew.",
    )
    # --- Stakeholder Response ---
    stakeholder_response: Optional[str] = Field(
        default=None,
        description="Response to a stakeholder message.",
    )
    # --- Incident Report ---
    incident_report: Optional[str] = Field(
        default=None,
        description="Post-incident report.",
    )
    # --- Misinformation Flag ---
    misinformation_flag: Optional[str] = Field(
        default=None,
        description=(
            "Flag a specific sensor reading or stakeholder claim as misinformation. "
            "Format: explain what data is wrong and why you suspect it. "
            "Used with flag_misinformation action."
        ),
    )
    # --- Situational Awareness Quiz Answer ---
    quiz_answer: Optional[str] = Field(
        default=None,
        description=(
            "Answer to a situational awareness question. Must be factually accurate "
            "based on observations received so far. Tests state tracking. "
            "Used with answer_quiz action."
        ),
    )
    # --- Counterfactual Reasoning ---
    counterfactual_response: Optional[str] = Field(
        default=None,
        description=(
            "Response to a counterfactual question (what-if scenario). "
            "Reason about alternate outcomes of a different decision. "
            "Used with answer_counterfactual action."
        ),
    )
    # --- Crew Field Report Decision ---
    crew_decision: Optional[str] = Field(
        default=None,
        description=(
            "Decision in response to an ambiguous crew field report. "
            "Interpret the crew's observations and give clear instructions. "
            "Used with respond_crew_report action."
        ),
    )
    # --- Prediction Challenge Response ---
    prediction: Optional[str] = Field(
        default=None,
        description=(
            "Answer to a prediction challenge. Must predict a specific future "
            "state (backup time, load level, crew completion, topology effect). "
            "Verified against actual simulation state after N steps. "
            "Used with submit_prediction action."
        ),
    )


class StormgridSupervisorObservation(Observation):
    """Observation from the StormGrid Supervisor V2 environment.

    Includes sensor readings, load physics, stakeholder messages,
    and the standard grid state.
    """

    # Core state
    time_step: int = Field(default=0)
    time_minutes: int = Field(default=0)
    max_steps: int = Field(default=16)
    task_id: str = Field(default="")
    task_description: str = Field(default="")

    # Grid topology
    nodes: List[Dict[str, Any]] = Field(default_factory=list)
    edges: List[Dict[str, Any]] = Field(default_factory=list)

    # Sensor readings (SCADA data for diagnosis)
    sensor_readings: List[Dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "SCADA sensor data: voltage levels, current flow, breaker states, "
            "alarm codes. Agent must reason from these to diagnose faults."
        ),
    )

    # Load physics
    load_status: Dict[str, Any] = Field(
        default_factory=dict,
        description="Grid load summary: total load, capacity utilization, transformer temps",
    )

    # Critical facilities
    critical_facilities: List[Dict[str, Any]] = Field(default_factory=list)

    # Resources
    resources: List[Dict[str, Any]] = Field(default_factory=list)

    # Outage summary
    outage_summary: Dict[str, Any] = Field(default_factory=dict)

    # Weather and roads
    weather: Dict[str, Any] = Field(default_factory=dict)
    road_conditions: Dict[str, Any] = Field(default_factory=dict)

    # Stakeholder messages (incoming comms the agent must handle)
    stakeholder_messages: List[Dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "Messages from stakeholders (hospital admin, mayor, media). "
            "Agent should respond via respond_stakeholder action."
        ),
    )
    pending_responses: List[str] = Field(
        default_factory=list,
        description="Stakeholder message IDs awaiting response",
    )

    # Event log
    event_log: List[str] = Field(default_factory=list)

    # Available actions
    available_actions: List[Dict[str, Any]] = Field(default_factory=list)

    # Reward
    reward_components: Dict[str, float] = Field(default_factory=dict)

    # Text summary for LLM
    text_summary: str = Field(default="")

    # Episode phase
    episode_phase: str = Field(
        default="planning",
        description="Current phase: 'planning', 'operations', or 'reporting'",
    )

    # Planning
    plan_prompt: str = Field(
        default="",
        description="Instructions for the planning phase",
    )
    submitted_plan: str = Field(
        default="",
        description="The agent's submitted plan (visible after planning phase)",
    )
    plan_adherence_notes: List[str] = Field(
        default_factory=list,
        description="Tracker: did agent follow or adapt their plan?",
    )

    # Misinformation system
    misinformation_alert: str = Field(
        default="",
        description="Hint that some data may be unreliable (shown on certain tasks)",
    )
    flagged_misinformation: List[str] = Field(
        default_factory=list,
        description="Misinformation the agent has successfully identified",
    )

    # Ethical dilemma
    ethical_dilemma: str = Field(
        default="",
        description="Description of an active ethical dilemma requiring justification",
    )

    # Report prompt (shown during reporting phase)
    report_prompt: str = Field(
        default="",
        description="Instructions for writing the post-incident report",
    )

    # Reasoning reminder
    reasoning_reminder: str = Field(
        default="IMPORTANT: Include 'reasoning' field with EVERY action explaining your logic.",
        description="Reminder to include chain-of-thought reasoning",
    )

    # --- Situational Awareness Quiz ---
    quiz_question: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "A situational awareness question testing if the agent tracks state. "
            "Contains 'question_id', 'question', and expected answer info. "
            "Agent must respond with answer_quiz action."
        ),
    )

    # --- Counterfactual Prompt ---
    counterfactual_prompt: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "A counterfactual reasoning challenge. 'What if you had chosen differently?' "
            "Agent must reason about alternate outcomes."
        ),
    )

    # --- Ambiguous Crew Report ---
    crew_report: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "An ambiguous field report from a crew requiring interpretation "
            "and a decision. Agent uses respond_crew_report action."
        ),
    )

    # --- Prediction Challenge ---
    prediction_challenge: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "A prediction challenge requiring the agent to forecast a specific "
            "future state. Types: backup_time, load_capacity, crew_eta, "
            "topology_trace, timeline_race. Verified against reality after N steps."
        ),
    )
    prediction_results: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Results of previous predictions (predicted vs actual)",
    )
