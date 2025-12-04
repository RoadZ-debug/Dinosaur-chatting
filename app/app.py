import eventlet
eventlet.monkey_patch()
import json
import os
import urllib.request
import requests
from flask import Flask, render_template, request, redirect, url_for, session, Response, stream_with_context
from flask_socketio import SocketIO, emit, join_room, leave_room

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dinosaur_chat_secret_key'
# Increase ping_timeout to handle poor network conditions better
# ping_timeout=60 (default 60, but good to be explicit if we want to increase)
# ping_interval=25 (default 25)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet', ping_timeout=60, ping_interval=25)

# Load config
def load_config():
    config_path = os.path.join(os.path.dirname(__file__), 'config.json')
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        nickname = request.form.get('nickname')
        password = request.form.get('password')
        server = request.form.get('server')
        
        if password == '123456':
            session['nickname'] = nickname
            session['server'] = server
            
            # Handle server redirection
            if server:
                # Strip trailing slashes for consistency
                target_server = server.rstrip('/')
                current_host = request.host_url.rstrip('/')
                
                # If target server is different from current, redirect to it
                # Note: This might require the user to login again on the target server
                # unless we implement token passing, but requirements just say "jump to"
                if target_server != current_host:
                    try:
                        # Check if server is reachable with a short timeout
                        requests.get(target_server, timeout=2)
                        return redirect(target_server)
                    except requests.RequestException:
                         return render_template('login.html', error="无法连接到该服务器，请尝试其他服务器", config=load_config())

            return redirect(url_for('chat'))
        else:
            return render_template('login.html', error="密码错误", config=load_config())
    
    return render_template('login.html', config=load_config())

@app.route('/chat')
def chat():
    if 'nickname' not in session:
        return redirect(url_for('login'))
    return render_template('chat.html', nickname=session['nickname'])

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# SocketIO Events
@socketio.on('join')
def on_join(data):
    username = data.get('username')
    room = 'dinosaur_room'
    join_room(room)
    emit('system_message', {'msg': f'{username} 加入了聊天室'}, room=room)

@socketio.on('leave')
def on_leave(data):
    username = data.get('username')
    room = 'dinosaur_room'
    leave_room(room)
    emit('system_message', {'msg': f'{username} 离开了聊天室'}, room=room)

