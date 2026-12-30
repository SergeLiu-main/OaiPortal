"""
Doc:
    In This File, for (start_index, end_index), if end_index is None, 
    **It Will Regard As Requiring Full Content**


    func: form_index(...)->tuple[int,int]
    func: rand_id()->int
    func: form_path(...)->Path
    func: is_formed_path(...)->bool
    func: automatic_form_path(...)->bool
    func: detect_pt(...)->Literal[str, str, ...]
    stub: OwnedDirMan
    stub: OwnedFileMan
    class: _FileMan:
        static_method: not_permits_err(...)->None
        cls_method: _prepare(...)->tuple
        cls_method: _read(...)->str|bytes
        cls_method: _write(...)->None
    class Explorer:
        __init__()
        instance_method: _refuse_in_editor()->None
        instance_method: automatic_transf_pt(...)->Path
        instance_method: owned_dir_man_factory(...)->OwnedDirMan(_FileMan)
            hidden_class OwnedDirMan:
                __init__()
                instance_method transf_pt(...)->Path
                instance_method lock_checker(...)->None
                ...
        instance_method: owned_file_man_factory(...)->OwnedFileMan(_FileMan)
            hidden_class OwnedFileMan:
                __init__()
                instance_method _automatic_init_lockfile()->None
                instance_method _automatic_clear_lockfile()->None
                ...
        __enter__()
        __exit__()
        __getattr__() # self.file_man
        instance_method cd(...)->Self
        instance_method list(...)->list[Path]
        instance_methods mkdir(...), mkfile(...), mkself(...), rmdir(...), rmfile(...), rmself(...)
    class FileMan(_FileMan):
        # some opened api

---

Writer: Serge
"""

from __future__ import annotations

from os.path import join
from pathlib import Path, PosixPath, PurePath, PurePosixPath, PureWindowsPath
from os import PathLike, sep, replace
from typing import Callable, Literal, Self, get_args
from json import JSONDecodeError, dumps, loads
from random import randint
from functools import lru_cache

from oai_portal.utils.num_utils import npn

PathTypes = Path|PosixPath|PurePath|PurePosixPath|PureWindowsPath|PathLike
PathCategory = Literal["dir","file","blk_dev","unusable"]
path_categories = get_args(PathCategory)
TMP_FILE_FLAG = "tmp_writing_file"
SIMILARITY_DEFENSE_LEN = 24
EXPLORER_DIR_LOCK_FLAG = ".explorer_locked"
EXPLORER_FILE_LOCK_FLAG = EXPLORER_DIR_LOCK_FLAG+".json"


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



class _FileMan:
    readonly: bool = False
    no_permission: bool = False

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
    def _read(cls, 
             pt: PathTypes|str, 
             content_type: Literal["text", "byte"], 
             start: int|None=None, end:int|None=None,  # 0 based, not included end-index char, end=None is full from start to end
             encoding: str|None=None
             )->str|bytes:
        """Meanings of para `start` and `end` may change with `content_type` 
        While content_type='text', `start` and `end` control which char the return of read() of `pt` starts and ends 
            ( tip: you should pass a valid encoding value while you're reading a file with text-type)
        While content_type='byte', these two para control which bytes will the return starts and ends.
        """
        if start or end: 
            if end == start: return ""

        pt, _t = cls._prepare(pt)
        if _t != "file":
            raise FileNotFoundError(f"Given path doesn't point to a file, path: {pt}")
        if content_type=="text":
            if not encoding:
                raise ValueError("When reading a text-type file, cannot pass encoding with None value.")
            with open(pt, mode="r", encoding=encoding) as f:
                t=f.read()
            return t[(start if start else 0):(end if end else None)]
        else:
            with open(pt, mode="rb") as f:
                if not (start or end): return f.read()
                start=0 if start is None else start; end = 0 if end==None else end
                f.seek(start)
                return f.read(end-start)

    @classmethod
    def _write(cls,
              pt: PathTypes|str, 
              content: str|bytes,
              content_type: Literal["text", "byte"],
              position: int=-1,  # char index in "text"(like: position points (...)"c"(...), add after "c"), bytes position in "byte"; accept negative; 0 based
              encoding: str|None=None,
              )->None:
        pt, _t = _FileMan._prepare(pt)
        if content_type == "text":
            if not isinstance(content, str): raise TypeError("Invalid type of content - need str")
            if position==-1:
                with open(pt, mode="a", encoding=encoding) as f: f.write(content)
                return 
            else:
                _c=str(_FileMan._read(pt, "text", encoding=encoding))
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


