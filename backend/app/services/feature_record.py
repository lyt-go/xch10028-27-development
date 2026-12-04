"""遗迹记录 -- 发掘中揭露的遗迹现象记录。上游依赖探方，下游供摄影和绘图引用。

开口层位未定位的遗迹只能保留暂号与现场照片，不能确认层位、也不能记成
没有现场发现；邻探方补报的同号遗迹不替本探方本壁面补全开口层位。
"""
from __future__ import annotations
from typing import Any
from app.services.base import BaseModuleService
from app.store import store


class FeatureRecordService(BaseModuleService):
    MODULE = "feature_record"
    ENTITY = "遗迹档案"
    LIST_FIELDS = ["遗迹编号", "所属探方", "壁面", "遗迹类型", "开口层位", "打破关系", "记录人", "记录日期", "备注说明"]
    REQUIRED_FIELDS = ["遗迹编号", "所属探方", "遗迹类型"]
    STATUS_ORDER = ["待记录", "已记录", "已绘图", "已发表"]
    ACTION_RULES = {"确认遗迹": "已记录", "完成绘图": "已绘图", "发表记录": "已发表"}
    NEGATIVE_ACTIONS = []
    LINK_FIELD = "所属探方"
    LINK_TARGET = "trench_layout"
    LINK_TARGET_FIELD = "探方编号"
    CROSS_CHECK = [
        {"actions": ["确认遗迹"], "module": "trench_layout",
         "link_field": "所属探方", "target_field": "探方编号",
         "require_statuses": ["已布设", "发掘中"], "require_exists": True},
    ]

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在或已归档"
        if action == "确认遗迹" and not str(entry.get("开口层位") or "").strip():
            return None, (
                f"遗迹{entry.get('遗迹编号')}开口层位尚未定位，不能确认层位；"
                "请先开具未定位续查单交下一班找层，未定位记录不得当作已确认层位"
            )
        return super()._run_action(entry_id, action)

    def feature_media_overview(self, feature_id: int) -> dict[str, Any]:
        """遗迹媒体档案概览：关联摄影和绘图。"""
        entry = store.find(self.MODULE, feature_id)
        if entry is None:
            return {"ok": False, "message": f"遗迹 {feature_id} 不存在"}
        feat_code = entry.get("遗迹编号", "")
        photos = [r for r in store.rows("photography_log")
                  if str(r.get("拍摄对象", "")) == feat_code]
        drawings = [r for r in store.rows("drawing_archive")
                    if str(r.get("绘图对象", "")) == feat_code]
        followups = [
            {"id": r["id"], "交班号": r.get("交班号"),
             "所属探方": r.get("所属探方"), "壁面": r.get("壁面"),
             "开口层位": r.get("开口层位") or "未定位", "status": r.get("status")}
            for r in store.rows("followup_check")
            if str(r.get("暂号遗迹", "")) == feat_code
        ]
        return {
            "ok": True, "feature": entry,
            "photos": [{"id": p["id"], "type": p.get("拍摄类型"), "angle": p.get("拍摄角度"),
                        "date": p.get("拍摄日期"), "status": p.get("status")}
                       for p in photos],
            "drawings": [{"id": d["id"], "type": d.get("绘图类型"), "scale": d.get("绘图比例"),
                          "date": d.get("绘图日期"), "status": d.get("status")}
                         for d in drawings],
            "followup_tickets": followups,
            "full_documented": len(photos) >= 2 and len(drawings) >= 1,
        }
