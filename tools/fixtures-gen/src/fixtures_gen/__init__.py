"""Synthetic fixture generators.

Every generator must be deterministic: the same input always produces the same
bytes. The committed test fixtures are regenerated from these functions, and CI
verifies that they match.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .avantes_ascii import generate_avantes_ascii
from .bruker_dpt import generate_bruker_dpt
from .bruker_opus import generate_bruker_opus
from .emsa_msa import generate_emsa_msa
from .envi_sli import generate_envi_sli
from .horiba_labspec import generate_horiba_labspec
from .jasco_jws import generate_jasco_jws
from .jcamp_dx import generate_jcamp_dx
from .npy import generate_npy
from .perkinelmer_sp import generate_perkinelmer_sp
from .renishaw_wdf import generate_renishaw_wdf
from .scio import generate_scio
from .shimadzu_uvprobe import generate_shimadzu_uvprobe
from .spectral_evolution_sed import generate_spectral_evolution_sed
from .spectral_table import generate_spectral_table
from .thermo_grams import generate_thermo_grams
from .thermo_omnic import generate_thermo_omnic
from .usgs_aref import generate_usgs_aref

Generator = Callable[[Path], None]

#: Format key -> generator.
GENERATORS: dict[str, Generator] = {
    "avantes-ascii": generate_avantes_ascii,
    "bruker-dpt": generate_bruker_dpt,
    "emsa-msa": generate_emsa_msa,
    "bruker-opus": generate_bruker_opus,
    "envi-sli": generate_envi_sli,
    "horiba-labspec": generate_horiba_labspec,
    "shimadzu-uvprobe": generate_shimadzu_uvprobe,
    "jcamp-dx": generate_jcamp_dx,
    "jasco-jws": generate_jasco_jws,
    "npy": generate_npy,
    "perkinelmer-sp": generate_perkinelmer_sp,
    "renishaw-wdf": generate_renishaw_wdf,
    "spectral-evolution-sed": generate_spectral_evolution_sed,
    "spectral-table": generate_spectral_table,
    "scio": generate_scio,
    "thermo-grams": generate_thermo_grams,
    "thermo-omnic": generate_thermo_omnic,
    "usgs-aref": generate_usgs_aref,
}


def generate(format_key: str, path: Path | str) -> Path:
    """Write a fixture for the given format key."""
    try:
        generator = GENERATORS[format_key]
    except KeyError:
        raise KeyError(
            "no fixture generator for {!r}; known: {}".format(
                format_key, ", ".join(sorted(GENERATORS))
            )
        ) from None
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    generator(path)
    return path


def main(argv: list[str] | None = None) -> int:
    """Command line entry point."""
    import argparse
    import tempfile

    parser = argparse.ArgumentParser(prog="fixtures-gen")
    parser.add_argument("format", help="format key, e.g. jcamp-dx")
    parser.add_argument("--out", required=True, help="output file")
    parser.add_argument(
        "--verify",
        action="store_true",
        help="regenerate and compare with the existing file instead of writing it",
    )
    args = parser.parse_args(argv)

    if not args.verify:
        generate(args.format, args.out)
        print(f"wrote {args.out}")
        return 0

    target = Path(args.out)
    if not target.exists():
        print(f"{target} does not exist", flush=True)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        regenerated = Path(tmp) / target.name
        generate(args.format, regenerated)
        same = regenerated.read_bytes() == target.read_bytes()
    if same:
        print(f"{target} is up to date")
        return 0
    print(f"{target} differs from the generator output")
    return 1


__all__ = ["GENERATORS", "generate", "main"]
