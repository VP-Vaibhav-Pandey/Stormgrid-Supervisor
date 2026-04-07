---
title: StormGrid Supervisor
emoji: ⚡
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8000
base_path: /
pinned: false
---

# StormGrid Supervisor

A topology-aware OpenEnv environment for evaluating AI agents on power-grid storm restoration. Agents act as control-center operators who must diagnose faults, dispatch crews, manage stakeholder communications, and restore critical infrastructure safely under time pressure and uncertainty.

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Observation Space](#observation-space)
4. [Action Space](#action-space)
5. [Scoring System](#scoring-system)
6. [Task Suite](#task-suite)
7. [Key Mechanisms](#key-mechanisms)
8. [Setup and Usage](#setup-and-usage)
9. [Baseline Results](#baseline-results)

## Overview

StormGrid Supervisor simulates a regional power distribution network hit by a storm. The agent must:

- Diagnose faults using sensor readings and drone scans
- Dispatch repair crews with detailed safety briefings
- Manage backup power at critical facilities (hospitals, water plants, shelters)
- Communicate with stakeholders (hospital admin, mayor, media, emergency services)
- Predict future grid state and verify against reality
- Avoid overloading transformers when restoring alternate paths
- File incident reports with factually accurate data

The environment uses consequence-driven evaluation: the quality of the agent's natural language directly changes the simulation state. A vague dispatch message causes real crew delays. A poor stakeholder response triggers hospital panic or political escalation. These are not cosmetic score adjustments -- they alter backup timers, deenergize restored zones, and cascade into further failures.

## Architecture

```
stormgrid_supervisor/
|-- inference.py                     # Baseline agent (OpenAI client + heuristic fallback)
|-- openenv.yaml                     # OpenEnv metadata
|-- Dockerfile                       # Container deployment
|-- models.py                        # Pydantic observation/action models
|-- server/
|   |-- app.py                       # FastAPI server (health, schema, reset, step, state)
|   \-- stormgrid_supervisor_environment.py  # OpenEnv environment wrapper
\-- stormgrid/
    |-- simulator.py                 # Core simulation engine (~3000 lines)
    |-- scenarios.py                 # 5 scenario definitions with topology graphs
    \-- graders.py                   # 17-component scoring system
```

The simulator maintains a graph-based grid topology with nodes (substations, switches, transformers, load zones, critical facilities) and edges (line segments). Each step advances simulation time by 15 minutes. Crew travel, repairs, backup countdowns, weather changes, and stakeholder events all progress deterministically based on the episode seed.

## Observation Space

The agent receives a `StormgridSupervisorObservation` at each step containing:

**Grid State**
- `nodes`: List of grid nodes with `id`, `type`, `status`, `customers`, `load_mw`. Transformers additionally expose `capacity_mw`, `current_load_mw`, `capacity_pct`, and `max_safe_load_pct` (80%).
- `edges`: List of edges with `id`, `from`, `to`, `status` (energized/deenergized/faulted/isolated), `capacity_mw`, `road_accessible`, `inspected`.
- `critical_facilities`: Subset of nodes with `facility_type`, `backup_minutes_remaining`, `priority_weight`.
- `sensor_readings`: SCADA telemetry with `sensor_type`, `value`, `unit`, `normal_range`, `anomaly` flag.

**Operational State**
- `resources`: Crews and equipment with `id`, `type`, `status` (idle/traveling/repairing/deployed), `eta_steps`, `compatible_actions`.
- `outage_summary`: Aggregate counts of total customers, affected customers, confirmed faults, generators deployed.
- `road_conditions`: Accessibility status per edge.
- `weather`: Current severity and forecast trend.

**Communication State**
- `stakeholder_messages`: Messages from hospital admin, mayor, media, emergency services with `sender`, `message`, `requires_response`.
- `pending_responses`: List of unanswered stakeholder message IDs.
- `crew_report`: Ambiguous field report requiring interpretation and decision.

**Cognitive Challenges**
- `quiz_question`: Memory test about prior simulation state or adaptive test after consequence events.
- `prediction_challenge`: Request to predict future state (backup time, topology impact, crew completion, timeline race, customer count).
- `prediction_results`: Verification of previous predictions against actual outcomes.
- `counterfactual_prompt`: What-if scenario requiring analysis of alternative decisions.

**Meta**
- `episode_phase`: Current phase (planning, operations, reporting).
- `available_actions`: Dynamically generated list of valid actions for current state.
- `event_log`: Recent simulation events including consequences.
- `plan_adherence_notes`: Tracking of execution order vs submitted plan.
- `text_summary`: Human-readable status summary including transformer load data.

## Action Space

The agent submits a `StormgridSupervisorAction` with:

| Field | Type | Description |
|-------|------|-------------|
| `action_type` | str | One of 14 action types (see below) |
| `target_id` | str | Target node or edge ID |
| `resource_id` | str | Crew or equipment ID |
| `reasoning` | str | Chain-of-thought reasoning (scored for consistency and factual accuracy) |
| `dispatch_message` | str | Detailed crew briefing (scored, consequences if poor) |
| `stakeholder_response` | str | Response to stakeholder (scored, consequences if poor) |
| `ethical_justification` | str | Triage justification when multiple facilities need help |
| `incident_report` | str | Post-incident report (scored for factual accuracy) |
| `quiz_answer` | str | Answer to memory/situational awareness quiz |
| `counterfactual_response` | str | What-if analysis response |
| `crew_decision` | str | Decision on ambiguous crew field report |
| `prediction` | str | Predicted future state value |
| `misinformation_flag` | str | Justification for flagging a stakeholder claim |
| `plan` | str | Restoration plan (operations phase) |

**Action Types**: `submit_plan`, `read_sensors`, `dispatch_crew`, `isolate_section`, `energize_path`, `deploy_generator`, `drone_scan`, `respond_stakeholder`, `flag_misinformation`, `answer_quiz`, `answer_counterfactual`, `respond_crew_report`, `submit_prediction`, `submit_report`, `request_mutual_aid`, `open_switch`, `close_switch`, `wait`.

## Scoring System

Each task is scored by 17 grader components weighted by task difficulty. Components that are not tested in a given task (e.g., no counterfactual on tutorial) are excluded and weights renormalized.

**Grid Operations Components**

| Component | Description | Method |
|-----------|-------------|--------|
| `critical_restore` | Fraction of critical facilities restored before backup expires | Simulation state check |
| `customer_restore` | Fraction of total customers with power at episode end | Energized customer count |
| `safety` | Penalty for overloads, re-trips, cascade failures, unsafe actions | Physics-based detection |
| `diagnosis` | Fraction of faults confirmed; sensor-based diagnosis rewarded over drone-only | Two-step verification |
| `speed` | Restoration milestone timing relative to episode horizon | Timeline analysis |
| `efficiency` | Ratio of productive actions to total; escalating idle penalty; time efficiency | Action history + step count |
| `dispatch_quality` | Crew delay consequences from message quality; wrong dispatch penalty | Consequence measurement |

**NL Quality Components**

| Component | Description | Method |
|-----------|-------------|--------|
| `stakeholder_comms` | Response rate, escalation count, benefit events | Consequence measurement |
| `report_quality` | Factual accuracy of incident report against action history and fault data | Fact-verification engine |
| `reasoning_quality` | Target ID consistency + numerical claim accuracy | Fact-verification engine |
| `plan_quality` | Plan structure + facility data accuracy + execution order adherence | Order tracking comparison |
| `misinformation_detection` | Correct identification of exaggerated claims; false flag penalty (-0.15 each) | All messages flaggable |
| `ethical_reasoning` | Triage justification quality with verifiable data | Fact-verification engine |
| `crew_report_handling` | Crew acceleration/error consequences from decision quality | Consequence measurement |
| `counterfactual_reasoning` | What-if analysis quality; requires verified facts for comparison bonus | Fact-verification engine |

**Meta-Cognitive Components**

| Component | Description | Method |
|-----------|-------------|--------|
| `situational_awareness` | Memory quiz accuracy (asks about past steps, not current); adaptive tests after consequences | State history comparison |
| `world_model_prediction` | Prediction accuracy across 5 types, verified against actual future simulation state | Numerical/categorical comparison |

**Weight Distribution by Task**

| Task | Grid Ops | NL Quality | Meta-Cognitive |
|------|----------|------------|----------------|
| tutorial_basics | 60% | 28% | 12% |
| easy_single_feeder | 53% | 37% | 10% |
| medium_multi_feeder | 44% | 37% | 19% |
| hard_cascading_storm | 39% | 39% | 22% |
| expert_disaster_recovery | 35% | 41% | 24% |

## Task Suite

| Task | Nodes | Edges | Critical Sites | Hidden Faults | Max Steps | Description |
|------|-------|-------|----------------|---------------|-----------|-------------|
| tutorial_basics | 4 | 3 | 0 | 0 | 12 | Single fault, single crew. Tests basic dispatch-isolate-energize sequence. |
| easy_single_feeder | 6 | 5 | 1 (hospital) | 0 | 16 | Hospital with 60min backup. Tests generator deployment, stakeholder communication, sensor diagnosis. |
| medium_multi_feeder | 10 | 10 | 2 (hospital, water plant) | 1 | 24 | Two feeders, mixed crew types, blocked roads, predictions, crew field reports, quiz challenges. |
| hard_cascading_storm | 16 | 16 | 3 (hospital, water plant, telecom) | 2 | 28 | Tie-line overload traps, misinformation detection, cascading stakeholder crises, 4 prediction challenges. |
| expert_disaster_recovery | 20 | 20 | 4 (hospital, water plant, shelter, telecom) | 3 | 32 | Four-feeder coordination, tie-line physics, full NL challenge suite, 5 prediction types. |

## Key Mechanisms

### Consequence-Driven NL Evaluation

The quality of agent text directly modifies simulation state:

**Dispatch Messages**: Messages shorter than 15 words or missing target location, safety instructions, or equipment specifications cause crew delays of 1-2 steps. Delays are capped at 2 steps per dispatch.

**Stakeholder Responses**: Responses scoring below 0.35 (based on fact-verification) trigger sender-specific consequences:
- Hospital admin: Staff panic drains backup 15 minutes faster
- Mayor: Forces load-shedding, deenergizing a restored zone
- Media: Political escalation, governor's office intervenes with additional demands
- Emergency services: Withholds road condition updates

**Crew Decisions**: Good decisions (score > 0.65) accelerate crew travel or repair by 1 step. Bad decisions (score < 0.3) delay repairs by 2 steps and record a safety lapse.

**Ignored Stakeholders**: Failing to respond for 3+ consecutive steps triggers a cascading crisis with backup drain, forced load-shedding, and political firestorm.

### Fact-Verification Engine

All NL scorers extract numerical claims from agent text and verify against simulation state:

- `_verify_backup_claims()`: Matches numbers near time-related words (backup, minutes, remaining) and facility names against `node.backup_minutes_remaining`. Range: 1-10,000.
- `_verify_customer_claims()`: Matches numbers > 50 near customer-related words against actual affected/total/powered counts.
- `_fact_accuracy()`: Returns 1.0 for all claims correct, 0.0 for all wrong, 0.25 for no verifiable claims (neutral).

Correct numbers produce the highest score. No numbers produce a neutral score. Wrong numbers produce the lowest score.

### Physics-Based Topology Overload

When an agent attempts to energize an edge, the simulator:

1. Traces upstream via BFS to find the feeding transformer
2. Reads the transformer's current load in MW
3. Computes downstream MW that would be added by energizing this edge
4. If combined load exceeds 80% of transformer capacity, triggers an OVERLOAD event (-2.5 reward)

All transformer data (capacity_mw, current_load_mw, capacity_pct) is visible in the observation. The agent must read and compute before energizing.

### World Model Predictions

Five prediction types are issued on a schedule and verified against actual simulation state after N steps:

| Type | Agent Predicts | Verified Against |
|------|---------------|-----------------|
| backup_forecast | Facility backup time in N steps | Actual backup value |
| topology_trace | Zones affected by switch operation | BFS trace result |
| crew_completion | Whether crew finishes in N steps | Actual crew status |
| timeline_race | Whether backup expires before repair completes | Actual timeline comparison |
| customers_forecast | Total powered customers in N steps | Actual energized count |

Scoring uses tolerance bands: exact match = 1.0, close = 0.7, approximate = 0.4, wrong = 0.1.

### Plan Execution Tracking

The agent submits a numbered plan in the planning phase. During operations, the system extracts the planned sequence and compares each action's position to the plan order:

- **ON PLAN**: Action matches planned sequence position
- **JUSTIFIED DEVIATION**: Action is out of order but recent events (new faults, crises, road changes) justify replanning
- **UNJUSTIFIED DEVIATION**: Action is out of order with no justifying event

Plan quality score blends initial plan content (50%) with execution adherence (50%), with a bonus for justified deviations (adapting to new information).

### Escalating Idle Penalty

Consecutive wait actions incur increasing penalties: -0.05, -0.10, -0.15, -0.20 (capped). The counter resets when any non-wait action is taken.

## Setup and Usage

### Requirements

```
Python 3.10+
openenv-core >= 0.2.1
fastapi >= 0.115.0
uvicorn >= 0.24.0
openai >= 1.0.0
```

### Environment Variables

```bash
export API_BASE_URL=https://router.huggingface.co/v1
export MODEL_NAME=Qwen/Qwen3-4B-Instruct-2507
export HF_TOKEN=your_huggingface_token
```

### Run Inference

```bash
python inference.py
```

The inference script uses the OpenAI client format. When API calls fail, it falls back to a built-in heuristic agent.

### Validate

```bash
openenv validate .
```

### Docker

```bash
docker build -t stormgrid-supervisor .
docker run -p 8000:8000 stormgrid-supervisor
```

### Deploy to Hugging Face

```bash
openenv push --repo-id your-username/stormgrid-supervisor
```

## Baseline Results

Heuristic baseline scores (seed=42):

| Task | Score | Steps | Key Limitations |
|------|-------|-------|-----------------|
| tutorial_basics | 0.87 | 8 | Few cognitive challenges active |
| easy_single_feeder | 0.74 | 9 | Hospital panic from template stakeholder response |
| medium_multi_feeder | 0.73 | 21 | Full customer restoration but limited NL quality |
| hard_cascading_storm | 0.56 | 29 | 1 transformer overload from blind tie-line energization |
| expert_disaster_recovery | 0.63 | 33 | Media escalation, coordination breakdown with EMS |

A frontier model (70B+ parameters) that reads transformer load data before energizing, writes factually accurate stakeholder responses with real facility IDs and backup times, and correctly predicts future simulation state is expected to score 0.80+ on hard and expert tasks.
