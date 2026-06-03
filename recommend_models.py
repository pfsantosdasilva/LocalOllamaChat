#!/usr/bin/env python3
"""Hardware-based starter recommendations for local Ollama models."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


GB = 1024**3


@dataclass(frozen=True)
class HardwareProfile:
    os_name: str
    architecture: str
    cpu_model: str
    cpu_cores: int
    ram_gb: float
    disk_free_gb: float
    gpu_names: tuple[str, ...]
    vram_gb: float


@dataclass(frozen=True)
class ModelRecommendation:
    name: str
    label: str
    use_case: str
    minimum_ram_gb: float
    preferred_ram_gb: float
    disk_gb: float
    note: str


MODEL_CATALOG: dict[str, ModelRecommendation] = {
    "gemma3:270m": ModelRecommendation(
        "gemma3:270m",
        "Tiny general chat",
        "Very small text chat and quick smoke tests",
        4,
        6,
        1,
        "Fastest safe starter when RAM is tight.",
    ),
    "qwen2.5-coder:0.5b": ModelRecommendation(
        "qwen2.5-coder:0.5b",
        "Tiny coding helper",
        "Small programming prompts on older laptops",
        4,
        6,
        1,
        "Use this first if the machine has less than 8 GB RAM.",
    ),
    "llama3.2:1b": ModelRecommendation(
        "llama3.2:1b",
        "Small general chat",
        "Light everyday chat",
        6,
        8,
        2,
        "Good balance for low-memory CPU-only systems.",
    ),
    "qwen2.5-coder:1.5b": ModelRecommendation(
        "qwen2.5-coder:1.5b",
        "Small coding helper",
        "Programming questions and shell/python snippets",
        8,
        10,
        2,
        "Better coding quality while still light.",
    ),
    "llama3.2:3b": ModelRecommendation(
        "llama3.2:3b",
        "Balanced general chat",
        "General local assistant work",
        10,
        16,
        4,
        "Good default for many 16 GB machines.",
    ),
    "qwen2.5-coder:3b": ModelRecommendation(
        "qwen2.5-coder:3b",
        "Balanced coding helper",
        "Programming, debugging, and command help",
        10,
        16,
        4,
        "Recommended coding model for mid-range laptops.",
    ),
    "gemma3:4b": ModelRecommendation(
        "gemma3:4b",
        "Mid-size general chat",
        "General chat with stronger answers than 1B models",
        12,
        16,
        5,
        "Useful when 3B models run comfortably.",
    ),
    "qwen2.5-coder:7b": ModelRecommendation(
        "qwen2.5-coder:7b",
        "Strong coding helper",
        "Programming and longer technical explanations",
        16,
        24,
        6,
        "Best first coding pull for machines with 16 GB or more.",
    ),
    "mistral:7b": ModelRecommendation(
        "mistral:7b",
        "Strong general chat",
        "General chat and writing",
        16,
        24,
        6,
        "Reliable general-purpose 7B choice.",
    ),
    "deepseek-r1:7b": ModelRecommendation(
        "deepseek-r1:7b",
        "Reasoning model",
        "Step-by-step reasoning experiments",
        16,
        24,
        6,
        "Use when reasoning is more important than speed.",
    ),
    "llama3.1:8b": ModelRecommendation(
        "llama3.1:8b",
        "Large general chat",
        "Higher-quality general assistance",
        20,
        32,
        7,
        "Good on 24 GB+ RAM systems or GPUs with enough VRAM.",
    ),
    "qwen2.5-coder:14b": ModelRecommendation(
        "qwen2.5-coder:14b",
        "Large coding helper",
        "Higher-quality coding assistance",
        32,
        48,
        10,
        "Worth trying on workstations with 32 GB+ RAM.",
    ),
    "gemma3:12b": ModelRecommendation(
        "gemma3:12b",
        "Large general chat",
        "Higher-quality general chat",
        32,
        48,
        10,
        "General model for larger local machines.",
    ),
    "qwen2.5-coder:32b": ModelRecommendation(
        "qwen2.5-coder:32b",
        "Workstation coding helper",
        "Demanding programming work",
        64,
        96,
        22,
        "Use only on high-memory workstations.",
    ),
    "gemma3:27b": ModelRecommendation(
        "gemma3:27b",
        "Workstation general chat",
        "High-quality general chat",
        64,
        96,
        20,
        "Use only when smaller models are already comfortable.",
    ),
}


TIERS: tuple[tuple[float, tuple[str, ...]], ...] = (
    (6, ("gemma3:270m", "qwen2.5-coder:0.5b")),
    (10, ("llama3.2:1b", "qwen2.5-coder:1.5b", "gemma3:270m")),
    (18, ("qwen2.5-coder:3b", "llama3.2:3b", "gemma3:4b")),
    (34, ("qwen2.5-coder:7b", "mistral:7b", "deepseek-r1:7b", "llama3.1:8b")),
    (66, ("qwen2.5-coder:14b", "gemma3:12b", "qwen2.5-coder:7b", "llama3.1:8b")),
    (10_000, ("qwen2.5-coder:32b", "gemma3:27b", "qwen2.5-coder:14b", "llama3.1:8b")),
)


def detect_hardware() -> HardwareProfile:
    return HardwareProfile(
        os_name=_detect_os_name(),
        architecture=platform.machine() or "unknown",
        cpu_model=_detect_cpu_model(),
        cpu_cores=os.cpu_count() or 1,
        ram_gb=_detect_ram_gb(),
        disk_free_gb=shutil.disk_usage(Path.home()).free / GB,
        gpu_names=_detect_gpu_names(),
        vram_gb=_detect_nvidia_vram_gb(),
    )


def recommend_models(profile: HardwareProfile, limit: int = 4) -> list[ModelRecommendation]:
    names = _tier_names(profile)
    models = [MODEL_CATALOG[name] for name in names]
    disk_limit = max(1.0, profile.disk_free_gb * 0.60)
    filtered = [model for model in models if model.disk_gb <= disk_limit]
    if not filtered:
        filtered = [MODEL_CATALOG["gemma3:270m"]]
    return filtered[:limit]


def installation_command(models: list[ModelRecommendation]) -> str:
    names = " ".join(model.name for model in models)
    return f"./install-models.sh {names}"


def hardware_summary(profile: HardwareProfile) -> str:
    gpu = ", ".join(profile.gpu_names) if profile.gpu_names else "No dedicated GPU detected"
    vram = f"{profile.vram_gb:.1f} GB VRAM" if profile.vram_gb else "VRAM unknown"
    return "\n".join(
        (
            f"OS: {profile.os_name}",
            f"CPU: {profile.cpu_model} ({profile.cpu_cores} cores)",
            f"Memory: {profile.ram_gb:.1f} GB RAM",
            f"Disk free: {profile.disk_free_gb:.1f} GB in home directory",
            f"GPU: {gpu} ({vram})",
        )
    )


def recommendation_reason(profile: HardwareProfile, models: list[ModelRecommendation]) -> str:
    if profile.ram_gb < 6:
        tier = "This machine has very limited RAM, so tiny models are the safest choice."
    elif profile.ram_gb < 10:
        tier = "This machine should start with 1B to 1.5B models."
    elif profile.ram_gb < 18:
        tier = "This machine should run 3B to 4B models comfortably."
    elif profile.ram_gb < 34:
        tier = "This machine can try 7B to 8B models, especially for coding."
    elif profile.ram_gb < 66:
        tier = "This machine has enough memory to try 12B to 14B models."
    else:
        tier = "This machine has workstation-class memory, so larger models are reasonable."

    if profile.vram_gb >= 8:
        tier += f" NVIDIA VRAM was detected ({profile.vram_gb:.1f} GB), which may improve speed."
    elif profile.gpu_names:
        tier += " A GPU was detected, but available VRAM could not be measured."
    else:
        tier += " No dedicated GPU was detected, so CPU speed may be the main limit."

    names = ", ".join(model.name for model in models)
    return f"{tier}\nRecommended starter pulls: {names}"


def _tier_names(profile: HardwareProfile) -> tuple[str, ...]:
    effective_memory = profile.ram_gb
    if profile.vram_gb >= 8:
        effective_memory = max(effective_memory, profile.vram_gb + 8)

    for max_memory, names in TIERS:
        if effective_memory < max_memory:
            return names
    return TIERS[-1][1]


def _detect_os_name() -> str:
    try:
        info = platform.freedesktop_os_release()
        return info.get("PRETTY_NAME") or info.get("NAME") or platform.platform()
    except OSError:
        return platform.platform()


def _detect_cpu_model() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        try:
            for line in cpuinfo.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine() or "unknown CPU"


def _detect_ram_gb() -> float:
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        try:
            for line in meminfo.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("MemTotal:"):
                    kib = float(line.split()[1])
                    return kib / (1024 * 1024)
        except (OSError, ValueError, IndexError):
            pass
    return 0.0


def _detect_gpu_names() -> tuple[str, ...]:
    names = _detect_nvidia_gpu_names()
    if names:
        return names

    lspci = _run_text(["lspci"])
    if not lspci:
        return ()

    found: list[str] = []
    for line in lspci.splitlines():
        if any(token in line for token in ("VGA compatible controller", "3D controller", "Display controller")):
            label = line.split(":", 2)[-1].strip()
            if label:
                found.append(label)
    return tuple(dict.fromkeys(found))


def _detect_nvidia_gpu_names() -> tuple[str, ...]:
    output = _run_text(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"])
    if not output:
        return ()
    return tuple(line.strip() for line in output.splitlines() if line.strip())


def _detect_nvidia_vram_gb() -> float:
    output = _run_text(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"])
    if not output:
        return 0.0

    values: list[float] = []
    for line in output.splitlines():
        try:
            values.append(float(line.strip()) / 1024)
        except ValueError:
            continue
    return max(values) if values else 0.0


def _run_text(args: list[str]) -> str:
    try:
        completed = subprocess.run(
            args,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Recommend Ollama models for this machine.")
    parser.add_argument("--names", action="store_true", help="print only recommended model names")
    parser.add_argument("--command", action="store_true", help="print the install-models command")
    parser.add_argument("--limit", type=int, default=4, help="maximum models to recommend")
    args = parser.parse_args()

    profile = detect_hardware()
    models = recommend_models(profile, limit=args.limit)

    if args.names:
        for model in models:
            print(model.name)
        return

    if args.command:
        print(installation_command(models))
        return

    print(hardware_summary(profile))
    print()
    print(recommendation_reason(profile, models))
    print()
    print("Install command:")
    print(f"  {installation_command(models)}")
    print()
    print("Models:")
    for model in models:
        print(f"  {model.name} - {model.use_case} ({model.note})")


if __name__ == "__main__":
    main()
