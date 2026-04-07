"""StormGrid Supervisor Client."""
from typing import Dict
from openenv.core import EnvClient
from openenv.core.client_types import StepResult
from openenv.core.env_server.types import State
from .models import StormgridSupervisorAction, StormgridSupervisorObservation


class StormgridSupervisorEnv(
    EnvClient[StormgridSupervisorAction, StormgridSupervisorObservation, State]
):
    def _step_payload(self, action: StormgridSupervisorAction) -> Dict:
        return {
            "action_type": action.action_type,
            "target_id": action.target_id,
            "resource_id": action.resource_id,
            "reasoning": action.reasoning,
            "plan": action.plan,
            "dispatch_message": action.dispatch_message,
            "stakeholder_response": action.stakeholder_response,
            "ethical_justification": action.ethical_justification,
            "misinformation_flag": action.misinformation_flag,
            "incident_report": action.incident_report,
            "quiz_answer": action.quiz_answer,
            "counterfactual_response": action.counterfactual_response,
            "crew_decision": action.crew_decision,
            "prediction": action.prediction,
        }

    def _parse_result(self, payload: Dict) -> StepResult[StormgridSupervisorObservation]:
        obs_data = payload.get("observation", {})
        observation = StormgridSupervisorObservation(**obs_data)
        return StepResult(observation=observation, reward=payload.get("reward"), done=payload.get("done", False))

    def _parse_state(self, payload: Dict) -> State:
        return State(episode_id=payload.get("episode_id"), step_count=payload.get("step_count", 0))
