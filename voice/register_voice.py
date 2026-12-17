import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "Audio8_TTS" / "onnx_runtime_0_1b_int8"
sys.path.insert(0, str(RUNTIME))

from arktts_runtime.registration import VoiceRegistration  # noqa: E402

manifest = json.loads((RUNTIME / "model" / "runtime_manifest.json").read_text(encoding="utf-8"))
reg = VoiceRegistration(
    RUNTIME / "model" / "registration",
    RUNTIME / "voices",
    manifest["model_fingerprint"],
)

data = (ROOT / "sample_clean.wav").read_bytes()
# 参考文本：前半为中文生肖，后半为样本里的英文句子；与录音内容对应。
text = ("子鼠丑牛寅虎卯兔 戌狗亥猪 "
        "Hello what do you doing I don't know I'm fine thank you You are Cara")

meta = reg.register(data, "sample_clean.wav", text, "yue", overwrite=True)
print(json.dumps(meta, ensure_ascii=False, indent=2))