class OwnedDirMan(_FileMan):  # stub
    lock_file_missed_err=FileNotFoundError("Cannot find lock file.")
    not_my_lock_err=ValueError("Found lock file not belongs this instance.")
    def __init__(self):
        self.lock_file: Path
        self.lock_id: int
        self.super_self: Explorer
    def transf_pt(self, pt:PathTypes|str)->Path: ...
    def lock_checker(self, pt: PathTypes|str)->None: ...
    def write(self,pt: PathTypes|str, content: str|bytes,content_type: Literal["text", "byte"],
              position: int=-1,encoding: str|None=None,*,_write_rand_id : bool=False)->None: ...
    def read(self,pt: PathTypes|str, content_type: Literal["text", "byte"], 
             start: int|None=None, end:int|None=None,encoding: str|None=None)->str|bytes: ...
    def __enter__(self)->OwnedDirMan: ...
    def __exit__(self, exc_type, exc_val, exc_tb): ...


class OwnedFileMan(_FileMan):
    lock_miss_err=RuntimeError("Cannot find lock in lock file.")
    def _automatic_init_lockfile(self): ...
    def _automatic_clear_lockfile(self, missing_ok:bool=True): ...
    def __init__(self):
        self.lock_file: Path
        self.lock_id: int
        self.file: Path
        self.super_self: Explorer
    def _check_lock(self)->tuple[Literal[-1,1], None]|tuple[Literal[0], dict]: ...    
    def mk_lock(self): ...
    def rm_lock(self): ...
    def __enter__(self)->OwnedFileMan: ...
    def _prefix(self, func: Callable, *args): ...
    def write(self, content: str|bytes, content_type: Literal["text", "byte"], 
              position: int=-1, encoding: str|None=None)->None: ...
    def read(self, content_type: Literal["text", "byte"], 
             start: int|None=None, end:int|None=None,encoding: str|None=None)->str|bytes: ...
    def __exit__(self, exc_type, exc_val, exc_tb): ...


class DirLockedError(RuntimeError):
    pass
class FileLockedError(RuntimeError):
    pass
class DirLockMissedAfterCreatedError(RuntimeError):
    pass
class FileLockMissedAfterCreatedError(RuntimeError):
    pass


