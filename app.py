#!/usr/bin/env python3
"""
MagniPi - Raspberry Pi Camera Microscope Server
Flask-based backend for camera streaming and control
"""

import io
import os
import time
import threading
import logging
from datetime import datetime
from flask import Flask, render_template, Response, jsonify, request, send_from_directory
from flask_cors import CORS

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder='static', template_folder='templates')
CORS(app)

# Configuration
PHOTOS_DIR = os.path.join(os.path.dirname(__file__), 'photos')
os.makedirs(PHOTOS_DIR, exist_ok=True)

# Camera settings with defaults
camera_settings = {
    'mode': 'video',  # 'video' for smooth streaming, 'photo' for high-res capture
    'brightness': 50,
    'contrast': 50,
    'saturation': 50,
    'sharpness': 50,
    'exposure_mode': 'auto',
    'awb_mode': 'auto',
    'iso': 0,  # 0 = auto
    'digital_zoom': 1.0,
    'zoom_center': (0.5, 0.5), # Center of the zoom region (0.0-1.0)
    'video_resolution': (1280, 720),   # Lower res for smooth streaming
    'photo_resolution': (4056, 3040),  # Full 12MP resolution for photos
    'framerate': 30,
}

# Camera instance (will be initialized on Pi)
camera = None
camera_lock = threading.Lock()
output_frame = None
frame_lock = threading.Lock()


def init_camera():
    """Initialize the Raspberry Pi camera"""
    global camera
    try:
        from picamera2 import Picamera2
        from picamera2.encoders import JpegEncoder
        from picamera2.outputs import FileOutput
        
        camera = Picamera2()
        configure_camera_mode(camera_settings['mode'])
        camera.start()
        logger.info("Camera initialized successfully")
        return True
    except ImportError:
        logger.warning("picamera2 not available - running in demo mode")
        return False
    except Exception as e:
        logger.error(f"Failed to initialize camera: {e}")
        return False


def configure_camera_mode(mode):
    """Configure camera for either video streaming or photo capture mode"""
    global camera
    if camera is None:
        return
    
    try:
        camera.stop()
        
        if mode == 'video':
            # Lower resolution for smooth streaming
            config = camera.create_video_configuration(
                main={"size": camera_settings['video_resolution'], "format": "RGB888"},
                buffer_count=4
            )
        else:
            # Full resolution for high-quality photos
            config = camera.create_still_configuration(
                main={"size": camera_settings['photo_resolution'], "format": "RGB888"},
            )
        
        camera.configure(config)
        camera.start()
        camera_settings['mode'] = mode
        logger.info(f"Camera configured for {mode} mode")
    except Exception as e:
        logger.error(f"Failed to configure camera mode: {e}")


