#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: sudo $0 {apply|show|clear} {baseline|typical_internet|poor_mobile|severe} INTERFACE" >&2
  exit 2
}

[[ $# -eq 3 ]] || usage
action=$1
scenario=$2
interface=$3

command -v tc >/dev/null || { echo "tc is required (install iproute2)." >&2; exit 1; }
ip link show dev "$interface" >/dev/null 2>&1 || { echo "Unknown interface: $interface" >&2; exit 1; }

case "$scenario" in
  baseline) profile="" ;;
  typical_internet) profile="delay 50ms 10ms distribution normal loss 0.5% rate 20mbit" ;;
  poor_mobile) profile="delay 150ms 40ms distribution normal loss 3% rate 5mbit" ;;
  severe) profile="delay 300ms 100ms distribution normal loss 10% rate 1mbit" ;;
  *) usage ;;
esac

case "$action" in
  apply)
    if [[ -z "$profile" ]]; then
      tc qdisc del dev "$interface" root 2>/dev/null || true
      echo "Baseline selected: no netem impairment is active on $interface."
    else
      # The profile is a fixed, repository-controlled argument list.
      read -r -a profile_args <<< "$profile"
      tc qdisc replace dev "$interface" root netem "${profile_args[@]}"
      tc -s qdisc show dev "$interface"
    fi
    ;;
  show)
    tc -s qdisc show dev "$interface"
    ;;
  clear)
    tc qdisc del dev "$interface" root 2>/dev/null || true
    echo "Cleared root qdisc on $interface."
    ;;
  *) usage ;;
esac
