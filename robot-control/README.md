# AI Robot Control Panel

A real-time web-based control interface for AI robots with Python Flask backend and WebSocket communication.

## Features

- 🎮 **Real-time Control**: WebSocket-based instant communication
- 🤖 **Robot Commands**: Forward, Back, Left, Right, Stop
- 🎯 **AI Features**: Human Following, Object Detection, Obstacle Avoidance
- 🎤 **Voice Control**: Talk to Robot feature (ready for integration)
- 💻 **Live Terminal**: Real-time command feedback and status updates
- 📱 **Responsive Design**: Works on desktop, tablet, and mobile
- 🔌 **Raspberry Pi Ready**: Easy integration with GPIO motors and sensors

## Project Structure

```
robot-control/
├── app.py                      # Simple Flask backend
├── app_integrated.py           # Flask backend with robot controller
├── robot_controller.py         # Robot hardware control module
├── requirements.txt            # Python dependencies
└── templates/
    └── index.html             # Web interface
```

## Installation

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

Or install manually:

```bash
pip install Flask==3.0.0
pip install flask-socketio==5.3.5
pip install python-socketio==5.10.0
pip install eventlet==0.33.3
```

### 2. For Raspberry Pi (Additional Hardware Libraries)

```bash
# For GPIO control
pip install RPi.GPIO
pip install gpiozero

# For camera/vision
pip install opencv-python
pip install numpy

# For voice recognition (optional)
pip install SpeechRecognition
pip install pyaudio
```

## Usage

### Option 1: Run Simple Backend (No Hardware Required)

Perfect for testing the UI without actual robot hardware:

```bash
python app.py
```

### Option 2: Run with Robot Controller Integration

For actual robot control with Raspberry Pi:

```bash
python app_integrated.py
```

### Access the Control Panel

1. Open your browser and go to:
   - Local: `http://localhost:5000`
   - Network: `http://YOUR_PI_IP:5000` (from phone/other devices)

2. You should see the connection status change to "✓ Connected"

3. Click any button to send commands to the robot

## Robot Controller Integration

### Hardware Setup

Edit `robot_controller.py` to match your hardware configuration:

```python
# Example GPIO pin configuration
self.robot = Robot(left=(17, 18), right=(22, 23))
self.front_sensor = DistanceSensor(echo=24, trigger=25)
```

### Customize for Your Robot

Replace the mock functions in `robot_controller.py` with actual hardware control:

```python
def move_forward(self, speed=None):
    # Replace with your motor control code
    self.robot.forward(speed=speed/100)
    return True
```

## API Endpoints

### REST API

- `GET /` - Serve web interface
- `GET /api/status` - Get robot status
- `GET /api/sensor/<sensor_type>` - Get sensor reading

### WebSocket Events

**Client to Server:**
- `command` - Send robot command
- `voice_toggle` - Toggle voice recognition
- `clear_terminal` - Clear terminal output
- `request_sensor_data` - Request sensor reading

**Server to Client:**
- `log` - Terminal log message
- `status_update` - Robot status update
- `sensor_data` - Sensor data reading
- `alert` - System alert
- `terminal_cleared` - Terminal cleared confirmation

## Commands

### Movement Commands
- `forward` - Move robot forward
- `back` - Move robot backward
- `left` - Turn left 90°
- `right` - Turn right 90°
- `stop` - Stop all motors

### AI Features
- `follow-human` - Activate human following mode
- `object-detect` - Activate object detection
- `avoid-on` - Enable obstacle avoidance
- `avoid-off` - Disable obstacle avoidance

## Customization

### Change Server Port

Edit the last line in `app.py` or `app_integrated.py`:

```python
socketio.run(app, debug=True, host='0.0.0.0', port=8080)  # Change port
```

### Update UI Colors

Edit the CSS in `templates/index.html`:

```css
.btn-cyan {
    background: #00f0ff;  /* Change button color */
}
```

### Add New Commands

1. Add button in `templates/index.html`:
```html
<button class="btn-cyan" onclick="sendCommand('new-command')">
    New Command
</button>
```

2. Handle command in `app_integrated.py`:
```python
elif command == 'new-command':
    result = robot.your_new_function()
    emit('log', log_message('Executing new command', 'info'))
```

3. Implement in `robot_controller.py`:
```python
def your_new_function(self):
    # Your code here
    return True
```

## Network Access

### Connect from Phone

1. Find your Raspberry Pi's IP address:
```bash
hostname -I
```

2. Make sure your phone is on the same WiFi network

3. Open browser on phone and go to:
```
http://RASPBERRY_PI_IP:5000
```

### Enable External Access (Advanced)

For access outside your local network, you can:
- Use ngrok: `ngrok http 5000`
- Set up port forwarding on your router
- Use a VPN service

## Troubleshooting

### Connection Issues

**Browser shows "Disconnected":**
- Check if Flask server is running
- Verify firewall isn't blocking port 5000
- Make sure you're using the correct IP address

**Solution:**
```bash
# Allow port 5000 through firewall
sudo ufw allow 5000
```

### GPIO Permission Errors

**Error: "No access to /dev/mem"**

**Solution:**
```bash
# Add user to gpio group
sudo usermod -a -G gpio $USER

# Or run with sudo (not recommended for production)
sudo python app_integrated.py
```

### Camera Not Working

**Error: "Cannot open camera"**

**Solution:**
```bash
# Enable camera
sudo raspi-config
# Navigate to Interface Options > Camera > Enable

# Test camera
raspistill -o test.jpg
```

## Security Notes

⚠️ **Important Security Considerations:**

1. **Change the secret key** in production:
```python
app.config['SECRET_KEY'] = 'your-secure-random-key-here'
```

2. **Use HTTPS** for production deployments

3. **Add authentication** if exposing to internet:
```python
from flask_login import LoginManager
# Implement login system
```

4. **Limit CORS origins**:
```python
socketio = SocketIO(app, cors_allowed_origins=["http://your-domain.com"])
```

## Contributing

Feel free to submit issues, fork the repository, and create pull requests for any improvements.

## License

MIT License - feel free to use this project for your own robots!

## Support

For issues or questions:
- Check the troubleshooting section
- Review the code comments
- Test with the simple backend first before adding hardware

---

**Happy Robot Building! 🤖**
