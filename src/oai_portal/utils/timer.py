from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True, order=True)
class Time:
    Y: int
    M: int
    D: int
    h: int
    m: int
    s: int

    def __post_init__(self):
        def in_range(n: int, x: int, y: int):
            return x <= n <= y
        ir = in_range
        if not (ir(self.Y, 2026, 3000) and ir(self.M, 1, 12)
                and ir(self.D, 1, 31) and ir(self.h, 0, 23)
                and ir(self.m, 0, 59) and ir(self.s, 0, 59)):
            raise ValueError("invalid time")

    def __iter__(self):
        yield from (self.Y, self.M, self.D, self.h, self.m, self.s)

def time_now() -> Time:
    now = datetime.now()
    return Time(
        Y=now.year,
        M=now.month,
        D=now.day,
        h=now.hour,
        m=now.minute,
        s=now.second,
    )