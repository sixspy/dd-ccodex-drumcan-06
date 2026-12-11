"""投喂与预览的入口。预览不落库，投喂才写册或写匣。

drumcan-06 甲口径：未登记的 29 位扩展标识一律禁升正式录包册。
升册前由 registry_gate 按电控登记原表独立复核，不信任解码判定里的登记态，
因此即便 cut_06 武装突变把判定洗白，硬闸仍把它改判成废帧并留下拒升痕迹。
"""

from __future__ import annotations

import threading

from drumcan.services.decode_svc import judge
from drumcan.services.guard_svc import bump_retry, commit_folio
from drumcan.services.registry_gate import extension_registered, report_refusal
from drumcan.services.scrap_svc import write_scrap

# 同一进程内把落库判定串行化，双路并发推送同一未登记扩展帧时，
# 两路都各自过一遍硬闸，杜绝「两边均升册」的争用窗口。
_INGEST_LOCK = threading.RLock()


def _slim(report: dict, keep_stream: bool) -> dict:
    data = dict(report)
    wire = dict(data.get("wire") or {}) if data.get("wire") else None
    if wire is not None and not keep_stream:
        wire.pop("dynamic_stuffed", None)
        wire.pop("fields", None)
    data["wire"] = wire
    if not keep_stream:
        data.pop("cut_watch", None)
    return data


def _apply_gate(conn, report: dict) -> dict:
    """升册/预览前的白名单硬闸复核，口径只认电控登记原表。"""
    if report.get("disposition") != "folio":
        return report
    arb = report.get("arbitration") or {}
    arb_id = arb.get("value")
    extended = bool(arb.get("extended"))
    if extension_registered(conn, report.get("channel") or "", arb_id, extended):
        return report
    return report_refusal(report)


def ingest(conn, body: dict, operator_name: str, persist: bool) -> dict:
    judged = judge(conn, body)
    if not persist:
        # 预览同样过闸：未登记扩展帧绝不画成可交割态。
        report = _apply_gate(conn, judged)
        return {
            "ok": True,
            "disposition": "preview",
            "would": report["disposition"],
            "persisted": False,
            "folio_id": None,
            "scrap_id": None,
            "gate_refused": bool(report.get("gate_refused")),
            "report": _slim(report, True),
        }
    # 复核与落库在同一把锁内，关闭并发争用窗口。
    with _INGEST_LOCK:
        report = _apply_gate(conn, judged)
        if report["disposition"] == "retry":
            bumped = bump_retry(conn, int(report["retry_folio_id"]))
            return {
                "ok": True,
                "disposition": "retry",
                "would": "retry",
                "persisted": True,
                "folio_id": bumped["folio_id"],
                "scrap_id": None,
                "retry_count": bumped["retry_count"],
                "received_ms": bumped["received_ms"],
                "gate_refused": False,
                "report": _slim(report, False),
            }
        if report["disposition"] != "folio":
            scrap_id = write_scrap(conn, report, operator_name)
            return {
                "ok": True,
                "disposition": "scrap",
                "would": "scrap",
                "persisted": True,
                "folio_id": None,
                "scrap_id": scrap_id,
                "gate_refused": bool(report.get("gate_refused")),
                "gate_code": report.get("gate_code"),
                "report": _slim(report, False),
            }
        folio_id = commit_folio(conn, report, operator_name)
        return {
            "ok": True,
            "disposition": "folio",
            "would": "folio",
            "persisted": True,
            "folio_id": folio_id,
            "scrap_id": None,
            "gate_refused": False,
            "report": _slim(report, False),
        }
