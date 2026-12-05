#!/usr/bin/env python3
"""
CrawlBand Original CC0 Brand Art Generator (PWA Icons + Steam Library Suite).

Generates 100% original CC0-1.0 artwork combining CrawlBand's obsidian/gold/
emerald/cyan SVG crest with audited CC0 32x32 sprites from lib/xtra/dcss32/:

  site/assets/icons/icon-192.png          (192x192 RGBA PNG)
  site/assets/icons/icon-512.png          (512x512 RGBA PNG)
  site/assets/icons/icon-maskable-512.png (512x512 RGBA PNG, 80% safe-zone)
  share/crawlband-1024.png                (1024x1024 RGBA PNG, macOS HIG squircle)
  share/crawlband.ico                     (Multi-res Windows ICO: 16..256 RGBA)
  share/steam/icon.png                    (256x256 RGBA PNG)
  share/steam/grid_portrait.png           (600x900 RGBA PNG)
  share/steam/hero.png                    (1920x620 RGBA PNG)
  share/steam/logo.png                    (1280x400 transparent RGBA PNG)

Requires Python 3 stdlib + ImageMagick (`magick`). Pure ASCII source.
"""

import argparse
import os
import shutil
import subprocess
import tempfile


ATLAS_FILES = [
    "atlas_dngn.png",
    "atlas_mon.png",
    "atlas_item.png",
    "atlas_player.png",
    "atlas_misc.png",
    "atlas_custom.png",
]


def find_font(pattern, fallback="DejaVu-Sans-Bold"):
    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{file}", pattern], stderr=subprocess.DEVNULL
        ).decode("utf-8").strip()
        if out and os.path.isfile(out):
            return out
    except (OSError, subprocess.SubprocessError):
        pass
    return fallback


def load_tile_index(dcss_dir):
    idx = {}
    with open(os.path.join(dcss_dir, "tiles_index.txt"), "r", encoding="ascii") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            k, a, c, r = s.split()
            idx[k] = (int(a), int(c), int(r))
    return idx


def extract_sprite(dcss_dir, idx, key, scale, out_path):
    a, c, r = idx[key]
    atlas = os.path.join(dcss_dir, ATLAS_FILES[a])
    size = 32 * scale
    subprocess.run([
        "magick", atlas,
        "-crop", f"32x32+{c * 32}+{r * 32}", "+repage",
        "-filter", "point", "-resize", f"{size}x{size}",
        "PNG32:" + out_path,
    ], check=True)
    return out_path


def extract_equipped_hero(dcss_dir, idx, scale, tmp_dir, out_path):
    """Composite a fully equipped CrawlBand CC0 paperdoll champion at 32x32, then scale."""
    layers = [
        "player/cloak_magic",
        "player/race_demigod",
        "player/boots_basic",
        "player/armor_plate",
        "player/helm_crown",
        "player/weapon_sword",
        "player/shield_kite",
    ]
    cmd = ["magick", "-size", "32x32", "xc:none"]
    for key in layers:
        a, c, r = idx[key]
        atlas = os.path.join(dcss_dir, ATLAS_FILES[a])
        cmd += [
            "(", atlas, "-crop", f"32x32+{c * 32}+{r * 32}", "+repage", ")",
            "-compose", "Over", "-composite",
        ]
    size = 32 * scale
    cmd += ["-filter", "point", "-resize", f"{size}x{size}", "PNG32:" + out_path]
    subprocess.run(cmd, check=True)
    return out_path


