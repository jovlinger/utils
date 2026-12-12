# QNAP QTS -- you cannot reassign the System volume (delete + reboot instead)

## Clickbait

QNAP QTS will happily put your System volume on the first static disk you ever
created, then refuse every UI control that looks like "make this SSD the
System volume instead." There is no "Set as System" action. Safely Detach is
blocked on the pool or static volume that holds System. App Center Migrate
moves some QPKGs, not the System flag. Official docs say the only way to move
System is to **remove** the current System volume so QTS assigns the role to
another static or thick volume -- and in practice the surviving target is
often **not** System until you **reboot with only that volume present**.
Safely Detach still works for every *other* data volume: park those disks out
of the chassis so QTS cannot promote the wrong drive, delete the old System
volume (that disk's data is gone), reboot so the remaining volume becomes
System, then Attach and Recover the parked disks. This does **not** replace a
full backup. It only keeps the non-System volumes intact so restore is mostly
"recreate the deleted System volume and pour the backup back onto it."

---

## Environment

| Component | Value |
|-----------|-------|
| NAS | QNAP TS-431+ (procedure is QTS-general; verified on this box) |
| OS | QTS 5.2.x |
| Storage layout | Multiple **static single** volumes (no multi-disk pool required) |
| Goal | Move the QTS **System** role onto a different volume (typically an SSD) |

---

## Why the obvious paths fail

- **No designate-existing-volume.** QNAP FAQ (2026): you cannot select an
  existing volume and mark it System while another System volume is live.
- **Safely Detach refuses System.** A pool or static volume that holds the
  System volume cannot be detached. You must **Remove Volume** (delete) it.
- **App Center Migrate is orthogonal.** Some QPKGs offer Migrate to another
  volume; that does not move the System tag. Built-ins under `/mnt/ext/opt`
  never migrate.
- **Wrong survivor gets System.** If other static volumes are still online when
  you delete System, QTS may promote one of *those* instead of your SSD. Park
  every volume you do not want as System **before** the delete.

---

## Mandatory: full backup first

Take a **verified** full backup of all NAS data (external disk large enough to
hold everything, checksum or spot restore) **before** any Remove Volume.

These steps do not invent a safe delete of the System volume. They only:

1. Preserve other volumes via Safely Detach + physical removal.
2. Force QTS to pin System on the volume you left in the chassis.
3. Let you Attach and Recover the parked volumes without reformatting them.

The deleted System volume's filesystem is **gone**. Recreate that volume and
repopulate it from the backup (shares, homes, apps that lived there).

Also save **Control Panel -> Backup/Restore -> Back up System Settings** so
you can restore QTS config after the cutover.

### Prefer: spare bay as a QTS static volume (then Safely Detach)

If you have a larger drive that will hold the backup (for example an 8 TB when
the live set fits on less), do **not** only fill it from a USB enclosure as a
one-off dump. Better:

1. Seat it in a free internal bay.
2. Create a **static single** volume on it (normal QTS ext4 packaging).
3. Copy the data you need onto that volume (File Station, `rsync`, Hybrid
   Backup, whatever you trust).
4. **Safely Detach** the volume, then pull the disk.

That disk then works two ways:

- In a USB/SATA enclosure as a normal standalone ext4 backup you can mount on
  a PC.
- Back in any bay of the same (or another compatible) QNAP via **Disks ->
  Recover -> Scan All Free Disks / Attach and Recover**, **without**
  reformatting.

USB-only or non-QNAP-formatted backups still count as backups, but they do
not give you the free Attach-and-Recover path. Skipping the spare-bay static
volume and treating the big disk as enclosure-only was a mistake on this
cutover; the procedure above would have sped restore without changing the
need to delete Old System.

---

## Procedure (relabel System onto a chosen volume)

Roles used below:

| Role | Meaning |
|------|---------|
| **Target** | Volume that should become System (often the SSD). Leave it in the chassis. |
| **Old System** | Current System volume (the one with the System tag / `(!)` in `qcli_storage`). Will be **deleted**. |
| **Others** | Every other data volume. Safely Detach, then pull the disks. |

### 1. Empty Old System of anything you care about

Copy or reshuffle hot data off Old System onto Target or Others (or rely
entirely on the external backup). After delete, Old System's contents exist
only in the backup.

### 2. Safely Detach every Other volume

For each non-System, non-Target volume:

1. **Storage & Snapshots -> Storage -> Storage/Snapshots**
2. Select the volume -> **Manage**
3. **Safely Detach** (wording may be under Remove / Action)

Do **not** Remove Volume on these. Detach preserves the on-disk volume so
Attach and Recover can remount it later.

### 3. Pull the Other disks out of the cage

Power can stay on after a clean detach, but physically remove those drives so
QTS cannot see them during the System cutover. Label bays/serials. Leave
**only Target and Old System** installed.

### 4. Delete Old System

1. Confirm Target is still Ready.
2. Select Old System -> **Manage** -> **Remove Volume** (destructive).
3. Accept the data-loss warnings. Apps installed only on Old System go with it.

Old System's disk may now show as **Free**. Do **not** create a new volume on
it yet.

### 5. Reboot before assigning anything else

Target is often **not** labeled System until QTS restarts with that volume as
the only live data volume. **Reboot the NAS** with Target still installed and
Others still out of the chassis.

After boot, open Storage & Snapshots and confirm Target shows the **System**
tag (volume details / Manage pane if the list view hides it). If it does not,
stop -- do not create volumes on the Free old System disk yet.

### 6. Recover the Safely Detached disks

1. Seat each Other disk (hot-plug is fine once the NAS is up).
2. **Storage & Snapshots -> Storage -> Disks**
3. Page toolbar (**...** / gear / **Manage Free Disks**, not the per-disk
   Action menu) -> **Recover** -> **Scan All Free Disks** (or **Attach and
   Recover Storage Pool**).
4. Apply when QTS finds the old volume.

**Do not** use per-disk **Action -> New Volume** or **Secure Erase** on a disk
you intend to recover -- those wipe it. Recover lives on the Disks *page*, not
inside the Free disk's Action dropdown (that menu only offers New Volume,
which is the trap).