@socketio.on('send_message')
def handle_message(data):
    room = 'dinosaur_room'
    msg_content = data['msg'].strip()
    
    # Handle @音乐 command
    if msg_content == '@音乐':
        try:
            # Temporarily clear proxies for this request
            session_req = requests.Session()
            session_req.trust_env = False
            
            url = "https://v2.xxapi.cn/api/randomkuwo"
            headers = {
                'User-Agent': 'xiaoxiaoapi/1.0.0'
            }
            
            music_data = None
            try:
                response = session_req.get(url, headers=headers, timeout=5)
                if response.status_code == 200:
                    res_json = response.json()
                    if res_json.get('code') == 200 and res_json.get('data', {}).get('url'):
                        music_data = res_json.get('data', {})
            except Exception as api_error:
                print(f"Music API Primary Failed: {api_error}")

            # Fallback to random song if API failed or returned empty URL
            if not music_data:
                import random
                fallback_songs = [
                    {
                        "name": "Demo Song 1",
                        "singer": "SoundHelix",
                        "url": "/static/music/song1.mp3",
                        "image": "https://ui-avatars.com/api/?name=Music&background=random"
                    },
                    {
                        "name": "Demo Song 2",
                        "singer": "SoundHelix",
                        "url": "/static/music/song2.mp3",
                        "image": "https://ui-avatars.com/api/?name=Music&background=random"
                    }
                ]
                music_data = random.choice(fallback_songs)

            emit('receive_message', {
                'user': data['user'],
                'msg': '分享了一首音乐',
                'type': 'music',
                'music_data': music_data,
                'avatar': data.get('avatar', 'default.png'),
                'time': data.get('time')
            }, room=room)
            return
        except Exception as e:
            print(f"Music API Error: {e}")
            # Fallback to normal text if error
            emit('receive_message', {
                'user': '系统',
                'msg': '获取音乐失败，请稍后再试',
                'type': 'system',
                'time': data.get('time')
            }, room=room)
            return

    # Handle @天气 [city] command
    if msg_content.startswith('@天气'):
        try:
            city = msg_content.replace('@天气', '').strip()
            if not city:
                city = '成都' # Default city
            
            # Temporarily clear proxies for this request
            session_req = requests.Session()
            session_req.trust_env = False
            
            # Use wttr.in as a stable free alternative since xxapi requires phone binding
            # https://wttr.in/{city}?format=j1&lang=zh
            url = f"https://wttr.in/{city}?format=j1&lang=zh"
            headers = {
                'User-Agent': 'Mozilla/5.0'
            }
            response = session_req.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                res_json = response.json()
                # Transform wttr.in data to match frontend expectation
                try:
                    current = res_json['current_condition'][0]
                    daily = res_json['weather'][0]
                    
                    weather_desc = current['lang_zh'][0]['value'] if 'lang_zh' in current else current.get('weatherDesc', [{}])[0].get('value', '未知')
                    temp_range = f"{daily.get('mintempC', '')}-{daily.get('maxtempC', '')}℃"
                    wind = f"{current.get('winddir16Point', '')} {current.get('windspeedKmph', '')}km/h"
                    
                    weather_data = {
                        "city": city,
                        "data": [{
                            "date": daily.get('date', ''),
                            "temperature": temp_range,
                            "weather": weather_desc,
                            "wind": wind,
                            "air_quality": "良" # Default value as wttr.in doesn't provide AQI
                        }]
                    }
                    
                    emit('receive_message', {
                        'user': data['user'],
                        'msg': f'查询了 {city} 的天气',
                        'type': 'weather',
                        'weather_data': weather_data,
                        'avatar': data.get('avatar', 'default.png'),
                        'time': data.get('time')
                    }, room=room)
                    return
                except (KeyError, IndexError) as e:
                    print(f"Weather Parsing Error: {e}")
                    # Fall through to error handling
            
            # If we get here, something failed (status code or parsing)
            emit('receive_message', {
                'user': '系统',
                'msg': '天气查询失败: 数据解析错误',
                'type': 'system',
                'time': data.get('time')
            }, room=room)
            return

        except Exception as e:
            print(f"Weather API Error: {e}")
            emit('receive_message', {
                'user': '系统',
                'msg': '获取天气失败，请稍后再试',
                'type': 'system',
                'time': data.get('time')
            }, room=room)
            return

    # Normal message
    emit('receive_message', {
        'user': data['user'], 
        'msg': data['msg'],
        'type': 'text',
        'avatar': data.get('avatar', 'default.png'),
        'time': data.get('time')
    }, room=room)

@app.route('/ask_ai')
def ask_ai():
    prompt = request.args.get('prompt')
    if not prompt:
        return "No prompt provided", 400

    # Remove the trigger prefix if present
    clean_prompt = prompt.replace('@成小理', '').strip()
    if not clean_prompt:
        clean_prompt = "你好"

    api_key = "sk-pnbtetlhndkdedcnzdkmvokvhdgfjztnmfybplrqpnhuqurw"
    model_name = "Qwen/Qwen2.5-7B-Instruct"
    api_url = "https://api.siliconflow.cn/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    data = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": "你是成小理，一个智能助手。"},
            {"role": "user", "content": clean_prompt}
        ],
        "stream": True
    }
    
    req = urllib.request.Request(api_url, data=json.dumps(data).encode('utf-8'), headers=headers, method='POST')
    
    # Create an opener that ignores system proxies to avoid SOCKS/pysocks issues
    proxy_handler = urllib.request.ProxyHandler({})
    opener = urllib.request.build_opener(proxy_handler)

    def generate():
        try:
            # Use a smaller timeout to avoid hanging indefinitely if network is bad
            with opener.open(req, timeout=30) as response:
                for line in response:
                    if line:
                        # line is bytes, yield it directly
                        yield line
        except Exception as e:
            # Format error as an SSE data message
            error_msg = json.dumps({"error": str(e)})
            yield f"data: {error_msg}\n\n".encode('utf-8')

    return Response(stream_with_context(generate()), content_type='text/event-stream')

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=8000)
