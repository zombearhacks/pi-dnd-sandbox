import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Content:
    cfg: dict
    classes: dict
    races: dict
    monsters: dict
    boss: dict
    items: dict
    quests: dict
    names: dict
    events: list
    lore: dict


def _load(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def load(config_path=None, data_dir=None):
    cfg = _load(config_path or ROOT / "config.toml")
    data = Path(data_dir or ROOT / "data")
    monsters = _load(data / "monsters.toml")
    boss = monsters.pop("boss")
    return Content(
        cfg=cfg,
        classes=_load(data / "classes.toml"),
        races=_load(data / "races.toml"),
        monsters=monsters,
        boss=boss,
        items=_load(data / "items.toml"),
        quests=_load(data / "quests.toml"),
        names=_load(data / "names.toml"),
        events=_load(data / "events.toml")["events"],
        lore=_load(data / "lore.toml"),
    )
