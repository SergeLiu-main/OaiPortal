from __future__ import annotations

from pathlib import Path, PosixPath, PurePath, PurePosixPath, PureWindowsPath
from os import PathLike
from typing import Any, Literal, Self, get_args
from json import dumps, loads
from random import randint

from oai_portal.utils.num_utils import npn

PathTypes = Path|PosixPath|PurePath|PurePosixPath|PureWindowsPath|PathLike
PathCategory = Literal["dir","file","blk_dev","unusable"]
path_categories = get_args(PathCategory)
TMP_FILE_FLAG = "tmp_writing_file"
SIMILARITY_DEFENSE_LEN = 24
EXPLORER_LOCK_FLAG = ".explorer_locked"

def rand_id()->int: return randint(10**SIMILARITY_DEFENSE_LEN, 10**(SIMILARITY_DEFENSE_LEN+1)-1)
def form_path(pt: str|PathTypes)->Path:
    return Path(pt).resolve()
def is_formed_path(pt)->bool:
    if isinstance(pt, Path):
        if pt.is_absolute(): return True
    return False
def automatic_form_path(pt: str|PathTypes)->Path: return form_path(pt) if not is_formed_path(pt) else pt # type: ignore
def detect_pt(pt: str|PathTypes)->PathCategory:
    pt=automatic_form_path(pt)
    if pt.is_file(): return "file"
    if pt.is_dir():  return "dir"
    if pt.is_block_device(): return "blk_dev"
    return "unusable"

ifp=is_formed_path
afp=automatic_form_path



class FileMan:
    readonly: bool = False
    no_permission: bool = False
    @staticmethod
    def _hook1_for_succeed():
        return
    @classmethod
    def _hook2_for_succeed(cls):
        return
    @staticmethod
    def _hook3_for_succeed():
        return
    @staticmethod
    def not_permits_err(reason: Literal["cls", "unreachable"], pt_string: str|None = None):
        prompt = f"we cannot solve {f"this path: {pt_string}." if pt_string else "path"}"
        raise PermissionError(("Because of Class setting, " if reason=="cls" else "Because we cannot reach , ")+prompt) # because no looping-import, cannot use logger's error system

    @classmethod
    def _prepare(cls, pt: PathTypes|str)->tuple[Path, PathCategory]:
        _p = (afp(pt), str(pt))
        if cls.no_permission:
            cls.not_permits_err("cls", _p[1])
        _d = detect_pt(pt)
        if _d=="unusable":
            cls.not_permits_err("unreachable", _p[1])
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
        cls._hook1_for_succeed()
        def _read(pt=pt, content_type=content_type, start=start, end=end, encoding=encoding):
            def _raise_negative_n_err(): raise ValueError("An index cannot be negative.") # to cut self-repeat
            if start: 
                if npn(start): _raise_negative_n_err() # npn: not a positive num
            if end: 
                if npn(end+1): _raise_negative_n_err()
            if start and end:
                if end==-1 and end < start: raise ValueError("End index cannot be less than start index.")
                if end == start: return ""
            pt, _t = cls._prepare(pt)
            if _t != "file":
                raise FileNotFoundError(f"Given path doesn't point to a file, path: {pt}")
            if content_type=="text":
                if not encoding:
                    raise ValueError("When reading a text-type file, cannot pass encoding with None value.")
                with open(pt, mode="r", encoding=encoding) as f:
                    t=f.read()
                return t[(start if start else 0):(end
                 if end is not None and end != -1 
                 else None)]
            else:
                with open(pt, mode="rb") as f:
                    if not (start or end): return f.read()
                    start=0 if start is None else start; end = 0 if end==None else end
                    f.seek(start)
                    return f.read(end-start)
        result=_read()
        cls._hook2_for_succeed()
        cls._hook3_for_succeed()
        return result

    @classmethod
    def write(cls,
              pt: PathTypes|str, 
              content: str|bytes,
              content_type: Literal["text", "byte"],
              position: int=-1,  # char index in "text"(like: position points (...)"c"(...), add after "c"), bytes position in "byte"; accept negative; 0 based
              encoding: str|None=None,
              )->None:
        cls._hook1_for_succeed()
        def _write(pt=pt, content=content, content_type=content_type, position=position, encoding=encoding):
            pt, _t = FileMan._prepare(pt)
            if content_type == "text":
                if not isinstance(content, str): raise TypeError("Invalid type of content - need str")
                if position==-1:
                    with open(pt, mode="a", encoding=encoding) as f: f.write(content)
                    return 
                else:
                    _c=str(FileMan.read(pt, "text", encoding=encoding))
                    new=_c[:position]+content+_c[position:]  # i dont think i can write safety by byte-cursor
                    tmp=f"{TMP_FILE_FLAG}-{rand_id()}.json"
                    p=Path(pt.parent) # dir obj
                    try:
                        (p/tmp).touch()
                    except FileExistsError as e:
                        raise RuntimeError("Crazy! How lucky you are! Try again later because there are same name (random-name) tmp file.")
                    with open(p/tmp, mode="w", encoding=encoding) as f: f.write(new)
                    pt.unlink()
                    (p/tmp).rename(pt)
                    return 
            else:
                if not isinstance(content, bytes): raise TypeError("Invalid type of content - need bytes")
                if position==-1:
                    with open(pt, mode="ab") as f: f.write(content); return
                else:
                    with open(pt, mode="ab") as f:
                        f.seek(position)
                        f.write(content)
                    return
        _write()
        cls._hook2_for_succeed()
        cls._hook3_for_succeed()
        return

                
