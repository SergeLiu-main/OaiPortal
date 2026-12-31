"""provides a logger can be config by stored file, code configuration is also accepted."""
import json
from os import PathLike
from oai_portal.log.log_base import *
import oai_portal.utils.file_man as file_man
import oai_portal.utils.io_utils as io

from typing import Literal, TypedDict, overload, Any


class LoggerProfile(TypedDict):
    out: Literal["cprint", "default_print", "file"]
    file_path: str|file_man.PathTypes|None
    form: list[Literal["time", "level", "msg"]]
    least_lev: LogLevel
    always_hold_lock: bool
_example_profile=LoggerProfile(out="cprint", file_path=None, form=["level", "time", "msg"], least_lev=LogLevel.INFO, always_hold_lock=True)
# use this example to check basic keys for user and inner code


class Logger: # won't check profile, please follow deals
    """use "Logger(...)|dict" to override keys and ".../..." to temporarily change(don't change self)"""
    class LogStr(str):
        def __new__(cls, value, super_self: Logger)->Logger.LogStr:
            s=super().__new__(cls, value)
            return s
        def __init__(self, value, super_self: Logger):
            self.super_self=super_self

        def write_down(self):
            self.super_self.write(self)
    def __init__(self, profile: LoggerProfile, default_level: LogLevel=LogLevel.INFO):
        self._profile=profile
        self.default_level=default_level

    def __repr__(self)->str:
        return str(self._profile)

    def __hash__(self)->int:
        return hash(self._profile)

    def __eq__(self, value: object)->bool:
        if not isinstance(value, Logger): raise TypeError("Logger can only compare size with Logger")
        return self._profile==self._profile

    def __truediv__(self, value: dict|LoggerProfile)->Logger:
        _d={}
        value_key=value.keys()
        if not set(self._profile.keys()).issuperset(value_key): raise ValueError("key of dict after '/' must be involved in LoggerProfile's keys")
        for key in _example_profile.keys():
            if key in value_key:
                _d[key]=value[key]
            else: _d[key]=self._profile[key]
        return Logger(LoggerProfile(_d)) # type: ignore

    def __or__(self, value: dict|LoggerProfile, /)->Self:
        self=self/value
        return self # type: ignore
    
    def __setattr__(self, name: str, value: Any, /) -> None:
        super().__setattr__(name, value)
        if name=="default_level": self._valid_lev()
        if self._profile["out"]=="file": self._valid_pt()
    
    def _valid_lev(self):
        if self.default_level < self._profile["least_lev"]:
            raise ValueError("default level lower than least_lev")
    def _valid_pt(self):
        if self._profile["file_path"] is None and self._profile["out"]=="file":
            raise ValueError("out at 'file' but didn't pass file_path")

    @overload
    def mklog(self, log_msg: Log, *,  annex: BaseError|Exception|None=None)->LogStr: ...
    @overload
    def mklog(self, log_msg: LogMsg,*, annex: BaseError|Exception|None=None)->LogStr: ...
    @overload
    def mklog(self, log_msg: str, log_time: LogTime, log_lev: LogLevel,*, annex: BaseError|Exception|None=None)->LogStr: ...

    def mklog(self,
              log_msg: LogMsg|Log|str,     # type: ignore
              log_time: LogTime|None=None, # type: ignore
              log_lev: LogLevel|None=None,
              *,
              annex: BaseError|Exception|None=None
              )->LogStr: # return json-like str, in-line
        if type(log_msg)==Log:
            log: Log=log_msg
            log_time=log["msg"].time if not log_time else log_time
            log_lev=log["lev"] if not log_lev else log_lev
            annex=log["annex"] if not annex else annex
            log_msg=log["msg"]

        log_msg: LogMsg|str

        if log_lev is None:
            log_lev=self.default_level                
        if type(log_msg)==str:
            if log_time is None:
                raise ValueError("Must provide log_time when passed str log_msg")
        else:
            log_time: LogTime=log_msg.time if not log_time else log_time #type: ignore

        _s=""
        for p in self._profile["form"]:
            match p:
                case "level": _s+=f'"level": "{log_lev}",'
                case "msg": _s+=f'"msg": "{log_msg}",'
                case "time": _s+=f'"time": "{log_time}",'
        return self.LogStr(("{"+_s[:-1]+"}"), self)

    def write(self, str_log: LogStr):
        match self._profile["out"]:
            case "cprint":
                io.cprint(str_log, "\n")
            case "default_print":
                print(str_log)
            case "file":
                file_man.FileMan.write(self._profile["file_path"], str_log, "text", encoding="utf-8") # type:ignore
        return



Logger(_example_profile).mklog("test", LogTime(*time_now()), log_lev=LogLevel.DEBUG).write_down()
