"""未定位续查场景端到端核验（直接调用领域服务与路由逻辑，不依赖 httpx）。

运行：cd backend && WORKBENCH_DB=/workspace/verify/scenario.sqlite3 \
      .venv/bin/python /workspace/verify/scenario_check.py
"""
from __future__ import annotations

import json
import sys

sys.path.insert(0, "/workspace/backend")

from fastapi import HTTPException

from app.services import service_for
from app.store import store

failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    if not condition:
        failures.append(name)


followup = service_for("followup_check")
journal = service_for("daily_journal")
feature = service_for("feature_record")

# 0. 种子场景就位
tickets, _ = followup.list_entries(size=100)
ticket_xj732 = next(r for r in tickets if r["交班号"] == "XJ-732")
ticket_xj733 = next(r for r in tickets if r["交班号"] == "XJ-733")
north_feat = next(r for r in store.rows("feature_record")
                  if r["遗迹编号"] == "FEAT-732" and r["所属探方"] == "TREN-0732" and r["壁面"] == "北壁")
neighbor_feat = next(r for r in store.rows("feature_record")
                     if r["遗迹编号"] == "FEAT-732" and r["所属探方"] == "TREN-0733")
log732 = next(r for r in store.rows("daily_journal") if r.get("日志编号") == "LOG-732")
log733 = next(r for r in store.rows("daily_journal") if r.get("日志编号") == "LOG-733")
check("种子：北壁FEAT-732开口层位为空", north_feat["开口层位"] == "")
check("种子：邻方FEAT-732已有开口层位", bool(neighbor_feat["开口层位"]))
check("种子：LOG-732关联续查单XJ-732", log732["关联续查单"] == "XJ-732")

# 1. 未定位遗迹不能确认层位，也不能记成没有发现
entry, msg = feature.run_action(north_feat["id"], "确认遗迹")
check("北壁未定位遗迹确认被拒", entry is None and "开口层位尚未定位" in msg, msg)
entry, msg = feature.run_action(neighbor_feat["id"], "确认遗迹")
check("邻方已定位同号遗迹可正常确认", entry is not None and entry["status"] == "已记录", msg)

# 2. 续查单按实际探方+壁面分别建单：邻方同号不能混入北壁
entry, missing = followup.create_entry({
    "交班号": "XJ-BAD1", "暂号遗迹": "FEAT-732",
    "所属探方": "TREN-0732", "壁面": "东壁", "当班填写人": "技师甲",
})
check("壁面不符的续查单被拒", entry is None and any("壁面" in m for m in missing), str(missing))
entry, missing = followup.create_entry({
    "交班号": "XJ-BAD2", "暂号遗迹": "FEAT-732",
    "所属探方": "TREN-0999", "壁面": "北壁", "当班填写人": "技师甲",
})
check("探方内无此暂号的续查单被拒", entry is None and any("邻探方" in m for m in missing), str(missing))
entry, missing = followup.create_entry({
    "交班号": "XJ-DUP", "暂号遗迹": "FEAT-732",
    "所属探方": "TREN-0732", "壁面": "北壁", "当班填写人": "技师甲",
})
check("同探方同壁面重复建单被拒", entry is None and any("已开过续查单" in m for m in missing), str(missing))
entry, missing = followup.create_entry({
    "交班号": "XJ-OK", "暂号遗迹": "FEAT-732",
    "所属探方": "TREN-0733", "壁面": "东壁", "当班填写人": "技师乙",
    "关联照片": "/archives/photos/2026/邻方复核/PHOTO-732B-东壁.jpg",
    "保护对象": "TREN-0733东壁FEAT-732", "接班技师": "技师丁",
})
check("邻方同号遗迹可单独建单（暂号分探方壁面）", entry is not None and entry["status"] == "待续查", str(missing))

# 3. 材料未齐不能交班；材料齐全可交班，下一班领到保护对象
entry, msg = followup.run_action(ticket_xj733["id"], "交班续查")
check("XJ-733材料未齐交班被拒", entry is None and "续查材料未齐" in msg, msg)
entry, msg = followup.run_action(ticket_xj732["id"], "交班续查")
check("XJ-732材料齐全交班成功", entry is not None and entry["status"] == "已交班", msg)
check("交班后可查到接班技师与保护对象",
      entry["接班技师"] == "技师丙" and "北壁" in entry["保护对象"])

# 4. 未定位期间申请当日归档：返回资格、未确认层位、补齐责任人
elig732 = journal.archive_eligibility(log732["id"])
check("LOG-732可带未定位说明归档", elig732["eligible"] is True, json.dumps(elig732, ensure_ascii=False))
check("返回仍未确认的层位",
      len(elig732["unconfirmed_strata"]) == 1
      and elig732["unconfirmed_strata"][0]["未确认项"] == "开口层位")