def build_crest_svg(maskable=False):
    """Return crisp CrawlBand obsidian/gold/emerald/cyan crest SVG."""
    if maskable:
        # Full-bleed dark obsidian background; core crest safely inside center 76% zone
        return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#182235"/>
      <stop offset="100%" stop-color="#0b0e14"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="48%" r="42%">
      <stop offset="0%" stop-color="#ffd23f" stop-opacity="0.22"/>
      <stop offset="65%" stop-color="#60c4ff" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#0b0e14" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ffe048"/>
      <stop offset="50%" stop-color="#4ce878"/>
      <stop offset="100%" stop-color="#60c4ff"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#fff4b0"/>
      <stop offset="52%" stop-color="#ffd23f"/>
      <stop offset="100%" stop-color="#c98212"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="512" height="512" fill="url(#bg)"/>
  <rect x="0" y="0" width="512" height="512" fill="url(#glow)"/>
  <g transform="translate(64,64) scale(0.75)">
    <rect x="16" y="16" width="480" height="480" rx="88" fill="#101724" stroke="url(#rim)" stroke-width="18"/>
    <rect x="52" y="52" width="408" height="408" rx="60" fill="none" stroke="#2c3a54" stroke-width="7"/>
    <g opacity="0.25" stroke="#60c4ff" stroke-width="4">
      <line x1="60" y1="168" x2="452" y2="168"/>
      <line x1="60" y1="344" x2="452" y2="344"/>
      <line x1="168" y1="60" x2="168" y2="452"/>
      <line x1="344" y1="60" x2="344" y2="452"/>
    </g>
    <rect x="86" y="86" width="38" height="38" rx="8" fill="#4ce878" opacity="0.88"/>
    <rect x="388" y="86" width="38" height="38" rx="8" fill="#ff5656" opacity="0.88"/>
    <rect x="86" y="388" width="38" height="38" rx="8" fill="#60c4ff" opacity="0.88"/>
    <rect x="388" y="388" width="38" height="38" rx="8" fill="#c660ff" opacity="0.88"/>
    <text x="256" y="338" text-anchor="middle" font-family="monospace" font-weight="bold" font-size="306" fill="#070a10" opacity="0.65" dy="8">@</text>
    <text x="256" y="338" text-anchor="middle" font-family="monospace" font-weight="bold" font-size="306" fill="url(#gold)">@</text>
  </g>
</svg>
"""
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#192338"/>
      <stop offset="100%" stop-color="#0b0e14"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="46%" r="48%">
      <stop offset="0%" stop-color="#ffd23f" stop-opacity="0.24"/>
      <stop offset="65%" stop-color="#60c4ff" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#0b0e14" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ffe048"/>
      <stop offset="50%" stop-color="#4ce878"/>
      <stop offset="100%" stop-color="#60c4ff"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#fff4b0"/>
      <stop offset="52%" stop-color="#ffd23f"/>
      <stop offset="100%" stop-color="#c98212"/>
    </linearGradient>
  </defs>
  <rect x="16" y="16" width="480" height="480" rx="92" fill="url(#bg)" stroke="url(#rim)" stroke-width="18"/>
  <rect x="16" y="16" width="480" height="480" rx="92" fill="url(#glow)"/>
  <rect x="52" y="52" width="408" height="408" rx="60" fill="none" stroke="#2c3a54" stroke-width="7"/>
  <g opacity="0.25" stroke="#60c4ff" stroke-width="4">
    <line x1="60" y1="168" x2="452" y2="168"/>
    <line x1="60" y1="344" x2="452" y2="344"/>
    <line x1="168" y1="60" x2="168" y2="452"/>
    <line x1="344" y1="60" x2="344" y2="452"/>
  </g>
  <rect x="86" y="86" width="38" height="38" rx="8" fill="#4ce878" opacity="0.88"/>
  <rect x="388" y="86" width="38" height="38" rx="8" fill="#ff5656" opacity="0.88"/>
  <rect x="86" y="388" width="38" height="38" rx="8" fill="#60c4ff" opacity="0.88"/>
  <rect x="388" y="388" width="38" height="38" rx="8" fill="#c660ff" opacity="0.88"/>
  <text x="256" y="338" text-anchor="middle" font-family="monospace" font-weight="bold" font-size="306" fill="#070a10" opacity="0.65" dy="8">@</text>
  <text x="256" y="338" text-anchor="middle" font-family="monospace" font-weight="bold" font-size="306" fill="url(#gold)">@</text>
</svg>
"""


