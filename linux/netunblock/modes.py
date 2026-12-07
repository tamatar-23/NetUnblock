"""DPI bypass modes and network constants matching Windows NetUnblock."""
from dataclasses import dataclass
from typing import List, Tuple

QUEUE_NUM = 200
FWMARK = 0x40000000
TCP_PORTS: Tuple[int, ...] = (80, 443, 5223)

DEFAULT_MODE = 4  # 0-based index -> Mode 5 · Fixed TTL (recommended)

DISCORD_IP = "104.16.0.1"
HOSTS_BEGIN = "# NetUnblock-Discord BEGIN"
HOSTS_END = "# NetUnblock-Discord END"

DISCORD_HOSTS: Tuple[str, ...] = (
    "discord.com",
    "discordapp.com",
    "gateway.discord.gg",
    "discord.gg",
    "cdn.discordapp.com",
    "media.discordapp.net",
    "images-ext-1.discordapp.net",
    "images-ext-2.discordapp.net",
    "updates.discord.com",
    "dl.discordapp.net",
    "status.discord.com",
    "latency.discord.media",
)

DISCORD_SUFFIXES: Tuple[str, ...] = (
    "discord.com",
    "discord.gg",
    "discord.media",
    "discordapp.com",
    "discordapp.net",
    "discord.dev",
    "discord.new",
    "discord.co",
)

RIOT_SUFFIXES: Tuple[str, ...] = ("riotcdn.net",)

TEST_URLS: Tuple[str, ...] = (
    "https://www.reddit.com/",
    "https://store.steampowered.com/",
    "https://discord.com/",
    "https://sg-hyp-api.hoyoverse.com/",
    "https://www.google.com/",
)


@dataclass(frozen=True)
class Mode:
    index: int
    number: int
    name: str
    args: Tuple[str, ...]
    needs_synack: bool = False

    def __str__(self) -> str:
        return self.name


MODES: Tuple[Mode, ...] = (
    Mode(
        index=0,
        number=1,
        name="Mode 1 · Fragment",
        args=(
            "--dpi-desync=fake,multidisorder",
            "--dpi-desync-split-pos=1",
            "--dpi-desync-autottl=2:3-20",
            "--dpi-desync-fooling=badseq",
        ),
        needs_synack=True,
    ),
    Mode(
        index=1,
        number=2,
        name="Mode 2 · SNI split",
        args=(
            "--hostcase",
            "--hostnospace",
            "--dpi-desync=fake,multisplit",
            "--dpi-desync-split-pos=sniext+1,midsld",
            "--dpi-desync-fooling=badseq",
        ),
    ),
    Mode(
        index=2,
        number=3,
        name="Mode 3 · Fake packets",
        args=(
            "--hostcase",
            "--hostnospace",
            "--dpi-desync=fake,multisplit",
            "--dpi-desync-split-pos=2",
            "--dpi-desync-repeats=5",
            "--dpi-desync-fake-tls=0x160301",
            "--dpi-desync-fooling=badseq",
        ),
    ),
    Mode(
        index=3,
        number=4,
        name="Mode 4 · Basic",
        args=(
            "--hostcase",
            "--hostnospace",
            "--dpi-desync=fake,multisplit",
            "--dpi-desync-split-pos=2",
            "--dpi-desync-fooling=badseq",
        ),
    ),
    Mode(
        index=4,
        number=5,
        name="Mode 5 · Fixed TTL (recommended)",
        args=(
            "--dpi-desync=fake,multidisorder",
            "--dpi-desync-split-pos=1",
            "--dpi-desync-ttl=4",
            "--dpi-desync-fooling=none",
        ),
    ),
)


def get_mode(idx: int) -> Mode:
    """Return Mode for 0-based index, clamping invalid indices to DEFAULT_MODE."""
    if 0 <= idx < len(MODES):
        return MODES[idx]
    return MODES[DEFAULT_MODE]


def build_engine_cmd(engine_path: str, mode_idx: int) -> List[str]:
    """Build the full nfqws command line for the given 0-based mode index."""
    mode = get_mode(mode_idx)
    ports = ",".join(str(p) for p in TCP_PORTS)
    return [
        engine_path,
        f"--qnum={QUEUE_NUM}",
        f"--dpi-desync-fwmark=0x{FWMARK:x}",
        "--bind-fix4",
        "--bind-fix6",
        f"--filter-tcp={ports}",
        *mode.args,
    ]