def generate_frames():
    """Generator function for MJPEG streaming"""
    global output_frame
    
    while True:
        if camera is not None:
            try:
                with camera_lock:
                    # Capture frame from camera
                    frame = camera.capture_array()
                    
                    # Convert to JPEG
                    from PIL import Image
                    img = Image.fromarray(frame)
                    
                    # Apply digital zoom if set
                    if camera_settings['digital_zoom'] > 1.0:
                        zoom = camera_settings['digital_zoom']
                        cx, cy = camera_settings.get('zoom_center', (0.5, 0.5))
                        
                        width, height = img.size
                        new_width = int(width / zoom)
                        new_height = int(height / zoom)
                        
                        # Calculate top-left based on center, clamping to image bounds
                        left = int(cx * width - new_width / 2)
                        top = int(cy * height - new_height / 2)
                        
                        # Clamp to valid range
                        left = max(0, min(left, width - new_width))
                        top = max(0, min(top, height - new_height))
                        
                        img = img.crop((left, top, left + new_width, top + new_height))
                        img = img.resize((width, height), Image.LANCZOS)
                    
                    # Convert to JPEG bytes
                    buffer = io.BytesIO()
                    img.save(buffer, format='JPEG', quality=85)
                    frame_bytes = buffer.getvalue()
                    
                    with frame_lock:
                        output_frame = frame_bytes
                        
            except Exception as e:
                logger.error(f"Frame capture error: {e}")
                time.sleep(0.1)
                continue
        else:
            # Demo mode - generate placeholder frame
            from PIL import Image, ImageDraw, ImageFont
            img = Image.new('RGB', (1280, 720), color='black')
            draw = ImageDraw.Draw(img)
            
            # Draw grid pattern
            for x in range(0, 1280, 50):
                draw.line([(x, 0), (x, 720)], fill='#333333', width=1)
            for y in range(0, 720, 50):
                draw.line([(0, y), (1280, y)], fill='#333333', width=1)
            
            # Draw center crosshair
            draw.line([(640-50, 360), (640+50, 360)], fill='#00ff41', width=2)
            draw.line([(640, 360-50), (640, 360+50)], fill='#00ff41', width=2)
            
            # Draw demo circles (simulating microscope view)
            t = time.time()
            for i in range(5):
                x = 400 + i * 120
                y = 360 + int(30 * (i % 2 - 0.5))
                r = 20 + i * 5
                draw.ellipse([x-r, y-r, x+r, y+r], outline='white', width=1)
            
            # Add text overlay
            draw.text((20, 20), "MAGNIPI // DEMO MODE", fill='#00ff41')
            draw.text((20, 40), f"Connect Raspberry Pi Camera for live feed", fill='#888888')
            draw.text((20, 680), f"Time: {datetime.now().strftime('%H:%M:%S')}", fill='#666666')
            
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=85)
            frame_bytes = buffer.getvalue()
            
            with frame_lock:
                output_frame = frame_bytes
        
        # Yield frame for MJPEG stream
        with frame_lock:
            if output_frame is not None:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + output_frame + b'\r\n')
        
        # Control frame rate
        time.sleep(1/camera_settings['framerate'])


@app.route('/')
def index():
    """Serve the main page"""
    return send_from_directory('.', 'index.html')


@app.route('/video_feed')
def video_feed():
    """Video streaming route"""
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/api/settings', methods=['GET', 'POST'])
def handle_settings():
    """Get or update camera settings"""
    if request.method == 'GET':
        return jsonify(camera_settings)
    
    elif request.method == 'POST':
        data = request.get_json()
        for key, value in data.items():
            if key in camera_settings:
                camera_settings[key] = value
                logger.info(f"Setting {key} updated to {value}")
        
        # Apply camera controls if camera is available
        apply_camera_settings()
        
        return jsonify({'status': 'ok', 'settings': camera_settings})


@app.route('/api/mode/<mode>', methods=['POST'])
def set_mode(mode):
    """Switch between video and photo mode"""
    if mode not in ['video', 'photo']:
        return jsonify({'status': 'error', 'message': 'Invalid mode'}), 400
    
    configure_camera_mode(mode)
    return jsonify({'status': 'ok', 'mode': mode})


@app.route('/api/snapshot', methods=['GET'])
def download_snapshot():
    """Capture and download a photo directly"""
    try:
        if camera is not None:
            # Capture to memory buffer
            buffer = io.BytesIO()
            
            # Switch to photo mode for highest quality if needed, or just capture
            # For speed, we might just capture from the video port if in video mode, 
            # but user likely wants high quality.
            # Let's try to capture a still.
            
            camera.capture_file(buffer, format='jpeg')
            buffer.seek(0)
            
            return Response(
                buffer.getvalue(),
                mimetype='image/jpeg',
                headers={
                    'Content-Disposition': f'attachment; filename=magnipi_{int(time.time())}.jpg'
                }
            )
        else:
            # Demo mode
            with frame_lock:
                if output_frame:
                    return Response(
                        output_frame,
                        mimetype='image/jpeg',
                        headers={
                            'Content-Disposition': f'attachment; filename=magnipi_demo_{int(time.time())}.jpg'
                        }
                    )
            return "Camera not available", 503
            
    except Exception as e:
        logger.error(f"Snapshot error: {e}")
        return str(e), 500