def build_macos_crest_svg():
    """Return 1024x1024 Apple HIG inset rounded squircle obsidian-gold crest SVG."""
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1b263d"/>
      <stop offset="100%" stop-color="#0b0e14"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="46%" r="48%">
      <stop offset="0%" stop-color="#ffd23f" stop-opacity="0.26"/>
      <stop offset="65%" stop-color="#60c4ff" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="#0b0e14" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ffe048"/>
      <stop offset="50%" stop-color="#4ce878"/>
      <stop offset="100%" stop-color="#60c4ff"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#fff4b0"/>
      <stop offset="52%" stop-color="#ffd23f"/>
      <stop offset="100%" stop-color="#c98212"/>
    </linearGradient>
    <filter id="drop" x="-12%" y="-10%" width="124%" height="128%">
      <feDropShadow dx="0" dy="18" stdDeviation="20" flood-color="#000000" flood-opacity="0.46"/>
    </filter>
  </defs>
  <!-- Apple HIG ~10% inset (824x824 squircle centered in 1024x1024 canvas) -->
  <g filter="url(#drop)">
    <rect x="100" y="100" width="824" height="824" rx="186" fill="url(#bg)" stroke="url(#rim)" stroke-width="26"/>
    <rect x="100" y="100" width="824" height="824" rx="186" fill="url(#glow)"/>
  </g>
  <rect x="158" y="158" width="708" height="708" rx="136" fill="none" stroke="#2c3a54" stroke-width="11"/>
  <g opacity="0.24" stroke="#60c4ff" stroke-width="6">
    <line x1="176" y1="358" x2="848" y2="358"/>
    <line x1="176" y1="666" x2="848" y2="666"/>
    <line x1="358" y1="176" x2="358" y2="848"/>
    <line x1="666" y1="176" x2="666" y2="848"/>
  </g>
  <rect x="224" y="224" width="62" height="62" rx="14" fill="#4ce878" opacity="0.90"/>
  <rect x="738" y="224" width="62" height="62" rx="14" fill="#ff5656" opacity="0.90"/>
  <rect x="224" y="738" width="62" height="62" rx="14" fill="#60c4ff" opacity="0.90"/>
  <rect x="738" y="738" width="62" height="62" rx="14" fill="#c660ff" opacity="0.90"/>
  <text x="512" y="654" text-anchor="middle" font-family="monospace" font-weight="bold" font-size="524" fill="#070a10" opacity="0.65" dy="14">@</text>
  <text x="512" y="654" text-anchor="middle" font-family="monospace" font-weight="bold" font-size="524" fill="url(#gold)">@</text>
