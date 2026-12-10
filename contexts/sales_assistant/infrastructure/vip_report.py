"""VIP 线索上报的桩实现（Stub）。

实现 `VipReportPort`：当前不真正对接外部 VIP 系统，留资后直接返回成功。
后续接入真实上报（HTTP/消息队列）时，只需替换此实现，业务代码不受影响。
"""

from shared.infrastructure.db.models.business import Lead


class StubVipReport:
    """VIP 上报桩：恒返回 True（未真正上报）。"""

    def report_vip(self, lead: Lead) -> bool:
        return True
