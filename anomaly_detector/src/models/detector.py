from models.ewma import EWMAOnlineStats

class OnlineAnomalyDetector:
    def __init__(self, alpha: float, warmup_samples: int, z_threshold: float, initial_state: dict | None = None):
        self.alpha = alpha
        self.warmup_samples = warmup_samples
        self.z_threshold = z_threshold
        
        # Mappa: "device_id:pollutant" / "'health':sintomo" -> EWMAOnlineStats
        self.stats: dict[str, EWMAOnlineStats] = {}
        if initial_state:
            self.load_state(initial_state)


    def load_state(self, raw_state: dict) -> None:
        for key, data in raw_state.items():
            self.stats[key] = EWMAOnlineStats.from_dict(data)

    def dump_state(self) -> dict:
        return {key: st.to_dict() for key, st in self.stats.items()}

    def reset_device(self, device_id: str) -> int:
        prefix = f"{device_id}:"
        keys_to_remove = [k for k in self.stats if k.startswith(prefix)]
        for k in keys_to_remove:
            del self.stats[k]
        return len(keys_to_remove)

    # Per le smartbox, topic è il device_id e entry è il pollutant
    # Per i dati sanitari, topic è "health" e entry è il sintomo
    def process_reading(self, topic: str, entry: str, value: float) -> dict:
        key = f"{topic}:{entry}"
        if key not in self.stats:
            self.stats[key] = EWMAOnlineStats(alpha=self.alpha)

        st = self.stats[key]
        is_anomaly = False
        z_score = 0.0

        if st.count >= self.warmup_samples and st.std_dev > 0:
            z_score = abs(value - st.mean) / st.std_dev
            if z_score > self.z_threshold:
                is_anomaly = True

        # Aggiorna lo stato EWMA
        st.update(value)

        return {
            "value": value,
            "mean": round(st.mean, 2),
            "std_dev": round(st.std_dev, 2),
            "z_score": round(z_score, 2),
            "is_anomaly": is_anomaly,
            "status": "learning" if st.count <= self.warmup_samples else ("ANOMALY" if is_anomaly else "NORMAL"),
        }

    def get_device_status(self, device_id: str) -> dict:
        prefix = f"{device_id}:"
        metrics: dict[str, dict] = {}

        for key, st in self.stats.items():
            if not key.startswith(prefix):
                continue
            pollutant = key[len(prefix):]
            count = int(getattr(st, "count", 0))
            metrics[pollutant] = {
                "samples_seen": count,
                "warmup_target": self.warmup_samples,
                "is_warmup": count < self.warmup_samples,
                "mean": round(float(st.mean), 2) if getattr(st, "mean", None) is not None else None,
                "std_dev": round(float(st.std_dev), 2) if getattr(st, "std_dev", None) is not None else None,
            }

        if not metrics:
            return {
                "device_id": device_id,
                "phase": "WARMUP",
                "samples_seen": 0,
                "warmup_target": self.warmup_samples,
                "active_metrics": [],
                "warmup_metrics": [],
                "metrics": {},
            }

        # Ogni metrica ha il proprio contatore: la fase del dispositivo li riassume.
        # WARMUP = nessuna metrica attiva, ACTIVE = tutte attive,
        # PARTIAL = alcune già rilevano anomalie, altre (es. sensore guasto o appena tornato) no.
        active_metrics = sorted(k for k, m in metrics.items() if not m["is_warmup"])
        warmup_metrics = sorted(k for k, m in metrics.items() if m["is_warmup"])
        if not active_metrics:
            phase = "WARMUP"
        elif not warmup_metrics:
            phase = "ACTIVE"
        else:
            phase = "PARTIAL"

        return {
            "device_id": device_id,
            "phase": phase,
            "samples_seen": min(m["samples_seen"] for m in metrics.values()),
            "warmup_target": self.warmup_samples,
            "active_metrics": active_metrics,
            "warmup_metrics": warmup_metrics,
            "metrics": metrics,
        }

    def get_all_devices_status(self) -> dict[str, dict]:
        device_ids = sorted({key.split(":", 1)[0] for key in self.stats if ":" in key})
        return {dev_id: self.get_device_status(dev_id) for dev_id in device_ids}