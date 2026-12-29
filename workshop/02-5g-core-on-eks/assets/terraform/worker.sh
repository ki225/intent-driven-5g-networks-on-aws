#!/bin/bash
# Run as root on an isolated EKS-optimized Amazon Linux 2023 worker.
set -euo pipefail

kernel=$(uname -r)
case "$kernel" in
  6.1.*) package=kernel ;;
  6.12.*|6.18.*) package="kernel$(cut -d. -f1,2 <<< "$kernel")" ;;
  *) echo "Check the AL2023 kernel package names for $kernel" >&2; exit 1 ;;
esac

dnf install -y git-core gcc make elfutils-libelf-devel \
  "$package-devel-$kernel" "$package-modules-extra-$kernel"

# free5gc/gtp5g #187 detects the UDP tunnel API in the installed headers.
revision=a4c2bc4a9910e6e8db6d157fa9f3ea8f847df605
git init /opt/gtp5g
cd /opt/gtp5g
git fetch --depth 1 https://github.com/free5gc/gtp5g.git "$revision"
git checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$revision"
make -j2
make install

for module in gtp5g sctp tun nf_conntrack; do
  modprobe "$module"
done
test -c /dev/net/tun
# Recent kernels include SCTP tracking in nf_conntrack itself.
test -r /proc/sys/net/netfilter/nf_conntrack_sctp_timeout_established
printf '%s\n' gtp5g sctp tun nf_conntrack > /etc/modules-load.d/5g-lab.conf
echo "5G worker ready on $kernel"
