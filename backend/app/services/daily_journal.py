"""发掘日志 -- 每日发掘工作日志管理。关联探方，下游供田野报告汇总。

未定位遗迹期间允许带未定位说明办理当日归档：只要关联的现场续查单已交班、
下一班能领到保护对象和继续找层的材料，日志即可归档；服务同时返回本次归档
资格、仍未确认的层位以及由谁补齐归档材料。
"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store


class DailyJournalService(BaseModuleService):
    MODULE = "daily_journal"
    ENTITY = "日志档案"
    LIST_FIELDS = ["日志编号", "发掘日期", "所属探方", "工作内容", "重要发现", "环境条件", "记录人", "到场人员", "关联续查单", "备注说明"]
    REQUIRED_FIELDS = ["发掘日期", "所属探方", "工作内容"]
    STATUS_ORDER = ["待填写", "已填写", "已审阅", "需补充", "已归档"]
    ACTION_RULES = {"提交日志": "已填写", "审阅通过": "已审阅", "退回补充": "需补充", "申请归档": "已归档"}
    NEGATIVE_ACTIONS = []
    LINK_FIELD = "所属探方"
    LINK_TARGET = "trench_layout"
    LINK_TARGET_FIELD = "探方编号"
    CROSS_CHECK = [
        {"actions": ["提交日志"], "module": "trench_layout",
         "link_field": "所属探方", "target_field": "探方编号",
         "require_statuses": ["已布设", "发掘中"], "require_exists": True},
    ]

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if action == "申请归档":
            result = self.archive_eligibility(entry_id)
            if not result["eligible"]:
                return None, result["message"]
            entry["status"] = "已归档"
            entry["pending"] = False
            entry["abnormal"] = False
            entry["归档说明"] = result["archive_note"]
            return entry, result["message"]
        return super()._run_action(entry_id, action)

    def archive_eligibility(self, journal_id: int) -> dict[str, Any]:
        """评估当日日记归档资格，返回仍未确认的层位和材料补齐责任人。"""
        journal = store.find(self.MODULE, journal_id)
        if journal is None:
            return {
                "ok": False, "eligible": False,
                "message": f"{self.ENTITY} {journal_id} 不存在或已归档",
            }
        ticket_no = str(journal.get("关联续查单") or "").strip()
        base = {
            "ok": True,
            "journal_id": journal_id,
            "日志编号": journal.get("日志编号"),
            "发掘日期": journal.get("发掘日期"),
            "所属探方": journal.get("所属探方"),
            "关联续查单": ticket_no,
            "保护工作可照常办理": True,
        }
        if not ticket_no:
            return {
                **base,
                "eligible": True,
                "archive_note": "无未定位续查事项，按常规当日归档",
                "unconfirmed_strata": [],
                "材料补齐责任人": [],
                "message": "日志符合当日归档条件",
            }
        ticket = next(
            (row for row in store.rows("followup_check")
             if str(row.get("交班号", "")) == ticket_no),
            None,
        )
        if ticket is None:
            return {
                **base,
                "eligible": False,
                "archive_note": "",
                "unconfirmed_strata": [],
                "材料补齐责任人": [],
                "message": (
                    f"日志引用的续查单{ticket_no}不存在：未定位遗迹必须先开具现场续查单，"
                    "不能记成没有现场发现，补齐续查单后再申请归档"
                ),
            }
        unconfirmed = []
        if not str(ticket.get("开口层位") or "").strip():
            unconfirmed.append({
                "暂号遗迹": ticket.get("暂号遗迹"),
                "所属探方": ticket.get("所属探方"),
                "壁面": ticket.get("壁面"),
                "未确认项": "开口层位",
            })
        if not unconfirmed:
            return {
                **base,
                "eligible": True,
                "archive_note": f"续查单{ticket_no}已补层，层位已确认，按常规当日归档",
                "unconfirmed_strata": [],
                "材料补齐责任人": [],
                "message": "日志符合当日归档条件",
            }
        missing_materials = [
            field for field in ("接班技师", "保护对象", "关联照片")
            if not str(ticket.get(field) or "").strip()
        ]
        if missing_materials:
            return {
                **base,
                "eligible": False,
                "archive_note": "",
                "unconfirmed_strata": unconfirmed,
                "材料补齐责任人": [ticket.get("当班填写人") or "当班技师"],
                "message": (
                    f"续查单{ticket_no}还缺{'、'.join(missing_materials)}，"
                    f"下一班领不到继续找层的材料；由当班填写人{ticket.get('当班填写人') or ''}"
                    "补齐续查材料并完成交班后才能归档，未定位记录不得记成没有现场发现"
                ),
            }
        return {
            **base,
            "eligible": True,
            "archive_note": (
                f"带未定位说明归档：{ticket_no}尚未确认开口层位，"
                f"保护对象「{ticket.get('保护对象')}」已交接班技师{ticket.get('接班技师')}继续找层"
            ),
            "unconfirmed_strata": unconfirmed,
            "材料补齐责任人": [ticket.get("接班技师")],
            "handover_no": ticket_no,
            "保护对象": ticket.get("保护对象"),
            "message": (
                "日志可带未定位说明当日归档；开口层位仍未确认，"
                f"由接班技师{ticket.get('接班技师')}凭原交班号{ticket_no}补齐层位材料"
            ),
        }

    def journal_report_export(self, trench_code: str = "") -> dict[str, Any]:
        """导出探索方或全部日志作为报告素材。"""
        rows = store.rows(self.MODULE)
        if trench_code:
            rows = [r for r in rows if str(r.get("所属探方", "")) == trench_code]
        by_date = {}
        for r in rows:
            d = r.get("发掘日期", "")
            if d not in by_date:
                by_date[d] = []
            by_date[d].append({
                "id": r["id"], "trench": r.get("所属探方"),
                "work": r.get("工作内容"), "findings": r.get("重要发现"),
                "staff": r.get("到场人员"), "status": r.get("status"),
            })
        return {
            "ok": True, "total_days": len(by_date),
            "total_entries": len(rows),
            "daily_log": {k: v for k, v in sorted(by_date.items())},
        }
