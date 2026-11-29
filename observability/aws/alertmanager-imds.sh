#!/bin/sh
set -eu

iptables -w -N DOCKER-USER 2>/dev/null || iptables -w -S DOCKER-USER >/dev/null
iptables -w -N TICKETING-IMDS 2>/dev/null || iptables -w -S TICKETING-IMDS >/dev/null

if ! iptables -w -C TICKETING-IMDS -d 169.254.169.254/32 -j DROP 2>/dev/null; then
    iptables -w -A TICKETING-IMDS -d 169.254.169.254/32 -j DROP
fi
if ! iptables -w -C TICKETING-IMDS -i br-ticket-am -s 172.29.211.2/32 -d 169.254.169.254/32 -j RETURN 2>/dev/null; then
    iptables -w -I TICKETING-IMDS 1 -i br-ticket-am -s 172.29.211.2/32 -d 169.254.169.254/32 -j RETURN
fi
if ! iptables -w -C DOCKER-USER -j TICKETING-IMDS 2>/dev/null; then
    iptables -w -I DOCKER-USER 1 -j TICKETING-IMDS
fi