class DirLockedError(RuntimeError):
    pass
class FileLockedError(RuntimeError):
    pass

class Explorer:

    def __init__(self, pt: str|PathTypes):
        pt=afp(pt)
        self.path=pt
        self.category: PathCategory =detect_pt(pt)
        self.file_man: Any=None
        self._lock_id: int|None=None
    
    def __enter__(self):
        super_self=self
        class OwnedDirMan(FileMan):
            lock_file_missed_err=FileNotFoundError("Cannot find lock file.")
            not_my_lock_err=ValueError("Found lock file not belongs this instance.")

            def __init__(self): # for passing a instance
                self.lock_file=afp(super_self.path/EXPLORER_LOCK_FLAG)

            @classmethod
            def _hook2_for_succeed(cls):
                lock_file=super_self.path/EXPLORER_LOCK_FLAG
                if not (lock_file).exists():
                    raise cls.lock_file_missed_err
                with open(lock_file, "r", encoding="utf-8") as f:
                    if f.read()!=str(super_self._lock_id):
                        raise cls.not_my_lock_err

            def __enter__(self)->OwnedDirMan:
                if (self.lock_file).exists():
                    raise DirLockedError("this dir has been locked, try again later.")
                (super_self.path.parent/EXPLORER_LOCK_FLAG).touch()
                super_self._lock_id=rand_id()
                self.write(self.lock_file, str(super_self._lock_id), "text", encoding="utf-8")
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                super_self.rmfile(EXPLORER_LOCK_FLAG)
                if exc_val is not None:
                    raise exc_val
                return
        class OwnedFileMan(FileMan):
            lock_miss_err=RuntimeError("Cannot find lock in lock file.")
            def __init__(self):
                if not self.lock_file.exists():
                    self.lock_file.touch()
                self.parent_dir=super_self.path.parent
                self.lock_file=afp(self.parent_dir/EXPLORER_LOCK_FLAG)
                super_self._lock_id=rand_id()
            
            @staticmethod
            def lock_exist()->bool:
                lock_f=FileMan.read(super_self.path.parent/EXPLORER_LOCK_FLAG, "text", encoding="utf-8")
                locks=lock_f.splitlines()
                if str(super_self._lock_id) in locks:
                    return True
                return False
            
            @staticmethod
            def mk_lock():
                if not OwnedFileMan.lock_exist:
                    OwnedFileMan.write(super_self.path.parent/EXPLORER_LOCK_FLAG, str(super_self._lock_id), "text", encoding="utf-8")
                    return
                raise ValueError("Same lock occurs, please try again later")

            @staticmethod
            def rm_lock():
                if OwnedFileMan.lock_exist:
                    locks=str(OwnedFileMan.read(super_self.path.parent/EXPLORER_LOCK_FLAG, "text", encoding="utf-8")).splitlines()
                    locks.remove(str(super_self._lock_id))
                    lock_f="\n".join(locks)
                    (super_self.path.parent/EXPLORER_LOCK_FLAG).unlink()
                    (super_self.path.parent/EXPLORER_LOCK_FLAG).touch()
                    OwnedFileMan.write(super_self.path.parent/EXPLORER_LOCK_FLAG, lock_f, "text", encoding="utf=8")
                    return
                raise OwnedFileMan.lock_miss_err
            
            @classmethod
            def _hook2_for_succeed(cls):
                if not cls.lock_exist():
                    raise cls.lock_miss_err
            
            def __enter__(self)->OwnedFileMan:
                if not self.lock_file.exists():
                    self.lock_file.touch()
                self.mk_lock()
                return self
            
            def writefile(self, content: str | bytes, content_type: Literal["text", "byte"],pt: PathTypes | str=super_self.path, position: int = -1, encoding: str | None = None) -> None:
                return self.write(pt, content, content_type, position, encoding)

            def __exit__(self, exc_type, exc_val, exc_tb):
                self.rm_lock()
                if exc_val is not None:
                    raise exc_val
                return

        if self.category == "dir":
            self.file_man=OwnedDirMan()
        elif self.category == "file":
            self.file_man=OwnedFileMan()
        else: raise ValueError("Cannot open file man with this instance")
        return self
    def __exit__(self, exc_type, exc_val, exc_tb): 
        if exc_val is not None:
            raise exc_val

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
        if self.category != "dir": raise TypeError("mkdir() is a dir-usage func.")
        (self.path/dirname).mkdir(exist_ok=exist_ok)
        return self

    def mkfile(self, filename: str, exist_ok: bool=False)->Self:
        if self.category != "dir": raise TypeError("mkfile() is a dir-usage func.")
        (self.path/filename).touch(exist_ok=exist_ok)
        return self

    def rmfile(self, filename: str, missing_ok:bool=False)->Self:
        if self.category != "dir": raise TypeError("rmfile() is a dir-usage func.")
        (self.path/filename).unlink(missing_ok=missing_ok)
        return self

    def rmdir(self, dirname: str|None, r: bool = False, missing_ok: bool = False)->Self:
        if self.category != "dir": raise TypeError("rmdir() is a dir-usage func.")
        target = (self.path / dirname) if dirname is not None else self.path
        if not target.exists(): 
            if missing_ok: 
                return self
            else:
                raise FileNotFoundError(target)
        if not target.is_dir(): raise NotADirectoryError(target)
        if not r: target.rmdir(); return self
        entries = self.list(pt=target)
        entries.sort(key=lambda p: (len(p.parts), not p.is_dir()), reverse=True)
        for p in entries:
            if p.is_symlink() or p.is_file(): self.rmfile(p.parts[-1]) 
            elif p.is_dir(): p.rmdir()
        target.rmdir()
        return self

    def rmself(self, missing_ok:bool=False)->Self:
        match self.category:
            case "file":
                self.path.unlink(missing_ok=missing_ok); return self
            case "dir":
                self.rmdir(None, r=True, missing_ok=missing_ok); return self
        raise TypeError("this self.path is undeletable category.")

    def mkself(self, category: Literal["file", "dir"], override: bool=False,* , parentless_ok: bool=False)->Self:
        if self.category != "unusable":
            if not override:
                raise FileExistsError("This path already pointed a valid object.")
            self.rmself()
        e=Explorer(self.path.parent)
        _target=self.path.parts[-1]
        if not e.path.exists():
            if parentless_ok:
                try:e.path.mkdir()
                except FileNotFoundError as e: raise FileNotFoundError(f"the super parent of the path: {self.path}, does not exist.") from e
            else:
                raise FileNotFoundError(f"the parent of the path: {self.path}, does not exist.")
        if category == "file":
            e.mkfile(_target)
        else:
            e.mkdir(_target)
        self.category=detect_pt(self.path)
        return self

    def rename(self, name: str, orig: str|None=None, missing_ok: bool=False, double_ok: bool=True)->Self:
        """if self.path points a file, change it's name to `name`; if self.path points a dir, search `orig` under it and rename it"""
        try:
            if self.category=="file":
                new_target=afp(self.path.parent)/name
                self.path.rename(new_target)
                self.cd(new_target)
            elif self.category=="dir":
                _l = self.list()
                if orig is None: 
                    raise ValueError("orig cannot be None when renaming objects under dir.")
                old_target=afp(self.path/orig)
                new_target=afp(self.path/name)
                if not old_target in _l: 
                    if missing_ok: return self
                    raise FileNotFoundError("Cannot find original file or dir.")
                old_target.rename(new_target)
            else:
                raise RuntimeError("Cannot rename because of self.path's category")
        except FileExistsError as e:
            if double_ok: raise e
        return self
            

                
if __name__ == "__main__":
    def test():
        with Explorer("/home/serge/code/OaiPortal/.tmp/txt").mkself("dir",True) as d:
            d.mkfile("txt1").cd("txt1")
            with d.file_man as f:
                f.writefile("hello my file man", "text", encoding="utf-8")
    test()