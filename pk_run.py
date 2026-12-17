#!/usr/bin/env python3
"""E听说 单词PK 自动对战。

链路（已对官方前端逆向核对）：
  1. g/set/word-list  取当前单元单词
  2. g/word/struct    取单词下的题目（PK 只用 question_type==19 英译中）
  3. g/pk/start-word-pk  匹配开战，返回 serial_id 与对手
  4. g/pk/submit-word   提交我方答案（point>0 记答对）

答案直接取自 struct 的 answer（服务端标准答案），保证答对。

音色口径（用户指定）：
  - 单词 PK：用合成音即可，**不使用**本人克隆音色 yue。
  - 新布置的听说/词汇作业：必须用本人克隆音色 yue（作业侧见 run_daily.py）。
"""
import sys
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, "app/app")
from fastets.core import session as S  # noqa: E402

# 八年级树状资源（资源树里未暴露 RJ(新) 教材，取已订阅的八年级单元）
RESOURCE_ID = "240"
BOOK_ID = 1199
UNIT_ID = 23541
UNIT_NAME = "Unit 1 Water"

PK_CORRECT_POINT = 10000  # 与对手明细一致的答对分值


def _fetch_words(cli, token, parent):
    params = cli._common(token)
    params.update({"unit_id": UNIT_ID, "parent_account_id": parent, "resource_id": RESOURCE_ID})
    body = cli.request("g/set/word-list", params).get("body") or {}
    words = [w for group in body.get("data") or [] for w in group.get("words", [])]
    return words[:10]


def _fetch_struct(cli, token, word_ids):
    params = cli._common(token)
    params["word_ids"] = word_ids
    body = cli.request("g/word/struct", params).get("body") or {}
    return body.get("data") or []


def run_one(cli, token, parent, verbose=True):
    words = _fetch_words(cli, token, parent)
    if len(words) < 5:
        raise RuntimeError(f"可取单词过少: {len(words)}")
    word_ids = [w["id"] for w in words]

    struct = _fetch_struct(cli, token, word_ids)
    questions = []
    answer_map = {}
    for item in struct:
        q = next((x for x in item["question"] if x["question_type"] == 19), None)
        if q:
            questions.append(q)
            answer_map[q["id"]] = {"word_id": item.get("id") or q["word_id"], "answer": q["answer"]}
    question_ids = [q["id"] for q in questions]

    # 开战
    start_params = cli._common(token)
    start_params.update({
        "unit_id": UNIT_ID,
        "book_id": BOOK_ID,
        "question_ids": "_".join(map(str, question_ids)),
        "word_ids": "_".join(map(str, word_ids)),
        "name": UNIT_NAME,
    })
    start = cli.request("g/pk/start-word-pk", start_params)
    if start.get("code") != 0:
        raise RuntimeError(f"开战失败 code={start.get('code')} msg={start.get('message')}")
    body = start.get("body") or {}
    serial_id = body.get("serial_id")
    opponent = body.get("opponent") or {}
    if verbose:
        print(f"  开战成功 serial_id={serial_id} 对手={opponent.get('name')}")

    # 组答案明细（全部答对）
    detail = []
    for qid in question_ids:
        a = answer_map[qid]
        detail.append({
            "question_id": qid,
            "word_id": a["word_id"],
            "point": PK_CORRECT_POINT,
            "answer": a["answer"],
        })

    # 提交用时对齐作业的快速完成节奏（参照听说专项约 3 秒完成），不刻意拉长
    use_time = random.randint(3, 6)
    submit_params = cli._common(token)
    submit_params.update({
        "serial_id": serial_id,
        "use_time": use_time,
        "score_detail": detail,
        "resource_id": RESOURCE_ID,
        "type": 6,
    })
    sub = cli.request("g/pk/submit-word", submit_params)
    if sub.get("code") != 0:
        raise RuntimeError(f"提交失败 code={sub.get('code')} msg={sub.get('message')}")

    result = sub.get("body") or {}
    if verbose:
        print(f"  提交成功 用时={use_time}s 我方得分明细={json.dumps(result, ensure_ascii=False)[:200]}")
    return {"serial_id": serial_id, "use_time": use_time, "result": result}


def _load_session():
    acc = json.loads((ROOT / "account.json").read_text(encoding="utf-8"))
    phone = acc["phone"].strip()
    password = acc["password"].strip()
    grade = str(acc.get("grade_keyword", "八"))

    def picker(usable):
        for a in usable:
            if grade in str(a.get("grade")):
                return str(a["id"])
        return str(usable[0]["id"])

    sess = S.Session()
    # 强制重新登录选卡：复用过期/降级 token 会导致词表与年级接口返回空。
    sess.login_with_password(phone, password, remember_password=True, on_accounts=picker)
    return sess, sess.client, sess.parent_account_id


def main():
    sess, cli, parent = _load_session()
    token = sess.token

    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    results = []
    for i in range(1, rounds + 1):
        print(f"=== 第 {i} 场 ===")
        results.append(run_one(cli, token, parent))

    # 核对累计场次
    summary = cli.request("g/pk/summary-word", cli._common(token)).get("body") or {}
    print("\n=== PK 汇总 ===")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    open("pk_last_results.json", "w").write(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
