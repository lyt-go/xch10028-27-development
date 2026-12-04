"""未定位续查 -- 开口层位暂时无法定位遗迹的现场续查单。

当班技师为暂无法定位开口层位的遗迹开具现场续查单，把暂号、实际探方与壁面、
现场照片和保护对象交给下一班继续找层。暂号必须按实际探方和壁面分别建单，
邻探方补报的同号遗迹不能替本壁面补全开口层位。补层后未定位期间的时间、
原图与当班填写人仍可凭原交班号复查。
"""
from __future__ import annotations

from datetime import date
from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class FollowupCheckService(BaseModuleService):
    MODULE = "followup_check"
    ENTITY = "现场续查单"
    LIST_FIELDS = [
        "交班号", "暂号遗迹", "所属探方", "壁面", "开口层位", "关联照片",
        "保护对象", "当班填写人", "接班技师", "当班日期", "备注说明",
    ]
    REQUIRED_FIELDS = ["交班号", "暂号遗迹", "所属探方", "壁面", "当班填写人"]
    STATUS_ORDER = ["待续查", "已交班", "已补层"]
    ACTION_RULES = {"交班续查": "已交班"}
    NEGATIVE_ACTIONS = []
    LINK_FIELD = "所属探方"
    LINK_TARGET = "trench_layout"
    LINK_TARGET_FIELD = "探方编号"
    CROSS_CHECK = [
        {"actions": ["交班续查"], "module": "trench_layout",
         "link_field": "所属探方", "target_field": "探方编号",
         "require_statuses": ["已布设", "发掘中"], "require_exists": True},
    ]

    # ---- 建单：暂号按实际探方与壁面分开，邻方同号遗迹各自建单 ----

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, missing
        feat_code = str(values.get("暂号遗迹") or "").strip()
        trench = str(values.get("所属探方") or "").strip()
        wall = str(values.get("壁面") or "").strip()
        own_features = [
            row for row in store.rows("feature_record")
            if str(row.get("遗迹编号", "")) == feat_code
            and str(row.get("所属探方", "")) == trench
        ]
        if not own_features:
            return None, [f"探方{trench}内不存在暂号{feat_code}的遗迹，不能开具续查单；邻探方同号记录不得作为本探方凭据"]
        if wall and not any(str(row.get("壁面") or "") == wall for row in own_features):
            return None, [f"探方{trench}的暂号{feat_code}没有{wall}记录，壁面与实际遗迹不符"]
        duplicate = [
            row for row in store.rows(self.MODULE)
            if str(row.get("暂号遗迹", "")) == feat_code
            and str(row.get("所属探方", "")) == trench
            and str(row.get("壁面", "")) == wall
        ]
        if duplicate:
            return None, [f"{trench}{wall}的暂号{feat_code}已开过续查单（{duplicate[0].get('交班号')}），不得重复建单"]
        return super()._create_entry(values)

    # ---- 交班：下一班必须能领到继续找层的全部材料 ----

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if action == "交班续查":
            missing = [
                field for field in ("接班技师", "保护对象", "关联照片")
                if not str(entry.get(field) or "").strip()
            ]
            if missing:
                return None, (
                    f"缺少{'、'.join(missing)}，续查材料未齐，不能交班；"
                    "下一班必须凭照片和保护对象才能继续找层"
                )
            if entry.get("status") == "已补层":
                return None, f"续查单{entry.get('交班号')}已补层，无需再交班"
        return super()._run_action(entry_id, action)

    # ---- 补层：只能由本探方本壁面的续查单补，邻方复核不能替代 ----

    def supplement_stratum(
        self,
        ticket_id: int,
        opening_stratum: str,
        report_code: str = "",
        operator: str = "",
    ) -> tuple[dict[str, Any] | None, str]:
        opening_stratum = str(opening_stratum or "").strip()
        if not opening_stratum:
            return None, "补层必须填写开口层位"
        with store.edit(self.MODULE):
            ticket = store.find(self.MODULE, ticket_id)
            if ticket is None:
                return None, f"{self.ENTITY} {ticket_id} 不存在或已归档"
            if ticket.get("status") == "已补层":
                return None, f"续查单{ticket.get('交班号')}已补层，不得重复补层"
            feat_code = str(ticket.get("暂号遗迹", ""))
            trench = str(ticket.get("所属探方", ""))
            wall = str(ticket.get("壁面", ""))
            target = next(
                (row for row in store.rows("feature_record")
                 if str(row.get("遗迹编号", "")) == feat_code
                 and str(row.get("所属探方", "")) == trench
                 and str(row.get("壁面") or "") == wall),
                None,
            )
            if target is None:
                return None, (
                    f"{trench}{wall}下查不到暂号{feat_code}的遗迹；"
                    "邻探方同号遗迹的复核不能替本壁面补全开口层位"
                )
            if report_code:
                report = next(
                    (row for row in store.rows("field_report")
                     if str(row.get("报告编号", "")) == str(report_code).strip()),
                    None,
                )
                if report is None:
                    return None, f"正式报告{report_code}不存在，无法据此核对纪录去向"
            # 留存未定位期间凭据：时间、原图、当班填写人随原交班号固化
            ticket.setdefault("补层记录", []).append({
                "补层日期": str(date.today()),
                "补层操作人": operator or ticket.get("接班技师") or "",
                "新开口层位": opening_stratum,
                "正式报告编号": str(report_code).strip(),
                "未定位起始日期": ticket.get("当班日期"),
                "未定位期间原图": ticket.get("关联照片"),
                "当班填写人": ticket.get("当班填写人"),
            })
            ticket["开口层位"] = opening_stratum
            ticket["补层日期"] = str(date.today())
            ticket["补层操作人"] = operator or ticket.get("接班技师") or ""
            ticket["正式报告编号"] = str(report_code).strip()
            ticket["未定位起始日期"] = ticket.get("当班日期")
            ticket["未定位期间原图"] = ticket.get("关联照片")
            ticket["当班填写人快照"] = ticket.get("当班填写人")
            ticket["status"] = "已补层"
            ticket["pending"] = False
            ticket["abnormal"] = False
            snapshot = dict(ticket)

        # 遗迹档案跨模块写入，使用独立事务，避免与续查单事务相互锁库
        with store.edit("feature_record"):
            feature = next(
                (row for row in store.rows("feature_record")
                 if str(row.get("遗迹编号", "")) == feat_code
                 and str(row.get("所属探方", "")) == trench
                 and str(row.get("壁面") or "") == wall),
                None,
            )
            if feature is None:
                return None, f"{trench}{wall}的遗迹{feat_code}已不存在，补层回写失败"
            feature["开口层位"] = opening_stratum
            feature.setdefault("补层依据", []).append(
                f"{snapshot.get('交班号')}（{str(date.today())}补层）"
            )
            feature_snapshot = dict(feature)
        return snapshot, (
            f"已按原交班单{snapshot.get('交班号')}补登{trench}{wall}暂号{feat_code}"
            f"开口层位「{opening_stratum}」，未定位期间凭据已留存"
        )

    # ---- 复查：凭原交班号查未定位时间、原图、填写人与纪录去向 ----

    def followup_trace(self, ticket_id: int) -> dict[str, Any]:
        ticket = store.find(self.MODULE, ticket_id)
        if ticket is None:
            return {"ok": False, "message": f"{self.ENTITY} {ticket_id} 不存在或已归档"}
        feat_code = str(ticket.get("暂号遗迹", ""))
        trench = str(ticket.get("所属探方", ""))
        wall = str(ticket.get("壁面", ""))
        same_code_features = [
            {
                "id": row["id"], "遗迹编号": row.get("遗迹编号"),
                "所属探方": row.get("所属探方"), "壁面": row.get("壁面"),
                "开口层位": row.get("开口层位") or "未定位",
                "status": row.get("status"),
                "是否本续查单对象": (
                    str(row.get("所属探方", "")) == trench
                    and str(row.get("壁面") or "") == wall
                ),
            }
            for row in store.rows("feature_record")
            if str(row.get("遗迹编号", "")) == feat_code
        ]
        photos = [
            {
                "id": row["id"], "拍摄类型": row.get("拍摄类型"),
                "拍摄角度": row.get("拍摄角度"), "存储位置": row.get("存储位置"),
                "拍摄日期": row.get("拍摄日期"), "status": row.get("status"),
            }
            for row in store.rows("photography_log")
            if str(row.get("拍摄对象", "")) == feat_code
        ]
        handover_no = str(ticket.get("交班号", ""))
        journals = [
            {
                "id": row["id"], "日志编号": row.get("日志编号"),
                "发掘日期": row.get("发掘日期"), "所属探方": row.get("所属探方"),
                "status": row.get("status"),
            }
            for row in store.rows("daily_journal")
            if str(row.get("关联续查单", "")) == handover_no
        ]
        trench_row = next(
            (row for row in store.rows("trench_layout")
             if str(row.get("探方编号", "")) == trench),
            None,
        )
        reports = []
        if trench_row:
            site_code = str(trench_row.get("所属遗址", ""))
            reports = [
                {"id": row["id"], "报告编号": row.get("报告编号"),
                 "报告章节": row.get("报告章节"), "status": row.get("status")}
                for row in store.rows("field_report")
                if str(row.get("所属遗址", "")) == site_code
            ]
        return {
            "ok": True,
            "ticket": ticket,
            "同暂号遗迹分探方壁面记录": same_code_features,
            "现场照片": photos,
            "关联日志": journals,
            "可核对正式报告": reports,
            "未定位期间凭据": {
                "交班号": handover_no,
                "未定位起始日期": ticket.get("未定位起始日期") or ticket.get("当班日期"),
                "补层日期": ticket.get("补层日期"),
                "未定位期间原图": ticket.get("未定位期间原图") or ticket.get("关联照片"),
                "当班填写人": ticket.get("当班填写人快照") or ticket.get("当班填写人"),
                "接班技师": ticket.get("接班技师"),
                "保护对象": ticket.get("保护对象"),
                "补层记录": ticket.get("补层记录", []),
            },
        }