### 7. Recreate and repopulate the deleted drive

1. **Create -> New Volume** on the Free disk that used to be Old System
   (static single disk is fine).
2. Restore data from the external backup onto that new volume.
3. Recreate shared folders / NFS / SMB paths as needed.
4. Restore System Settings backup if shares and apps need the old config.
5. Reinstall or Migrate QPKGs onto Target if you want apps on the SSD.

---

## What "done" looks like

- Target volume carries the **System** tag.
- Former Other volumes are Ready again via Attach and Recover (same data).
- Former Old System disk is a **new** empty-then-restored volume, not the
  pre-delete filesystem.
- External backup was the source of truth for everything that lived on Old
  System.

---

## Related QNAP docs

- [Can I change the system volume on my NAS?](https://www.qnap.com/en/how-to/faq/article/can-i-change-the-system-volume-on-my-nas)
- [Will deleting the System volume promote another volume?](https://www.qnap.com/en/how-to/faq/article/will-there-be-any-issues-or-special-instructions-when-deleting-the-system-volume-will-the-qnap-nas-promote-the-second-volume-to-the-system-volume)
- [Safely Detach and Reattach Volume/Storage Pool](https://www.qnap.com/en/how-to/faq/article/how-to-safely-detach-and-reattach-volumestorage-pool)
- [Storage pool migration (Recover UI path)](https://docs.qnap.com/operating-system/qts/5.2.x/en-us/storage-pool-migration-2AB64DC6.html)

---

## Operator note (this repo)

Worked through on a TS-431+ while re-homing System onto a bay-1 SSD: Other
volume recovered after Safely Detach; Old System had to be deleted; Target did
not show as System until only that volume remained and the NAS was rebooted.
Local inventory after cutover: `~/QNAP_HOWTO.md`.
