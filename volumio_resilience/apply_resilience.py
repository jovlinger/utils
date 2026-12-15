#!/usr/bin/env python3
"""Apply the Volumio "external server failure must not freeze Volumio" patch.

Usage:
    apply_resilience.py [VOLUMIO_APP_ROOT]

VOLUMIO_APP_ROOT defaults to /volumio/app (the installed Volumio backend).

Each replacement is a (relative path, old text, new text) triple. The applier
is idempotent: a replacement whose new text is already present is skipped. If
neither old nor new text is found the applier fails, because that means the
upstream file drifted and the patch needs a human look.

Each touched file is backed up once to <file>.bak-resilience before the first
write.
"""

import os
import shutil
import sys
from typing import Dict, List, Sequence, Tuple

DEFAULT_ROOT: str = "/volumio/app"
BACKUP_SUFFIX: str = ".bak-resilience"

NETWORKFS_REL: str = "plugins/system_controller/networkfs/index.js"
MPD_REL: str = "plugins/music_service/mpd/index.js"

Patch = Tuple[str, str, str]

PATCHES: List[Patch] = [
    # 1a) NAS mounts: fail fast instead of the kernel default (timeo=600 is
    #     six minutes per retry). User-supplied options still win (appended last).
    (
        NETWORKFS_REL,
        """    if (options) {
      options = self.properQuote(options);
      fsopts = credentials + 'ro,dir_mode=0777,file_mode=0666,iocharset=utf8,noauto,soft,' + options;
    } else {
      fsopts = credentials + 'ro,dir_mode=0777,file_mode=0666,iocharset=utf8,noauto,soft';
    }
  } else { // nfs
    pointer = config.get('NasMounts.' + shareid + '.ip') + ':' + path;
    if (options) {
      options = self.properQuote(options);
      fsopts = 'ro,soft,noauto,' + options;
    } else {
      fsopts = 'ro,soft,noauto';
    }
  }""",
        """    var cifsDefaults = 'ro,dir_mode=0777,file_mode=0666,iocharset=utf8,noauto,soft';
    if (!options || options.indexOf('echo_interval=') === -1) {
      cifsDefaults += ',echo_interval=10';
    }
    if (options) {
      options = self.properQuote(options);
      fsopts = credentials + cifsDefaults + ',' + options;
    } else {
      fsopts = credentials + cifsDefaults;
    }
  } else { // nfs
    pointer = config.get('NasMounts.' + shareid + '.ip') + ':' + path;
    var nfsDefaults = 'ro,soft,noauto';
    if (!options || options.indexOf('timeo=') === -1) {
      nfsDefaults += ',timeo=15';
    }
    if (!options || options.indexOf('retrans=') === -1) {
      nfsDefaults += ',retrans=2';
    }
    if (!options || options.indexOf('retry=') === -1) {
      nfsDefaults += ',retry=0';
    }
    if (options) {
      options = self.properQuote(options);
      fsopts = nfsDefaults + ',' + options;
    } else {
      fsopts = nfsDefaults;
    }
  }""",
    ),
    # 1b) Do not call fs.existsSync() on a mountpoint of a dead remote share:
    #     access() on a hung NFS mount blocks the Node event loop.
    (
        NETWORKFS_REL,
        """  var mountpoint = '/mnt/NAS/' + mountid;
  var createDir = true;
  if (fs.existsSync(mountpoint)) {
    createDir = false;
  }""",
        """  var mountpoint = '/mnt/NAS/' + mountid;
  var createDir = true;
  if (mountutil.isMounted(mountpoint, false).mounted) {
    createDir = false;
  } else {
    try {
      if (fs.readdirSync('/mnt/NAS').indexOf(mountid) !== -1) {
        createDir = false;
      }
    } catch (e) {}
  }""",
    ),
    # 1c) Share size lookup: df on a hung mount must not hang listShares.
    (
        NETWORKFS_REL,
        "    var promise = libQ.ncall(exec, respShare, cmd).then(function (stdout) {",
        "    var promise = libQ.ncall(exec, respShare, cmd, {timeout: 3000}).then(function (stdout) {",
    ),
    # 2a) MPD client: reconnect on end/error instead of staying wedged on a
    #     dead socket (every browse then hangs forever).
    (
        MPD_REL,
        """ControllerMpd.prototype.mpdConnect = function () {
  var self = this;

  var nHost = self.config.get('nHost');
  var nPort = self.config.get('nPort');
  self.clientMpd = libMpd.connect({port: nPort, host: nHost});
};""",
        """ControllerMpd.prototype.mpdConnect = function () {
  var self = this;

  var nHost = self.config.get('nHost');
  var nPort = self.config.get('nPort');
  self.clientMpd = libMpd.connect({port: nPort, host: nHost});
  self._mpdReconnecting = false;
  var scheduleReconnect = function (reason) {
    if (self._mpdReconnecting) return;
    self._mpdReconnecting = true;
    self.logger.error('MPD client disconnected (' + reason + '), reconnecting in 2s');
    setTimeout(function () {
      self._mpdReconnecting = false;
      self.mpdEstablish();
    }, 2000);
  };
  self.clientMpd.on('error', function (err) { scheduleReconnect('error: ' + err); });
  self.clientMpd.on('end', function () { scheduleReconnect('end'); });
};""",
    ),
    # 2b) Bound the synchronous mpc rescan so a stuck MPD cannot pin Node.
    (
        MPD_REL,
        "execSync('/usr/bin/mpc rescan', { uid: 1000, gid: 1000});",
        "execSync('/usr/bin/mpc rescan', { uid: 1000, gid: 1000, timeout: 5000});",
    ),
]


def apply_patch(text: str, old: str, new: str, label: str) -> Tuple[str, bool]:
    """Return (new_text, changed). Raise ValueError if neither form is present."""
    if new in text:
        return text, False
    if old in text:
        return text.replace(old, new, 1), True
    raise ValueError("patch '%s': neither old nor new text found (upstream drift?)" % label)


def apply_all(root: str, patches: Sequence[Patch]) -> List[str]:
    """Apply patches under root. Return the list of files that were written."""
    by_file: Dict[str, List[Tuple[str, str]]] = {}
    for rel, old, new in patches:
        by_file.setdefault(rel, []).append((old, new))

    written: List[str] = []
    for rel, items in by_file.items():
        path: str = os.path.join(root, rel)
        with open(path, "r", encoding="utf-8") as fh:
            text: str = fh.read()
        original: str = text
        for index, (old, new) in enumerate(items):
            text, _ = apply_patch(text, old, new, "%s#%d" % (rel, index))
        if text == original:
            continue
        backup: str = path + BACKUP_SUFFIX
        if not os.path.exists(backup):
            shutil.copy2(path, backup)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        written.append(path)
    return written


def main(argv: Sequence[str]) -> int:
    root: str = argv[1] if len(argv) > 1 else DEFAULT_ROOT
    try:
        written: List[str] = apply_all(root, PATCHES)
    except (OSError, ValueError) as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        return 1
    if written:
        for path in written:
            print("patched %s" % path)
    else:
        print("already patched: %s" % root)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
