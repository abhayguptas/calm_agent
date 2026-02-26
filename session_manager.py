"""
Session Manager

Manages session state, mood tracking, exercise logging, and report generation.
"""

import json
import time
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Any, Optional
from datetime import datetime
import statistics


@dataclass
class MoodSample:
    """Single mood/stress sample during a session"""
    timestamp: float  # Unix timestamp
    stress_level: int  # 1-10
    notes: str = ""
    context: str = ""  # "breathing", "meditation", "idle", etc.
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExerciseSession:
    """Record of completed stress relief exercise"""
    exercise_type: str  # "deep_breathing", "grounding", "meditation"
    start_time: float
    end_time: float
    duration_seconds: float = field(init=False)
    effectiveness_rating: Optional[int] = None  # 1-5, user rating
    notes: str = ""
    
    def __post_init__(self):
        self.duration_seconds = self.end_time - self.start_time
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "exercise_type": self.exercise_type,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_seconds": self.duration_seconds,
            "effectiveness_rating": self.effectiveness_rating,
            "notes": self.notes,
        }


@dataclass
class SessionReport:
    """Complete session report with insights"""
    session_id: str
    start_time: float
    end_time: Optional[float] = None
    duration_seconds: float = 0
    mood_samples: List[MoodSample] = field(default_factory=list)
    exercises: List[ExerciseSession] = field(default_factory=list)
    initial_stress: int = 5
    final_stress: int = 5
    stress_reduction: int = 0
    peak_stress: int = 5
    lowest_stress: int = 5
    conversation_turns: int = 0
    key_topics: List[str] = field(default_factory=list)
    insights: str = ""
    recommendations: List[str] = field(default_factory=list)
    user_name: str = "Anonymous Participant"
    lifestyle_plan: str = ""
    improvement_plan: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to serializable dict"""
        return {
            "session_id": self.session_id,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_seconds": self.duration_seconds,
            "mood_samples": [s.to_dict() for s in self.mood_samples],
            "exercises": [e.to_dict() for e in self.exercises],
            "initial_stress": self.initial_stress,
            "final_stress": self.final_stress,
            "stress_reduction": self.stress_reduction,
            "peak_stress": self.peak_stress,
            "lowest_stress": self.lowest_stress,
            "conversation_turns": self.conversation_turns,
            "key_topics": self.key_topics,
            "insights": self.insights,
            "recommendations": self.recommendations,
            "user_name": self.user_name,
            "lifestyle_plan": self.lifestyle_plan,
            "improvement_plan": self.improvement_plan,
        }
    
    def to_json(self) -> str:
        """Serialize to JSON string"""
        return json.dumps(self.to_dict(), indent=2)


class SessionManager:
    """Manages session lifecycle, state tracking, and reporting"""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.report = SessionReport(
            session_id=session_id,
            start_time=time.time(),
        )
        self._conversation_topics = []
        self._stress_values_for_stats = []
    
    def log_mood(
        self,
        stress_level: int,
        notes: str = "",
        context: str = "conversation",
    ) -> None:
        """Log a mood/stress sample"""
        sample = MoodSample(
            timestamp=time.time(),
            stress_level=min(10, max(1, stress_level)),
            notes=notes,
            context=context,
        )
        self.report.mood_samples.append(sample)
        self._stress_values_for_stats.append(stress_level)
        
        # Update initial/final stress
        if len(self.report.mood_samples) == 1:
            self.report.initial_stress = stress_level
        
        self.report.final_stress = stress_level
        self.report.peak_stress = max(self.report.peak_stress, stress_level)
        self.report.lowest_stress = min(self.report.lowest_stress, stress_level)
    
    def log_exercise(
        self,
        exercise_type: str,
        duration_seconds: float,
        effectiveness_rating: Optional[int] = None,
        notes: str = "",
    ) -> ExerciseSession:
        """Log completion of stress relief exercise"""
        now = time.time()
        exercise = ExerciseSession(
            exercise_type=exercise_type,
            start_time=now - duration_seconds,  # estimate start time
            end_time=now,
            effectiveness_rating=effectiveness_rating,
            notes=notes,
        )
        self.report.exercises.append(exercise)
        return exercise
    
    def increment_conversation_turn(self) -> None:
        """Increment conversation turn counter"""
        self.report.conversation_turns += 1
    
    def add_topic(self, topic: str) -> None:
        """Add identified conversation topic"""
        if topic not in self._conversation_topics:
            self._conversation_topics.append(topic)
            if len(self._conversation_topics) <= 5:
                self.report.key_topics.append(topic)
    
    def finalize_session(self) -> SessionReport:
        """Complete the session and generate final report"""
        self.report.end_time = time.time()
        self.report.duration_seconds = self.report.end_time - self.report.start_time
        
        # Calculate stress reduction
        self.report.stress_reduction = self.report.initial_stress - self.report.final_stress
        
        # Generate insights
        self._generate_insights()
        
        # Generate recommendations
        self._generate_recommendations()
        
        return self.report

    def finalize_with_ai(
        self, 
        user_name: Optional[str] = None,
        insights: Optional[str] = None, 
        lifestyle_plan: Optional[str] = None,
        improvement_plan: Optional[str] = None,
        recommendations: Optional[List[str]] = None
    ) -> SessionReport:
        """Allow AI to provide rich contextual insights before finalizing."""
        if user_name:
            self.report.user_name = user_name
        if insights:
            self.report.insights = insights
        if lifestyle_plan:
            self.report.lifestyle_plan = lifestyle_plan
        if improvement_plan:
            self.report.improvement_plan = improvement_plan
        if recommendations:
            self.report.recommendations = recommendations
            
        return self.finalize_session()
    
    def _generate_insights(self) -> None:
        """Generate human-readable insights from session data"""
        insights = []
        
        # Stress reduction insight
        if self.report.stress_reduction > 2:
            insights.append(
                f"Great progress! You reduced your stress level by {self.report.stress_reduction} "
                f"points (from {self.report.initial_stress} to {self.report.final_stress})."
            )
        elif self.report.stress_reduction > 0:
            insights.append(
                f"You showed some improvement, reducing stress from {self.report.initial_stress} "
                f"to {self.report.final_stress}."
            )
        elif self.report.stress_reduction == 0:
            insights.append(
                "Your stress level remained steady. This is a good baseline for future sessions."
            )
        else:
            insights.append(
                f"Your stress level increased by {abs(self.report.stress_reduction)} points. "
                "This is normal—sometimes talking about stress can temporarily increase awareness."
            )
        
        # Exercise insights
        if self.report.exercises:
            exercise_summary = {}
            for ex in self.report.exercises:
                ex_type = ex.exercise_type.replace("_", " ").title()
                exercise_summary[ex_type] = exercise_summary.get(ex_type, 0) + 1
            
            ex_text = ", ".join([f"{count} {name}" for name, count in exercise_summary.items()])
            insights.append(f"You completed {len(self.report.exercises)} exercises: {ex_text}.")
        else:
            insights.append("This was a conversation-focused session. Consider trying exercises next time.")
        
        # Resilience insight
        if len(self._stress_values_for_stats) > 1:
            std_dev = statistics.stdev(self._stress_values_for_stats)
            if std_dev > 2:
                insights.append(
                    "You showed strong resilience with fluctuations in stress during the session, "
                    "indicating good capacity to respond to different techniques."
                )
        
        # Duration insight
        mins = int(self.report.duration_seconds // 60)
        if mins > 10:
            insights.append(f"You invested {mins} minutes in your mental health today. That's meaningful work.")
        
        self.report.insights = " ".join(insights)
    
    def _generate_recommendations(self) -> None:
        """Generate personalized recommendations"""
        recommendations = []
        
        # If stress still high
        if self.report.final_stress > 7:
            recommendations.append(
                "Consider scheduling regular sessions (2-3x per week) for more consistent stress management."
            )
        
        # If few exercises were done
        if len(self.report.exercises) < 1:
            recommendations.append(
                "Try incorporating guided exercises in your next session—they often help more than conversation alone."
            )
        
        # High oscillation
        if len(self._stress_values_for_stats) > 1:
            std_dev = statistics.stdev(self._stress_values_for_stats)
            if std_dev > 3:
                recommendations.append(
                    "Your stress fluctuated significantly. This suggests grounding techniques might help stabilize your mood."
                )
        
        # Session duration
        mins = int(self.report.duration_seconds // 60)
        if mins < 5:
            recommendations.append(
                "Aim for 10-15 minute sessions for better therapeutic benefit."
            )
        elif mins > 30:
            recommendations.append(
                "You had a long session—that's great, but remember breaks are important too."
            )
        
        # Default if no recommendations
        if not recommendations:
            recommendations.append("Keep up the great work with your mental health!")
        
        self.report.recommendations = recommendations
    
    def get_mood_trend(self) -> Dict[str, Any]:
        """Get mood trend over the session"""
        if not self.report.mood_samples:
            return {"trend": "no_data"}
        
        start_stress = self.report.mood_samples[0].stress_level
        end_stress = self.report.mood_samples[-1].stress_level
        
        if len(self.report.mood_samples) > 2:
            mid_idx = len(self.report.mood_samples) // 2
            mid_stress = self.report.mood_samples[mid_idx].stress_level
        else:
            mid_stress = (start_stress + end_stress) // 2
        
        if end_stress < start_stress - 1:
            trend = "improving"
        elif end_stress > start_stress + 1:
            trend = "worsening"
        else:
            trend = "stable"
        
        return {
            "trend": trend,
            "start": start_stress,
            "end": end_stress,
            "peak": self.report.peak_stress,
            "lowest": self.report.lowest_stress,
            "samples": len(self.report.mood_samples),
        }
    
    def get_session_summary(self) -> Dict[str, Any]:
        """Get current session summary for LLM"""
        return {
            "duration_minutes": int(self.report.duration_seconds // 60),
            "conversation_turns": self.report.conversation_turns,
            "current_stress": self.report.final_stress,
            "stress_change": self.report.final_stress - self.report.initial_stress,
            "exercises_completed": len(self.report.exercises),
            "mood_samples_recorded": len(self.report.mood_samples),
            "topics_discussed": self.report.key_topics,
        }
