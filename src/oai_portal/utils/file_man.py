from pathlib import Path, PosixPath, PurePath, PurePosixPath, PureWindowsPath
from os import PathLike
from typing import Literal, Self
from json import dumps, loads
from random import randint

from oai_portal.utils.num_utils import npn

PathTypes = Path|PosixPath|PurePath|PurePosixPath|PureWindowsPath|PathLike
PathCategory = Literal["dir","file","blk_dev","unusable"]
TMP_FILE_FLAG = "tmp_writing_file"


def form_path(pt: str|PathTypes)->Path:
    return Path(pt).resolve()
def is_formed_path(pt)->bool:
    if isinstance(pt, Path):
        if pt.is_absolute(): return True
    return False
def automatic_form_path(pt: str|PathTypes)->Path: return form_path(pt) if not is_formed_path(pt) else pt
def detect_pt(pt: str|PathTypes)->PathCategory:
    pt=automatic_form_path(pt)
    if pt.is_file(): return "file"
    if pt.is_dir():  return "dir"
    if pt.is_block_device(): return "blk_dev"
    return "unusable"

ifp=is_formed_path
afp=automatic_form_path


class Explorer:
    def __init__(self, pt: str|PathTypes):
        pt=afp(pt)
        self.path=pt
        self.category: PathCategory =detect_pt(pt)
    def cd(self, pt: str|PathTypes)->Self:
        self.path=afp(pt)
        self.category=detect_pt(pt)
        return self
    def list(self, file_only: bool = False, pt: str | PathTypes | None = None) -> list[Path]:
        root = afp(pt) if pt is not None else self.path
        cat = detect_pt(root) if pt is not None else self.category
        if cat != "dir":
            raise TypeError
        return [
            dirpath / name
            for dirpath, dirnames, filenames in root.walk()
            for name in (dirnames + filenames if not file_only else filenames)
        ]
    def mkdir(self, dirname: str, exist_ok: bool=False)->Self:
        (self.path/dirname).mkdir(exist_ok=exist_ok)
        return self
    def mkfile(self, filename: str, exist_ok: bool=False)->Self:
        (self.path/filename).touch(exist_ok=exist_ok)
        return self
    def rmfile(self, filename: str, missing_ok:bool=False)->Self:
        (self.path/filename).unlink(missing_ok=missing_ok)
        return self
    def rmdir(self, dirname: str, r: bool = False)->Self:
        target = self.path / dirname
        if not target.exists(): raise FileNotFoundError(target)
        if not target.is_dir(): raise NotADirectoryError(target)
        if not r: target.rmdir(); return self
        entries = self.list(target)
        entries.sort(key=lambda p: (len(p.parts), not p.is_dir()), reverse=True)
        for p in entries:
            if p.is_symlink() or p.is_file(): self.rmfile(p.relative_to(self.path)) 
            elif p.is_dir(): p.rmdir()
        target.rmdir()
        return self
    def rename(self, name: str, orig: str|None=None,*, missing_ok: bool=False, double_err: bool=True)->Self:
        """if self.path points a file, change it's name to `name`; if self.path points a dir, search `orig` under it and rename it"""
        try:
            if self.category=="file":
                new_target=afp(self.path.parent)/name
                self.path.rename(new_target)
                self.cd(new_target)
            elif self.category=="dir":
                _l = self.list()
                old_target=afp(self.path/orig)
                new_target=afp(self.path/name)
                if not old_target in _l: 
                    if missing_ok: return self
                    raise FileNotFoundError("Cannot find original file or dir.")
                old_target.rename(new_target)
            else:
                raise RuntimeError("Cannot rename because of self.path's category")
        except FileExistsError as e:
            if double_err: raise e
        return self
            


