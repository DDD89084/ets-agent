"""
E听说每日自动完成脚本（无头）。
- 读取 account.json 中的账号，登录并选对年级 E卡。
- 拉取全部作业，跳过已达标（pass=1）的，其余待做作业自动完成。
- 目标得分率 target_score_ratio（默认 0.75，即 10 分拿 7–8 分，不打满分）。
- 报告写入 home/last_report.json，同时打印摘要。
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
INNER = ROOT / "app" / "app"
HOME = ROOT / "home"
HOME.mkdir(parents=True, exist_ok=True)

AUDIO8_DIR = ROOT / "voice" / "Audio8_TTS" / "onnx_runtime_0_1b_int8"
AUDIO8_URL = "http://127.0.0.1:8024"


def ensure_audio8_server() -> None:
    """确保本地 Audio8 克隆音色服务在运行；未运行则拉起并等待健康检查通过。"""
    try:
        resp = requests.get(f"{AUDIO8_URL}/api/health", timeout=10)
        if resp.status_code == 200:
            return
    except Exception:
        pass

    script = AUDIO8_DIR / "start_server.sh"
    if not script.is_file():
        raise RuntimeError("Audio8 启动脚本缺失")
    subprocess.run(["bash", str(script)], cwd=str(AUDIO8_DIR), check=False)
    for _ in range(60):
        try:
            if requests.get(f"{AUDIO8_URL}/api/health", timeout=5).status_code == 200:
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError("Audio8 服务启动超时")

os.environ["FASTETS_HOME"] = str(HOME)
sys.path.insert(0, str(INNER))

from fastets.core import session as session_mod  # noqa: E402
from fastets.core import completer as comp_mod  # noqa: E402
from fastets import config  # noqa: E402

TARGET_RATIO = 0.75  # 得分率 70%–80%，不要打满分
DRY_RUN = False


def load_account():
    acc = json.loads((ROOT / "account.json").read_text(encoding="utf-8"))
    return acc["phone"].strip(), acc["password"].strip(), str(acc.get("grade_keyword", "八"))


def make_picker(grade_keyword):
    def picker(usable):
        for a in usable:
            if grade_keyword in str(a.get("grade")):
                return str(a.get("id"))
        return str(usable[0]["id"])
    return picker


def flatten_contents(homework):
    raw = homework.get("raw") or {}
    contents = []
    for s in raw.get("structs", []):
        for e in s.get("contents", []):
            contents.append({
                "group_name": e.get("group_name") or s.get("set_name") or "",
                "url": e.get("url") or "",
                "real_id": e.get("real_id") or "",
                "entity_type": e.get("entity_type") or "",
                "read_type": e.get("read_type") or "",
            })
    homework["contents"] = contents
    return contents


def main():
    phone, password, grade_keyword = load_account()
    sess = session_mod.Session()

    if not sess.is_logged_in:
        sess.login_with_password(
            phone, password, remember_password=True,
            on_accounts=make_picker(grade_keyword),
        )

    ensure_audio8_server()

    settings = config.load_settings()
    settings["dry_run"] = DRY_RUN
    settings["tts_provider"] = "audio8"
    settings["audio8_base_url"] = AUDIO8_URL
    settings["audio8_voice"] = "yue"
    settings["tts_fallback"] = "edge"
    settings["target_score_ratio"] = TARGET_RATIO
    settings["pace_enabled"] = True

    comp = comp_mod.Completer(sess, settings=settings)
    res = comp.list_all_homework()

    reports = []
    now = int(time.time())
    fresh_window = 48 * 3600  # 只处理近 48 小时内布置的新作业，历史补考/旧作业不自动重做

    for hw in res.get("homeworks", []):
        raw = hw.get("raw") or {}
        hw_id = str(hw.get("id") or "")
        name = str(raw.get("name") or hw.get("name") or "")
        passed = str(raw.get("pass")) == "1"
        need_redo = bool(raw.get("need_redo"))
        begin = int(raw.get("begin") or 0)
        fresh = (raw.get("practise_count") == 0) or (now - begin <= fresh_window)

        if passed:
            reports.append({"id": hw_id, "name": name, "status": "skipped-passed"})
            continue
        if need_redo:
            reports.append({"id": hw_id, "name": name, "status": "skipped-redo"})
            continue
        if not fresh:
            reports.append({"id": hw_id, "name": name, "status": "skipped-history"})
            continue

        try:
            contents = flatten_contents(hw)
            if not contents:
                reports.append({"id": hw_id, "name": name, "status": "skipped-no-content"})
                continue
            paper = comp.load_paper(hw)
            report = comp.complete_homework(hw, paper=paper, dry_run=DRY_RUN)
            reports.append({
                "id": hw_id,
                "name": name,
                "status": "done" if report.get("failed") == 0 else "partial",
                "done": report.get("done"),
                "failed": report.get("failed"),
                "total": report.get("total"),
                "point": (report.get("official") or {}).get("point"),
            })
        except Exception as exc:  # noqa: BLE001
            reports.append({"id": hw_id, "name": name, "status": "failed", "error": str(exc)[:300]})

    summary = {
        "account": sess.selected_ecard_id,
        "target_ratio": TARGET_RATIO,
        "reports": reports,
    }
    (HOME / "last_report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("=== E听说每日自动完成摘要 ===")
    for r in reports:
        print(f"- {r['id']} {r['name']} -> {r['status']}")
    if not reports:
        print("（当前没有待做作业）")


if __name__ == "__main__":
    main()