</svg>
"""


def render_svg_png(svg_text, out_png, width, height, tmp_dir):
    svg_path = os.path.join(tmp_dir, "tmp.svg")
    with open(svg_path, "w", encoding="ascii") as f:
        f.write(svg_text)
    subprocess.run([
        "magick", "-background", "none", svg_path,
        "-resize", f"{width}x{height}!",
        "PNG32:" + out_png,
    ], check=True)


def generate_windows_ico(svg_text, out_ico, tmp_dir):
    """Build multi-resolution RGBA Windows ICO (16, 24, 32, 48, 64, 128, 256)."""
    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = []
    for sz in sizes:
        frame = os.path.join(tmp_dir, f"ico_{sz}.png")
        render_svg_png(svg_text, frame, sz, sz, tmp_dir)
        frames.append(frame)
    subprocess.run(["magick"] + frames + [out_ico], check=True)
    lines = subprocess.check_output(
        ["magick", "identify", "-format", "%wx%h\n", out_ico]
    ).decode("utf-8").strip().splitlines()
    expected = [f"{s}x{s}" for s in sizes]
    if lines != expected:
        raise RuntimeError(f"{out_ico}: expected ICO frames {expected}, got {lines}")
    kb = os.path.getsize(out_ico) / 1024.0
    print(f"[brand] {os.path.relpath(out_ico)} -> {len(lines)} frames ({','.join(lines)}), {kb:.1f} KiB")


def build_tiled_dungeon_backdrop(dcss_dir, idx, width, height, tile_scale, tmp_dir, out_png):
    """Build a crisp atmospheric tiled dungeon stone/wall backdrop with vignette."""
    floor_tile = extract_sprite(dcss_dir, idx, "dngn/floor_stone", tile_scale, os.path.join(tmp_dir, "bg_floor.png"))
    wall_tile = extract_sprite(dcss_dir, idx, "dngn/wall_vault", tile_scale, os.path.join(tmp_dir, "bg_wall.png"))
    ts = 32 * tile_scale
    # Tile floor across full canvas, add top & bottom vault wall framing bands, darken cleanly
    floor_tiled = os.path.join(tmp_dir, "floor_tiled.png")
    wall_row = os.path.join(tmp_dir, "wall_row.png")
    subprocess.run(["magick", "-size", f"{width}x{height}", f"tile:{floor_tile}", floor_tiled], check=True)
    subprocess.run(["magick", "-size", f"{width}x{ts}", f"tile:{wall_tile}", wall_row], check=True)
    subprocess.run([
        "magick", floor_tiled,
        wall_row, "-gravity", "north", "-compose", "Over", "-composite",
        wall_row, "-gravity", "south", "-compose", "Over", "-composite",
        # Dark obsidian atmospheric grade so foreground sprites & gold typography pop
        "(", "-size", f"{width}x{height}", "xc:#0a0e16", "-alpha", "set",
        "-channel", "A", "-evaluate", "set", "54%", "+channel", ")",
        "-compose", "Over", "-composite",
        # Subtle warm torchlight radial lift in center
        "(", "-size", f"{width}x{height}", "radial-gradient:#ffd23f30-#080b11d8", ")",
        "-compose", "Over", "-composite",
        "PNG32:" + out_png,
    ], check=True)
    return out_png


def generate_grid_portrait(dcss_dir, idx, out_png, font_sans, font_serif, tmp_dir):
    """600x900 Steam vertical library capsule."""
    W, H = 600, 900
    bg = build_tiled_dungeon_backdrop(dcss_dir, idx, W, H, 2, tmp_dir, os.path.join(tmp_dir, "port_bg.png"))

    # Extract crisp 4x (128x128) & 3x (96x96) CC0 hero/boss/loot sprites
    sp = {
        "morgoth": extract_sprite(dcss_dir, idx, "custom/morgoth", 4, os.path.join(tmp_dir, "p_morgoth.png")),
        "dragon": extract_sprite(dcss_dir, idx, "mon/dragons_fire_dragon", 4, os.path.join(tmp_dir, "p_dragon.png")),
        "beholder": extract_sprite(dcss_dir, idx, "custom/beholder", 3, os.path.join(tmp_dir, "p_beholder.png")),
        "warden": extract_sprite(dcss_dir, idx, "mon/abyss_herald_of_the_abyss", 3, os.path.join(tmp_dir, "p_warden.png")),
        "hero": extract_equipped_hero(dcss_dir, idx, 4, tmp_dir, os.path.join(tmp_dir, "p_hero.png")),
        "home": extract_sprite(dcss_dir, idx, "custom/player_home", 3, os.path.join(tmp_dir, "p_home.png")),
        "orb": extract_sprite(dcss_dir, idx, "item/orb_of_zot1", 2, os.path.join(tmp_dir, "p_orb.png")),
        "staff": extract_sprite(dcss_dir, idx, "item/weapon_spwpn_wucad_mu", 2, os.path.join(tmp_dir, "p_staff.png")),
        "crown": extract_sprite(dcss_dir, idx, "item/armour_urand_crown_of_vainglory", 2, os.path.join(tmp_dir, "p_crown.png")),
    }

    # Gold title banner overlay via SVG for crisp gradient typography
    header_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 900" width="600" height="900">
  <defs>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffe048"/>
      <stop offset="50%" stop-color="#4ce878"/>
      <stop offset="100%" stop-color="#60c4ff"/>
    </linearGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#fff6bd"/>
      <stop offset="55%" stop-color="#ffd23f"/>
      <stop offset="100%" stop-color="#c98010"/>
    </linearGradient>
    <radialGradient id="stage" cx="50%" cy="56%" r="36%">
      <stop offset="0%" stop-color="#ffd23f" stop-opacity="0.22"/>
      <stop offset="65%" stop-color="#60c4ff" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#0b0e14" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect x="14" y="14" width="572" height="872" rx="18" fill="none" stroke="url(#rim)" stroke-width="5" opacity="0.9"/>
  <rect x="24" y="24" width="552" height="852" rx="12" fill="none" stroke="#30405c" stroke-width="2" opacity="0.8"/>
  <rect x="24" y="24" width="552" height="852" fill="url(#stage)"/>
  <!-- Top crest pill -->
  <rect x="128" y="46" width="344" height="32" rx="16" fill="#0d1320" fill-opacity="0.88" stroke="#3c5070" stroke-width="1.5"/>
  <!-- Bottom plate -->
  <rect x="44" y="756" width="512" height="96" rx="14" fill="#0c111c" fill-opacity="0.88" stroke="#2c3a54" stroke-width="2"/>
  <line x1="76" y1="760" x2="524" y2="760" stroke="url(#rim)" stroke-width="3" opacity="0.85"/>
  <!-- Subtle ground contact shadows under sprites -->
  <ellipse cx="300" cy="402" rx="54" ry="14" fill="#05070c" opacity="0.72"/>
  <ellipse cx="144" cy="456" rx="46" ry="12" fill="#05070c" opacity="0.68"/>
  <ellipse cx="456" cy="456" rx="46" ry="12" fill="#05070c" opacity="0.68"/>
  <ellipse cx="152" cy="610" rx="38" ry="10" fill="#05070c" opacity="0.65"/>
  <ellipse cx="448" cy="610" rx="38" ry="10" fill="#05070c" opacity="0.65"/>
  <ellipse cx="300" cy="670" rx="48" ry="13" fill="#05070c" opacity="0.78"/>
</svg>
"""
    frame_png = os.path.join(tmp_dir, "port_frame.png")
    render_svg_png(header_svg, frame_png, W, H, tmp_dir)

    subprocess.run([
        "magick", bg,
        frame_png, "-compose", "Over", "-composite",
        # Monsters & Sanctuary Diorama
        sp["morgoth"], "-gravity", "northwest", "-geometry", "+236+274", "-composite",
        sp["dragon"], "-gravity", "northwest", "-geometry", "+80+332", "-composite",
        sp["warden"], "-gravity", "northwest", "-geometry", "+408+356", "-composite",
        sp["beholder"], "-gravity", "northwest", "-geometry", "+104+506", "-composite",
        sp["home"], "-gravity", "northwest", "-geometry", "+400+510", "-composite",
        # Glowing loot row
        sp["staff"], "-gravity", "northwest", "-geometry", "+168+644", "-composite",
        sp["orb"], "-gravity", "northwest", "-geometry", "+368+644", "-composite",
        sp["crown"], "-gravity", "northwest", "-geometry", "+268+454", "-composite",
        # Hero in front center
        sp["hero"], "-gravity", "northwest", "-geometry", "+236+544", "-composite",
        # Typography
        "-gravity", "north",
        "-font", font_sans, "-pointsize", "14", "-fill", "#8ed6ff",
        "-annotate", "+0+54", "FROGCOMPOSBAND  x  DCSS TACTICS",
        "-font", font_serif, "-pointsize", "72", "-fill", "#05070c",
        "-annotate", "+3+106", "CRAWLBAND",
        "-fill", "#ffd84d",
        "-annotate", "+0+102", "CRAWLBAND",
        "-font", font_sans, "-pointsize", "17", "-fill", "#cbd8ec",
        "-annotate", "+0+186", "MAXIMALIST TACTICAL ROGUELIKE",
        "-font", font_sans, "-pointsize", "16", "-fill", "#ffe066",
        "-annotate", "+0+778", "74 RACES  *  52 CLASSES  *  8 SPRINTS",
        "-font", font_sans, "-pointsize", "14", "-fill", "#9bb0cc",
        "-annotate", "+0+812", "2,228 CC0 TILES  |  ASCII F10  |  CRAWLBAND.ORG",
        "PNG32:" + out_png,
    ], check=True)


