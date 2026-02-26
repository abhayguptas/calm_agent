"""
Stress Detection Module

Analyzes facial expressions and voice characteristics to detect user stress levels.
Combines facial metrics and audio metrics into a unified stress score (1-10).
"""

import os
import asyncio
from dataclasses import dataclass
from typing import Optional, Tuple
import numpy as np

# Optional imports for video analysis
try:
    import mediapipe as mp
    import cv2
    VIDEO_LIBS_AVAILABLE = True
except ImportError:
    VIDEO_LIBS_AVAILABLE = False

DISABLE_VIDEO = os.getenv("DISABLE_VIDEO_ANALYSIS", "false").lower() == "true"


@dataclass
class FacialMetrics:
    """Facial stress indicators"""
    eye_aspect_ratio: float  # 0-1, lower = eye closure/tension
    mouth_distance: float  # distance between lips, normalized
    head_pose_variance: float  # head movement intensity
    forehead_wrinkles: float  # estimated wrinkle depth (0-1)
    jaw_tension: float  # jaw clenching indicator (0-1)
    
    @property
    def facial_stress_score(self) -> float:
        """Compute 0-1 facial stress score"""
        # Lower eye aspect ratio = stress
        eye_stress = 1.0 - np.clip(self.eye_aspect_ratio, 0, 1)
        # Closed mouth + reduced distance = stress
        mouth_stress = 1.0 - np.clip(self.mouth_distance, 0, 1)
        # High jaw tension = stress
        jaw_stress = np.clip(self.jaw_tension, 0, 1)
        # Wrinkles = stress
        wrinkle_stress = np.clip(self.forehead_wrinkles, 0, 1)
        
        # Weighted average
        score = (eye_stress * 0.3 + mouth_stress * 0.2 + 
                jaw_stress * 0.3 + wrinkle_stress * 0.2)
        return float(np.clip(score, 0, 1))


@dataclass
class AudioMetrics:
    """Audio/voice stress indicators"""
    pitch_mean: float  # average frequency (Hz)
    pitch_baseline: Optional[float]  # user's typical pitch
    speaking_rate: float  # words per second
    pause_frequency: float  # number of long pauses per minute
    energy_level: float  # voice volume intensity (0-1)
    
    @property
    def audio_stress_score(self) -> float:
        """Compute 0-1 audio stress score"""
        # Higher pitch than baseline = stress (max 50% contribution)
        pitch_stress = 0.0
        if self.pitch_baseline:
            pitch_diff = (self.pitch_mean - self.pitch_baseline) / self.pitch_baseline
            pitch_stress = np.clip(pitch_diff / 0.3, 0, 1) * 0.5  # max 50%
        
        # Higher speaking rate = stress
        normal_rate = 2.5  # words per second (typical conversation)
        rate_stress = np.clip((self.speaking_rate - normal_rate) / normal_rate, 0, 1) * 0.3
        
        # High pause frequency = hesitation/stress
        pause_stress = np.clip(self.pause_frequency / 10, 0, 1) * 0.2
        
        score = pitch_stress + rate_stress + pause_stress
        return float(np.clip(score, 0, 1))


