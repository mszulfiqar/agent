import logging
from typing import Literal

from dotenv import load_dotenv
from livekit.plugins import deepgram, openai

from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    RunContext,
    cli,
    function_tool,
    inference,
)

from prompts import build_session_instructions
from tools import (
    check_service_area as check_service_area_impl,
    flag_human_handoff as flag_human_handoff_impl,
    get_business_info as get_business_info_impl,
)

load_dotenv(".env.local")

logger = logging.getLogger("hvac-agent")
logger.setLevel(logging.INFO)

server = AgentServer()


class HVACAgent(Agent):
    """Apex Heating & Air voice agent and its currently available tools."""

    def __init__(self, instructions: str):
        super().__init__(
            instructions=instructions,
            tools=[
                self.get_business_info,
                self.check_service_area,
                self.flag_human_handoff,
            ],
        )

    @function_tool()
    async def get_business_info(
        self,
        context: RunContext,
    ) -> str:
        """Get confirmed company information, business hours, pricing, and supported equipment."""

        return get_business_info_impl()

    @function_tool()
    async def check_service_area(
        self,
        context: RunContext,
        zip_code: str,
    ) -> str:
        """Check whether a customer's five-digit ZIP code is inside the company's service area."""

        return check_service_area_impl(zip_code=zip_code)

    @function_tool()
    async def flag_human_handoff(
        self,
        context: RunContext,
        reason: str,
        urgency: Literal[
            "general_dispatcher",
            "urgent",
            "emergency",
        ] = "general_dispatcher",
    ) -> str:
        """Flag a situation requiring human follow-up. This does not transfer the call."""

        return flag_human_handoff_impl(
            reason=reason,
            urgency=urgency,
        )


@server.rtc_session(agent_name="my-agent")
async def entrypoint(ctx: JobContext):
    logger.info("Starting HVAC voice agent for room: %s", ctx.room.name)

    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    instructions = build_session_instructions()

    session = AgentSession(
        stt=deepgram.STT(
            model="nova-3",
            language="en",
        ),
        llm=openai.responses.LLM(model="gpt-4.1"),
        tts=inference.TTS(
            model="fishaudio/s2.1-pro",
            voice="fa4c9eb3dccc4806b382b40d61c6b10a",
        ),
        user_away_timeout=10.0,
        preemptive_generation=True,
        turn_detection=inference.TurnDetection(),
    )

    agent = HVACAgent(instructions=instructions)

    await session.start(
        agent=agent,
        room=ctx.room,
    )

    await ctx.connect()

    logger.info("HVAC voice agent connected successfully.")


if __name__ == "__main__":
    cli.run_app(server)
