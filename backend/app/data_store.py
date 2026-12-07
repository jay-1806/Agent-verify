"""Loads the fictional Acme Corp records (vendors, orders, handbook) from `data/world`."""

import json
from dataclasses import dataclass
from pathlib import Path

from .config import Settings, get_settings


@dataclass(frozen=True)
class WorldData:
    vendors: dict[str, dict]
    orders: dict[str, dict]
    handbook: dict[str, dict]  # section id -> {title, text, facts}
    invoices: dict[str, dict]
    users: dict[str, dict]
    resources: dict[str, dict]
    tickets: dict[str, dict]
    datasets: dict[str, dict]

    @classmethod
    def load(cls, settings: Settings | None = None) -> "WorldData":
        settings = settings or get_settings()
        world = Path(settings.data_dir) / "world"
        vendors = json.loads((world / "vendors.json").read_text())
        orders = json.loads((world / "orders.json").read_text())
        handbook = json.loads((world / "handbook.json").read_text())
        def table(name: str) -> dict[str, dict]:
            return {row["id"]: row for row in json.loads((world / f"{name}.json").read_text())}

        return cls(
            vendors={v["id"]: v for v in vendors},
            orders={o["id"]: o for o in orders},
            handbook=handbook["sections"],
            invoices=table("invoices"),
            users=table("users"),
            resources=table("resources"),
            tickets=table("tickets"),
            datasets=table("datasets"),
        )