class Explorer:
    parent_flag=".."
    self_flag="."

    def __init__(self, pt: str|PathTypes|Explorer):
        pt=afp(pt) if not isinstance(pt, Explorer) else pt.path
        self.path=pt
        self.category: PathCategory =detect_pt(pt)
        self._instance_id=rand_id()
        self._lock_id: int|None=None
        self._in_editor: bool=False
        self._entered: bool=False
    
    def _refuse_in_editor(self):
        if self._in_editor: raise RuntimeError("Instance is unavailable because you are using file_man.")
    
    def flush_category(self):
        self.category=detect_pt(self.path)

    def afp(self, pt: PathTypes|str|Explorer)->Path:
        # for explorer
        if isinstance(pt, Explorer):
            return pt.path
        # for dir instance
        if sep not in str(pt):
            _p=(self.path/pt)
            if _p.exists():
                return _p
        # for pathType
        if isinstance(pt, (PosixPath, Path, PurePath)):
            return Path(pt)
        pt=str(pt)
        # prepare
        if self.parent_flag in pt or self.self_flag in pt:
            if sep not in pt: # like '.', '..' (valid local-path like '..file', '.dir' are detected)
                return self.path if pt==self.self_flag else self.path.parent
            else:
                return Path(pt).resolve()
        return Path(pt)
        

    @lru_cache(maxsize=10)
    def owned_dir_man_factory(self)->OwnedDirMan:
        super_self=self
        class OwnedDirMan(_FileMan):
            lock_file_missed_err=FileNotFoundError("Cannot find lock file.")
            not_my_lock_err=ValueError("Found lock file not belongs this instance.")

            def __init__(self): # for passing a instance
                self.lock_file=afp(super_self.path/EXPLORER_DIR_LOCK_FLAG)
                super_self._lock_id=rand_id()
                self.lock_id=super_self._lock_id
                self.super_self=super_self
            
            def transf_pt(self, pt:PathTypes|str)->Path:
                return self.super_self.afp(pt)

            def lock_checker(self, pt: PathTypes|str)->None:  # this func does not transform path
                if pt not in self.super_self.list(file_only=True):
                    raise FileNotFoundError("Cannot find writing file under dir instance of Explorer")
                if not self.lock_file.exists():
                    raise DirLockMissedAfterCreatedError("Owned lock missed.")
                with open(self.lock_file, encoding='utf-8', mode='r') as f:
                    if str(self.lock_id) != f.read(): raise DirLockedError("This dir has been locked by another script thread.")


            def write(self,
                      pt: PathTypes|str, 
                      content: str|bytes,
                      content_type: Literal["text", "byte"],
                      position: int=-1,
                      encoding: str|None=None,
                      *,
                      _write_rand_id : bool=False
                      )->None:
                pt=self.transf_pt(pt) 
                if not _write_rand_id:
                    self.lock_checker(pt)
                return self._write(pt, content, content_type, position, encoding)
            
            def read(self,
                     pt: PathTypes|str, 
                     content_type: Literal["text", "byte"], 
                     start: int|None=None, end:int|None=None,
                     encoding: str|None=None
                     )->str|bytes:
                pt=self.transf_pt(pt) 
                self.lock_checker(pt)
                return self._read(pt, content_type, start, end, encoding)
                

            def __enter__(self)->OwnedDirMan:
                super_self._in_editor=True
                if (self.lock_file).exists():
                    raise DirLockedError("this dir has been locked, try again later.")
                (self.lock_file).touch()
                self.write(self.lock_file, str(super_self._lock_id), "text", encoding="utf-8", _write_rand_id=True)
                self.super_self=super_self # idk why, but nothing bad, so leave
                return self # type: ignore

            def __exit__(self, exc_type, exc_val, exc_tb):
                super_self._in_editor=False
                self.lock_file.unlink()
                if exc_val is not None:
                    raise exc_val
                return
        return OwnedDirMan() # type: ignore
    
    @lru_cache(maxsize=10)
    def owned_file_man_factory(self)->OwnedFileMan:
        super_self=self
        class OwnedFileMan(_FileMan):
            lock_miss_err=RuntimeError("Cannot find lock in lock file.")
            def _automatic_init_lockfile(self):  # only init in __init__() and __enter__()
                if not self.lock_file.exists():
                    self.lock_file.touch()
            def _automatic_clear_lockfile(self, missing_ok:bool=True): # only clean in __exit__()
                if self.lock_file.exists():
                    has_content=bool(loads(_FileMan._read(self.lock_file, "text", encoding="utf-8")))
                    if not has_content:
                        self.lock_file.unlink()
                if not missing_ok:
                    raise FileNotFoundError("Doesn't detected lockfile.")
            
            def __init__(self):
                self.lock_file=afp(super_self.path.parent/EXPLORER_FILE_LOCK_FLAG)
                super_self._lock_id=rand_id()
                self.lock_id=super_self._lock_id
                self.file=super_self.path
                self.super_self=super_self
                self._automatic_init_lockfile()
            
            # won't check exist possibility
            def _check_lock(self)->tuple[Literal[-1,1], None]|tuple[Literal[0], dict]: # -1: file not in locks, 0: holding file, 1: lock_id wrong
                try:
                    lock_dict: dict = loads(_FileMan._read(self.lock_file, "text", encoding="utf-8"))
                except JSONDecodeError:
                    lock_dict = {}
                if str(self.file) not in lock_dict.keys():
                    return (-1, None)
                elif str(self.lock_id) != lock_dict.get(str(self.file)):
                    return (1, None)
                else:
                    return (0, lock_dict)

            
            def mk_lock(self):
                if self.lock_file.exists():
                    v=self._check_lock()[0]
                    if v == -1:
                        _FileMan._write(self.lock_file, dumps({str(self.file): str(self.lock_id)}), "text", encoding="utf-8")
                        return
                    elif v == 1:
                        raise FileLockedError("File lock id doesn't pair.")
                    raise FileLockedError("File locked, cannot lock again.")
                else:
                    raise FileNotFoundError("No lockfile detected.")

            def rm_lock(self):
                if not self.lock_file.exists(): raise FileNotFoundError("No lockfile detected.")
                lock=self._check_lock()
                if lock[0] == 0:
                    lock[1].pop(str(self.file))
                    tmp=afp(str(self.lock_file)+".tmp")
                    tmp.touch()
                    _FileMan._write(tmp, dumps(lock[1]), "text", encoding="utf-8")
                    replace(tmp, self.lock_file)
                    return
                elif lock[0] == -1:
                    raise self.lock_miss_err
                else:
                    raise FileLockMissedAfterCreatedError("Detected id not match wrote id.")
            
            def __enter__(self)->OwnedFileMan:
                super_self._in_editor=True
                self._automatic_init_lockfile()
                self.mk_lock()
                self.super_self=super_self
                return self # type: ignore
            
            def _prefix(self, func: Callable, *args):
                v=self._check_lock()[0]
                if v == 0:
                    return func(*args)
                if v == 1:
                    raise FileLockMissedAfterCreatedError("Cannot detect id that matches wrote id.")
                else:
                    raise RuntimeError("No match lock detected, cannot write file without lock.")

            def write(self, 
                      content: str|bytes,
                      content_type: Literal["text", "byte"],
                      position: int=-1,
                      encoding: str|None=None,
                      )->None:
                return self._prefix(_FileMan._write, self.file, content, content_type, position, encoding)
            
            def read(self,
                     content_type: Literal["text", "byte"], 
                     start: int|None=None, end:int|None=None,
                     encoding: str|None=None
                     )->str|bytes:
                return self._prefix(_FileMan._read, self.file, content_type, start, end, encoding)

            def __exit__(self, exc_type, exc_val, exc_tb):
                self.rm_lock()
                self._automatic_clear_lockfile()
                super_self._in_editor=False
                if exc_val is not None:
                    raise exc_val
                return
        return OwnedFileMan() # type: ignore

    def __enter__(self):
        self._entered=True
        self.flush_category()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb): 
        self._entered=False
        if exc_val is not None:
            raise exc_val
        self.flush_category()
        return

    def __getattr__(
        self,
        name: str
        ):
        match name:
            case "file_man":
                if self.category=="file":
                    return self.owned_file_man_factory()
                elif self.category=="dir":
                    return self.owned_dir_man_factory()
                else:
                    raise TypeError("Unusable type to create file_man.")

    def __hash__(self) -> int:
        self.flush_category()
        return hash(str(hash(self.path)*hash(self.category)-self._instance_id))
    
    def __eq__(self, value: object, /) -> bool:
        return hash(self) == hash(value)

    def __truediv__(self, value: Explorer|Path|PathTypes|str)->Explorer:
        pt=self.afp(value)
        return Explorer(self.path/pt)

    def __str__(self) -> str:
        return str(self.path)
    
    def __repr__(self) -> str:
        self.flush_category()
        return "Explorer: {"+f"\n path: {self.path},\n category: {self.category},\n instance_id: {self._instance_id}\n"+"}"

    def cd(self, pt: str|PathTypes)->Self:
        self._refuse_in_editor()
        self.path=self.afp(pt)
        self.flush_category()
        return self

    def list(self, file_only: bool = False, pt: str | PathTypes | None = None) -> list[Path]:
        # self._refuse_in_editor() # disable because not write operation
        root = self.afp(pt) if pt is not None else self.path
        cat = detect_pt(root) if pt is not None else self.category
        if cat != "dir":
            raise TypeError("list() only can be used by dir instance")
        return [
            dirpath / name
            for dirpath, dirnames, filenames in root.walk()
            for name in (dirnames + filenames if not file_only else filenames)
        ]

    def mkdir(self, dirname: str, exist_ok: bool=False)->Self:
        # self._refuse_in_editor() # disable because don't change self
        if self.category != "dir": raise TypeError("mkdir() is a dir-usage func.")
        (self.path/dirname).mkdir(exist_ok=exist_ok)
        return self

    def mkfile(self, filename: str, exist_ok: bool=False)->Self:
        # self._refuse_in_editor() # disable because don't change self
        if self.category != "dir": raise TypeError("mkfile() is a dir-usage func.")
        (self.path/filename).touch(exist_ok=exist_ok)
        return self

    def rmfile(self, filename: str, missing_ok:bool=False)->Self:
        # self._refuse_in_editor() # disable because don't change self
        if self.category != "dir": raise TypeError("rmfile() is a dir-usage func.")
        (self.path/filename).unlink(missing_ok=missing_ok)
        return self

    def rmdir(self, dirname: str|None, missing_ok: bool = False, *, r: bool = False)->Self:       
        # self._refuse_in_editor() # disable because don't change self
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
            if p.is_symlink() or p.is_file(): p.unlink()
            elif p.is_dir(): p.rmdir()
        target.rmdir()
        return self

    def rmself(self, missing_ok:bool=False)->Self:
        self._refuse_in_editor()
        match self.category:
            case "file":
                self.path.unlink(missing_ok=missing_ok)
            case "dir":
                self.rmdir(None, r=True, missing_ok=missing_ok)
            case _:raise TypeError("this self.path is undeletable category.")
        self.flush_category()
        return self

    def mkself(self, 
               category: Literal["file", "dir"], 
               override: bool=False,
               exist_ok: bool=False,
               * , 
               parentless_ok: bool=False)->Self:
        self._refuse_in_editor()
        if self.category != "unusable":
            if not override:
                if exist_ok: return self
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
        self.flush_category()
        return self

    def absolute_mk(self, pt: PathTypes|str|Explorer, category: Literal["file", "dir"], exist_ok: bool=False)->Self:
        pt=self.afp(pt)
        if category=="file":
            pt.touch(exist_ok=exist_ok)
        else:
            pt.mkdir(exist_ok=exist_ok)
        if self.path == pt:
            self.category=category # but recommend to use mkself
        return self
    
    def absolute_rm(self, pt: PathTypes|str|Explorer, missing_ok: bool=False, *, r:bool=False)->Self:
        pt=self.afp(pt)
        match detect_pt(pt):
            case "file":
                pt.unlink()
            case "dir":
                self.__class__(pt).rmdir(None, missing_ok, r=r)
            case _:
                if missing_ok:
                    return self
                class PathInvalidError(FileNotFoundError): pass
                raise PathInvalidError("Path not invalid for deleting")
        self.flush_category()
        return self
        
    def rename(self, name: str, orig: str|None=None, missing_ok: bool=False, double_ok: bool=True)->Self:
        """if self.path points a file, change it's name to `name`; if self.path points a dir, search `orig` under it and rename it"""
        self._refuse_in_editor() # enable because might change locking file
        try:
            if self.category=="file":
                new_target=self.afp(self.path.parent)/name
                self.path.rename(new_target)
                self.cd(new_target)
            elif self.category=="dir":
                if orig is None: 
                    raise ValueError("orig cannot be None when renaming objects under dir.")
                old_target=self.afp(self.path/orig)
                new_target=self.afp(self.path/name)
                if not old_target.exists():
                    if missing_ok: return self
                    raise FileNotFoundError("Cannot find original file or dir.")
                old_target.rename(new_target)
            else:
                raise RuntimeError("Cannot rename because of self.path's category")
        except FileExistsError as e:
            if double_ok: raise e
        self.flush_category()
        return self


