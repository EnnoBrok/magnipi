# MagniPi

**A Raspberry Pi-powered digital microscope with live streaming, high-resolution capture, and a sleek kiosk-mode interface.**

![License](https://img.shields.io/badge/license-MIT-green)
![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%204-red)
![Python](https://img.shields.io/badge/python-3.9+-blue)

---

## Features

MagniPi provides a comprehensive interface for digital microscopy, organized into three main control panels:

### Main Control
- **Live Video Streaming**: Smooth 720p @ 30fps MJPEG stream for real-time viewing.
- **High-Resolution Capture**: Full 12.3MP photos (4056×3040) using the Raspberry Pi HQ Camera.
- **Digital Zoom**: 1x to 8x smooth digital zoom with real-time preview.
- **2-Point Zoom**: Select a region of interest on the screen to automatically zoom into that area.
- **Measurement Tools**: Interactive 2-point distance measurement overlay.

### Image Adjustments
- **Fine Tuning**: Real-time control over brightness, contrast, and sharpness.
- **Microscopy Presets**: One-click configuration for common observation techniques:
  - **Brightfield**: Standard illumination.
  - **Darkfield**: High contrast for transparent specimens.
  - **High Contrast**: Maximum detail visibility.
  - **Natural**: Neutral, unprocessed view.

### System & Gallery
- **System Status**: Real-time monitoring of camera connection, resolution, and framerate.
- **Gallery**: Quick access to the 6 most recent captures.
- **Theme Support**: Toggle between Dark and Light modes for comfortable viewing in different lighting conditions.

### Additional Capabilities
- **Kiosk Mode**: Auto-launching fullscreen browser for dedicated microscope stations.
- **Touch Optimized**: Designed specifically for 16:9 HDMI touchscreen displays.
- **Remote Access**: Access the interface from any device on the local network.

---

## Hardware Requirements

| Component | Description |
|-----------|-------------|
| **Raspberry Pi** | Raspberry Pi 4 (2GB+ RAM recommended) should work fine with other models too, not tested tho |
| **Camera** | Raspberry Pi Camera Module 3 or HQ Camera (with C/CS-mount) |
| **Lens** | 100x Zoom Microscope Lens (C/CS-mount compatible) |
| **Display** | 16:9 HDMI Touchscreen (7" or larger) can be skipped if only web access is needed| 
| **Storage** | 16GB+ SD Card |
| **Power** | Official Pi 4 Power Supply (5V 3A USB-C) or similar |

### Recommended Camera Setup

For best results, use the **Raspberry Pi HQ Camera** with a **100x C-mount microscope objective lens**. This combination provides:
- 12.3 megapixel sensor
- Back-illuminated sensor technology
- Adjustable back focus
- Standard C/CS-mount compatibility

---

## Installation

### Quick Start

```bash
# Clone the repository
git clone https://github.com/yourusername/magnipi.git
cd magnipi

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the server
./start.sh
```

### Full Kiosk Mode Setup

For a dedicated microscope station that auto-starts on boot:

```bash
# Run the setup script (requires sudo)
sudo ./setup_autostart.sh
```

This will:
- Install required system packages
- Create a systemd service for the Flask server
- Configure Chromium to launch in kiosk mode on boot
- Disable screen blanking and auto-hide cursor

---

## Usage

### Starting the Server

```bash
# Development mode
./start.sh

# Or manually
python app.py
```

The server will start on `http://0.0.0.0:5000`

### Accessing the Interface

- **Local**: Open `http://localhost:5000` in a browser
- **Remote**: Access from any device at `http://<pi-ip-address>:5000`

### Camera Modes

| Mode | Resolution | FPS | Use Case |
|------|------------|-----|----------|
| **Video** | 1280×720 | 30 | Smooth live viewing, focusing |
| **Photo** | 4056×3040 | — | High-resolution capture |

Switch between modes using the control panel. When capturing a photo, the system automatically switches to high-res mode for the capture.

### Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `F11` | Toggle Fullscreen |
| `+/-` | Zoom In/Out |
| `C` | Capture Photo |

---

## Project Structure

```
magnipi/
├── app.py                 # Flask server & API endpoints
├── camera_module.py       # Camera abstraction layer
├── index.html             # Frontend interface
├── requirements.txt       # Python dependencies
├── start.sh               # Quick start script
├── setup_autostart.sh     # Kiosk mode setup
├── scripts/
│   └── start_kiosk.sh     # Kiosk launcher (auto-generated)
└── photos/                # Captured images (auto-created)
```

---

## API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Main web interface |
| `GET` | `/video_feed` | MJPEG video stream |
| `GET` | `/api/status` | System status |
| `GET` | `/api/settings` | Current camera settings |
| `POST` | `/api/settings` | Update camera settings |
| `POST` | `/api/mode/<mode>` | Switch camera mode (video/photo) |
| `POST` | `/api/zoom` | Set digital zoom level |
| `POST` | `/api/capture` | Capture high-res photo |
| `GET` | `/api/photos` | List captured photos |
| `GET` | `/photos/<filename>` | Serve captured photo |

### Example: Capture Photo via API

```bash
curl -X POST http://localhost:5000/api/capture
```

Response:
```json
{
  "status": "ok",
  "filename": "magnipi_20260103_143052.jpg",
  "path": "/photos/magnipi_20260103_143052.jpg"
}
```

---

## Configuration

### Camera Settings

Edit `camera_module.py` to customize default settings:

```python
@dataclass
class CameraConfig:
    video_resolution: Tuple[int, int] = (1280, 720)
    photo_resolution: Tuple[int, int] = (4056, 3040)
    video_framerate: int = 30
    # ... more settings
```

### Microscopy Presets

Built-in presets optimized for common microscopy techniques:

- **Brightfield**: Standard illumination
- **Darkfield**: High contrast for transparent specimens
- **High Contrast**: Maximum detail visibility
- **Natural**: Neutral, unprocessed view

---

## Troubleshooting

### Camera Not Detected

1. Ensure camera is properly connected
2. Enable camera interface: `sudo raspi-config` → Interface Options → Camera
3. Check camera: `libcamera-hello`

### Stream Lag or Stuttering

1. Lower video resolution in settings
2. Ensure adequate power supply
3. Check for thermal throttling: `vcgencmd get_throttled`

### Kiosk Mode Issues

```bash
# Check service status
sudo systemctl status magnipi

# View logs
sudo journalctl -u magnipi -f

# Restart service
sudo systemctl restart magnipi
```

---

## Contributing

Corrently this is only a initial diy/vibe project. feel free to fork/clone/...

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

