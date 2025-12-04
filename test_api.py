import requests
import json

def test_music():
    print("Testing Music API (xxapi)...")
    url = "https://v2.xxapi.cn/api/randomkuwo"
    headers = {'User-Agent': 'xiaoxiaoapi/1.0.0'}
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        print(f"Status: {resp.status_code}")
        print(f"Content: {resp.text}")
    except Exception as e:
        print(f"Error: {e}")

    print("\nTesting Music API (uomg)...")
    url2 = "https://api.uomg.com/api/rand.music?sort=热歌榜&format=json"
    try:
        resp = requests.get(url2, timeout=10, verify=False) # Bypass SSL error
        print(f"Status: {resp.status_code}")
        print(f"Content: {resp.text}")
    except Exception as e:
        print(f"Error: {e}")

def test_weather_parsing():
    print("\nTesting Weather API Parsing (wttr.in)...")
    url = "https://wttr.in/Chengdu?format=j1&lang=zh"
    headers = {'User-Agent': 'Mozilla/5.0'}
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            res_json = resp.json()
            # Simulate app.py parsing logic
            try:
                current = res_json['current_condition'][0]
                daily = res_json['weather'][0]
                
                weather_desc = current['lang_zh'][0]['value'] if 'lang_zh' in current else current.get('weatherDesc', [{}])[0].get('value', '未知')
                temp_range = f"{daily.get('mintempC', '')}-{daily.get('maxtempC', '')}℃"
                wind = f"{current.get('winddir16Point', '')} {current.get('windspeedKmph', '')}km/h"
                
                weather_data = {
                    "city": "Chengdu",
                    "data": [{
                        "date": daily.get('date', ''),
                        "temperature": temp_range,
                        "weather": weather_desc,
                        "wind": wind,
                        "air_quality": "良"
                    }]
                }
                print("Parsed Data:")
                print(json.dumps(weather_data, indent=2, ensure_ascii=False))
            except Exception as e:
                print(f"Parsing Error: {e}")
        else:
            print("Failed to fetch weather")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_music()
    test_weather_parsing()
