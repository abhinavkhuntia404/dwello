import pytest
from pydantic import ValidationError
from httpx import ASGITransport, AsyncClient

from app.agents.schemas import AgentId, AgentMessage, AgentMessageType
from app.database.session import init_db
from app.main import app


def test_invalid_agent_messages_rejected():
    # Invalid sender
    with pytest.raises(ValidationError):
        AgentMessage(
            message_id="msg-1",
            simulation_id="sim-1",
            tick=1,
            sender="unknown_agent",
            recipient=AgentId.OPTIMIZATION,
            message_type=AgentMessageType.FORECAST,
            payload={"confidence": 0.9, "forecast_horizon_seconds": 300},
        )

    # Confidence out of [0, 1]
    with pytest.raises(ValidationError):
        AgentMessage(
            message_id="msg-2",
            simulation_id="sim-1",
            tick=1,
            sender=AgentId.DEMAND,
            recipient=AgentId.OPTIMIZATION,
            message_type=AgentMessageType.FORECAST,
            payload={"confidence": 1.5, "forecast_horizon_seconds": 300},
        )

    # Missing forecast_horizon_seconds for FORECAST
    with pytest.raises(ValidationError):
        AgentMessage(
            message_id="msg-3",
            simulation_id="sim-1",
            tick=1,
            sender=AgentId.DEMAND,
            recipient=AgentId.OPTIMIZATION,
            message_type=AgentMessageType.FORECAST,
            payload={"confidence": 0.9},
        )


@pytest.mark.asyncio
async def test_agents_and_forecasts_endpoints():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        sim_res = await client.post(
            "/api/v1/simulations", json={"name": "Agents API Test", "seed": 888}
        )
        assert sim_res.status_code == 201
        sim_id = sim_res.json()["id"]

        await client.post(f"/api/v1/simulations/{sim_id}/step")

        agents_res = await client.get(f"/api/v1/simulations/{sim_id}/agents")
        assert agents_res.status_code == 200
        agents = agents_res.json()
        assert len(agents) == 9
        for a in agents:
            assert 0.0 <= a["last_confidence"] <= 1.0

        msgs_res = await client.get(f"/api/v1/simulations/{sim_id}/agents/messages")
        assert msgs_res.status_code == 200
        assert len(msgs_res.json()) > 0

        fc_res = await client.get(f"/api/v1/simulations/{sim_id}/forecasts")
        assert fc_res.status_code == 200
        assert len(fc_res.json()["zones"]) == 3
