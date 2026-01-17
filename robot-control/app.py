from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from datetime import datetime
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'robot_control_secret_key'
socketio = SocketIO(app, cors_allowed_origins="*")

# Store robot state
robot_state = {
    'status': 'idle',
    'last_command': None,
    'avoid_mode': False,
    'follow_mode': False,
    'object_detect_mode': False,
    'voice_listening': False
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

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print('Client connected')
    emit('log', log_message('Connected to robot control server', 'success'))
    emit('log', log_message('System initialized - Ready to receive commands', 'info'))
    emit('log', log_message('Connection: Phone → Raspberry Pi → Robot', 'info'))
    emit('status_update', robot_state)

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print('Client disconnected')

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
    
    # Handle specific commands
    if command == 'forward':
        robot_state['status'] = 'moving_forward'
        emit('log', log_message('→ Robot moving forward at 50% speed', 'info'))
        # Here you would call actual robot control functions
        # Example: robot.move_forward(speed=50)
        
    elif command == 'back':
        robot_state['status'] = 'moving_backward'
        emit('log', log_message('→ Robot moving backward at 50% speed', 'info'))
        # robot.move_backward(speed=50)
        
    elif command == 'left':
        robot_state['status'] = 'turning_left'
        emit('log', log_message('→ Robot turning left 90°', 'info'))
        # robot.turn_left(angle=90)
        
    elif command == 'right':
        robot_state['status'] = 'turning_right'
        emit('log', log_message('→ Robot turning right 90°', 'info'))
        # robot.turn_right(angle=90)
        
    elif command == 'stop':
        robot_state['status'] = 'stopped'
        emit('log', log_message('⬛ Robot stopped - All motors OFF', 'warning'))
        # robot.stop()
        
    elif command == 'follow-human':
        robot_state['follow_mode'] = True
        robot_state['status'] = 'following'
        emit('log', log_message('👤 Human detection mode activated', 'success'))
        emit('log', log_message('→ Camera initialized - Scanning for humans...', 'info'))
        # robot.start_follow_mode()
        
    elif command == 'object-detect':
        robot_state['object_detect_mode'] = True
        robot_state['status'] = 'detecting'
        emit('log', log_message('📦 Object detection mode activated', 'success'))
        emit('log', log_message('→ AI model loaded - Detecting objects...', 'info'))
        # robot.start_object_detection()
        
    elif command == 'avoid-on':
        robot_state['avoid_mode'] = True
        emit('log', log_message('📏 Obstacle avoidance: ENABLED', 'success'))
        emit('log', log_message('→ Ultrasonic sensors active', 'info'))
        # robot.enable_obstacle_avoidance()
        
    elif command == 'avoid-off':
        robot_state['avoid_mode'] = False
        emit('log', log_message('❌ Obstacle avoidance: DISABLED', 'warning'))
        emit('log', log_message('⚠ Manual control mode', 'warning'))
        # robot.disable_obstacle_avoidance()
    
    socketio.sleep(0.3)
    emit('log', log_message('✓ Action completed', 'success'))
    emit('log', log_message('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━', 'separator'))
    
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
        # robot.start_voice_recognition()
    else:
        emit('log', log_message('Voice recognition stopped', 'warning'))
        # robot.stop_voice_recognition()
    
    emit('status_update', robot_state)

@socketio.on('clear_terminal')
def handle_clear_terminal():
    """Handle terminal clear request"""
    emit('terminal_cleared')
    emit('log', log_message('Terminal cleared - Ready for new commands', 'info'))
    emit('log', log_message('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━', 'separator'))

# Example function to send robot sensor data (you can call this from robot sensors)
def send_sensor_data(sensor_type, value):
    """Send sensor data to connected clients"""
    socketio.emit('sensor_data', {
        'type': sensor_type,
        'value': value,
        'timestamp': datetime.now().strftime('%H:%M:%S')
    })

# Example function to send robot alerts
def send_alert(message, level='warning'):
    """Send alerts to connected clients"""
    socketio.emit('alert', log_message(message, level))

if __name__ == '__main__':
    print('Starting Robot Control Server...')
    print('Server running on http://localhost:5000')
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
