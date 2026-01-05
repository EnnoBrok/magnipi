#!/usr/bin/env python3
"""
MagniPi - Camera Module
Handles Raspberry Pi Camera initialization and configuration for microscopy
Supports both picamera2 (recommended) and legacy picamera
"""

import io
import time
import logging
from typing import Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class CameraMode(Enum):
    VIDEO = "video"      # Smooth streaming at lower resolution
    PHOTO = "photo"      # High-resolution capture mode
    PREVIEW = "preview"  # Balanced mode for preview with decent quality


@dataclass
class CameraConfig:
    """Camera configuration settings"""
    # Resolution settings
    video_resolution: Tuple[int, int] = (1280, 720)
    photo_resolution: Tuple[int, int] = (4056, 3040)  # Full 12.3MP for HQ camera
    preview_resolution: Tuple[int, int] = (1920, 1080)
    
    # Frame rate
    video_framerate: int = 30
    photo_framerate: int = 15
    
    # Image adjustments (0-100 scale, 50 is neutral)
    brightness: int = 50
    contrast: int = 50
    saturation: int = 50
    sharpness: int = 50
    
    # Exposure settings
    exposure_mode: str = "auto"  # auto, off, sport, night, etc.
    exposure_compensation: int = 0  # -25 to 25
    
    # White balance
    awb_mode: str = "auto"  # auto, sunlight, cloudy, tungsten, fluorescent
    
    # ISO (0 = auto)
    iso: int = 0
    
    # Digital zoom (1.0 = no zoom)
    digital_zoom: float = 1.0
    max_digital_zoom: float = 8.0
    
    # Focus (for cameras with autofocus)
    autofocus: bool = True
    focus_distance: float = 0.0  # 0 = infinity, higher = closer


