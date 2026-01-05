#!/bin/bash
# MagniPi - Autostart Script for Raspberry Pi
# This script configures the Pi to auto-launch MagniPi in kiosk mode

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MAGNIPI_DIR="$SCRIPT_DIR"

echo "╔══════════════════════════════════════════╗"
echo "║     MagniPi Kiosk Mode Setup             ║"
echo "╚══════════════════════════════════════════╝"

# Check if running as root for system-level changes
if [ "$EUID" -ne 0 ]; then
    echo "Please run with sudo for system-level setup"
    echo "Usage: sudo ./setup_autostart.sh"
    exit 1
fi

# Get the actual user (not root)
ACTUAL_USER="${SUDO_USER:-$USER}"
ACTUAL_HOME=$(getent passwd "$ACTUAL_USER" | cut -d: -f6)

echo "[1/6] Installing required packages..."
apt-get update
apt-get install -y chromium-browser unclutter xdotool

echo "[2/6] Creating Python virtual environment..."
if [ ! -d "$MAGNIPI_DIR/venv" ]; then
    sudo -u "$ACTUAL_USER" python3 -m venv "$MAGNIPI_DIR/venv"
fi
sudo -u "$ACTUAL_USER" "$MAGNIPI_DIR/venv/bin/pip" install -r "$MAGNIPI_DIR/requirements.txt"

echo "[3/6] Creating systemd service for MagniPi server..."
cat > /etc/systemd/system/magnipi.service << EOF
[Unit]
Description=MagniPi Microscope Server
After=network.target

[Service]
Type=simple
User=$ACTUAL_USER
WorkingDirectory=$MAGNIPI_DIR
Environment=PATH=$MAGNIPI_DIR/venv/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=$MAGNIPI_DIR/venv/bin/python $MAGNIPI_DIR/app.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

echo "[4/6] Creating kiosk mode autostart..."
AUTOSTART_DIR="$ACTUAL_HOME/.config/autostart"
mkdir -p "$AUTOSTART_DIR"

cat > "$AUTOSTART_DIR/magnipi-kiosk.desktop" << EOF
[Desktop Entry]
Type=Application
Name=MagniPi Kiosk
Comment=Launch MagniPi in kiosk mode
Exec=$MAGNIPI_DIR/scripts/start_kiosk.sh
Terminal=false
X-GNOME-Autostart-enabled=true
EOF

chown "$ACTUAL_USER:$ACTUAL_USER" "$AUTOSTART_DIR/magnipi-kiosk.desktop"

echo "[5/6] Creating kiosk launcher script..."
mkdir -p "$MAGNIPI_DIR/scripts"
cat > "$MAGNIPI_DIR/scripts/start_kiosk.sh" << 'EOF'
#!/bin/bash
# MagniPi Kiosk Launcher

# Wait for the desktop to be ready
sleep 5

# Disable screen blanking
xset s off
xset -dpms
xset s noblank

# Hide mouse cursor after 3 seconds of inactivity
unclutter -idle 3 -root &

# Wait for the Flask server to start
echo "Waiting for MagniPi server..."
while ! curl -s http://localhost:5000 > /dev/null; do
    sleep 1
done

# Launch Chromium in kiosk mode
chromium-browser \
    --kiosk \
    --noerrdialogs \
    --disable-infobars \
    --disable-session-crashed-bubble \
    --disable-restore-session-state \
    --no-first-run \
    --start-fullscreen \
    --disable-translate \
    --disable-features=TranslateUI \
    --overscroll-history-navigation=0 \
    --disable-pinch \
    --check-for-update-interval=31536000 \
    http://localhost:5000
EOF

chmod +x "$MAGNIPI_DIR/scripts/start_kiosk.sh"
chown -R "$ACTUAL_USER:$ACTUAL_USER" "$MAGNIPI_DIR/scripts"

echo "[6/6] Enabling and starting MagniPi service..."
systemctl daemon-reload
systemctl enable magnipi.service
systemctl start magnipi.service

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║     Setup Complete!                      ║"
echo "╚══════════════════════════════════════════╝"
echo ""
echo "MagniPi will now:"
echo "  • Start the Flask server on boot"
echo "  • Launch Chromium in kiosk mode"
echo "  • Auto-hide the mouse cursor"
echo "  • Disable screen blanking"
echo ""
echo "Commands:"
echo "  sudo systemctl status magnipi   - Check server status"
echo "  sudo systemctl restart magnipi  - Restart server"
echo "  sudo systemctl stop magnipi     - Stop server"
echo ""
echo "Access MagniPi at: http://localhost:5000"
echo "Or from another device: http://$(hostname -I | awk '{print $1}'):5000"
echo ""
echo "Reboot to test the full kiosk experience!"