@app.route('/api/capture', methods=['POST'])
def capture_photo():
    """Capture a high-resolution photo"""
    try:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'magnipi_{timestamp}.jpg'
        filepath = os.path.join(PHOTOS_DIR, filename)
        
        if camera is not None:
            # Switch to photo mode for highest quality
            original_mode = camera_settings['mode']
            if original_mode == 'video':
                configure_camera_mode('photo')
                time.sleep(0.5)  # Allow camera to adjust
            
            # Capture high-res image
            camera.capture_file(filepath)
            
            # Switch back to video mode if needed
            if original_mode == 'video':
                configure_camera_mode('video')
            
            logger.info(f"Photo captured: {filename}")
        else:
            # Demo mode - save current frame
            with frame_lock:
                if output_frame:
                    with open(filepath, 'wb') as f:
                        f.write(output_frame)
        
        return jsonify({
            'status': 'ok',
            'filename': filename,
            'path': f'/photos/{filename}'
        })
    except Exception as e:
        logger.error(f"Capture error: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/zoom', methods=['POST'])
def set_zoom():
    """Set digital zoom level and center"""
    data = request.get_json()
    zoom = float(data.get('zoom', camera_settings['digital_zoom']))
    zoom = max(1.0, min(8.0, zoom))  # Clamp between 1x and 8x
    
    center_x = float(data.get('center_x', camera_settings['zoom_center'][0]))
    center_y = float(data.get('center_y', camera_settings['zoom_center'][1]))
    
    # Clamp center to 0.0-1.0
    center_x = max(0.0, min(1.0, center_x))
    center_y = max(0.0, min(1.0, center_y))
    
    camera_settings['digital_zoom'] = zoom
    camera_settings['zoom_center'] = (center_x, center_y)
    
    return jsonify({
        'status': 'ok', 
        'zoom': zoom, 
        'center': camera_settings['zoom_center']
    })


@app.route('/photos/<filename>')
def serve_photo(filename):
    """Serve captured photos"""
    return send_from_directory(PHOTOS_DIR, filename)


@app.route('/api/photos', methods=['GET'])
def list_photos():
    """List all captured photos"""
    photos = []
    for f in os.listdir(PHOTOS_DIR):
        if f.endswith(('.jpg', '.jpeg', '.png')):
            photos.append({
                'filename': f,
                'path': f'/photos/{f}',
                'timestamp': os.path.getmtime(os.path.join(PHOTOS_DIR, f))
            })
    photos.sort(key=lambda x: x['timestamp'], reverse=True)
    return jsonify(photos)


@app.route('/api/status', methods=['GET'])
def get_status():
    """Get system status"""
    return jsonify({
        'camera_connected': camera is not None,
        'mode': camera_settings['mode'],
        'resolution': camera_settings['video_resolution'] if camera_settings['mode'] == 'video' else camera_settings['photo_resolution'],
        'digital_zoom': camera_settings['digital_zoom'],
        'framerate': camera_settings['framerate']
    })


def apply_camera_settings():
    """Apply current settings to the camera"""
    if camera is None:
        return
    
    try:
        controls = {}
        
        # Map our settings to picamera2 controls
        if camera_settings['brightness'] != 50:
            controls['Brightness'] = (camera_settings['brightness'] - 50) / 50.0
        if camera_settings['contrast'] != 50:
            controls['Contrast'] = camera_settings['contrast'] / 50.0
        if camera_settings['saturation'] != 50:
            controls['Saturation'] = camera_settings['saturation'] / 50.0
        if camera_settings['sharpness'] != 50:
            controls['Sharpness'] = camera_settings['sharpness'] / 50.0
        
        if controls:
            camera.set_controls(controls)
            
    except Exception as e:
        logger.error(f"Failed to apply camera settings: {e}")


if __name__ == '__main__':
    # Initialize camera
    init_camera()
    
    # Run Flask server
    app.run(
        host='0.0.0.0',
        port=5000,
        threaded=True,
        debug=False
    )
