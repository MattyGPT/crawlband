#!/usr/bin/env python3
"""
CrawlBand Compendium / Catalog JSON Generator (`crawlband.org`).

Stdlib-only Python 3 generator that parses live CrawlBand sources:
  - lib/edit/{k,a,e,r,d,f}_info.txt
  - lib/xtra/dcss32/tiles_index.txt & lib/pref/tiles-dcss32.prf
  - src/defines.h, src/crawlband_sets.c, src/py_birth.c, src/classes.c
  - lib/help/{Races,MonsterRaces,Classes}.txt

Outputs compact JSON datasets to site/data/:
  weapons.json, armor.json, items.json, artifacts.json, egos.json,
  monsters.json, dungeons.json, builds.json, summary.json
"""

import argparse
import datetime
import json
import os
import re
import shutil
import sys

ATLAS_PATHS = [
    "assets/tiles/atlas_dngn.png",
    "assets/tiles/atlas_mon.png",
    "assets/tiles/atlas_item.png",
    "assets/tiles/atlas_player.png",
    "assets/tiles/atlas_misc.png",
    "assets/tiles/atlas_custom.png",
]

CLASS_SPRITE_KEYS = {
    "Warrior": "item/weapon_long_sword1",
    "Berserker": "item/weapon_battle_axe1",
    "Paladin": "item/weapon_blessed_blade",
    "Cavalry": "item/weapon_urand_force_lance",
    "Duelist": "item/weapon_rapier1",
    "Samurai": "item/weapon_urand_katana",
    "Weaponmaster": "item/weapon_greatsword1",
    "Weaponsmith": "item/weapon_hammer1",
    "Mauler": "item/weapon_giant_spiked_club",
    "Blood-Knight": "item/weapon_urand_bloodbane",
    "Chaos-Warrior": "item/weapon_spwpn_sword_of_cerebov",
    "Rune-Knight": "item/rune_elven",
    "Archer": "item/weapon_longbow1",
    "Ranger": "item/armour_hat_archer",
    "Sniper": "item/weapon_arbalest1",
    "Rogue": "item/weapon_dagger",
    "Ninja": "item/armour_urand_hood_assassin",
    "Scout": "item/armour_urand_assassin",
    "Archaeologist": "item/armour_hat_explorer",
    "Mage": "item/armour_wizard_hat",
    "High-Mage": "item/weapon_spwpn_wucad_mu",
    "Sorcerer": "item/book_purple",
    "Necromancer": "item/book_book_of_the_dead",
    "Priest": "item/book_white",
    "Monk": "item/armour_urand_fencer",
    "Force-Trainer": "item/orb_of_zot1",
    "Mystic": "item/staff_staff_artefact1",
    "Mindcrafter": "item/armour_orb",
    "Psion": "mon/aberrations_glowing_orange_brain",
    "Mirror-Master": "item/misc_phantom_mirror",
    "Time-Lord": "item/misc_quad",
    "Warlock": "item/weapon_spwpn_sceptre_of_asmodeus",
    "Red-Mage": "item/book_red",
    "Blue-Mage": "item/book_dark_blue",
    "Gray-Mage": "item/book_light_gray",
    "Yellow-Mage": "item/book_yellow",
    "Blood-Mage": "item/potion_ruby",
    "Rage-Mage": "item/weapon_spwpn_wrath_of_trog",
    "Warrior-Mage": "item/weapon_urand_spellbinder",
    "Magic-Eater": "item/wand_gem_silver",
    "Devicemaster": "item/misc_lightning_rod",
    "Alchemist": "item/potion_emerald",
    "Bard": "item/misc_horn",
    "Beastmaster": "item/misc_box_of_beasts",
    "Disciple": "item/amulet_diamond",
    "Wild-Talent": "item/rune_abyss",
    "Skillmaster": "item/book_manual1",
    "Tourist": "item/misc_voucher",
    "Lawyer": "item/scroll_scroll",
    "Politician": "item/armour_urand_crown_of_vainglory",
    "Ninja-Lawyer": "item/weapon_urand_throatcutter",
    "Monster": "mon/dragons_fire_dragon",
}

SPRINT_SPRITE_KEYS = {
    "pits": "mon/abyss_herald_of_the_abyss",
    "linesprint": "item/weapon_urand_dark_maul",
    "draft": "item/armour_urand_crown_of_vainglory",
    "pocket": "mon/player_jormungandr",
    "predator": "mon/dragons_fire_dragon",
    "vaults": "item/armour_urand_forgewarden",
    "dojo": "mon/abyss_abyssal_acolyte",
    "ziggurat": "item/misc_zigfig",
}

TVAL_WEAPON_CAT = {
    23: "Blades",
    21: "Blunt & Hafted",
    20: "Blunt & Hafted",
    22: "Polearms",
    19: "Launchers",
    16: "Ammunition",
    17: "Ammunition",
    18: "Ammunition",
}

TVAL_ARMOR_SLOT = {
    36: "Body Armor",
    37: "Body Armor",
    38: "Dragon Scale Mail",
    34: "Shields",
    35: "Cloaks",
    32: "Helms & Crowns",
    33: "Helms & Crowns",
    31: "Gloves",
    30: "Boots",
}

TVAL_SLOT_LABEL = {
    16: "Shot", 17: "Arrow", 18: "Bolt", 19: "Launcher",
    20: "Digger", 21: "Hafted", 22: "Polearm", 23: "Blade",
    30: "Boots", 31: "Gloves", 32: "Helm", 33: "Crown",
    34: "Shield", 35: "Cloak", 36: "Soft Armor", 37: "Hard Armor",
    38: "Dragon Scale Mail", 39: "Light", 40: "Amulet", 45: "Ring",
    55: "Staff", 65: "Wand", 66: "Rod", 70: "Scroll", 75: "Potion",
    80: "Provision",
}

TVAL_ITEM_CAT = {
    75: "Potions",
    76: "Potions",
    70: "Scrolls",
    80: "Mushrooms & Provisions",
    45: "Rings",
    40: "Amulets",
    65: "Wands",
    55: "Staves",
    66: "Rods",
    39: "Lights & Utility",
    7: "Lights & Utility",
    4: "Lights & Utility",
    5: "Lights & Utility",
    11: "Lights & Utility",
    12: "Lights & Utility",
    13: "Lights & Utility",
    14: "Lights & Utility",
    77: "Lights & Utility",
}


