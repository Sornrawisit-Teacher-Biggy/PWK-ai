#!/bin/sh
# PWK Vision OS — device-side READ-ONLY inventory (busybox sh compatible).
#
# Use ONLY on a shell the owner has authorised (UART console or telnet that the
# device already offers). It reads /proc, /sys, /etc listings and prints to
# stdout. It writes NOTHING to the device: no files, no mounts, no flash access,
# no kill, no config change. Capture the output with the serial/telnet client
# log feature, then run on the PC:   python -m pwkvos bootlog <capture.txt>
#
# Paste the whole file into the shell, or type:  sh   then paste.
# Privacy: does not print /etc/shadow, password hashes, face databases or logs.

sec() { echo; echo "===== $1 ====="; }
run() { echo "\$ $*"; "$@" 2>&1; }
cat_if() { for f in "$@"; do [ -r "$f" ] && { echo "--- $f"; cat "$f" 2>&1; }; done; }

echo "PWKVOS-INVENTORY-BEGIN v0.1"
sec "identity";      run uname -a; cat_if /proc/version /proc/device-tree/model /proc/device-tree/compatible; echo
sec "cpu";           cat_if /proc/cpuinfo
sec "memory";        cat_if /proc/meminfo; run free
sec "cmdline";       cat_if /proc/cmdline
sec "mtd";           cat_if /proc/mtd
sec "partitions";    cat_if /proc/partitions
sec "emmc";          for d in /sys/block/mmcblk*; do [ -d "$d" ] && { echo "--- $d size=$(cat $d/size 2>/dev/null)"; cat_if $d/device/name $d/device/manfid $d/device/type $d/device/fwrev; ls $d 2>/dev/null; }; done; run ls -la /dev/block/by-name 2>/dev/null
sec "mounts";        run mount; run df -h 2>/dev/null || run df
sec "modules";       cat_if /proc/modules
sec "ko dirs";       for d in /ko /komod /lib/modules /usr/lib/modules /mnt/ko /app/ko; do [ -d "$d" ] && run ls -la "$d"; done
sec "processes";     run ps w 2>/dev/null || run ps
sec "proc cmdlines"; for p in /proc/[0-9]*; do [ -r "$p/cmdline" ] && { c=$(tr '\000' ' ' < "$p/cmdline"); [ -n "$c" ] && echo "${p#/proc/}: $c"; }; done
sec "listening";     run netstat -lntup 2>/dev/null || run netstat -an
sec "network";       run ifconfig -a 2>/dev/null || run ip addr
sec "startup";       run ls -la /etc/init.d; cat_if /etc/init.d/rcS /etc/inittab /etc/profile
sec "users (names only)"; [ -r /etc/passwd ] && cut -d: -f1,3,7 /etc/passwd
sec "app dirs";      for d in /mnt /app /opt /home /userdata /usr/app /mnt/mtd /mnt/app; do [ -d "$d" ] && run ls -la "$d"; done
sec "dev";           run ls -la /dev
sec "framebuffer";   for f in /sys/class/graphics/fb*; do [ -d "$f" ] && { echo "--- $f"; for a in name virtual_size bits_per_pixel stride modes; do [ -r "$f/$a" ] && echo "$a: $(cat $f/$a)"; done; }; done
sec "hisilicon mpp"; [ -d /proc/umap ] && { run ls /proc/umap; for f in sys vi vpss vo venc ai ao aio acodec hifb nnie ive isp mipi_rx mipi_tx; do cat_if /proc/umap/$f; done; }
sec "audio";         cat_if /proc/asound/cards; run ls -la /dev/snd 2>/dev/null
sec "usb";           for u in /sys/bus/usb/devices/*; do [ -r "$u/idVendor" ] && echo "$(basename $u) $(cat $u/idVendor):$(cat $u/idProduct) $(cat $u/product 2>/dev/null)"; done; run ls /sys/class/udc 2>/dev/null
sec "i2c/spi/gpio";  run ls /sys/bus/i2c/devices /sys/bus/spi/devices /sys/class/gpio 2>/dev/null
sec "interrupts";    cat_if /proc/interrupts
sec "storage ids";   for b in /sys/block/*; do echo "$(basename $b) size=$(cat $b/size 2>/dev/null) $(cat $b/device/name 2>/dev/null) $(cat $b/device/type 2>/dev/null)"; done
sec "binaries";      run ls -la /bin /sbin /usr/bin /usr/sbin 2>/dev/null | head -n 400
sec "libraries";     run ls -la /lib /usr/lib 2>/dev/null | head -n 400
sec "dmesg";         run dmesg
echo "PWKVOS-INVENTORY-END"
