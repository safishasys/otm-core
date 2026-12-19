"""Grant only nginx traversal and file reads for the migrated media tree."""
from ctypes import CDLL, c_char_p, c_void_p, c_int
from pathlib import Path
import os
assert Path.cwd() == Path("/opt/mapmytree/live")
acl = CDLL("libacl.so.1", use_errno=True)
acl.acl_from_text.argtypes = [c_char_p]
acl.acl_from_text.restype = c_void_p
acl.acl_set_file.argtypes = [c_char_p, c_int, c_void_p]
acl.acl_free.argtypes = [c_void_p]
root = Path("media")
for path in [root, *root.rglob("*")]:
    assert not path.is_symlink() and path.stat().st_uid == os.getuid()
    if path.is_dir():
        mode = b"u::rwx,u:101:--x,g::---,m::--x,o::---"
    else:
        assert path.is_file()
        mode = b"u::rw-,u:101:r--,g::---,m::r--,o::---"
    entry = acl.acl_from_text(mode)
    if not entry or acl.acl_set_file(os.fsencode(path),0x8000,entry):
        raise OSError("Failed to assign nginx media ACL")
    acl.acl_free(entry)