class MicroscopeCamera:
    """
    Camera handler for MagniPi microscope
    Optimized for microscopy with a 100x lens on Raspberry Pi Camera
    """
    
    def __init__(self, config: Optional[CameraConfig] = None):
        self.config = config or CameraConfig()
        self.camera = None
        self.mode = CameraMode.VIDEO
        self._initialized = False
        self._backend = None
    
    def initialize(self) -> bool:
        """Initialize the camera with the best available backend"""
        # Try picamera2 first (recommended for Pi 4 and newer)
        if self._init_picamera2():
            self._backend = "picamera2"
            self._initialized = True
            logger.info("Camera initialized with picamera2 backend")
            return True
        
        # Fall back to legacy picamera
        if self._init_picamera():
            self._backend = "picamera"
            self._initialized = True
            logger.info("Camera initialized with legacy picamera backend")
            return True
        
        logger.warning("No camera backend available - running in demo mode")
        return False
    
    def _init_picamera2(self) -> bool:
        """Initialize using picamera2 (recommended)"""
        try:
            from picamera2 import Picamera2
            
            self.camera = Picamera2()
            self._configure_for_mode(self.mode)
            self.camera.start()
            return True
        except ImportError:
            logger.debug("picamera2 not installed")
            return False
        except Exception as e:
            logger.error(f"picamera2 initialization failed: {e}")
            return False
    
    def _init_picamera(self) -> bool:
        """Initialize using legacy picamera"""
        try:
            import picamera
            
            self.camera = picamera.PiCamera()
            self._apply_settings_legacy()
            return True
        except ImportError:
            logger.debug("picamera not installed")
            return False
        except Exception as e:
            logger.error(f"picamera initialization failed: {e}")
            return False
    
    def _configure_for_mode(self, mode: CameraMode):
        """Configure camera for the specified mode (picamera2)"""
        if self._backend != "picamera2" or self.camera is None:
            return
        
        try:
            self.camera.stop()
        except:
            pass
        
        if mode == CameraMode.VIDEO:
            config = self.camera.create_video_configuration(
                main={"size": self.config.video_resolution, "format": "RGB888"},
                buffer_count=4
            )
        elif mode == CameraMode.PHOTO:
            config = self.camera.create_still_configuration(
                main={"size": self.config.photo_resolution, "format": "RGB888"}
            )
        else:  # PREVIEW
            config = self.camera.create_preview_configuration(
                main={"size": self.config.preview_resolution, "format": "RGB888"}
            )
        
        self.camera.configure(config)
        self.camera.start()
        self.mode = mode
        self._apply_controls()
    
    def _apply_controls(self):
        """Apply image controls to the camera (picamera2)"""
        if self._backend != "picamera2" or self.camera is None:
            return
        
        controls = {}
        
        # Brightness (-1.0 to 1.0)
        controls['Brightness'] = (self.config.brightness - 50) / 50.0
        
        # Contrast (0.0 to 2.0)
        controls['Contrast'] = self.config.contrast / 50.0
        
        # Saturation (0.0 to 2.0)
        controls['Saturation'] = self.config.saturation / 50.0
        
        # Sharpness (0.0 to 2.0)
        controls['Sharpness'] = self.config.sharpness / 50.0
        
        try:
            self.camera.set_controls(controls)
        except Exception as e:
            logger.error(f"Failed to apply controls: {e}")
    
    def _apply_settings_legacy(self):
        """Apply settings for legacy picamera"""
        if self._backend != "picamera" or self.camera is None:
            return
        
        self.camera.resolution = self.config.video_resolution
        self.camera.framerate = self.config.video_framerate
        self.camera.brightness = self.config.brightness
        self.camera.contrast = self.config.contrast
        self.camera.saturation = self.config.saturation
        self.camera.sharpness = self.config.sharpness
    
    def set_mode(self, mode: CameraMode):
        """Switch camera mode"""
        if mode == self.mode:
            return
        
        logger.info(f"Switching camera mode to {mode.value}")
        
        if self._backend == "picamera2":
            self._configure_for_mode(mode)
        elif self._backend == "picamera":
            if mode == CameraMode.PHOTO:
                self.camera.resolution = self.config.photo_resolution
                self.camera.framerate = self.config.photo_framerate
            else:
                self.camera.resolution = self.config.video_resolution
                self.camera.framerate = self.config.video_framerate
        
        self.mode = mode
    
    def capture_frame(self) -> Optional[bytes]:
        """Capture a single frame as JPEG bytes"""
        if not self._initialized:
            return None
        
        try:
            if self._backend == "picamera2":
                frame = self.camera.capture_array()
                return self._array_to_jpeg(frame)
            
            elif self._backend == "picamera":
                stream = io.BytesIO()
                self.camera.capture(stream, format='jpeg', use_video_port=True)
                stream.seek(0)
                return stream.read()
        
        except Exception as e:
            logger.error(f"Frame capture failed: {e}")
            return None
    
    def capture_photo(self, filepath: str) -> bool:
        """Capture a high-resolution photo to file"""
        if not self._initialized:
            return False
        
        original_mode = self.mode
        
        try:
            # Switch to photo mode for highest quality
            if self.mode != CameraMode.PHOTO:
                self.set_mode(CameraMode.PHOTO)
                time.sleep(0.5)  # Allow camera to adjust
            
            if self._backend == "picamera2":
                self.camera.capture_file(filepath)
            elif self._backend == "picamera":
                self.camera.capture(filepath)
            
            logger.info(f"Photo saved to {filepath}")
            
            # Restore original mode
            if original_mode != CameraMode.PHOTO:
                self.set_mode(original_mode)
            
            return True
        
        except Exception as e:
            logger.error(f"Photo capture failed: {e}")
            return False
    
    def _array_to_jpeg(self, frame, quality: int = 85) -> bytes:
        """Convert numpy array to JPEG bytes"""
        from PIL import Image
        
        img = Image.fromarray(frame)
        
        # Apply digital zoom if configured
        if self.config.digital_zoom > 1.0:
            img = self._apply_digital_zoom(img)
        
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=quality)
        return buffer.getvalue()
    
    def _apply_digital_zoom(self, img):
        """Apply digital zoom by cropping and scaling"""
        from PIL import Image
        
        zoom = min(self.config.digital_zoom, self.config.max_digital_zoom)
        width, height = img.size
        
        new_width = int(width / zoom)
        new_height = int(height / zoom)
        
        left = (width - new_width) // 2
        top = (height - new_height) // 2
        
        cropped = img.crop((left, top, left + new_width, top + new_height))
        return cropped.resize((width, height), Image.LANCZOS)
    
    def set_digital_zoom(self, zoom: float):
        """Set digital zoom level"""
        self.config.digital_zoom = max(1.0, min(zoom, self.config.max_digital_zoom))
        logger.info(f"Digital zoom set to {self.config.digital_zoom}x")
    
    def update_settings(self, **kwargs):
        """Update camera settings"""
        for key, value in kwargs.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        
        self._apply_controls()
    
    def get_status(self) -> dict:
        """Get current camera status"""
        return {
            'initialized': self._initialized,
            'backend': self._backend,
            'mode': self.mode.value,
            'resolution': self.config.video_resolution if self.mode == CameraMode.VIDEO else self.config.photo_resolution,
            'digital_zoom': self.config.digital_zoom,
            'settings': {
                'brightness': self.config.brightness,
                'contrast': self.config.contrast,
                'saturation': self.config.saturation,
                'sharpness': self.config.sharpness,
            }
        }
    
    def cleanup(self):
        """Clean up camera resources"""
        if self.camera is not None:
            try:
                if self._backend == "picamera2":
                    self.camera.stop()
                    self.camera.close()
                elif self._backend == "picamera":
                    self.camera.close()
                logger.info("Camera resources cleaned up")
            except Exception as e:
                logger.error(f"Cleanup error: {e}")
        
        self._initialized = False
        self.camera = None


# Microscopy-specific presets
MICROSCOPY_PRESETS = {
    'brightfield': {
        'brightness': 50,
        'contrast': 60,
        'saturation': 40,
        'sharpness': 70,
    },
    'darkfield': {
        'brightness': 40,
        'contrast': 80,
        'saturation': 50,
        'sharpness': 60,
    },
    'high_contrast': {
        'brightness': 50,
        'contrast': 90,
        'saturation': 30,
        'sharpness': 80,
    },
    'natural': {
        'brightness': 50,
        'contrast': 50,
        'saturation': 50,
        'sharpness': 50,
    }
}


def apply_preset(camera: MicroscopeCamera, preset_name: str):
    """Apply a microscopy preset to the camera"""
    if preset_name in MICROSCOPY_PRESETS:
        camera.update_settings(**MICROSCOPY_PRESETS[preset_name])
        logger.info(f"Applied preset: {preset_name}")
    else:
        logger.warning(f"Unknown preset: {preset_name}")