def generate_hero_banner(dcss_dir, idx, out_png, tmp_dir):
    """1920x620 Steam wide library hero banner (left side open for logo.png overlay)."""
    W, H = 1920, 620
    bg = build_tiled_dungeon_backdrop(dcss_dir, idx, W, H, 2, tmp_dir, os.path.join(tmp_dir, "hero_bg.png"))

    sp = {
        "morgoth": extract_sprite(dcss_dir, idx, "custom/morgoth", 5, os.path.join(tmp_dir, "h_morgoth.png")),
        "serpent": extract_sprite(dcss_dir, idx, "mon/player_jormungandr", 5, os.path.join(tmp_dir, "h_serpent.png")),
        "dragon": extract_sprite(dcss_dir, idx, "mon/dragons_fire_dragon", 4, os.path.join(tmp_dir, "h_dragon.png")),
        "beholder": extract_sprite(dcss_dir, idx, "custom/beholder", 4, os.path.join(tmp_dir, "h_beholder.png")),
        "lancer": extract_sprite(dcss_dir, idx, "mon/abyss_abyssal_acolyte", 4, os.path.join(tmp_dir, "h_lancer.png")),
        "mimic": extract_sprite(dcss_dir, idx, "custom/chest_mimic", 3, os.path.join(tmp_dir, "h_mimic.png")),
        "hero": extract_equipped_hero(dcss_dir, idx, 4, tmp_dir, os.path.join(tmp_dir, "h_hero.png")),
        "tonberry": extract_sprite(dcss_dir, idx, "custom/tonberry", 4, os.path.join(tmp_dir, "h_tonberry.png")),
        "home": extract_sprite(dcss_dir, idx, "custom/player_home", 4, os.path.join(tmp_dir, "h_home.png")),
        "orb": extract_sprite(dcss_dir, idx, "item/orb_of_zot1", 3, os.path.join(tmp_dir, "h_orb.png")),
    }

    accent_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 620" width="1920" height="620">
  <defs>
    <linearGradient id="leftFade" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#070a10" stop-opacity="0.88"/>
      <stop offset="44%" stop-color="#0a0e17" stop-opacity="0.52"/>
      <stop offset="100%" stop-color="#0a0e17" stop-opacity="0.12"/>
    </linearGradient>
    <linearGradient id="beam" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#60c4ff" stop-opacity="0.0"/>
      <stop offset="45%" stop-color="#60c4ff" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="#ff5656" stop-opacity="0.85"/>
    </linearGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffe048"/>
      <stop offset="50%" stop-color="#4ce878"/>
      <stop offset="100%" stop-color="#60c4ff"/>
    </linearGradient>
    <radialGradient id="battleGlow" cx="74%" cy="52%" r="28%">
      <stop offset="0%" stop-color="#ffd23f" stop-opacity="0.24"/>
      <stop offset="60%" stop-color="#ff5656" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#0b0e14" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect x="0" y="0" width="1920" height="620" fill="url(#leftFade)"/>
  <rect x="0" y="0" width="1920" height="620" fill="url(#battleGlow)"/>
  <!-- Subtle arcane telegraph beam between hero side and bosses -->
  <line x1="1120" y1="365" x2="1495" y2="270" stroke="url(#beam)" stroke-width="10" stroke-linecap="round" opacity="0.55"/>
  <line x1="1120" y1="365" x2="1495" y2="270" stroke="#ffffff" stroke-width="2" stroke-linecap="round" opacity="0.65"/>
  <!-- Ground shadows -->
  <ellipse cx="1050" cy="434" rx="54" ry="14" fill="#04060a" opacity="0.76"/>
  <ellipse cx="920" cy="462" rx="44" ry="12" fill="#04060a" opacity="0.70"/>
  <ellipse cx="1445" cy="390" rx="66" ry="16" fill="#04060a" opacity="0.76"/>
  <ellipse cx="1660" cy="364" rx="66" ry="16" fill="#04060a" opacity="0.76"/>
  <ellipse cx="1290" cy="482" rx="44" ry="12" fill="#04060a" opacity="0.70"/>
  <ellipse cx="1770" cy="482" rx="44" ry="12" fill="#04060a" opacity="0.70"/>
  <!-- Top & bottom accent hairlines -->
  <rect x="0" y="0" width="1920" height="5" fill="url(#rim)" opacity="0.85"/>
  <rect x="0" y="615" width="1920" height="5" fill="url(#rim)" opacity="0.85"/>
