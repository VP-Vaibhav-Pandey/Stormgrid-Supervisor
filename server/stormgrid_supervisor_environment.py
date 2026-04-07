"""StormGrid Supervisor Environment Implementation."""

from typing import Any, Dict, Optional
from uuid import uuid4
from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import State

try:
    from ..models import StormgridSupervisorAction, StormgridSupervisorObservation
    from ..stormgrid.simulator import StormGridSimulator
    from ..stormgrid.scenarios import SCENARIOS, TASK_LIST
    from ..stormgrid.graders import grade_task
except ImportError:
    from models import StormgridSupervisorAction, StormgridSupervisorObservation
    from stormgrid.simulator import StormGridSimulator
    from stormgrid.scenarios import SCENARIOS, TASK_LIST
    from stormgrid.graders import grade_task


class StormgridSupervisorEnvironment(Environment):
    """StormGrid Supervisor V2 with sensor diagnosis, NL dispatch,
    stakeholder management, load physics, and incident reporting.
    5 tasks: tutorial -> easy -> medium -> hard -> expert."""

    SUPPORTS_CONCURRENT_SESSIONS: bool = True

    def __init__(self):
        super().__init__()
        self._sim = StormGridSimulator()
        self._state = State(episode_id=str(uuid4()), step_count=0)
        self._current_task_id = "tutorial_basics"
        self._current_task_desc = ""
        self._episode_score = None
        self._episode_components = {}

    def reset(self, seed=None, episode_id=None, **kwargs):
        task_id = kwargs.get("task_id", "tutorial_basics")
        if task_id not in SCENARIOS:
            task_id = "tutorial_basics"
        self._current_task_id = task_id
        actual_seed = seed if seed is not None else 42
        scenario = SCENARIOS[task_id]()
        self._current_task_desc = scenario["task_description"]
        self._sim = StormGridSimulator()
        self._sim.load_scenario(scenario, seed=actual_seed)
        self._state = State(episode_id=episode_id or str(uuid4()), step_count=0)
        self._episode_score = None
        self._episode_components = {}
        obs_data = self._sim.build_observation_data(self._current_task_id, self._current_task_desc)
        return self._build_observation(obs_data)

    def step(self, action, timeout_s=None, **kwargs):
        if self._sim.done:
            obs_data = self._sim.build_observation_data(self._current_task_id, self._current_task_desc)
            return self._build_observation(obs_data)
        reward, components = self._sim.execute_action(
            action.action_type, action.target_id, action.resource_id,
            dispatch_message=action.dispatch_message,
            stakeholder_response=action.stakeholder_response,
            incident_report=action.incident_report,
            reasoning=action.reasoning,
            plan=action.plan,
            ethical_justification=action.ethical_justification,
            misinformation_flag=action.misinformation_flag,
            quiz_answer=action.quiz_answer,
            counterfactual_response=action.counterfactual_response,
            crew_decision=action.crew_decision,
            prediction=action.prediction,
        )
        if self._sim.episode_phase == "operations":
            self._sim.advance_step()
        self._sim.last_reward = reward
        self._sim.last_reward_components = components
        self._sim.cumulative_reward += reward
        self._state.step_count = self._sim.step_count
        if self._sim.done:
            score, sc = grade_task(self._sim, self._current_task_id)
            self._episode_score = score
            self._episode_components = sc
        obs_data = self._sim.build_observation_data(self._current_task_id, self._current_task_desc)
        if self._sim.done and self._episode_score is not None:
            obs_data["metadata"] = {
                "final_score": self._episode_score,
                "score_components": self._episode_components,
                "done_reason": self._sim.done_reason,
            }
        return self._build_observation(obs_data)

    @property
    def state(self):
        full_state = self._sim.get_full_state()
        full_state.pop("step_count", None)
        return State(episode_id=self._state.episode_id, step_count=self._state.step_count, **full_state)

    def _build_observation(self, obs_data):
        meta = obs_data.get("metadata", {})
        return StormgridSupervisorObservation(
            time_step=obs_data.get("time_step", 0),
            time_minutes=obs_data.get("time_minutes", 0),
            max_steps=obs_data.get("max_steps", 16),
            task_id=obs_data.get("task_id", ""),
            task_description=obs_data.get("task_description", ""),
            nodes=obs_data.get("nodes", []),
            edges=obs_data.get("edges", []),
            sensor_readings=obs_data.get("sensor_readings", []),
            load_status=obs_data.get("load_status", {}),
            critical_facilities=obs_data.get("critical_facilities", []),
            resources=obs_data.get("resources", []),
            outage_summary=obs_data.get("outage_summary", {}),
            weather=obs_data.get("weather", {}),
            road_conditions=obs_data.get("road_conditions", {}),
            stakeholder_messages=obs_data.get("stakeholder_messages", []),
            pending_responses=obs_data.get("pending_responses", []),
            event_log=obs_data.get("event_log", []),
            available_actions=obs_data.get("available_actions", []),
            reward_components=obs_data.get("reward_components", {}),
            text_summary=obs_data.get("text_summary", ""),
            done=obs_data.get("done", False),
            reward=obs_data.get("reward", 0.0),
            metadata=meta,
            episode_phase=obs_data.get("episode_phase", "planning"),
            plan_prompt=obs_data.get("plan_prompt", ""),
            submitted_plan=obs_data.get("submitted_plan", ""),
            plan_adherence_notes=obs_data.get("plan_adherence_notes", []),
            misinformation_alert=obs_data.get("misinformation_alert", ""),
            flagged_misinformation=obs_data.get("flagged_misinformation", []),
            ethical_dilemma=obs_data.get("ethical_dilemma", ""),
            report_prompt=obs_data.get("report_prompt", ""),
            quiz_question=obs_data.get("quiz_question"),
            counterfactual_prompt=obs_data.get("counterfactual_prompt"),
            crew_report=obs_data.get("crew_report"),
            prediction_challenge=obs_data.get("prediction_challenge"),
            prediction_results=obs_data.get("prediction_results", []),
        )

    def get_metadata(self):
        from openenv.core.env_server.types import EnvironmentMetadata
        return EnvironmentMetadata(
            name="StormGrid Supervisor V2",
            description="Topology-aware power-grid restoration with sensor diagnosis, NL dispatch, stakeholder management, load physics, and incident reporting. 5 tasks.",
            version="2.0.0",
        )
