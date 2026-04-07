"""FastAPI application for StormGrid Supervisor """
try:
    from openenv.core.env_server.http_server import create_app
except Exception as e:
    raise ImportError("openenv required") from e
try:
    from ..models import StormgridSupervisorAction, StormgridSupervisorObservation
    from .stormgrid_supervisor_environment import StormgridSupervisorEnvironment
except (ImportError, SystemError):
    from models import StormgridSupervisorAction, StormgridSupervisorObservation
    from server.stormgrid_supervisor_environment import StormgridSupervisorEnvironment

app = create_app(
    StormgridSupervisorEnvironment,
    StormgridSupervisorAction,
    StormgridSupervisorObservation,
    env_name="stormgrid_supervisor",
    max_concurrent_envs=4,
)

def main(host: str = "0.0.0.0", port: int = 8000):
    import uvicorn
    uvicorn.run(app, host=host, port=port)

if __name__ == "__main__":
    main()
