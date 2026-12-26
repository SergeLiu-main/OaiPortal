from typing import Literal, Any, Iterable, Generator
from sys import stderr, stdout, stdin
from os import read
import select

def cprint(*strings: Any, sep: str='', is_err: bool=False, flush: bool=True, auto_str_transf: bool=True)->Literal[0,1]:
    """custom printing"""
    def strict_print(s: Iterable[str]):
        try:
            if is_err: 
                stderr.write(sep.join(s))
                if flush: stderr.flush()
            else: 
                stdout.write(sep.join(s))
                if flush: stdout.flush()
            return 0
        except Exception:
            return 1
    if not strings: return 1 # passing empty string tuple is not an expected action
    if auto_str_transf:
        s:list[str] = []
        for string in strings:
            if isinstance(string, str): s.append(string); continue
            try:
                s.append(str(string))
            except Exception:
                s.append(repr(string))
        return strict_print(s)
    else: return strict_print(strings)  # ignore wide-type warning

    
def gen_cinput(wait_sec: float=0.1, buffer: int=40960)->Generator[bytes, None, None]:  # big difference between this method and cinput()
    while True:
        readable, _, _ = select.select([stdin], [], [], wait_sec)   # [TODO]: 兼容win
        if not readable:
            continue
        data = read(stdin.fileno(), buffer)
        if not data:
            break  # EOF
        yield data
    
def cinput()->str:
    return stdin.read()

def fix_eof_enter():
    cprint("\033[F")

def fix_space(location: Literal["head", "last", "both"], strings: list[str])->list[str]:
    width=0
    lens=[]
    for s in strings:
        lens.append(len(s))
        if lens[-1]>width: width=lens[-1]
    out=[]
    match location:
        case "head":
            out=[" "*(width-lens[i])+s for i, s in enumerate(strings)]
        case "last":
            out=[s+" "*(width-lens[i]) for i, s in enumerate(strings)]
        case "both":
            for i, s in enumerate(strings):
                _fl=width-lens[i]
                if _fl==0: out.append(s); continue
                if _fl%2:
                    out.append(" " * (_fl // 2) + s + " " * ((_fl + 1) // 2))
                else:
                    out.append(" "*(_fl//2)+s+" "*(_fl//2))
    return out


if __name__ == "__main__":
    def test():
        from random import randint
        cprint("Nothing", "Happened", "Here", sep=" ", is_err=True, auto_str_transf=False)
        cprint("\n","input something: ");x=cinput();fix_eof_enter()
        cprint("\n",x)
        for i in fix_space("both",[randint(0,10)*"*" for _ in range(10)]):
            cprint("\n   "+i)
        for x in gen_cinput(): print(x)
    test()