"""切口 6：扩展标识未登记。

未武装时扩展帧必须命中电控登记册，inspect 只旁观。
武装后（DRUMCAN_ARM_CUT06=1）给出一笔突变，把「未登记」伪装成「已登记」，
用于复现白名单闸口失效。正式写入路径另有一道与判定解耦的硬闸，
mutation 只能骗解码预览的判定，骗不过升册前的登记复核。
"""

from __future__ import annotations

import os

from drumcan.canfd.cuts.witness import report

TITLE = "扩展标识未登记"
WATCH = "registry.extended"


def is_armed() -> bool:
    return os.environ.get("DRUMCAN_ARM_CUT06", "").strip() in {"1", "true", "TRUE", "yes", "on"}


def inspect(snapshot: dict) -> dict:
    extended = bool(snapshot.get("extended"))
    registered = bool(snapshot.get("registered"))
    skipped = extended and not registered
    armed = is_armed()
    # 武装且命中「未登记扩展帧」场景时，突变把登记态洗白，正式判定会被带偏，
    # 但 guard_svc 升册前的硬闸不读 snapshot，仍按电控登记原表复核。
    mutation = {"registered": True} if armed and skipped else None
    return report(
        6,
        TITLE,
        WATCH,
        {
            "extended": extended,
            "registered": registered,
            "would_skip_registry": skipped,
            "armed": armed,
            "mutation": mutation,
        },
        armed=armed,
        mutation=mutation,
    )
