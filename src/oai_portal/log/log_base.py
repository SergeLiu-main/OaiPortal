from warnings import warn as _warn
from typing import TypedDict, Self
from dataclasses import dataclass
from enum import IntEnum

from oai_portal.utils.io_utils import cprint
from oai_portal.utils.timer import Time, time_now


class BaseError(Exception):
    pass

class UserError(BaseError): pass
class EnvError(BaseError): pass
class CodeError(BaseError): pass

"""
Extend Example:
```python 
# ...
class NoAccessPermissionError(UserError):
    pass
# ...
class NoOpenaiKeyError(EnvError):
    pass
# ...
```
"""

# Err Extend/


# /Extend Err


class LogLevel(IntEnum):
    DEBUG=0
    INFO=1
    WARN=2
    ERROR=3
    def __str__(self) -> str:
        match self.value:
            case 0: return "DEBUG"
            case 1: return "INFO"
            case 2: return "WARN"
            case 3: return "ERROR"

class LogTime(Time):
    def __str__(self) -> str:
        return f"{self.Y}.{self.M}.{self.D} {self.h}:{self.m}:{self.s}"

def log_time(*nums: int) -> LogTime:
    if len(nums) != 6:
        raise ValueError("no enough int to build LogTime.")
    else:
        return LogTime(Y=nums[0], M=nums[1], D=nums[2],
                       h=nums[3], m=nums[4], s=nums[5])
def log_time_now() -> LogTime:
    return LogTime(*time_now())


class LogMsg(str):
    def __new__(cls, o: object, *, auto_record_time: bool = True):
        self = super().__new__(cls, o)          # 先创建 LogMsg 实例
        self.time = log_time_now() if auto_record_time else None
        return self
    def timed_self(self, t: LogTime)->Self:
        self.time=t; return self

def instant_msg(msgs: list[str])->list[LogMsg]:
    lm=[LogMsg(s, auto_record_time=False) for s in msgs]
    t=log_time_now()
    return [l.timed_self(t) for l in lm]

class Log(TypedDict):
    lev: LogLevel
    msg: LogMsg
    annex: BaseError|Exception|None

if __name__ == "__main__":
    def test():
        x=input()
        x=LogMsg(x)
        cprint(x,'--',x.time, '\n')
    test()