def clean_item_name(raw):
    s = raw.strip()
    if s.startswith("& "):
        s = s[2:]
    s = s.replace("~", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def strip_zdoc_tags(text):
    s = re.sub(r"</?(?:color|style|topic|link|indent|tab)[^>]*>", "", text)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def load_version(defines_h):
    major = minor = extra = ""
    patch = ""
    with open(defines_h, "r", encoding="latin-1") as f:
        for line in f:
            m = re.match(r'^#define\s+VER_MAJOR\s+(\d+)', line)
            if m: major = m.group(1)
            m = re.match(r'^#define\s+VER_MINOR\s+(\d+)', line)
            if m: minor = m.group(1)
            m = re.match(r'^#define\s+VER_PATCH\s+"([^"]+)"', line)
            if m: patch = m.group(1)
            m = re.match(r'^#define\s+VER_EXTRA\s+(\d+)', line)
            if m: extra = m.group(1)
    return f"{major}.{minor}.{patch}.{extra}"


def load_tile_maps(repo_root):
    idx_path = os.path.join(repo_root, "lib", "xtra", "dcss32", "tiles_index.txt")
    prf_path = os.path.join(repo_root, "lib", "pref", "tiles-dcss32.prf")
    idx = {}
    with open(idx_path, "r", encoding="ascii") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            key, a, c, r = s.split()
            idx[key] = (int(a), int(c), int(r))

    def mk_sprite(key, tint):
        a, c, r = idx[key]
        return {"a": a, "c": c, "r": r, "tint": tint}

    maps = {"F": {}, "K": {}, "A": {}, "R": {}, "P": {}, "B": {}, "idx": idx, "index_count": len(idx)}
    with open(prf_path, "r", encoding="ascii") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            p = s.split(":")
            if p[0] == "F":
                maps["F"][int(p[1])] = mk_sprite(p[2], p[3])
            elif p[0] == "K":
                maps["K"][(int(p[1]), int(p[2]))] = mk_sprite(p[3], p[4])
            elif p[0] == "A":
                maps["A"][int(p[1])] = mk_sprite(p[2], p[3])
            elif p[0] == "R":
                maps["R"][int(p[1])] = mk_sprite(p[2], p[3])
            elif p[0] == "P":
                maps["P"][int(p[1])] = mk_sprite(p[2], p[3])
            elif p[0] == "B":
                maps["B"][int(p[1])] = (mk_sprite(p[2], p[4]), mk_sprite(p[3], p[5]))
    return maps


def sprite_by_key(tile_maps, key, tint="FFFFFF"):
    assert "_i_" not in key, f"Inventory overlay badge forbidden as standalone sprite: {key}"
    a, c, r = tile_maps["idx"][key]
    return {"a": a, "c": c, "r": r, "tint": tint}


def map_ego_sprite(e, tile_maps):
    eid = e["id"]
    nl = e["name"].lower()
    slots = set(e["slots"])
    flags = set(e["flags"])

    # CrawlBand 9 signature new egos (270..278) -- full 32x32 sprites only!
    new_ego_map = {
        270: "item/rune_abyss",                       # of the Warped
        271: "item/misc_lightning_rod",               # of the Energetic
        272: "item/weapon_spwpn_scythe_of_curses",    # of the Flayed
        273: "item/armour_urand_boreal_bulwark",      # of Shielding
        274: "item/weapon_spwpn_wucad_mu",            # of the Archmage
        275: "item/weapon_spwpn_mace_of_variability", # of Chaos-Weaving
        276: "item/armour_urand_forgewarden",         # of Bunkering
        277: "item/armour_urand_war",                 # Clawed
        278: "item/weapon_urand_storm_bow",           # of Ricochet
    }
    if eid in new_ego_map and new_ego_map[eid] in tile_maps["idx"]:
        return sprite_by_key(tile_maps, new_ego_map[eid])

    is_weapon_like = bool(slots & {"WEAPON", "BOW", "AMMO", "DIGGER"})
    if is_weapon_like:
        rules = [
            (("chaos", "chaotic", "trump"), "item/weapon_spwpn_sword_of_cerebov"),
            (("fire", "flame", "burn", "brand_fire"), "item/weapon_urand_flaming_death"),
            (("cold", "frost", "ice", "freez"), "item/weapon_urand_frostbite"),
            (("elec", "shock", "lightning", "storm"), "item/weapon_urand_arc_blade"),
            (("acid", "melt", "corro", "digg"), "item/weapon_urand_plutonium"),
            (("pois", "venom", "viper", "morgul"), "item/weapon_urand_snakebite"),
            (("vamp", "blood", "drain", "death"), "item/weapon_spwpn_vampires_tooth"),
            (("holy", "bless", "western", "gondolin", "crusade", "life", "slay_evil", "slay_demon", "slay_undead"), "item/weapon_blessed_blade"),
            (("speed", "quick", "extra attack", "blows", "daemon"), "item/weapon_quickblade1"),
            (("anti", "mage", "dispel", "armageddon"), "item/weapon_urand_spellbinder"),
            (("vorpal", "sharp", "slay", "kill", "nature", "lance"), "item/weapon_urand_wyrmbane"),
            (("defend", "protect", "parry"), "item/weapon_urand_guard"),
            (("heavy", "might", "force"), "item/weapon_urand_dark_maul"),
            (("return", "velocity", "accura", "sniper"), "item/weapon_urand_sniper"),
        ]
        for words, key in rules:
            if (any(w in nl for w in words) or any(any(w.upper() in fl for w in words) for fl in flags)) and key in tile_maps["idx"]:
                return sprite_by_key(tile_maps, key)
        if "BOW" in slots or "AMMO" in slots:
            return sprite_by_key(tile_maps, "item/weapon_urand_zephyr")
        return sprite_by_key(tile_maps, "item/weapon_urand_order")

    if "DEVICE" in slots or "WAND" in slots or "STAFF" in slots or "ROD" in slots:
        if "STAFF" in slots:
            return sprite_by_key(tile_maps, "item/staff_staff_artefact1")
        return sprite_by_key(tile_maps, "item/wand_gem_gold")
    if "LITE" in slots:
        return sprite_by_key(tile_maps, "item/misc_lantern")
    if "RING" in slots or "AMULET" in slots or "JEWELRY" in slots:
        if "RING" in slots and "AMULET" not in slots:
            return sprite_by_key(tile_maps, "item/ring_four_colour")
        return sprite_by_key(tile_maps, "item/amulet_diamond")

    # Armor / Shield / Helm / Cloak / Gloves / Boots egos (full 32x32 sprites only)
    armor_rules = [
        (("resist", "permanence", "elvenkind", "aman"), "item/armour_urand_resistance"),
        (("stealth", "shadow", "quiet", "bat"), "item/armour_urand_night"),
        (("magi", "archmagi", "lordliness", "intel", "wisdom", "mana"), "item/armour_urand_high_council"),
        (("speed", "haste", "sprint", "stride"), "item/armour_urand_seven_league_boots"),
        (("fly", "levit", "air", "wind"), "item/armour_urand_clouds"),
        (("reflect", "mirror"), "item/misc_phantom_mirror"),
        (("invis", "see", "telep", "esp", "sight", "aware", "search"), "item/armour_urand_scarf_invisibility"),
        (("fire", "flame"), "item/armour_urand_salamander"),
        (("cold", "frost", "ice"), "item/armour_urand_ice_dragon_arcanist_scales"),
        (("pois", "venom"), "item/armour_urand_swamp_witch_scales"),
        (("acid", "corro"), "item/armour_acid_dragon_armour"),
        (("power", "might", "strength", "giant", "ogre", "troll"), "item/armour_urand_power_gloves"),
        (("dex", "agil", "free action", "slay"), "item/armour_urand_fencer"),
        (("regen", "life", "health"), "item/armour_urand_justicars_regalia"),
    ]
    for words, key in armor_rules:
        if any(w in nl for w in words) and key in tile_maps["idx"]:
            return sprite_by_key(tile_maps, key)
    if "SHIELD" in slots:
        return sprite_by_key(tile_maps, "item/armour_urand_storm_queen")
    if "HELM" in slots or "CROWN" in slots:
        return sprite_by_key(tile_maps, "item/armour_urand_crown_of_vainglory")
    if "CLOAK" in slots:
        return sprite_by_key(tile_maps, "item/armour_urand_thief")
    if "GLOVES" in slots:
        return sprite_by_key(tile_maps, "item/armour_urand_war")
    if "BOOTS" in slots:
        return sprite_by_key(tile_maps, "item/armour_urand_assassin")
    return sprite_by_key(tile_maps, "item/armour_urand_arcane_splint")


def parse_k_info(path):
    records = []
    cur = None
    auto_id = 0
    with open(path, "r", encoding="latin-1") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            if line.startswith("N:"):
                p = line.split(":")
                if p[1] == "*":
                    auto_id += 1
                    rid = auto_id
                else:
                    rid = int(p[1])
                    auto_id = rid
                cur = {
                    "id": rid, "raw_name": p[2] if len(p) > 2 else "",
                    "tval": None, "sval": None, "pval": 0,
                    "depth": 0, "weight": 0, "cost": 0,
                    "ac": 0, "damage": "0d0", "to_h": 0, "to_d": 0, "to_a": 0,
                    "alloc": [], "flags": [], "desc": [],
                }
                records.append(cur)
            elif cur is None:
                continue
            elif line.startswith("I:"):
                p = line.split(":")
                cur["tval"] = int(p[1])
                cur["sval"] = int(p[2])
                cur["pval"] = int(p[3]) if len(p) > 3 and p[3].lstrip("-").isdigit() else 0
            elif line.startswith("W:"):
                p = line.split(":")
                cur["depth"] = int(p[1]) if len(p) > 1 and p[1].isdigit() else 0
                cur["weight"] = int(p[3]) if len(p) > 3 and p[3].isdigit() else 0
                cur["cost"] = int(p[4]) if len(p) > 4 and p[4].isdigit() else 0
            elif line.startswith("P:"):
                p = line.split(":")
                cur["ac"] = int(p[1]) if len(p) > 1 and p[1].lstrip("-").isdigit() else 0
                cur["damage"] = p[2] if len(p) > 2 else "0d0"
                cur["to_h"] = int(p[3]) if len(p) > 3 and p[3].lstrip("-").isdigit() else 0
                cur["to_d"] = int(p[4]) if len(p) > 4 and p[4].lstrip("-").isdigit() else 0
                cur["to_a"] = int(p[5]) if len(p) > 5 and p[5].lstrip("-").isdigit() else 0
            elif line.startswith("A:"):
                cur["alloc"].append(line[2:].strip())
            elif line.startswith("F:"):
                for tok in line[2:].split("|"):
                    t = tok.strip()
                    if t:
                        cur["flags"].append(t)
            elif line.startswith("D:"):
                cur["desc"].append(line[2:].strip())
    return records


def parse_crawlband_sets(sets_c):
    text = open(sets_c, "r", encoding="latin-1").read()
    # Parse each set block inside _sets[...]
    sets = []
    block_pat = re.compile(
        r'\{\s*CRAWLBAND_SET_[A-Z_]+,\s*"([^"]+)",\s*(\d+),\s*\{([^}]+)\},\s*(\d+),\s*\{((?:\s*\{[^{}]*\}\s*,?)+)\s*\}\s*\}',
        re.S,
    )
    bonus_pat = re.compile(r'\{\s*(\d+),\s*"([^"]+)"\s*\}')
    for idx, m in enumerate(block_pat.finditer(text)):
        name = m.group(1)
        num_pieces = int(m.group(2))
        ids = [int(x.strip()) for x in m.group(3).split(",") if x.strip().isdigit() and int(x.strip()) > 0][:num_pieces]
        bonuses = [{"count": int(bm.group(1)), "text": bm.group(2)} for bm in bonus_pat.finditer(m.group(5))]
        sets.append({"set_id": idx, "name": name, "piece_ids": ids, "bonuses": bonuses})
    return sets


def parse_a_info(path):
    records = []
    cur = None
    with open(path, "r", encoding="latin-1") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            if line.startswith("N:"):
                p = line.split(":")
                cur = {
                    "id": int(p[1]), "name": p[2] if len(p) > 2 else "",
                    "tval": 0, "sval": 0, "pval": 0,
                    "depth": 0, "rarity": 0, "weight": 0, "cost": 0,
                    "ac": 0, "damage": "0d0", "to_h": 0, "to_d": 0, "to_a": 0,
                    "flags": [], "desc": [],
                }
                records.append(cur)
            elif cur is None:
                continue
            elif line.startswith("I:"):
                p = line.split(":")
                cur["tval"] = int(p[1])
                cur["sval"] = int(p[2])
                cur["pval"] = int(p[3]) if len(p) > 3 and p[3].lstrip("-").isdigit() else 0
            elif line.startswith("W:"):
                p = line.split(":")
                cur["depth"] = int(p[1]) if len(p) > 1 and p[1].isdigit() else 0
                cur["rarity"] = int(p[2]) if len(p) > 2 and p[2].isdigit() else 0
                cur["weight"] = int(p[3]) if len(p) > 3 and p[3].isdigit() else 0
                cur["cost"] = int(p[4]) if len(p) > 4 and p[4].isdigit() else 0
            elif line.startswith("P:"):
                p = line.split(":")
                cur["ac"] = int(p[1]) if len(p) > 1 and p[1].lstrip("-").isdigit() else 0
                cur["damage"] = p[2] if len(p) > 2 else "0d0"
                cur["to_h"] = int(p[3]) if len(p) > 3 and p[3].lstrip("-").isdigit() else 0
                cur["to_d"] = int(p[4]) if len(p) > 4 and p[4].lstrip("-").isdigit() else 0
                cur["to_a"] = int(p[5]) if len(p) > 5 and p[5].lstrip("-").isdigit() else 0
            elif line.startswith("F:"):
                for tok in line[2:].split("|"):
                    t = tok.strip()
                    if t:
                        cur["flags"].append(t)
            elif line.startswith("D:"):
                cur["desc"].append(line[2:].strip())
    return records


def parse_e_info(path):
    records = []
    cur = None
    with open(path, "r", encoding="latin-1") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            if line.startswith("N:"):
                p = line.split(":")
                cur = {
                    "id": int(p[1]), "name": p[2] if len(p) > 2 else "",
                    "slots": [], "rating": 0, "rarity": 0, "flags": [], "desc": [],
                }
                records.append(cur)
            elif cur is None:
                continue
            elif line.startswith("T:"):
                for tok in line[2:].split("|"):
                    t = tok.strip()
                    if t and t not in cur["slots"]:
                        cur["slots"].append(t)
            elif line.startswith("W:"):
                p = line.split(":")
                if len(p) > 1 and p[1].isdigit():
                    cur["rating"] = int(p[1])
                if len(p) > 3 and p[3].isdigit():
                    cur["rarity"] = int(p[3])
            elif line.startswith("F:"):
                for tok in line[2:].split("|"):
                    t = tok.strip()
                    if t:
                        cur["flags"].append(t)
            elif line.startswith("D:"):
                cur["desc"].append(line[2:].strip())
    return records


def parse_r_info(path):
    records = []
    cur = None
    with open(path, "r", encoding="latin-1") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            if line.startswith("N:"):
                p = line.split(":")
                cur = {
                    "id": int(p[1]), "name": p[2] if len(p) > 2 else "",
                    "char": "?", "attr": "w",
                    "speed": 0, "hp": "1d1", "ac": 0,
                    "level": 0, "rarity": 0, "xp": 0,
                    "blows": [], "spells": [], "flags": [], "desc": [],
                }
                records.append(cur)
            elif cur is None:
                continue
            elif line.startswith("G:"):
                p = line.split(":")
                cur["char"] = p[1] if len(p) > 1 else "?"
                cur["attr"] = p[2] if len(p) > 2 else "w"
            elif line.startswith("I:"):
                p = line.split(":")
                raw_spd = int(p[1]) if len(p) > 1 and p[1].lstrip("-").isdigit() else 110
                cur["speed"] = raw_spd - 110
                cur["hp"] = p[2] if len(p) > 2 else "1d1"
                cur["ac"] = int(p[4]) if len(p) > 4 and p[4].lstrip("-").isdigit() else 0
            elif line.startswith("W:"):
                p = line.split(":")
                cur["level"] = int(p[1]) if len(p) > 1 and p[1].isdigit() else 0
                cur["rarity"] = int(p[2]) if len(p) > 2 and p[2].isdigit() else 0
                cur["xp"] = int(p[4]) if len(p) > 4 and p[4].isdigit() else 0
            elif line.startswith("B:"):
                cur["blows"].append(line[2:].strip())
            elif line.startswith("S:"):
                for tok in line[2:].split("|"):
                    t = tok.strip()
                    if t and not t.startswith("1_IN_"):
                        cur["spells"].append(t)
            elif line.startswith("F:"):
                for tok in line[2:].split("|"):
                    t = tok.strip()
                    if t:
                        cur["flags"].append(t)
            elif line.startswith("D:"):
                cur["desc"].append(line[2:].strip())
    return records


def parse_d_info(path):
    records = []
    cur = None
    with open(path, "r", encoding="latin-1") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            if line.startswith("N:"):
                p = line.split(":")
                cur = {
                    "id": int(p[1]), "name": p[2] if len(p) > 2 else "",
                    "min_depth": 0, "max_depth": 0,
                    "hint": "", "reward": "",
                    "flags": [],
                }
                records.append(cur)
            elif cur is None:
                continue
            elif line.startswith("W:"):
                p = line.split(":")
                cur["min_depth"] = int(p[1]) if len(p) > 1 and p[1].isdigit() else 0
                cur["max_depth"] = int(p[2]) if len(p) > 2 and p[2].isdigit() else 0
            elif line.startswith("H:"):
                cur["hint"] = (cur["hint"] + " " + line[2:].strip()).strip()
            elif line.startswith("R:"):
                cur["reward"] = (cur["reward"] + " " + line[2:].strip()).strip()
            elif line.startswith("F:"):
                for tok in line[2:].split("|"):
                    t = tok.strip()
                    if t:
                        cur["flags"].append(t)
    return records


def classify_monster_family(m):
    if m["id"] >= 1395:
        return "CrawlBand Tactical"
    ch = m["char"]
    name_l = m["name"].lower()
    if ch == "A" or any(w in name_l for w in ("goddess", "god of", "olymp", "archon", "seraph", "angel", "zeus", "odin", "athena", "ares", "thor", "loki", "shiva", "vishnu", "brahma", "apollo", "artemis", "poseidon", "hades", "hera")):
        return "Pantheon Deities"
    if ch in ("d", "D"):
        return "Dragons"
    if ch in ("u", "U"):
        return "Demons"
    if ch in ("z", "s", "L", "V", "W", "G", "M"):
        return "Undead"
    if ch in ("P", "T", "O"):
        return "Giants & Trolls"
    if ch in ("p", "h", "o", "k", "t", "y", "n"):
        return "Humanoids"
    if ch in ("C", "Z", "f", "B", "b", "J", "R", "r", "q", "H", "F", "Y"):
        return "Animals & Beasts"
    if ch == "g":
        return "Constructs & Golems"
    if ch in ("E", "v"):
        return "Elementals & Vortices"
    if ch in ("S", "a", "c", "I", "K", "l", "w"):
        return "Spiders & Insects"
    if ch in ("j", "i", "m", ",", "#"):
        return "Jellies & Molds"
    return "Other"


def extract_monster_traits(m):
    traits = []
    fset = set(m["flags"])
    if "TACTICAL_WINDUP" in fset:
        traits.append("Wind-Up Beam")
    if "SLOT_SUPPRESS" in fset:
        traits.append("Slot-Suppress")
    if "UNIQUE" in fset:
        traits.append("Unique")
    if "GUARDIAN" in fset:
        traits.append("Guardian")
    if "NEVER_MOVE" in fset:
        traits.append("Immobile")
    if any(f.startswith("AURA_") for f in fset):
        traits.append("Aura")
    if any(s.startswith("S_") for s in m["spells"]):
        traits.append("Summoner")
    if any(s.startswith("BR_") for s in m["spells"]):
        traits.append("Breather")
    if m["spells"]:
        traits.append("Spellcaster")
    return traits


def parse_help_blurbs(path):
    """Extract first clean paragraph per <topic:Name> from lib/help/{Races,MonsterRaces,Classes}.txt."""
    blurbs = {}
    if not os.path.isfile(path):
        return blurbs
    text = open(path, "r", encoding="latin-1").read()
    parts = re.split(r"<topic:([^>]+)>", text)
    for i in range(1, len(parts) - 1, 2):
        topic = parts[i].strip()
        body = parts[i + 1]
        lines = body.splitlines()
        para = []
        started = False
        for line in lines[1:]:
            s = line.strip()
            if "<style:table>" in s or "<style:heading>" in s or s.startswith("Stats "):
                break
            if not s:
                if started:
                    break
                continue
            started = True
            para.append(s)
        blurb = strip_zdoc_tags(" ".join(para))
        if blurb:
            blurbs[topic.lower()] = blurb[:320] + ("..." if len(blurb) > 320 else "")
    return blurbs


def parse_builds(repo_root, tile_maps):
    defines_h = os.path.join(repo_root, "src", "defines.h")
    birth_c = os.path.join(repo_root, "src", "py_birth.c")
    classes_c = os.path.join(repo_root, "src", "classes.c")

    # Parse race/class badges from py_birth.c
    birth_src = open(birth_c, "r", encoding="latin-1").read()
    race_badges = {}
    class_badges = {}
    m_rb = re.search(r"static cptr _race_badge\b.*?\n\}", birth_src, re.S)
    if m_rb:
        cur_cases = []
        for line in m_rb.group(0).splitlines():
            cur_cases.extend(re.findall(r"case\s+(RACE_[A-Z0-9_]+):", line))
            mb = re.search(r'return\s+"\[(Starter|Exotic|Challenge|Monster)\]"', line)
            if mb:
                for c in cur_cases:
                    race_badges[c] = mb.group(1)
                cur_cases = []
    m_cb = re.search(r"static cptr _class_badge\b.*?\n\}", birth_src, re.S)
    if m_cb:
        cur_cases = []
        for line in m_cb.group(0).splitlines():
            cur_cases.extend(re.findall(r"case\s+(CLASS_[A-Z0-9_]+):", line))
            mb = re.search(r'return\s+"\[(Starter|Exotic|Challenge)\]"', line)
            if mb:
                for c in cur_cases:
                    class_badges[c] = mb.group(1)
                cur_cases = []

    race_blurbs = parse_help_blurbs(os.path.join(repo_root, "lib", "help", "Races.txt"))
    mon_race_blurbs = parse_help_blurbs(os.path.join(repo_root, "lib", "help", "MonsterRaces.txt"))
    class_blurbs = parse_help_blurbs(os.path.join(repo_root, "lib", "help", "Classes.txt"))

    def nice_name(sym, prefix):
        raw = sym[len(prefix):]
        if raw.startswith("MON_"):
            raw = raw[4:]
        words = raw.lower().split("_")
        # Keep hyphenated forms for well-known names
        joined = " ".join(w.capitalize() for w in words)
        hyphens = {
            "Half Troll": "Half-Troll", "Half Giant": "Half-Giant", "Half Titan": "Half-Titan",
            "High Elf": "High-Elf", "Dark Elf": "Dark-Elf", "Wood Elf": "Wood-Elf",
            "Half Orc": "Half-Orc", "Mind Flayer": "Mindflayer", "Shadow Fairy": "Shadow-Fairy",
            "Warrior Mage": "Warrior-Mage", "Chaos Warrior": "Chaos-Warrior", "High Mage": "High-Mage",
            "Magic Eater": "Magic-Eater", "Red Mage": "Red-Mage", "Blue Mage": "Blue-Mage",
            "Mirror Master": "Mirror-Master", "Time Lord": "Time-Lord", "Blood Knight": "Blood-Knight",
            "Wild Talent": "Wild-Talent", "Rune Knight": "Rune-Knight", "Blood Mage": "Blood-Mage",
            "Rage Mage": "Rage-Mage", "Gray Mage": "Gray-Mage", "Yellow Mage": "Yellow-Mage",
            "Ninja Lawyer": "Ninja-Lawyer", "Forcetrainer": "Force-Trainer",
            "Sword": "Death-Sword", "Armor": "Filthy Rag",
        }
        return hyphens.get(joined, joined)

    def lookup_blurb(name, d1, d2=None):
        candidates = [
            name.lower(),
            name.lower().replace("-", ""),
            name.lower().replace("-", " "),
            name.lower().replace(" ", ""),
            name.lower().replace(" ", "-"),
        ]
        for c in candidates:
            if c in d1:
                return d1[c]
            if d2 and c in d2:
                return d2[c]
        return ""

    # Races from defines.h
    races = []
    pat_r = re.compile(r"^#define\s+(RACE_[A-Z0-9_]+)\s+(\d+)\b")
    with open(defines_h, "r", encoding="latin-1") as f:
        for line in f:
            m = pat_r.match(line.strip())
            if not m:
                continue
            sym, rid = m.group(1), int(m.group(2))
            if sym.startswith("RACE_IS_") or sym.startswith("RACE_NO_") or sym in ("RACE_DEMI_TALENT", "RACE_NIGHT_START", "RACE_EATS_DEVICES"):
                continue
            is_mon = sym.startswith("RACE_MON_")
            name = nice_name(sym, "RACE_")
            badge = "Monster" if is_mon else race_badges.get(sym, "")
            desc = lookup_blurb(name, mon_race_blurbs if is_mon else race_blurbs, race_blurbs)
            if not desc:
                desc = f"Playable {'monster body' if is_mon else 'standard'} race in CrawlBand."
            races.append({
                "id": rid,
                "name": name,
                "group": "Monster" if is_mon else "Standard",
                "badge": badge,
                "desc": desc,
                "sprite": tile_maps["P"][rid],
            })
    races.sort(key=lambda x: x["id"])

    # Active classes from classes.c + IDs from defines.h
    class_ids = {}
    pat_c = re.compile(r"^#define\s+(CLASS_[A-Z0-9_]+)\s+(\d+)\b")
    with open(defines_h, "r", encoding="latin-1") as f:
        for line in f:
            m = pat_c.match(line.strip())
            if m:
                class_ids[m.group(1)] = int(m.group(2))

    classes_src = open(classes_c, "r", encoding="latin-1").read()
    active_syms = sorted(set(re.findall(r"case\s+(CLASS_[A-Z0-9_]+):", classes_src)))
    classes = []
    for sym in active_syms:
        if sym not in class_ids:
            continue
        cid = class_ids[sym]
        name = nice_name(sym, "CLASS_")
        if sym == "CLASS_MONSTER":
            desc = "Dedicated class automatically assigned to all 27 playable Monster Races, unlocking innate racial evolutions, breaths, and unique body-topology powers."
            badge = "Monster"
        else:
            desc = lookup_blurb(name, class_blurbs)
            if not desc:
                desc = "Playable character class in CrawlBand."
            badge = class_badges.get(sym, "")
        cls_key = CLASS_SPRITE_KEYS.get(name, "item/weapon_long_sword1")
        classes.append({
            "id": cid,
            "name": name,
            "badge": badge,
            "desc": desc,
            "sprite": sprite_by_key(tile_maps, cls_key),
        })
    # Also include Monster meta-class if needed? No, 52 playable classes? Let's check exact count!
    classes.sort(key=lambda x: x["name"])
    return races, classes


def write_json(path, obj):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=True, separators=(",", ":"))
    return os.path.getsize(path)