check("指明由接班技师补齐材料", elig732["材料补齐责任人"] == ["技师丙"])
check("保护工作可照常办理", elig732["保护工作可照常办理"] is True)

# 4b. 材料未齐的日志归档被拒，责任人是当班填写人
elig733 = journal.archive_eligibility(log733["id"])
check("LOG-733归档资格不通过", elig733["eligible"] is False)
check("不通过时指明当班填写人补齐", elig733["材料补齐责任人"] == ["技师甲"], str(elig733))

# 5. 执行当日归档（带未定位说明）
entry, msg = journal.run_action(log732["id"], "申请归档")
check("LOG-732当日归档成功且状态为已归档", entry is not None and entry["status"] == "已归档", msg)
check("归档说明保留未定位与接班人信息", "未定位" in entry["归档说明"] and "技师丙" in entry["归档说明"])
entry_bad, msg_bad = journal.run_action(log733["id"], "申请归档")
check("LOG-733执行归档被拦截", entry_bad is None and "续查单XJ-733" in msg_bad, msg_bad)

# 6. 邻方复核不能替北壁补层
# 复用前面已建的邻方（TREN-0733 东壁）续查单，手动把壁面改成北壁，
# 制造“邻方记录想替北壁补层”的情形，验证补层时本壁面查无遗迹会被拦
wrong_ticket = next(r for r in followup.list_entries(size=100)[0]
                    if r["交班号"] == "XJ-OK")
with store.edit("followup_check"):
    bad = store.find("followup_check", wrong_ticket["id"])
    bad["壁面"] = "北壁"
entry, msg = followup.supplement_stratum(wrong_ticket["id"], "第2层下")
check("邻方记录不能替北壁补层", entry is None and "邻探方" in msg, msg)

# 7. 翌日按原交班号+正式报告补层
entry, msg = followup.supplement_stratum(
    ticket_xj732["id"], "第2层下", report_code="RPT-732", operator="技师丙")
check("XJ-732补层成功", entry is not None and entry["status"] == "已补层", msg)
check("补层后续查单留存未定位起始日期", entry["未定位起始日期"] == "2026-12-04")
check("补层后留存原图与当班填写人",
      entry["未定位期间原图"].endswith("PHOTO-732A-北壁.jpg")
      and entry["当班填写人快照"] == "技师甲")
updated_feat = store.find("feature_record", north_feat["id"])
check("遗迹档案开口层位已回写", updated_feat["开口层位"] == "第2层下")
check("遗迹档案保留补层依据（原交班号）",
      any("XJ-732" in str(x) for x in updated_feat.get("补层依据", [])))
entry, msg = followup.supplement_stratum(ticket_xj732["id"], "第3层下")
check("重复补层被拒", entry is None and "已补层" in msg, msg)
entry, msg = followup.supplement_stratum(ticket_xj733["id"], "第3层下", report_code="RPT-NOPE")
check("报告不存在时补层被拒", entry is None and "正式报告" in msg, msg)

# 8. 补层后凭原交班号复查
trace = followup.followup_trace(ticket_xj732["id"])
check("复查可凭原交班号取到凭据", trace["ok"] and trace["未定位期间凭据"]["交班号"] == "XJ-732")
check("复查含未定位时间/原图/填写人",
      trace["未定位期间凭据"]["未定位起始日期"] == "2026-12-04"
      and trace["未定位期间凭据"]["当班填写人"] == "技师甲"
      and bool(trace["未定位期间凭据"]["未定位期间原图"]))
same_code = trace["同暂号遗迹分探方壁面记录"]
check("复查区分两个探方壁面的同号遗迹",
      len({(r["所属探方"], r["壁面"]) for r in same_code}) >= 2
      and sum(1 for r in same_code if r["是否本续查单对象"]) == 1)
check("复查能核到正式报告RPT-732", any(r["报告编号"] == "RPT-732" for r in trace["可核对正式报告"]))
check("复查关联到原交班日志LOG-732", any(r["日志编号"] == "LOG-732" for r in trace["关联日志"]))
check("复查带出北壁现场照片", any("PHOTO-732A" in p["存储位置"] for p in trace["现场照片"]))

# 9. 补层后遗迹可正常确认、归档资格转为常规
entry, msg = feature.run_action(north_feat["id"], "确认遗迹")
check("补层后北壁遗迹可确认", entry is not None and entry["status"] == "已记录", msg)
elig_after = journal.archive_eligibility(log732["id"])
check("已归档日志复查仍可读取资格结论", elig_after["ok"] is True)

# 10. 媒体概览带出续查单
media = feature.feature_media_overview(north_feat["id"])
check("遗迹媒体概览含续查单链路", any(t["交班号"] == "XJ-732" for t in media["followup_tickets"]))

print()
if failures:
    print(f"共 {len(failures)} 项失败：{failures}")
    sys.exit(1)
print("全部核验通过")