</svg>
"""
    acc_png = os.path.join(tmp_dir, "hero_acc.png")
    render_svg_png(accent_svg, acc_png, W, H, tmp_dir)

    subprocess.run([
        "magick", bg,
        acc_png, "-compose", "Over", "-composite",
        # Cozy Home & Hero vanguard (center-right)
        sp["home"], "-gravity", "northwest", "-geometry", "+805+200", "-composite",
        sp["tonberry"], "-gravity", "northwest", "-geometry", "+856+338", "-composite",
        sp["hero"], "-gravity", "northwest", "-geometry", "+986+310", "-composite",
        sp["orb"], "-gravity", "northwest", "-geometry", "+1126+410", "-composite",
        # Boss & Monster legion (right)
        sp["dragon"], "-gravity", "northwest", "-geometry", "+1240+154", "-composite",
        sp["morgoth"], "-gravity", "northwest", "-geometry", "+1365+232", "-composite",
        sp["serpent"], "-gravity", "northwest", "-geometry", "+1580+208", "-composite",
        sp["beholder"], "-gravity", "northwest", "-geometry", "+1226+360", "-composite",
        sp["lancer"], "-gravity", "northwest", "-geometry", "+1520+382", "-composite",
        sp["mimic"], "-gravity", "northwest", "-geometry", "+1722+398", "-composite",
        "PNG32:" + out_png,
    ], check=True)


def generate_transparent_logo(out_png, font_serif, font_sans, tmp_dir):
    """1280x400 transparent RGBA Steam library overlay logo."""
    W, H = 1280, 400
    # Left crest emblem rendered cleanly onto transparent canvas + sculpted gold wordmark
    crest_png = os.path.join(tmp_dir, "logo_crest.png")
    render_svg_png(build_crest_svg(maskable=False), crest_png, 240, 240, tmp_dir)

    bar_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 400" width="1280" height="400">
  <defs>
    <linearGradient id="rim" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffe048"/>
      <stop offset="50%" stop-color="#4ce878"/>
      <stop offset="100%" stop-color="#60c4ff"/>
    </linearGradient>
  </defs>
  <rect x="330" y="246" width="870" height="6" rx="3" fill="url(#rim)"/>
</svg>
"""
    bar_png = os.path.join(tmp_dir, "logo_bar.png")
    render_svg_png(bar_svg, bar_png, W, H, tmp_dir)

    subprocess.run([
        "magick", "-size", f"{W}x{H}", "xc:none",
        crest_png, "-gravity", "northwest", "-geometry", "+56+80", "-compose", "Over", "-composite",
        bar_png, "-compose", "Over", "-composite",
        # Dark drop shadow + crisp gold title
        "-gravity", "northwest",
        "-font", font_serif, "-pointsize", "134",
        "-fill", "#05070c", "-annotate", "+330+104", "CRAWLBAND",
        "-fill", "#ffd84d", "-annotate", "+324+98", "CRAWLBAND",
        # Subtitle with crisp shadow
        "-font", font_sans, "-pointsize", "30",
        "-fill", "#05070c", "-annotate", "+334+274", "MAXIMALIST TACTICAL ROGUELIKE",
        "-fill", "#dceaff", "-annotate", "+331+271", "MAXIMALIST TACTICAL ROGUELIKE",
        "PNG32:" + out_png,
    ], check=True)


