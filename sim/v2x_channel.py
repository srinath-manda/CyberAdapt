"""
v2x_channel.py — Realistic IEEE 802.11p / DSRC CSMA/CA Contention &
Gilbert-Elliott Burst-Loss Channel Model for CyberAdapt stress testing.
"""

from dataclasses import dataclass
import math
import random


@dataclass
class ChannelConfig:
    """IEEE 802.11p MAC/PHY channel profile."""
    name: str = "nominal"
    n_neighbors: int = 10           # nearby competing vehicles broadcasting at 10 Hz
    base_prop_s: float = 0.010      # propagation + PHY processing floor (10 ms)
    slot_time_s: float = 13e-6      # 802.11p slot duration
    aifs_s: float = 58e-6           # AC_VI / safety AIFS
    pkt_airtime_s: float = 0.6e-3   # ~450-byte beacon at 6 Mbps + preamble
    cw_min: int = 15
    p_good_loss: float = 0.01       # residual bit-error loss in GOOD state
    p_bad_loss: float = 0.85        # burst drop rate in BAD fade/hidden-terminal state
    p_gb: float = 0.02              # P(GOOD -> BAD) per beacon tick
    p_bg: float = 0.35              # P(BAD -> GOOD) per beacon tick (mean burst ~2.9 beacons = 290 ms)


CHANNEL_PROFILES = {
    "nominal": ChannelConfig(name="nominal", n_neighbors=8, p_good_loss=0.015, p_bad_loss=0.50, p_gb=0.01, p_bg=0.50),
    "moderate_congestion": ChannelConfig(name="moderate_congestion", n_neighbors=30, p_good_loss=0.02, p_bad_loss=0.80, p_gb=0.03, p_bg=0.35),
    "heavy_burst": ChannelConfig(name="heavy_burst", n_neighbors=60, p_good_loss=0.03, p_bad_loss=0.90, p_gb=0.06, p_bg=0.28),
}


class V2XChannelModel:
    """Stateful per-link Gilbert-Elliott + CSMA/CA contention channel simulator."""

    def __init__(self, profile: ChannelConfig, seed: int = 0):
        self.cfg = profile
        self.rnd = random.Random(seed)
        self.in_bad_state = {}
        self.total_sent = 0
        self.total_dropped = 0
        self.delays_s = []
        self.max_consec_drops = {}
        self._cur_consec = {}

    def sample_tx(self, link_idx: int) -> tuple[bool, float]:
        """Return (delivered, latency_s) for one V2X beacon on receiver link_idx."""
        self.total_sent += 1
        bad = self.in_bad_state.get(link_idx, False)
        if bad:
            if self.rnd.random() < self.cfg.p_bg:
                bad = False
        else:
            if self.rnd.random() < self.cfg.p_gb:
                bad = True
        self.in_bad_state[link_idx] = bad

        p_drop = self.cfg.p_bad_loss if bad else self.cfg.p_good_loss
        # Hidden-terminal collision probability rises with channel load rho
        rho = min(0.85, self.cfg.n_neighbors * 10.0 * self.cfg.pkt_airtime_s)
        p_mac_col = 1.0 - math.exp(-0.25 * rho)
        if self.rnd.random() < p_drop or self.rnd.random() < p_mac_col:
            self.total_dropped += 1
            c = self._cur_consec.get(link_idx, 0) + 1
            self._cur_consec[link_idx] = c
            self.max_consec_drops[link_idx] = max(self.max_consec_drops.get(link_idx, 0), c)
            return False, 0.0

        self._cur_consec[link_idx] = 0
        # CSMA/CA busy-channel + backoff + queueing latency
        retries = 1 if bad else 0
        expected_slots = (self.cfg.cw_min * (2 ** retries)) / 2.0
        busy_wait = self.rnd.expovariate(max(1.0, (1.0 - rho) / (self.cfg.pkt_airtime_s * max(1, self.cfg.n_neighbors))))
        jitter = self.rnd.uniform(0.0, 0.015 * (1.0 + 3.0 * rho))
        delay = self.cfg.base_prop_s + self.cfg.aifs_s + expected_slots * self.cfg.slot_time_s + min(0.18, busy_wait) + jitter
        self.delays_s.append(delay)
        return True, delay

    def stats(self) -> dict:
        delays_ms = [d * 1000.0 for d in self.delays_s]
        delays_sorted = sorted(delays_ms)
        p95 = delays_sorted[int(0.95 * len(delays_sorted))] if delays_sorted else 0.0
        return {
            "total_sent": self.total_sent,
            "total_dropped": self.total_dropped,
            "drop_rate": (self.total_dropped / self.total_sent) if self.total_sent else 0.0,
            "mean_delay_ms": (sum(delays_ms) / len(delays_ms)) if delays_ms else 0.0,
            "p95_delay_ms": p95,
            "max_burst_drops": max(self.max_consec_drops.values()) if self.max_consec_drops else 0,
        }