class FileMan(_FileMan):
    @staticmethod
    def _path(pt: PathTypes|Explorer|str)->PathTypes|str:
        return pt if not isinstance(pt,Explorer) else pt.path
    @staticmethod
    def read( pt: PathTypes|Explorer|str, 
              content_type: Literal["text", "byte"], 
              start: int|None=None, end:int|None=None,
              encoding: str|None="utf-8"
              )->str|bytes:
        return FileMan._read(FileMan._path(pt), content_type, start, end, encoding)
    @staticmethod
    def write(pt: PathTypes|Explorer|str, 
              content: str|bytes,
              content_type: Literal["text", "byte"],
              position: int=-1,
              encoding: str|None=None
              )->None:
        return FileMan._write(FileMan._path(pt), content, content_type, position, encoding)
    @staticmethod
    def readline(pt: PathTypes|Explorer|str,
                 line_index: int|tuple[int, int|None]=(0,None),
                 encoding: str|None="utf-8"
                 )->list[str]:
        """
        default equal to read(..., "text", ...).
        only use with text-type file,
        return [line_content] if isinstance(line_index, int), won't keep end("\\n", "\\r\\n")"""
        content: list[str]=FileMan.read(pt, "text", encoding=encoding).splitlines() # type: ignore
        if isinstance(line_index, int): return [content[line_index]]
        return content[line_index[0]:line_index[1]]


 
if __name__ == "__main__":
    def builtin_smoke_test():
        sep='\n\n'
        rand_id_str=str(rand_id())
        exp=Explorer(__file__)
        print("initialed, "+repr(exp)+sep)

        exp.cd("..")
        print("cd .., "+repr(exp)+sep)

        tmp_dir=".tmp"+rand_id_str
        exp.mkdir(tmp_dir)
        p=exp/tmp_dir/"test"
        exp.absolute_mk(p, "file")
        # that's stupid
        exp.absolute_rm(p)
        p.mkself("file")
        with p.file_man as man: # type: ignore
            man: OwnedFileMan
            man.write("Hello", "text", encoding="utf-8")
            print(f"lock id: {man.lock_id}"+sep)
        
        exp.cd(tmp_dir)
        print("cd tmp, "+repr(exp)+sep)

        with exp.file_man as newman: # type: ignore
            newman: OwnedDirMan
            _t=newman.read("test", "text", encoding="utf-8")
            print(f"from test file: \"{_t}\""+sep)

        exp.rmself()
        print("self removed: "+repr(exp)+sep)
        
        try:
            print(exp.list())
        except TypeError:
            print("finish")

    builtin_smoke_test()