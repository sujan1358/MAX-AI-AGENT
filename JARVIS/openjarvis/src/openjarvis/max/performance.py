"""Performance Optimization Engine — monitors CPU/RAM/GPU/VRAM and tunes MAX."""

from __future__ import annotations

import shutil
import subprocess
from typing import Any

import psutil

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase


class PerformanceOptimizationEngine:
    """Monitors hardware resources (GTX 1650 4 GB VRAM, 16 GB RAM) and tunes inference."""

    def __init__(self, config: MaxConfig, db: MaxDatabase) -> None:
        self.config = config
        self.db = db

    def probe_gpu_vram(self) -> tuple[float, float]:
        """Return (vram_used_mb, vram_total_mb) via nvidia-smi, or (0.0, 0.0)."""
        if not shutil.which("nvidia-smi"):
            return 0.0, 0.0
        try:
            proc = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            line = proc.stdout.strip().splitlines()[0]
            used_s, total_s = [part.strip() for part in line.split(",", 1)]
            return float(used_s), float(total_s)
        except Exception:
            return 0.0, 0.0

    def collect_metrics(self, *, save_to_db: bool = True) -> dict[str, Any]:
        """Collect live CPU, RAM, and GPU VRAM telemetry and compute tuning hints."""
        cpu_pct = float(psutil.cpu_percent(interval=0.1))
        vm = psutil.virtual_memory()
        ram_pct = float(vm.percent)
        ram_avail_mb = round(float(vm.available) / (1024 * 1024), 1)
        vram_used_mb, vram_total_mb = self.probe_gpu_vram()

        recommendations: list[str] = []
        recommended_num_ctx = self.config.num_ctx
        if vram_total_mb > 0 and (vram_used_mb / vram_total_mb) > 0.85:
            recommended_num_ctx = min(self.config.num_ctx, 4096)
            recommendations.append(
                "High VRAM usage (>85%): reduce num_ctx to 4096 and keep OLLAMA_MAX_LOADED_MODELS=1."
            )
        if ram_pct >= self.config.max_ram_percent:
            recommendations.append(
                f"High system RAM ({ram_pct:.1f}%): pause concurrent Unreal/Docker runs before pytest."
            )
        if not recommendations:
            recommendations.append(
                f"Hardware healthy (RAM {ram_pct:.1f}%, VRAM {vram_used_mb:.0f}/{vram_total_mb:.0f} MiB); "
                f"recommended num_ctx={recommended_num_ctx}."
            )
        rec_text = " ".join(recommendations)

        if save_to_db:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.performance_metrics
                            (cpu_percent, ram_percent, ram_available_mb,
                             vram_used_mb, vram_total_mb, recommendation)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            cpu_pct,
                            ram_pct,
                            ram_avail_mb,
                            vram_used_mb,
                            vram_total_mb,
                            rec_text,
                        ),
                    )

        return {
            "cpu_percent": cpu_pct,
            "ram_percent": ram_pct,
            "ram_available_mb": ram_avail_mb,
            "vram_used_mb": vram_used_mb,
            "vram_total_mb": vram_total_mb,
            "recommended_num_ctx": recommended_num_ctx,
            "recommendation": rec_text,
        }
