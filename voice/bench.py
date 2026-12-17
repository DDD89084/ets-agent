import time
import io
import json
import urllib.request
import soundfile as sf

url = "http://127.0.0.1:8024/api/tts"
samples = [
    "Hello, what are you doing this weekend? I'm going to the park with my friends.",
    "I usually get up at seven o'clock in the morning and then have breakfast.",
    "My favorite subject is English because it is interesting and useful.",
    "Last Sunday I went to the zoo with my parents and saw many animals.",
    "The weather is sunny today, and we are going to play basketball after school.",
]
for i, t in enumerate(samples):
    body = json.dumps({"text": t, "voice_name": "yue", "max_new_tokens": 256, "seed": 42}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
    dt = time.time() - t0
    a, sr = sf.read(io.BytesIO(data))
    dur = len(a) / sr
    print(f"q{i+1}: 合成 {dt:5.1f}s | 音频 {dur:4.1f}s | RTF {dt/dur:4.1f}")
