import json
from datetime import UTC, datetime

T = datetime(2026, 12, 1, 1, 30, tzinfo=UTC)
REGUA = json.dumps(
    [
        dict(dateData=f"2026-11-30T{h}:00:00-03:00", valueData=v)
        for h, v in zip(range(19, 23), [1, 0, 3, 99], strict=True)
    ]
).encode()
