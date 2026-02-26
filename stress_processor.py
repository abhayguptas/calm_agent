"""
Stress Relief Processor

Session manager and analytics helper for Dr. Calm.

Tracks mood samples, exercises, conversation state, and emits events
when stress crosses significant thresholds.

NOTE: This class is intentionally NOT a VideoProcessor because we use
it statically (via LLM tool functions) rather than as a registered
frame-by-frame processor. DISABLE_VIDEO_ANALYSIS=true is the default
and recommended setting.
"""

import time
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from enum import Enum
import logging

from vision_agents.core.events import PluginBaseEvent, EventManager

from session_manager import SessionManager

logger = logging.getLogger(__name__)


class StressLevelCategory(str, Enum):
    """Stress level categories"""
    CALM = "calm"        # 1-3
    MILD = "mild"        # 4-5
    MODERATE = "moderate"  # 6-7
    HIGH = "high"        # 8-9
    CRITICAL = "critical"  # 10


@dataclass
class StressLevelChangedEvent(PluginBaseEvent):
    """Event emitted when stress level crosses threshold"""
    type: str = field(default="stress.level_changed", init=False)
    previous_level: int = 0
    current_level: int = 0
    category: str = ""
    is_worsening: bool = False
    magnitude_change: int = 0


@dataclass
class ExerciseCompletedEvent(PluginBaseEvent):
    """Event emitted when exercise is completed"""
    type: str = field(default="stress.exercise_completed", init=False)
    exercise_type: str = ""
    duration_seconds: float = 0.0
    effectiveness_rating: Optional[int] = None


@dataclass
class SessionStartedEvent(PluginBaseEvent):
    """Event emitted when session starts"""
    type: str = field(default="stress.session_started", init=False)
    session_id: str = ""
    timestamp: float = 0.0


@dataclass
class SessionEndedEvent(PluginBaseEvent):
    """Event emitted when session ends"""
    type: str = field(default="stress.session_ended", init=False)
    session_id: str = ""
    duration_seconds: float = 0.0
    final_stress_level: int = 0