def main():
    ap = argparse.ArgumentParser(description="Build CrawlBand crawlband.org Compendium JSON data.")
    ap.add_argument("--repo-root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args()

    repo_root = os.path.abspath(args.repo_root)
    edit_dir = os.path.join(repo_root, "lib", "edit")
    data_dir = os.path.join(repo_root, "site", "data")
    tiles_src_dir = os.path.join(repo_root, "lib", "xtra", "dcss32")
    tiles_dst_dir = os.path.join(repo_root, "site", "assets", "tiles")
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(tiles_dst_dir, exist_ok=True)

    # Keep site/assets/tiles/ 100% synced with lib/xtra/dcss32/ (Atlases 0..5 + LICENSE-CC0.txt)
    for fn in ("atlas_dngn.png", "atlas_mon.png", "atlas_item.png", "atlas_player.png", "atlas_misc.png", "atlas_custom.png", "LICENSE-CC0.txt"):
        sp = os.path.join(tiles_src_dir, fn)
        if os.path.isfile(sp):
            shutil.copyfile(sp, os.path.join(tiles_dst_dir, fn))

    version = load_version(os.path.join(repo_root, "src", "defines.h"))
    tile_maps = load_tile_maps(repo_root)

    k_records = parse_k_info(os.path.join(edit_dir, "k_info.txt"))
    k_by_ts = {(k["tval"], k["sval"]): k for k in k_records if k["tval"] is not None}

    weapons = []
    armor = []
    items = []

    for k in k_records:
        if k["tval"] is None:
            continue
        tval, sval = k["tval"], k["sval"]
        name = clean_item_name(k["raw_name"])
        desc = " ".join(k["desc"]).strip()
        sprite = tile_maps["K"][(tval, sval)]
        weight_lb = round(k["weight"] / 10.0, 1)

        if tval in TVAL_WEAPON_CAT:
            weapons.append({
                "id": k["id"],
                "name": name,
                "category": TVAL_WEAPON_CAT[tval],
                "tval": tval,
                "sval": sval,
                "damage": k["damage"],
                "weight": weight_lb,
                "depth": k["depth"],
                "cost": k["cost"],
                "flags": k["flags"],
                "desc": desc,
                "spoiler": False,
                "sprite": sprite,
            })
        elif tval in TVAL_ARMOR_SLOT:
            armor.append({
                "id": k["id"],
                "name": name,
                "slot": TVAL_ARMOR_SLOT[tval],
                "tval": tval,
                "sval": sval,
                "ac": k["ac"],
                "weight": weight_lb,
                "depth": k["depth"],
                "cost": k["cost"],
                "flags": k["flags"],
                "desc": desc,
                "spoiler": False,
                "sprite": sprite,
            })
        else:
            cat = TVAL_ITEM_CAT.get(tval)
            if cat is None and 90 <= tval <= 115:
                cat = "Spellbooks"
            if cat is None:
                continue
            # Omit retired pure-calorie filler foods that have no allocation line
            if tval == 80 and not k["alloc"] and sval >= 25:
                continue
            note = ""
            if tval == 70 and "warding" in name.lower():
                note = "CrawlBand: Replaced old Inventory Protection scroll; grants temporary elemental & status ward."
            elif tval == 70 and "enchant weapon" in name.lower():
                note = "CrawlBand: Enchants both To-Hit and To-Dam together."
            elif tval == 70 and "remove curse" in name.lower():
                note = "CrawlBand: Uncurses worn gear, or grants a +1 blessing polish when nothing is cursed."
            elif tval == 80:
                note = "CrawlBand: Generic hunger clocks are removed -- mushrooms and waybread act as tactical consumables."
            elif tval in (55, 65, 66):
                note = "CrawlBand: Unified Evoke (' or x) casts any wand, staff, or rod with pruned duplicate loot."
            entry = {
                "id": k["id"],
                "name": name,
                "category": cat,
                "tval": tval,
                "sval": sval,
                "depth": k["depth"],
                "cost": k["cost"],
                "flags": k["flags"],
                "desc": desc,
                "spoiler": False,
                "sprite": sprite,
            }
            if note:
                entry["crawlband_note"] = note
            items.append(entry)

    # Artifacts + Multi-Piece Artifact Sets
    sets_raw = parse_crawlband_sets(os.path.join(repo_root, "src", "crawlband_sets.c"))
    art_to_set = {}
    for s in sets_raw:
        for aid in s["piece_ids"]:
            art_to_set[aid] = s

    a_records = parse_a_info(os.path.join(edit_dir, "a_info.txt"))
    a_by_id = {}
    artifacts_list = []
    default_item_sprite = next(iter(tile_maps["K"].values()))

    for a in a_records:
        if a["id"] <= 0:
            continue
        tval, sval = a["tval"], a["sval"]
        base_k = k_by_ts.get((tval, sval))
        if "FULL_NAME" in a["flags"] or not base_k:
            full_name = clean_item_name(a["name"])
        else:
            bname = clean_item_name(base_k["raw_name"])
            aname = clean_item_name(a["name"])
            full_name = f"{bname} {aname}".strip()
        a_by_id[a["id"]] = full_name

        slot = TVAL_SLOT_LABEL.get(tval, "Relic")
        sprite = tile_maps["A"].get(a["id"]) or tile_maps["K"].get((tval, sval), default_item_sprite)
        s_info = art_to_set.get(a["id"])
        if s_info is not None:
            tier = "set"
        elif a["depth"] <= 25:
            tier = "early"
        elif a["depth"] <= 55:
            tier = "mid"
        elif a["depth"] <= 80:
            tier = "deep"
        else:
            tier = "endgame"

        artifacts_list.append({
            "id": a["id"],
            "name": full_name,
            "slot": slot,
            "tval": tval,
            "sval": sval,
            "depth": a["depth"],
            "rarity": a["rarity"],
            "ac": a["ac"],
            "damage": a["damage"],
            "to_h": a["to_h"],
            "to_d": a["to_d"],
            "to_a": a["to_a"],
            "weight": round(a["weight"] / 10.0, 1),
            "flags": a["flags"],
            "desc": " ".join(a["desc"]).strip(),
            "tier": tier,
            "set_id": s_info["set_id"] if s_info else None,
            "set_name": s_info["name"] if s_info else None,
            "spoiler": True,
            "sprite": sprite,
        })

    art_item_by_id = {x["id"]: x for x in artifacts_list}
    sets_out = []
    for s in sets_raw:
        pieces_out = []
        for pid in s["piece_ids"]:
            pi = art_item_by_id[pid]
            pieces_out.append({
                "id": pid,
                "name": pi["name"],
                "slot": pi["slot"],
                "sprite": pi["sprite"],
            })
        sets_out.append({
            "set_id": s["set_id"],
            "name": s["name"],
            "pieces": pieces_out,
            "bonuses": s["bonuses"],
        })
    artifacts_payload = {"sets": sets_out, "items": artifacts_list}

    # Egos
    e_records = parse_e_info(os.path.join(edit_dir, "e_info.txt"))
    egos = []
    for e in e_records:
        if e["id"] <= 0:
            continue
        is_new = 270 <= e["id"] <= 278
        is_spoiler = (not is_new) and (e["rating"] >= 25 or e["rarity"] >= 25)
        egos.append({
            "id": e["id"],
            "name": clean_item_name(e["name"]),
            "slots": e["slots"],
            "rating": e["rating"],
            "crawlband_new": is_new,
            "flags": e["flags"],
            "desc": " ".join(e["desc"]).strip(),
            "spoiler": is_spoiler,
            "sprite": map_ego_sprite(e, tile_maps),
        })

    # Monsters
    r_records = parse_r_info(os.path.join(edit_dir, "r_info.txt"))
    r_by_id = {}
    monsters = []
    uniques_count = 0
    for m in r_records:
        if m["id"] <= 0:
            continue
        r_by_id[m["id"]] = m["name"]
        lvl = m["level"]
        if lvl <= 20:
            band = "early"
        elif lvl <= 50:
            band = "mid"
        elif lvl <= 80:
            band = "deep"
        else:
            band = "endgame"
        is_uniq = "UNIQUE" in m["flags"]
        if is_uniq:
            uniques_count += 1
        monsters.append({
            "id": m["id"],
            "name": m["name"],
            "char": m["char"],
            "level": lvl,
            "depth_band": band,
            "family": classify_monster_family(m),
            "unique": is_uniq,
            "crawlband_new": m["id"] >= 1395,
            "hp": m["hp"],
            "ac": m["ac"],
            "speed": m["speed"],
            "xp": m["xp"],
            "traits": extract_monster_traits(m),
            "blows": m["blows"],
            "spells": m["spells"],
            "flags": m["flags"],
            "desc": " ".join(m["desc"]).strip(),
            "spoiler": is_uniq or lvl >= 51,
            "sprite": tile_maps["R"][m["id"]],
        })

    # Dungeons
    d_records = parse_d_info(os.path.join(edit_dir, "d_info.txt"))
    dungeons = []
    for d in d_records:
        if d["id"] <= 0:
            continue
        g_name = None
        a_name = None
        for fl in d["flags"]:
            mg = re.match(r"^FINAL_GUARDIAN_(\d+)$", fl)
            if mg:
                g_name = r_by_id.get(int(mg.group(1)))
            ma = re.match(r"^FINAL_ARTIFACT_(\d+)$", fl)
            if ma:
                a_name = a_by_id.get(int(ma.group(1)))
        fl_sp, wl_sp = tile_maps["B"][d["id"]]
        dungeons.append({
            "id": d["id"],
            "name": d["name"],
            "min_depth": d["min_depth"],
            "max_depth": d["max_depth"],
            "hint": d["hint"],
            "reward": d["reward"],
            "guardian_name": g_name,
            "artifact_name": a_name,
            "spoiler": d["max_depth"] >= 70,
            "floor_sprite": fl_sp,
            "wall_sprite": wl_sp,
        })

    # Builds (Races & Classes)
    races, classes = parse_builds(repo_root, tile_maps)
    builds_payload = {"races": races, "classes": classes}

    # Sprints & Micro-Games (lib/edit/sprints/)
    sprints = []
    sprints_dir = os.path.join(edit_dir, "sprints")
    sprints_index = os.path.join(sprints_dir, "index.txt")
    if os.path.isfile(sprints_index):
        with open(sprints_index, "r", encoding="ascii") as sf:
            slugs = [l.strip() for l in sf if l.strip() and not l.strip().startswith("#")]
        for sl in slugs:
            sp_path = os.path.join(sprints_dir, sl + ".txt")
            if not os.path.isfile(sp_path):
                continue
            hdr = {}
            desc_lines = []
            with open(sp_path, "r", encoding="ascii") as spf:
                for raw in spf:
                    l = raw.strip()
                    if not l or l.startswith("#") or not l.startswith("S:"):
                        continue
                    parts = l.split(":")
                    k = parts[1] if len(parts) > 1 else ""
                    v = ":".join(parts[2:]) if len(parts) > 2 else ""
                    if k == "DESC":
                        desc_lines.append(v)
                    elif k not in ("STARTER_ITEM", "STAGE_ITEM", "WAVE", "FLOOR", "STAGE", "WING_GUARDIAN"):
                        hdr[k] = v
            wc = hdr.get("WIN_CONDITION", "")
            win_summary = wc
            if wc.startswith("KILL_BOSS:"):
                bid = int(wc.split(":", 1)[1])
                bname = r_by_id.get(bid, f"Boss #{bid}")
                win_summary = f"Slay {bname}"
            elif wc.startswith("CLEAR_WAVES:"):
                n = wc.split(":", 1)[1]
                win_summary = f"Clear all {n} waves"
            elif wc.startswith("CLEAR_STAGES:"):
                n = wc.split(":", 1)[1]
                win_summary = f"Clear all {n} stages"
            skey = SPRINT_SPRITE_KEYS.get(sl, "item/misc_zigfig")
            sprints.append({
                "slug": sl,
                "name": hdr.get("NAME", sl),
                "category": hdr.get("CATEGORY", "Sprint"),
                "tagline": hdr.get("TAGLINE", ""),
                "duration": hdr.get("DURATION", "15-25 min"),
                "difficulty": hdr.get("DIFFICULTY", "Standard"),
                "mode": hdr.get("MODE", "MAP"),
                "xp_mult": int(hdr.get("XP_MULT", "500")),
                "gold_mult": int(hdr.get("GOLD_MULT", "300")),
                "start_level": int(hdr.get("START_LEVEL", "1")),
                "race_filter": hdr.get("RACE_FILTER", "ALL"),
                "win_summary": win_summary,
                "desc": desc_lines,
                "play_url": f"play.html?sprint={sl}",
                "sprite": sprite_by_key(tile_maps, skey),
            })

    # Summary
    std_races = sum(1 for r in races if r["group"] == "Standard")
    mon_races = sum(1 for r in races if r["group"] == "Monster")
    summary = {
        "version": version,
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "atlases": ATLAS_PATHS,
        "counts": {
            "weapons": len(weapons),
            "armor": len(armor),
            "items": len(items),
            "artifacts": len(artifacts_list),
            "artifact_sets": len(sets_out),
            "egos": len(egos),
            "monsters": len(monsters),
            "uniques": uniques_count,
            "dungeons": len(dungeons),
            "races": len(races),
            "standard_races": std_races,
            "monster_races": mon_races,
            "classes": len(classes),
            "sprints": len(sprints),
            "tiles": tile_maps["index_count"],
        },
    }

    outputs = [
        ("weapons.json", weapons),
        ("armor.json", armor),
        ("items.json", items),
        ("artifacts.json", artifacts_payload),
        ("egos.json", egos),
        ("monsters.json", monsters),
        ("dungeons.json", dungeons),
        ("builds.json", builds_payload),
        ("sprints.json", sprints),
        ("summary.json", summary),
    ]
    total_bytes = 0
    for fname, payload in outputs:
        sz = write_json(os.path.join(data_dir, fname), payload)
        total_bytes += sz
        print(f"[catalog] site/data/{fname:16s} {sz/1024:7.1f} KiB")
    print(f"[catalog] Total JSON size: {total_bytes/1024:.1f} KiB")
    print(f"[catalog] Summary counts: {json.dumps(summary['counts'])}")


if __name__ == "__main__":
    main()
