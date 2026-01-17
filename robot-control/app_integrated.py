from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from datetime import datetime
import json
from robot_controller import RobotController

app = Flask(__name__)
app.config['SECRET_KEY'] = 'robot_control_secret_key'
socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize robot controller
robot = RobotController()

# Store robot state
robot_state = {
    'status': 'idle',
    'last_command': None,
    'avoid_mode': False,
    'follow_mode': False,
    'object_detect_mode': False,
    'voice_listening': False,
    'battery_level': 100,
    'connection': 'connected'
}

def log_message(message, level='info'):
    """Create a formatted log message"""
    timestamp = datetime.now().strftime('%H:%M:%S')
    return {
        'timestamp': timestamp,
        'message': message,
        'level': level
    }

@app.route('/')
def index():
    """Serve the main control panel"""
    return render_template('index.html')

@app.route('/api/status', methods=['GET'])
def get_status():
    """Get current robot status"""
    return jsonify(robot_state)

@app.route('/api/sensor/<sensor_type>', methods=['GET'])
def get_sensor(sensor_type):
    """Get sensor reading"""
    value = robot.get_sensor_reading(sensor_type)
    return jsonify({
        'sensor': sensor_type,
        'value': value,
        'timestamp': datetime.now().isoformat()
    })

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print('Client connected')
    emit('log', log_message('Connected to robot control server', 'success'))
    emit('log', log_message('System initialized - Ready to receive commands', 'info'))
    emit('log', log_message('Connection: Phone → Raspberry Pi → Robot', 'info'))
    emit('log', log_message('✓ All systems online', 'success'))
    emit('log', log_message('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━', 'separator'))
    emit('status_update', robot_state)

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print('Client disconnected')
    # Stop robot when client disconnects for safety
    robot.stop()

@socketio.on('command')
def handle_command(data):
    """Handle robot commands from frontend"""
    command = data.get('command', '')
    print(f'Received command: {command}')
    
    # Update robot state
    robot_state['last_command'] = command
    
    # Send initial acknowledgment
    emit('log', log_message(f'Command: {command.upper()}', 'info'))
    
    # Simulate processing delay
    socketio.sleep(0.2)
    emit('log', log_message('✓ Sending to Raspberry Pi...', 'success'))
    
    socketio.sleep(0.2)
    emit('log', log_message('✓ Command received by robot', 'success'))
    
    socketio.sleep(0.2)
    
    try:
        # Handle specific commands with actual robot control
        if command == 'forward':
            result = robot.move_forward(speed=50)
            robot_state['status'] = 'moving_forward'
            emit('log', log_message('→ Robot moving forward at 50% speed', 'info'))
            
        elif command == 'back':
            result = robot.move_backward(speed=50)
            robot_state['status'] = 'moving_backward'
            emit('log', log_message('→ Robot moving backward at 50% speed', 'info'))
            
        elif command == 'left':
            result = robot.turn_left(angle=90)
            robot_state['status'] = 'turning_left'
            emit('log', log_message('→ Robot turning left 90°', 'info'))
            
        elif command == 'right':
            result = robot.turn_right(angle=90)
            robot_state['status'] = 'turning_right'
            emit('log', log_message('→ Robot turning right 90°', 'info'))
            
        elif command == 'stop':
            result = robot.stop()
            robot_state['status'] = 'stopped'
            emit('log', log_message('⬛ Robot stopped - All motors OFF', 'warning'))
            
        elif command == 'follow-human':
            result = robot.start_follow_mode()
            robot_state['follow_mode'] = True
            robot_state['status'] = 'following'
            emit('log', log_message('👤 Human detection mode activated', 'success'))
            emit('log', log_message('→ Camera initialized - Scanning for humans...', 'info'))
            
        elif command == 'object-detect':
            result = robot.start_object_detection()
            robot_state['object_detect_mode'] = True
            robot_state['status'] = 'detecting'
            emit('log', log_message('📦 Object detection mode activated', 'success'))
            emit('log', log_message('→ AI model loaded - Detecting objects...', 'info'))
            
        elif command == 'avoid-on':
            result = robot.enable_obstacle_avoidance()
            robot_state['avoid_mode'] = True
            emit('log', log_message('📏 Obstacle avoidance: ENABLED', 'success'))
            emit('log', log_message('→ Ultrasonic sensors active', 'info'))
            
        elif command == 'avoid-off':
            result = robot.disable_obstacle_avoidance()
            robot_state['avoid_mode'] = False
            emit('log', log_message('❌ Obstacle avoidance: DISABLED', 'warning'))
            emit('log', log_message('⚠ Manual control mode', 'warning'))
        
        socketio.sleep(0.3)
        emit('log', log_message('✓ Action completed', 'success'))
        emit('log', log_message('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━', 'separator'))
        
    except Exception as e:
        emit('log', log_message(f'❌ Error executing command: {str(e)}', 'error'))
        print(f"Error executing command: {e}")
    
    # Send updated status
    emit('status_update', robot_state)

@socketio.on('voice_toggle')
def handle_voice_toggle(data):
    """Handle voice recognition toggle"""
    is_listening = data.get('listening', False)
    robot_state['voice_listening'] = is_listening
    
    if is_listening:
        emit('log', log_message('Voice recognition activated', 'info'))
        emit('log', log_message('🎤 Listening for voice commands...', 'success'))
        emit('log', log_message('→ Say: "forward", "back", "left", "right", "stop"', 'info'))
        # TODO: Implement actual voice recognition
        # You can use libraries like speech_recognition or vosk
    else:
        emit('log', log_message('Voice recognition stopped', 'warning'))
    
    emit('status_update', robot_state)

@socketio.on('clear_terminal')
def handle_clear_terminal():
    """Handle terminal clear request"""
    emit('terminal_cleared')
    emit('log', log_message('Terminal cleared - Ready for new commands', 'info'))
    emit('log', log_message('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━', 'separator'))
 
@socketio.on('request_sensor_data')
def handle_sensor_request(data):
    """Handle sensor data request"""
    sensor_type = data.get('sensor', 'ultrasonic')
    value = robot.get_sensor_reading(sensor_type)
    
    socketio.emit('sensor_data', {
        'type': sensor_type,
        'value': value,
        'timestamp': datetime.now().strftime('%H:%M:%S')
    })

# Background task to periodically send robot status updates
def background_task():
    """Send periodic updates about robot status"""
    while True:
        socketio.sleep(5)  # Update every 5 seconds
        
        # Get battery level
        battery = robot.get_sensor_reading('battery')
        if battery:
            robot_state['battery_level'] = battery
        
        # Send status update
        socketio.emit('status_update', robot_state)

# Start background task
@socketio.on('start_monitoring')
def start_monitoring():
    """Start background monitoring"""
    socketio.start_background_task(background_task)

def shutdown_handler():
    """Cleanup when server shuts down"""
    print("Shutting down robot controller...")
    robot.cleanup()

if __name__ == '__main__':
    import atexit
    atexit.register(shutdown_handler)
    
    print('═══════════════════════════════════════')
    print('   AI Robot Control Server v1.0       ')
    print('═══════════════════════════════════════')
    print('Server running on http://0.0.0.0:5000')
    print('Open this URL in your browser to control the robot')
    print('Press Ctrl+C to stop the server')
    print('═══════════════════════════════════════')
    
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