def verify_rgba_png(path, expected_w, expected_h):
    dims = subprocess.check_output(
        ["magick", "identify", "-format", "%w %h %[channels]", path]
    ).decode("utf-8").strip().split()
    w, h = int(dims[0]), int(dims[1])
    if (w, h) != (expected_w, expected_h):
        raise RuntimeError(f"{path}: expected {expected_w}x{expected_h}, got {w}x{h}")
    sz = os.path.getsize(path)
    print(f"[brand] {os.path.relpath(path)} -> {w}x{h} ({dims[2]}), {sz / 1024.0:.1f} KiB")


def main():
    ap = argparse.ArgumentParser(description="Generate CrawlBand CC0 PWA icons & Steam library art.")
    ap.add_argument("--repo-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args()

    repo = os.path.abspath(args.repo_root)
    dcss_dir = os.path.join(repo, "lib", "xtra", "dcss32")
    icons_dir = os.path.join(repo, "site", "assets", "icons")
    steam_dir = os.path.join(repo, "share", "steam")
    os.makedirs(icons_dir, exist_ok=True)
    os.makedirs(steam_dir, exist_ok=True)

    idx = load_tile_index(dcss_dir)
    font_sans = find_font("sans:bold")
    font_serif = find_font("serif:bold")

    tmp_dir = tempfile.mkdtemp(prefix="crawlband_brand_")
    try:
        # 1. PWA Icons + Native Desktop Icons (macOS 1024px & Windows ICO) + Steam Icon
        crest_std = build_crest_svg(maskable=False)
        crest_mask = build_crest_svg(maskable=True)
        crest_macos = build_macos_crest_svg()

        p192 = os.path.join(icons_dir, "icon-192.png")
        p512 = os.path.join(icons_dir, "icon-512.png")
        pmask = os.path.join(icons_dir, "icon-maskable-512.png")
        sicon = os.path.join(steam_dir, "icon.png")
        mac1024 = os.path.join(repo, "share", "crawlband-1024.png")
        winico = os.path.join(repo, "share", "crawlband.ico")

        render_svg_png(crest_std, p192, 192, 192, tmp_dir)
        render_svg_png(crest_std, p512, 512, 512, tmp_dir)
        render_svg_png(crest_mask, pmask, 512, 512, tmp_dir)
        render_svg_png(crest_std, sicon, 256, 256, tmp_dir)
        render_svg_png(crest_macos, mac1024, 1024, 1024, tmp_dir)
        generate_windows_ico(crest_std, winico, tmp_dir)

        # 2. Steam Library Suite
        sgrid = os.path.join(steam_dir, "grid_portrait.png")
        shero = os.path.join(steam_dir, "hero.png")
        slogo = os.path.join(steam_dir, "logo.png")

        generate_grid_portrait(dcss_dir, idx, sgrid, font_sans, font_serif, tmp_dir)
        generate_hero_banner(dcss_dir, idx, shero, tmp_dir)
        generate_transparent_logo(slogo, font_serif, font_sans, tmp_dir)

        # 3. Verify dimensions & RGBA channels
        verify_rgba_png(p192, 192, 192)
        verify_rgba_png(p512, 512, 512)
        verify_rgba_png(pmask, 512, 512)
        verify_rgba_png(sicon, 256, 256)
        verify_rgba_png(mac1024, 1024, 1024)
        verify_rgba_png(sgrid, 600, 900)
        verify_rgba_png(shero, 1920, 620)
        verify_rgba_png(slogo, 1280, 400)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
