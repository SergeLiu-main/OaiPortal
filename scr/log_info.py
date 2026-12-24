from dataclasses import dataclass


@dataclass
class _LogInfo:
    info: str


@dataclass
class Debug(_LogInfo):
    pass

@dataclass
class Info(_LogInfo):
    pass

@dataclass
class Warn(_LogInfo):
    warn: Warning

@dataclass
class Error(_LogInfo):
    error: Exception

###
#       DEBUG Class     #
###


###
#       INFO Class      #
###


###
#       WARN Class      #
###


###
#       ERROR Class     #
###


