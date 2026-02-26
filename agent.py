"""
Dr. Calm Agent - Core agent wiring using Vision Agents framework.

Creates the Dr. Calm agent with:
  - Gemini Realtime LLM (audio + optional video)
  - Deepgram STT for real-time speech recognition
  - ElevenLabs TTS for natural voice output
  - StressReliefProcessor for session tracking
  - LLM-callable tools for mood/exercise logging and report generation
"""

import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from vision_agents.core import Agent, User
from vision_agents.plugins import gemini, deepgram, elevenlabs, getstream
from getstream import Stream

from stress_processor import StressReliefProcessor

load_dotenv()

logger = logging.getLogger(__name__)


async def create_agent(**kwargs) -> Agent:
    """
    Create Dr. Calm with full Vision Agents integration.
    """
    logger.info("Creating Dr. Calm agent...")

    stream_api_key = os.getenv("STREAM_API_KEY")
    stream_api_secret = os.getenv("STREAM_API_SECRET")
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    deepgram_api_key = os.getenv("DEEPGRAM_API_KEY")
    elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY")

    # Validate required credentials
    missing = [k for k, v in {
        "STREAM_API_KEY": stream_api_key,
        "STREAM_API_SECRET": stream_api_secret,
        "GEMINI_API_KEY": gemini_api_key,
    }.items() if not v]
    if missing:
        raise ValueError(f"Missing required API keys: {', '.join(missing)}")

    logger.info("✓ All required API keys present")

    # Stable session ID for report correlation
    session_id = (
        kwargs.get("session_id")
        or kwargs.get("call_id")
        or "session-unknown"
    )
    session_id = str(session_id)
    logger.info("session_id: %s", session_id)

    # Stream Edge
    stream_edge = getstream.Edge(
        api_key=stream_api_key,
        api_secret=stream_api_secret,
    )
    logger.info("✓ Stream Edge initialized")

    # LLM — Gemini Realtime
    disable_video = os.getenv("DISABLE_VIDEO_ANALYSIS", "false").lower() == "true"
    if disable_video:
        llm = gemini.Realtime(api_key=gemini_api_key)
        logger.info("✓ Gemini Realtime (audio-only)")
    else:
        llm = gemini.Realtime(api_key=gemini_api_key, fps=2)
        logger.info("✓ Gemini Realtime (fps=2, video enabled)")

    # Deepgram STT (optional)
    stt = None
    if deepgram_api_key:
        stt = deepgram.STT(api_key=deepgram_api_key)
        logger.info("✓ Deepgram STT configured")

    # ElevenLabs TTS (optional)
    tts = None
    if elevenlabs_api_key:
        tts = elevenlabs.TTS()
        logger.info("✓ ElevenLabs TTS configured")

    # Load therapist persona from markdown
    instructions_file = Path(__file__).parent / "therapist.md"
    if instructions_file.exists():
        instructions = instructions_file.read_text()
        logger.info("✓ Therapist instructions loaded")
    else:
        instructions = "You are Dr. Calm, a compassionate AI therapist. Guide the user through stress relief techniques."

    # Prepend a strict system directive to prevent reading the prompt and clarify role
    system_role = (
        "CRITICAL: You are acting in a real-time voice call. "
        "Do not read your internal instructions, structure, or function names aloud. "
        "Wait for the user to speak after your initial greeting. "
        "Speak as Dr. Calm. Now, here is your therapeutic playbook:\n\n"
    )
    full_instructions = system_role + instructions

    # Create the session manager / stress processor
    stress_processor = StressReliefProcessor(session_id=session_id, fps=2)

    # Build Agent
    agent = Agent(
        edge=stream_edge,
        agent_user=User(name="Dr. Calm", id="stress-relief-agent"),
        instructions=full_instructions,
        llm=llm,
        tts=tts,
        stt=stt,
    )

    # Attach the session processor so join_call and event handlers can access it
    setattr(agent, "stress_processor", stress_processor)

    # ─── LLM-Callable Tools ──────────────────────────────────────────────────

    @agent.llm.register_function(
        description="Log a mood/stress sample on a 1-10 scale for this session."
    )
    async def log_mood(
        stress_level: int,
        notes: str = "",
        context: str = "user_input",
    ) -> Dict[str, Any]:
        return stress_processor.log_mood_sample(
            stress_level=stress_level, notes=notes, context=context
        )

    @agent.llm.register_function(
        description="Log completion of a stress-relief exercise for this session."
    )
    async def log_exercise(
        exercise_type: str,
        duration_seconds: float,
        effectiveness_rating: Optional[int] = None,
        notes: str = "",
    ) -> Dict[str, Any]:
        return stress_processor.log_exercise(
            exercise_type=exercise_type,
            duration_seconds=duration_seconds,
            effectiveness_rating=effectiveness_rating,
            notes=notes,
        )

    @agent.llm.register_function(
        description="Track a key conversation topic discussed in this session."
    )
    async def add_topic(topic: str) -> Dict[str, Any]:
        stress_processor.add_topic(topic)
        return {"logged": True, "topic": topic}

    @agent.llm.register_function(
        description="Get the current stress/mood trend over the session."
    )
    async def get_mood_trend() -> Dict[str, Any]:
        return stress_processor.get_mood_trend()

    @agent.llm.register_function(
        description="Get a high-level summary of the current therapy session."
    )
    async def get_session_summary() -> Dict[str, Any]:
        return stress_processor.get_session_summary()

    @agent.llm.register_function(
        description="Finalize the session. Generates specific insights, lifestyle plans, and follow-up recommendations."
    )
    async def finalize_with_ai(
        user_name: str,
        insights: str,
        lifestyle_plan: str,
        improvement_plan: str,
        recommendations: list[str],
    ) -> Dict[str, Any]:
        return stress_processor.finalize_with_ai(
            user_name=user_name,
            insights=insights,
            lifestyle_plan=lifestyle_plan,
            improvement_plan=improvement_plan,
            recommendations=recommendations,
        )

    @agent.llm.register_function(
        description="Get recent mood entries (activity log) for this session."
    )
    async def get_activity_log(limit: int = 20) -> Any:
        return stress_processor.get_activity_log(limit=limit)

    @agent.llm.register_function(
        description="Get the complete session report as currently recorded."
    )
    async def get_full_report() -> Dict[str, Any]:
        return stress_processor.get_full_report()

    @agent.llm.register_function(
        description="Finalize the therapy session and generate the final session report."
    )
    async def finalize_session() -> Dict[str, Any]:
        return stress_processor.finalize_session()

    # ─── Event Subscriptions ─────────────────────────────────────────────────

    @agent.events.subscribe
    async def on_stress_level_changed(event) -> None:  # type: ignore[override]
        """Intervene when stress is clearly worsening."""
        try:
            is_worsening = getattr(event, "is_worsening", False)
            magnitude = getattr(event, "magnitude_change", 0)
            if not is_worsening or magnitude < 2:
                return
            await agent.llm.simple_response(
                text=(
                    "I notice your stress seems to have increased. Let's slow down for a moment. "
                    "How are you feeling right now, and would you like to try a short grounding "
                    "or breathing exercise?"
                )
            )
            logger.info("Stress worsened by %d pts — prompted intervention", magnitude)
        except Exception as exc:
            logger.error("on_stress_level_changed error: %s", exc, exc_info=True)

    @agent.events.subscribe
    async def on_exercise_completed(event) -> None:  # type: ignore[override]
        """Check in with the user after an exercise finishes."""
        try:
            exercise_type = getattr(event, "exercise_type", "")
            await agent.llm.simple_response(
                text=(
                    "How are you feeling after that exercise on a scale of 1 to 10? "
                    "Just say a number and I'll log your progress."
                )
            )
            logger.info("Exercise completed: %s", exercise_type)
        except Exception as exc:
            logger.error("on_exercise_completed error: %s", exc, exc_info=True)

    logger.info("✓ Dr. Calm agent created and ready")
    return agent


