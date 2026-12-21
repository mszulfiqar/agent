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
    book_customer_appointment as book_customer_appointment_impl,
    check_availability as check_availability_impl,
    check_service_area as check_service_area_impl,
    create_or_update_customer as create_or_update_customer_impl,
    flag_human_handoff as flag_human_handoff_impl,
    get_business_info as get_business_info_impl,
    lookup_customer as lookup_customer_impl,
)

load_dotenv(".env.local")

logger = logging.getLogger("hvac-agent")
logger.setLevel(logging.INFO)

server = AgentServer()


class HVACAgent(Agent):
    """Apex Heating & Air voice agent with Neon and Google Calendar tools."""

    def __init__(self, instructions: str):
        super().__init__(
            instructions=instructions,
            tools=[
                self.get_business_info,
                self.check_service_area,
                self.lookup_customer,
                self.create_or_update_customer,
                self.check_availability,
                self.book_customer_appointment,
                self.flag_human_handoff,
            ],
        )

    @function_tool()
    async def get_business_info(self, context: RunContext) -> str:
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
    async def lookup_customer(
        self,
        context: RunContext,
        phone: str,
    ) -> str:
        """Find a customer by callback phone number and retrieve their active service addresses."""
        return await lookup_customer_impl(phone=phone)

    @function_tool()
    async def create_or_update_customer(
        self,
        context: RunContext,
        first_name: str,
        last_name: str,
        phone: str,
        email: str = "",
        address_line1: str = "",
        city: str = "",
        state: str = "",
        postal_code: str = "",
        address_line2: str = "",
        customer_id: str = "",
        address_id: str = "",
    ) -> str:
        """Create or update a customer and save a service address when address details are provided."""
        return await create_or_update_customer_impl(
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            email=email,
            address_line1=address_line1,
            city=city,
            state=state,
            postal_code=postal_code,
            address_line2=address_line2,
            customer_id=customer_id,
            address_id=address_id,
        )

    @function_tool()
    async def check_availability(
        self,
        context: RunContext,
        requested_date: str,
    ) -> str:
        """Check Google Calendar and return available two-hour appointment windows for a date."""
        return await check_availability_impl(requested_date=requested_date)

    @function_tool()
    async def book_customer_appointment(
        self,
        context: RunContext,
        customer_id: str,
        customer_address_id: str,
        requested_date: str,
        slot_start: str,
        slot_end: str,
        appointment_type: Literal[
            "repair",
            "maintenance_tune_up",
            "new_system_estimate",
        ],
        service_details: str = "",
    ) -> str:
        """Book a confirmed two-hour repair, tune-up, or new-system estimate appointment in Google Calendar and Neon."""
        return await book_customer_appointment_impl(
            customer_id=customer_id,
            customer_address_id=customer_address_id,
            requested_date=requested_date,
            slot_start=slot_start,
            slot_end=slot_end,
            appointment_type=appointment_type,
            service_details=service_details,
        )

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
        return await flag_human_handoff_impl(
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