class StressReliefProcessor:
    """
    Session manager for Dr. Calm therapy sessions.

    Tracks mood, exercises, conversation state and fires events when
    stress thresholds are crossed. Used exclusively via LLM tool functions
    (not as a VideoProcessor).
    """

    def __init__(
        self,
        session_id: str,
        fps: int = 2,
        stress_threshold: int = 2,
    ):
        self.session_id = session_id
        self.fps = fps
        self.stress_threshold = stress_threshold

        # Session tracking
        self.session_manager = SessionManager(session_id)

        # Stress state
        self._last_stress_level = 5
        self._current_stress_level = 5
        self._finalized = False

        # Event system
        self.events = EventManager()
        self.events.register(StressLevelChangedEvent)
        self.events.register(ExerciseCompletedEvent)
        self.events.register(SessionStartedEvent)
        self.events.register(SessionEndedEvent)

        # Emit session started
        self.events.send(
            SessionStartedEvent(
                session_id=self.session_id,
                timestamp=time.time(),
            )
        )

        logger.info("StressReliefProcessor initialized for session %s", session_id)

    # ─── Mood & Stress ───────────────────────────────────────────────────────

    def log_mood_sample(
        self,
        stress_level: int,
        notes: str = "",
        context: str = "user_input",
    ) -> Dict[str, Any]:
        """Log a mood/stress sample from the user."""
        self.session_manager.log_mood(
            stress_level=stress_level,
            notes=notes,
            context=context,
        )
        self._current_stress_level = stress_level
        self._check_stress_threshold_crossing()

        return {
            "logged": True,
            "stress_level": stress_level,
            "trend": self.session_manager.get_mood_trend(),
        }

    def _check_stress_threshold_crossing(self) -> None:
        """Check if stress level crossed a significant threshold and emit event."""
        change = abs(self._current_stress_level - self._last_stress_level)
        if change >= self.stress_threshold:
            category = self._get_stress_category(self._current_stress_level)
            is_worsening = self._current_stress_level > self._last_stress_level

            event = StressLevelChangedEvent(
                previous_level=self._last_stress_level,
                current_level=self._current_stress_level,
                category=category,
                is_worsening=is_worsening,
                magnitude_change=change,
            )
            self.events.send(event)
            logger.info(
                "Stress changed: %d → %d (%s%d pts)",
                self._last_stress_level,
                self._current_stress_level,
                "+" if is_worsening else "-",
                change,
            )
            self._last_stress_level = self._current_stress_level

    @staticmethod
    def _get_stress_category(stress_level: int) -> str:
        if stress_level <= 3:
            return StressLevelCategory.CALM.value
        elif stress_level <= 5:
            return StressLevelCategory.MILD.value
        elif stress_level <= 7:
            return StressLevelCategory.MODERATE.value
        elif stress_level <= 9:
            return StressLevelCategory.HIGH.value
        else:
            return StressLevelCategory.CRITICAL.value

    # ─── Exercise Tracking ───────────────────────────────────────────────────

    def log_exercise(
        self,
        exercise_type: str,
        duration_seconds: float,
        effectiveness_rating: Optional[int] = None,
        notes: str = "",
    ) -> Dict[str, Any]:
        """Log completion of a stress-relief exercise."""
        self.session_manager.log_exercise(
            exercise_type=exercise_type,
            duration_seconds=duration_seconds,
            effectiveness_rating=effectiveness_rating,
            notes=notes,
        )

        event = ExerciseCompletedEvent(
            exercise_type=exercise_type,
            duration_seconds=duration_seconds,
            effectiveness_rating=effectiveness_rating,
        )
        self.events.send(event)
        logger.info("Exercise logged: %s (%.0fs)", exercise_type, duration_seconds)

        return {
            "logged": True,
            "exercise_type": exercise_type,
            "duration_seconds": duration_seconds,
            "total_exercises": len(self.session_manager.report.exercises),
        }

    # ─── Session State Accessors (exposed as LLM tools) ─────────────────────

    def increment_turn(self) -> None:
        self.session_manager.increment_conversation_turn()

    def add_topic(self, topic: str) -> None:
        self.session_manager.add_topic(topic)

    def get_mood_trend(self) -> Dict[str, Any]:
        return self.session_manager.get_mood_trend()

    def get_session_summary(self) -> Dict[str, Any]:
        return self.session_manager.get_session_summary()

    def get_activity_log(self, limit: int = 20) -> List[Dict[str, Any]]:
        samples = self.session_manager.report.mood_samples[-limit:]
        return [
            {
                "timestamp": s.timestamp,
                "stress_level": s.stress_level,
                "notes": s.notes,
                "context": s.context,
            }
            for s in samples
        ]

    def get_full_report(self) -> Dict[str, Any]:
        return self.session_manager.report.to_dict()

    # ─── Session Finalization ────────────────────────────────────────────────

    def finalize_session(self) -> Dict[str, Any]:
        """Finalize session and persist report. Safe to call multiple times."""
        if self._finalized:
            return self.session_manager.report.to_dict()

        report = self.session_manager.finalize_session()
        self._finalized = True

        self.events.send(
            SessionEndedEvent(
                session_id=self.session_id,
                duration_seconds=report.duration_seconds,
                final_stress_level=report.final_stress,
            )
        )

        logger.info(
            "Session %s ended. Stress: %d→%d, Duration: %.0fs, Exercises: %d",
            self.session_id,
            report.initial_stress,
            report.final_stress,
            report.duration_seconds,
            len(report.exercises),
        )

        # Persist to disk
        try:
            from report_store import save_report_dict
            save_report_dict(self.session_id, report.to_dict())
        except Exception as exc:
            logger.error("Failed to persist report for %s: %s", self.session_id, exc, exc_info=True)

        return report.to_dict()

    def finalize_with_ai(
        self,
        user_name: Optional[str] = None,
        insights: Optional[str] = None,
        lifestyle_plan: Optional[str] = None,
        improvement_plan: Optional[str] = None,
        recommendations: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Finalize the session using content generated by the AI agent."""
        if self._finalized:
            return self.session_manager.report.to_dict()

        report = self.session_manager.finalize_with_ai(
            user_name=user_name,
            insights=insights,
            lifestyle_plan=lifestyle_plan,
            improvement_plan=improvement_plan,
            recommendations=recommendations
        )
        self._finalized = True
        
        # Persist to disk
        try:
            from report_store import save_report_dict
            save_report_dict(self.session_id, report.to_dict())
        except Exception as exc:
            logger.error("Failed to persist AI report for %s: %s", self.session_id, exc, exc_info=True)

        return report.to_dict()