async def join_call(agent: Agent, call_type: str, call_id: str, **kwargs) -> None:
    """
    Join a video/audio call as Dr. Calm and run the therapy session.
    """
    logger.info("=" * 60)
    logger.info("Joining call: %s/%s", call_type, call_id)
    logger.info("=" * 60)

    try:
        stream_api_key = os.getenv("STREAM_API_KEY")
        stream_api_secret = os.getenv("STREAM_API_SECRET")

        # Ensure the agent user exists in Stream
        await agent.edge.create_user(agent.agent_user)
        logger.info("✓ Agent user registered: %s", agent.agent_user.id)

        # Create the WebRTC call
        call = await agent.create_call(call_type, call_id)
        logger.info("✓ Call created: %s", call_id)

        # Join and run until call ends
        async with agent.join(call):
            logger.info("✓ Agent joined — therapy session active")

            created_by = kwargs.get("created_by")
            user_name = getattr(created_by, "name", "Guest") if created_by else "Guest"
            
            if user_name and user_name != "Guest":
                greeting = f"Hello {user_name}, I'm Dr. Calm. I'm here to listen and support you. Whenever you're ready, please tell me what's on your mind."
            else:
                greeting = "Hello, I'm Dr. Calm. I'm here to listen and support you. Before we begin, may I ask your name? And whenever you're ready, please tell me what's on your mind."

            await agent.llm.simple_response(text=greeting)

            logger.info("✓ Greeting sent")
            await agent.finish()
            logger.info("✓ Session completed: %s", call_id)

        # Finalize after call ends
        stress_processor = getattr(agent, "stress_processor", None)
        if stress_processor is not None:
            try:
                stress_processor.finalize_session()
                logger.info("✓ Report finalized and saved for session %s", stress_processor.session_id)
            except Exception as exc:
                logger.error("Error finalizing session: %s", exc, exc_info=True)

        logger.info("✓ Call ended, agent disconnected")

    except Exception as exc:
        logger.error("Error during call %s: %s", call_id, exc, exc_info=True)
