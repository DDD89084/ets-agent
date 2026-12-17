# 本人音色克隆（Audio8 0.1B ONNX INT8）

## 方案
- 模型：GitHub `Audio8-AI/Audio8_TTS`，独立 CPU ONNX 运行时 `onnx_runtime_0_1b_int8`；权重在 HF `Edge0/audio8-TTS-0.1B-ONNX-INT8`（约 819MB，torch-free，numpy + onnxruntime）。
- 选它的原因：这台云主机只有 2 vCPU / 3.9GB 内存、无显卡、不能加 swap；该运行时纯 ONNX、低内存（实测峰值约 1.0GB），中英双语零样本克隆。
- 音色名：`yue`，注册信息见 `Audio8_TTS/onnx_runtime_0_1b_int8/voices/yue/meta.json`。

## 目录
- `sample.m4a`：原始录音（14.3s，48kHz 立体声 AAC）。
- `sample_clean.wav`：去前导静音 + 响度归一化后的注册用样本（22050Hz 单声道，运行时内部重采样到 44100）。
- `register_voice.py`：重新注册音色（改样本或参考文本后重跑）。
- `Audio8_TTS/onnx_runtime_0_1b_int8/`：运行时、`.venv`、`model/`（权重）、`voices/`（已注册音色）、`outputs/`（试听）。

## 常用命令
运行时目录：`Audio8_TTS/onnx_runtime_0_1b_int8`

```bash
# 重新注册音色（样本或参考文本改了之后）
../../../../voice/register_voice.py   # 实际用 .venv/bin/python 跑

# 合成
.venv/bin/python -m arktts_runtime.cli \
  --voice yue \
  --text "要朗读的句子" \
  --output outputs/line.wav \
  --threads 2 --seed 42
```

## 实测表现（2 vCPU / 无显卡）
- 英文 4.8s 音频、中文 3.7s 音频均可被语音识别正确转写，内容清晰。
- 合成速度慢：中文一句约 31s（RTF ≈ 8.3）；批量 50 题预估 25 分钟以上，后续接入作业流程时需保持运行时常驻、逐句合成。

## 接入作业流程前需确认
- 音色相似度由本人试听判断；样本只有约 14s、英文参考仅约 6s，偏短，效果不及长样本。
- 作业音频上传要求：采样率/格式/时长由 FastETS 上传环节决定，接入时核对。
- 克隆音频仅用于本人作业，注意声音使用授权。
