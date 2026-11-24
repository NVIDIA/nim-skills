#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Shared helpers for the nim-select scripts: `import ns_common as ns`.

Holds the JSON output contract (one object on stdout), the exit codes, the error that library code
raises for a script to report, the JSON files of --out and of the list's cache (written only in a
folder no other user can change, and read back only when no other user could have changed them),
the one way the scripts open a URL (open_url: no redirect is followed, so a request goes only to
the host it names) and small parsers. Stdlib only. Run directly, it prints a notice: it has no
command of its own.
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import json
import os
import re
import shlex
import stat
import struct
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any, NoReturn

EXIT_OK, EXIT_INPUT, EXIT_PRECONDITION, EXIT_EXTERNAL, EXIT_REFUSED = 0, 2, 3, 4, 5


def error(code: str, message: str, fix: str) -> dict[str, str]:
    """One entry of the `errors` list."""
    return {"code": code, "message": message, "fix": fix}


class ScriptError(Exception):
    """An error a script reports as one `errors` entry, with the exit code to use."""

    def __init__(
        self,
        code: str,
        message: str,
        fix: str,
        exit_code: int = EXIT_INPUT,
        facts: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.fix = fix
        self.exit_code = exit_code
        self.facts: dict[str, Any] = facts or {}

    def as_error(self) -> dict[str, str]:
        return error(self.code, self.message, self.fix)


def log(message: str) -> None:
    """Progress and diagnostics go to stderr; stdout carries only the JSON object."""
    print(message, file=sys.stderr)


def emit(
    ok: bool,
    state: str,
    next_: str,
    facts: dict[str, Any] | None = None,
    errors: list[dict[str, str]] | None = None,
    code: int | None = None,
) -> NoReturn:
    """Print the one JSON object of the script-output contract and exit."""
    payload = {
        "ok": ok,
        "state": state,
        "next": next_,
        "facts": facts or {},
        "errors": errors or [],
    }
    sys.stdout.write(json.dumps(payload, sort_keys=True) + "\n")
    sys.stdout.flush()
    raise SystemExit(code if code is not None else (EXIT_OK if ok else EXIT_INPUT))


NOT_UTF8_FIX = (
    "Pass the file a nim-select command wrote with --out, or save the file as UTF-8 (Windows "
    "PowerShell's > and Out-File write UTF-16: use Set-Content -Encoding utf8)"
)


def load_json_file(path: Path, code: str = "bad_input") -> Any:
    """Read a JSON file (a leading ~ is the home folder; UTF-8, with or without a byte order
    mark), or raise a ScriptError (exit 2) that names the file: one that cannot be read, is not
    UTF-8 text (UTF-16, as Windows PowerShell's > writes it) or is not JSON."""
    try:
        return json.loads(path.expanduser().read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise ScriptError(
            code, f"cannot read {path}: {exc.strerror}", f"Pass a readable file: {path}"
        ) from exc
    except UnicodeDecodeError as exc:
        raise ScriptError(
            code,
            f"{path} is not UTF-8 text (byte {exc.start}: {exc.reason}); a UTF-16 file cannot be "
            "read",
            NOT_UTF8_FIX,
        ) from exc
    except json.JSONDecodeError as exc:
        raise ScriptError(
            code,
            f"{path}:{exc.lineno}: not valid JSON ({exc.msg})",
            "Pass the file a nim-select command wrote with --out",
        ) from exc
    except (ValueError, RecursionError) as exc:  # a number too long, or nesting too deep
        raise ScriptError(
            code,
            f"{path}: not valid JSON ({type(exc).__name__}: {str(exc)[:200]})",
            "Pass the file a nim-select command wrote with --out",
        ) from exc


NSSWITCH = Path("/etc/nsswitch.conf")
LISTED_SOURCES = {"files", "systemd"}  # account sources that list all their accounts


def accounts_all_listed() -> bool:
    """True when /etc/nsswitch.conf takes the accounts and the groups only from sources that list
    all of theirs: the local files and systemd. A directory service (sss, ldap, winbind) need not
    list its accounts, so the account list can hold the user yet leave out another account of the
    same primary group. `compat` is not trusted either: it reads the local files but hands their
    `+` entries to another source (passwd_compat or group_compat, NIS when they are unset), which
    need not list its accounts. No file, or no line for them, is not known."""
    try:
        text = NSSWITCH.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    sources: dict[str, set[str]] = {}
    for line in text.splitlines():
        database, colon, rest = line.split("#", 1)[0].partition(":")
        if colon:  # the [STATUS=action] items are not sources
            sources[database.strip()] = set(re.sub(r"\[[^]]*\]", " ", rest).split())
    return all(
        bool(sources.get(database)) and sources[database] <= LISTED_SOURCES
        for database in ("passwd", "group")
    )


def private_group(uid: int, gid: int) -> bool:
    """True when the group `gid` is the private group of the user `uid`, as useradd makes one for
    each user: it has the user's name, lists no other member, and is the primary group of the
    user's account and of no other (the group's member list leaves out the accounts whose primary
    group it is, so the account list is read). There a umask of 002 makes the user's folders
    group-writable, yet no other user can write in them. A group that other users share (`staff`
    on macOS, `users`), or one that cannot be looked up, is not private. Nor is one when the
    account list may be partial: when the accounts or groups may come from a directory service,
    directly or through the `+` entries of `compat` (accounts_all_listed), or the list leaves out
    the user. It could leave out another account of the group too."""
    if not accounts_all_listed():
        return False
    try:
        import grp
        import pwd

        group, user = grp.getgrgid(gid), pwd.getpwuid(uid)
        if group.gr_name != user.pw_name or not set(group.gr_mem) <= {user.pw_name}:
            return False
        primary = {account.pw_uid for account in pwd.getpwall() if account.pw_gid == gid}
    except (ImportError, KeyError):
        return False
    return primary == {uid}


# The POSIX ACL of a folder as Linux gives it: a version, then entries (tag, permissions, id).
ACL_XATTR, ACL_VERSION = "system.posix_acl_access", 2
ACL_USER, ACL_GROUP, ACL_WRITE = 0x02, 0x08, 0x02  # a named user, a named group; w


def acl_lets_others_write(folder: Path, uid: int, own_group: int | None) -> bool:
    """True when the POSIX ACL of `folder` lets a user other than `uid` (root aside) or a group
    other than `own_group` write. With an ACL, the group bits of the mode show its mask, not the
    folder's group: after setfacl -m u:bob:rwx, a folder of the user's private group still looks
    writable by that group alone. A value that is no POSIX ACL counts as one that lets them.
    False when the folder has no ACL, or the system keeps none as this attribute (only Linux
    does: an ACL of another kind, as on macOS, is not read). Read without following a symlink."""
    getxattr = getattr(os, "getxattr", None)
    if getxattr is None:
        return False
    try:
        value = getxattr(folder, ACL_XATTR, follow_symlinks=False)
    except OSError as exc:
        if exc.errno in (errno.ENODATA, errno.ENOTSUP, errno.EOPNOTSUPP):
            return False  # no ACL, or a file system that keeps none
        raise
    if len(value) < 4 or (len(value) - 4) % 8 or struct.unpack_from("<I", value)[0] != ACL_VERSION:
        return True
    return any(
        perm & ACL_WRITE
        and ((tag == ACL_USER and who not in (uid, 0)) or (tag == ACL_GROUP and who != own_group))
        for tag, perm, who in struct.iter_unpack("<HHI", value[4:])
    )


def check_private(folder: Path) -> Path:
    """Raise ScriptError out_not_private when another user could replace a file written in
    `folder`: the folder, or one above it, belongs to another user (root aside), or other users
    can write in it (others, a group other than the user's private group, or a user or group its
    POSIX ACL names: acl_lets_others_write) and it has no sticky bit. A sticky folder such as
    /tmp lets no one replace a file of another user. For a folder of the user's, the fix names it
    and the chmod that leaves it writable by the user alone (with an ACL, chmod g-w takes w out of
    its mask); root, which owns the system folders, is sent to a folder of its own instead. Each
    folder is read as it is (lstat), never through a symlink: one that is no folder now changed
    after `resolve` (another user can swap a folder of theirs for a symlink to a folder of the
    user's) and is refused. So once the check passes, no other user can rename or replace a
    folder on the way, as far as the owners, the mode bits and a POSIX ACL show (an ACL of another
    kind, as on macOS, is not read). Return the folder checked, its symlinks resolved, to write
    in: a symlink on the way could change after the check. No check on a system without POSIX
    owners."""
    resolved = folder.resolve()
    if not hasattr(os, "getuid"):
        return resolved
    uid, gid = os.getuid(), os.getgid()
    own_group = gid if private_group(uid, gid) else None  # the one group that may write
    for part in (resolved, *resolved.parents):
        info = part.lstat()
        mode = info.st_mode
        shared = mode & stat.S_IWOTH or (
            mode & stat.S_IWGRP  # with an ACL: its mask
            and (info.st_gid != own_group or acl_lets_others_write(part, uid, own_group))
        )
        fix = "Pass --out a file in a folder of your own, such as ~/.cache/nim-select/"
        if not stat.S_ISDIR(mode):
            problem = "is no longer a folder (it changed during the check)"
        elif info.st_uid not in (uid, 0):
            problem = "belongs to another user"
        elif shared and not mode & stat.S_ISVTX:
            problem = "can be written by other users"
            # The user's own folder: the user can take that access away. Not as root: root owns
            # the system folders, and a group shares some of them on purpose (/var/local is
            # root:staff 2775 on Debian), so root keeps the fix above.
            if info.st_uid == uid != 0:
                who = "go" if mode & stat.S_IWOTH else "g"
                fix = (
                    f"Ask the user to run chmod {who}-w {shlex.quote(str(part))}, so that only "
                    "they can write in it, or pass --out a file in a folder only the user can "
                    "write"
                )
        else:
            continue
        raise ScriptError(
            "out_not_private",
            f"{part} {problem}, so another user could replace the file written in {folder}",
            fix,
        )
    return resolved


def make_folders(folder: Path) -> None:
    """Create `folder` and each missing folder above it, one level at a time from the top, each
    with mode 0700. Path.mkdir(parents=True) gives the folders above the last one 0777 less the
    umask: with a umask of 002 a new ~/.cache would be group-writable, which check_private
    refuses unless the group is the user's private group. A folder that exists is left as it
    is. OSError when one cannot be created."""
    missing: list[Path] = []
    while not folder.is_dir() and folder.parent != folder:
        missing.append(folder)
        folder = folder.parent
    for part in reversed(missing):
        try:
            part.mkdir(mode=0o700)
        except OSError:  # one made meanwhile is fine; EEXIST can come as EACCES or EROFS
            if not part.is_dir():
                raise


def write_json_file(path: Path, data: Any, compact: bool = False) -> None:
    """Write `data` as indented JSON (`compact`: on one line; a leading ~ in `path` is the home
    folder). Each missing folder on the way is created private (0700, make_folders); a folder
    that another user could change is refused (check_private), and the file is written in the
    folder checked. The JSON goes to a new temporary file (mode 0600) that then replaces `path`,
    so a symlink at `path` is replaced, never followed. OSError when the folder or the file cannot
    be written."""
    path = path.expanduser()
    folder = path.parent
    make_folders(folder)
    folder = check_private(folder)  # resolved; refused when another user can change a folder
    path = folder / path.name
    if compact:
        text = json.dumps(data, separators=(",", ":"), sort_keys=True) + "\n"
    else:
        text = json.dumps(data, indent=1, sort_keys=True) + "\n"
    handle, temporary = tempfile.mkstemp(dir=folder, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise


PRIVATE_FOLDER = "~/.cache/nim-select"  # the skill's own folder for its files
MAX_PRIVATE_FILE = 64_000_000  # bytes read of one private file


def full_path(path: str) -> str:
    """The absolute path of a file named on the command line (a leading ~ is the home folder)."""
    return str(Path(path).expanduser().resolve())


def private_folder() -> Path:
    """~/.cache/nim-select, the folder SKILL.md keeps the files in; the list keeps its cache here."""
    return Path(PRIVATE_FOLDER).expanduser()


def read_private_json(path: Path) -> tuple[Any, str | None]:
    """(JSON data, None) of a file write_json_file wrote; (None, None) when there is no file; and
    (None, why) when it is refused or cannot be used: a symlink, not a regular file, another user's,
    one that the group or others can write, in a folder another user could change (check_private),
    larger than MAX_PRIVATE_FILE, or not JSON. The file is opened without following a symlink, and
    the opened file must be the one checked."""
    path = path.expanduser()
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None, None
    except OSError as exc:
        return None, f"cannot read {path}: {exc.strerror}"
    if stat.S_ISLNK(info.st_mode):
        return None, f"{path} is a symlink"
    if not stat.S_ISREG(info.st_mode):
        return None, f"{path} is not a regular file"
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        return None, f"{path} belongs to another user"
    if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        return None, f"{path} can be written by other users"
    if info.st_size > MAX_PRIVATE_FILE:
        return None, f"{path} is larger than {MAX_PRIVATE_FILE:,} bytes"
    try:
        check_private(path.parent)
        handle = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except ScriptError as exc:
        return None, exc.message
    except OSError as exc:
        return None, f"cannot read {path}: {exc.strerror}"
    with os.fdopen(handle, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
            return None, f"{path} was replaced while it was read"
        raw = stream.read(MAX_PRIVATE_FILE + 1)
    try:
        return json.loads(raw.decode("utf-8")), None
    except (ValueError, RecursionError):  # not UTF-8, not JSON, a number too long, too deep
        return None, f"{path} is not valid JSON"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Follows no redirect. urllib then raises HTTPError with the 3xx status, which the caller
    reports: a redirect is a proxy or a portal answering, and following it would send the request
    to a host the scripts never name (references/security.md)."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def open_url(request: urllib.request.Request, timeout: float) -> Any:
    """Open `request` without following a redirect (a 3xx answer raises HTTPError). The proxy
    settings of the environment apply, as with urllib.request.urlopen."""
    return urllib.request.build_opener(NoRedirect).open(request, timeout=timeout)


_VERSION = re.compile(r"^\s*(\d+(?:\.\d+)*)")


def parse_version(text: object) -> tuple[int, ...] | None:
    """Leading dotted integers: '580.126.09' -> (580, 126, 9); None when there are none."""
    if not isinstance(text, str):
        return None
    match = _VERSION.match(text)
    if match is None:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def as_list(value: object) -> list[str]:
    """A field that may be absent, a string or a list of strings (the API may turn a string into a
    list later), as a list of non-empty strings."""
    if value is None:
        return []
    items = value if isinstance(value, list) else [value]
    return [item.strip() for item in items if isinstance(item, str) and item.strip()]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Shared helpers for the nim-select scripts; import it, do not run it.",
        epilog='Example: python3 -I "<SKILL_DIR>/scripts/ns_common.py" --help',
    )
    parser.parse_args(argv)
    emit(True, "library", "done", {"note": "import this module; it has no command of its own"})


if __name__ == "__main__":
    main()
