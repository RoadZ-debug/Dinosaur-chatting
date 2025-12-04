import requests
import os

def download_file(url, filename):
    try:
        print(f"Downloading {url}...")
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        save_path = os.path.join('app/static/music', filename)
        with open(save_path, 'wb') as f:
            f.write(response.content)
        print(f"Saved to {save_path}")
        return True
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return False

# SoundHelix (Reliable test files)
url1 = "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3"
download_file(url1, "song1.mp3")

# Another SoundHelix file
url2 = "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-2.mp3"
download_file(url2, "song2.mp3")
