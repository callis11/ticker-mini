#!/bin/bash
# ScoreBoxTicker: opens the small writable part of the card, before Wi-Fi and the ticker start.
#
# The rest of the card is read-only, so pulling the plug can never damage it.  Settings, logos and updates live in one
# file on the boot partition, scoreboxticker.img: a little ext4 disk with a journal, which survives a power cut in the
# middle of a write.  If it is ever beyond repair it is made new (the ticker then asks for its Wi-Fi again).
IMG=${SBT_IMG:-/boot/firmware/scoreboxticker.img}
DATA=${SBT_DATA:-/var/lib/scoreboxticker}
MB=${SBT_MB:-128}
say() { echo "scoreboxticker-data: $*"; }

mkdir -p "$DATA"
mountpoint -q "$DATA" && exit 0

make_img() {
    say "making $IMG ($MB MB)"
    rm -f "$IMG"
    dd if=/dev/zero of="$IMG" bs=1M count="$MB" conv=fsync status=none || return 1
    mkfs.ext4 -q -F -L sbtdata -m 0 "$IMG" && sync
}
open_img() { mount -o loop,noatime,data=journal,commit=5 "$IMG" "$DATA"; }

[ -s "$IMG" ] || make_img
e2fsck -p "$IMG" >/dev/null 2>&1
if [ $? -gt 2 ]; then
    say "needs repair"
    e2fsck -y "$IMG" >/dev/null 2>&1
fi
if ! open_img; then
    say "could not be opened: kept as scoreboxticker.img.bad, starting a fresh one"
    mv -f "$IMG" "$IMG.bad" 2>/dev/null
    { make_img || { rm -f "$IMG.bad"; make_img; }; } && open_img || { say "running from memory: settings will not last"; mount -t tmpfs -o size=64m,mode=755 tmpfs "$DATA"; }
fi
mkdir -p "$DATA"/{nm,app,logos,teams}
chmod 700 "$DATA" "$DATA/nm"

# the home Wi-Fi, for NetworkManager (which starts after this)
RUN=/run/NetworkManager/system-connections
mkdir -p "$RUN"
for f in "$DATA"/nm/*.nmconnection; do
    [ -f "$f" ] && install -m 600 -o root -g root "$f" "$RUN/"
done
exit 0