class FileMan:
    readonly: bool = False
    no_permission: bool = False
    @staticmethod
    def not_permits_err(reason: Literal["cls", "unreachable"], pt_string: str|None = None):
        prompt = f"we cannot solve {f"this path: {pt_string}." if pt_string else "path"}"
        raise PermissionError(("Because of Class setting, " if reason=="cls" else "Because we cannot reach due to not enough permission, ")+prompt) # because no looping-import, cannot use logger's error system

    @classmethod
    def _prepare(cls, pt: PathTypes|str)->tuple[Path, PathCategory]:
        _p = (afp(pt), str(pt))
        if cls.no_permission:
            FileMan.not_permits_err("cls", _p[1])
        _d = detect_pt(pt)
        if _d=="unusable":
            FileMan.not_permits_err("unreachable", _p[1])
        return (_p[0], _d)

    @classmethod
    def read(cls, 
             pt: PathTypes|str, 
             content_type: Literal["text", "byte"], 
             start: int|None=None, end:int|None=None,  # 0 based, not included end-index char, end accepts "-1"
             encoding: str|None=None
             )->str|bytes:
        """Meanings of para `start` and `end` may change with `content_type` 
        While content_type='text', `start` and `end` control which char the return of read() of `pt` starts and ends 
            ( tip: you should pass a valid encoding value while you're reading a file with text-type)
        While content_type='byte', these two para control which bytes will the return starts and ends.
        """
        def _raise_negative_n_err(): raise ValueError("An index cannot be negative.") # to cut self-repeat
        if start: 
            if npn(start): _raise_negative_n_err() # npn: not a positive num
        if end: 
            if npn(end+1): _raise_negative_n_err()
        if start and end:
            if end==-1 and end < start: raise ValueError("End index cannot be less than start index.")
            if end == start: return ""
        pt, _t = FileMan._prepare(pt)
        if _t != "file":
            raise FileNotFoundError(f"Given path doesn't point to a file, path: {pt}")
        if content_type=="text":
            if not encoding:
                raise ValueError("When reading a text-type file, cannot pass encoding with None value.")
            with open(pt, mode="r", encoding=encoding) as f:
                t=f.read()
            return t[(start if start else 0):(end if end is not None and end != -1 else None)]
        else:
            with open(pt, mode="rb") as f:
                if not (start or end): return f.read()
                f.seek(start)
                return f.read(end-start)

    @classmethod
    def write(cls,
              pt: PathTypes|str, 
              content: str|bytes,
              content_type: Literal["text", "byte"],
              position: int=-1,  # char index in "text"(like: position points (...)"c"(...), add after "c"), bytes position in "byte"; accept negative; 0 based
              encoding: str|None=None,
              )->str|None:
        pt, _t = FileMan._prepare(pt)
 
        if content_type == "text":
            if not isinstance(content, str): raise TypeError("Invalid type of content - need bytes")
            if position==-1:
                with open(pt, mode="a", encoding=encoding) as f: f.write(content)
                return 
            else:
                _c=FileMan.read(pt, "text", encoding=encoding)
                new=_c[:position]+content+_c[position:]  # i dont think i can write safety by byte-cursor
                tmp=f"{TMP_FILE_FLAG}-{randint(0,1000000000000)}.json"
                exp=Explorer(pt.parent) # dir obj
                try:
                    exp.mkfile(tmp)
                except FileExistsError as e:
                    raise RuntimeError("Crazy! How lucky you are! Try again later because there are same name (random-name) tmp file.")
                with open(exp.path/tmp, mode="w", encoding=encoding) as f: f.write(new)
                exp.rmfile(pt.parts[-1]).rename(pt.parts[-1], tmp)
                return 
        else:
            if not isinstance(content, bytes): raise TypeError("Invalid type of content - need str")
            if position==-1:
                with open(pt, mode="ab") as f: f.write(content); return
            else:
                with open(pt, mode="ab") as f:
                    f.seek(position)
                    f.write(content)
                return

                


                
if __name__ == "__main__":
    def test():
        print(FileMan.read("/home/serge/code/OaiPortal/.tmp/txt",content_type="text", encoding="utf-8"))
        print(FileMan.write("/home/serge/code/OaiPortal/.tmp/txt", 'abc\nanc\naoc', 'text', encoding='utf-8'))
        print("after write\n---")
        print(FileMan.read("/home/serge/code/OaiPortal/.tmp/txt",content_type="text", encoding="utf-8"))
    test()