class FacialAnalyzer:
    """Analyze facial metrics using MediaPipe"""
    
    def __init__(self):
        if not VIDEO_LIBS_AVAILABLE or DISABLE_VIDEO:
            self.face_mesh = None
            return
            
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.baseline_metrics = None
    
    def analyze_frame(self, frame: np.ndarray) -> Optional[FacialMetrics]:
        """
        Analyze a video frame for facial stress indicators.
        
        Args:
            frame: BGR video frame from OpenCV
            
        Returns:
            FacialMetrics object or None if face not detected
        """
        if self.face_mesh is None:
            return None
            
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb_frame)
        
        if not results.multi_face_landmarks:
            return None
        
        landmarks = results.multi_face_landmarks[0]
        h, w = frame.shape[:2]
        
        # Convert to normalized coordinates
        lm = [(lm.x, lm.y) for lm in landmarks.landmark]
        
        # Eye aspect ratio (EAR) - indicates eye closure
        # Left eye: 33, 160, 158, 133, 153, 144
        # Right eye: 263, 387, 385, 362, 380, 381
        left_ear = self._eye_aspect_ratio(lm, [33, 160, 158, 133, 153, 144])
        right_ear = self._eye_aspect_ratio(lm, [263, 387, 385, 362, 380, 381])
        eye_aspect_ratio = (left_ear + right_ear) / 2
        
        # Mouth distance (normalized) - closed mouth = stress
        mouth_top = lm[13]  # upper lip center
        mouth_bottom = lm[14]  # lower lip center
        mouth_distance = abs(mouth_bottom[1] - mouth_top[1])
        
        # Jaw tension - distance between chin and mouth corners
        chin = lm[152]  # chin
        mouth_left = lm[61]  # left mouth corner
        mouth_right = lm[291]  # right mouth corner
        jaw_dist = (abs(chin[1] - mouth_left[1]) + abs(chin[1] - mouth_right[1])) / 2
        jaw_tension = 1.0 - np.clip(jaw_dist * 5, 0, 1)  # inverted: low distance = tension
        
        # Head pose variance (use landmark spread)
        # More focused = less movement = potential stress
        head_pose_variance = np.std([lm[i][0] for i in range(len(lm))]) * 0.5
        
        # Forehead wrinkles (simplified: use intensity changes on forehead)
        # In a real scenario, would use optical flow or texture analysis
        forehead_wrinkles = 0.2  # placeholder
        
        return FacialMetrics(
            eye_aspect_ratio=float(eye_aspect_ratio),
            mouth_distance=float(mouth_distance),
            head_pose_variance=float(head_pose_variance),
            forehead_wrinkles=float(forehead_wrinkles),
            jaw_tension=float(jaw_tension),
        )
    
    @staticmethod
    def _eye_aspect_ratio(landmarks: list, eye_indices: list) -> float:
        """Calculate eye aspect ratio"""
        # EAR = ||p2 - p6|| + ||p3 - p5|| / 2 * ||p1 - p4||
        p1 = landmarks[eye_indices[0]]
        p2 = landmarks[eye_indices[1]]
        p3 = landmarks[eye_indices[2]]
        p4 = landmarks[eye_indices[3]]
        p5 = landmarks[eye_indices[4]]
        p6 = landmarks[eye_indices[5]]
        
        dist_v1 = np.sqrt((p2[0] - p6[0])**2 + (p2[1] - p6[1])**2)
        dist_v2 = np.sqrt((p3[0] - p5[0])**2 + (p3[1] - p5[1])**2)
        dist_h = np.sqrt((p1[0] - p4[0])**2 + (p1[1] - p4[1])**2)
        
        if dist_h == 0:
            return 0.0
        
        return (dist_v1 + dist_v2) / (2 * dist_h)


class AudioAnalyzer:
    """Analyze audio metrics from transcription and voice characteristics"""
    
    def __init__(self):
        self.baseline_pitch = None
        self.baseline_rate = 2.5  # typical conversation rate
        self.audio_history = []
    
    def analyze_audio_segment(
        self,
        transcript: str,
        duration_seconds: float,
        pitch_hz: Optional[float] = None,
        energy_level: float = 0.5,
    ) -> AudioMetrics:
        """
        Analyze audio segment for stress indicators.
        
        Args:
            transcript: Transcribed text from the audio
            duration_seconds: Duration of this audio segment
            pitch_hz: Average pitch frequency (if available from STT)
            energy_level: Voice energy/volume (0-1)
            
        Returns:
            AudioMetrics object
        """
        # Calculate speaking rate
        word_count = len(transcript.split())
        speaking_rate = word_count / max(duration_seconds, 0.1)
        
        # Count long pauses (estimated from transcript)
        # Real implementation would use VAD (Voice Activity Detection)
        pause_frequency = self._estimate_pause_frequency(transcript)
        
        # Use provided pitch or default
        pitch_mean = pitch_hz or 200.0  # default ~200Hz
        
        # Set baseline if not already set
        if self.baseline_pitch is None:
            self.baseline_pitch = pitch_mean
        
        metrics = AudioMetrics(
            pitch_mean=pitch_mean,
            pitch_baseline=self.baseline_pitch,
            speaking_rate=speaking_rate,
            pause_frequency=pause_frequency,
            energy_level=energy_level,
        )
        
        self.audio_history.append(metrics)
        return metrics
    
    @staticmethod
    def _estimate_pause_frequency(transcript: str) -> float:
        """Estimate pause frequency from punctuation"""
        # Count ellipses and other pause indicators
        pause_indicators = transcript.count('...') + transcript.count(' - ')
        return float(pause_indicators)


def compute_stress_level(
    facial_metrics: Optional[FacialMetrics],
    audio_metrics: Optional[AudioMetrics],
    default_stress: float = 5.0,
) -> int:
    """
    Compute overall stress level (1-10 scale) from facial and audio metrics.
    
    Args:
        facial_metrics: Facial analysis results or None
        audio_metrics: Audio analysis results or None
        default_stress: Default stress level if no metrics available
        
    Returns:
        Stress level (1-10 integer)
    """
    if facial_metrics is None and audio_metrics is None:
        return int(default_stress)
    
    facial_score = facial_metrics.facial_stress_score if facial_metrics else 0
    audio_score = audio_metrics.audio_stress_score if audio_metrics else 0
    
    # Weight facial + audio (50-50 blend)
    blended_score = (facial_score * 0.5 + audio_score * 0.5)
    
    # Convert 0-1 scale to 1-10 scale
    stress_level = 1 + (blended_score * 9)
    
    return min(10, max(1, int(round(stress_level))))
