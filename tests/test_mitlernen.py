"""Mitlernen beim Hören (RAD-165): was die App beim Hören als Strom schickt, wertet der Filter danach aus wie einen Mitschnitt
des Lernlaufs. Ein Spot, der bei zwei gehörten Sendern lief, wird ein Vorschlag; kurzes Hören und ausgeschaltetes Mitlernen
lernen nichts; der Ton bleibt nie liegen."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx
import numpy as np

from conftest import RADIOHUB, kellerwolke, klang
from propagandafilter.main import app_bauen
from test_strom import kodieren, strom

SPOT = klang(20, 42)


async def hoeren(c: httpx.AsyncClient, quelle: str, ton: np.ndarray) -> None:
    """Einen Sender hören wie RadioHub: den Strom schicken, dann beenden; warten, bis die Auswertung fertig ist."""
    stand = await strom(c, kodieren(ton), quelle=quelle, ab=0.0)
    await c.delete(f"/api/v1/stroeme/{stand['id']}")
    for _ in range(600):
        if (await c.get("/api/v1/lernlauf")).json()["mitgehoert"] == 0:
            return
        await asyncio.sleep(0.1)
    raise AssertionError("Auswertung beim Hören endet nicht")


def app(tmp_path: Path):
    return app_bauen(tmp_path / "daten", kellerwolke=kellerwolke())


async def test_spot_bei_zwei_gehoerten_sendern_wird_vorschlag(tmp_path: Path):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app(tmp_path)), base_url="http://filter", headers=RADIOHUB) as c:
        assert (await c.get("/api/v1/lernlauf")).json()["beim_hoeren"] is True
        await hoeren(c, "a", np.concatenate([klang(60, 1), SPOT, klang(60, 2)]))
        assert (await c.get("/api/v1/signaturen")).json()["signaturen"] == [], "einmal gehört ist noch keine Wiederholung"
        await hoeren(c, "b", np.concatenate([klang(45, 3), SPOT, klang(75, 4)]))
        (sig,) = (await c.get("/api/v1/signaturen")).json()["signaturen"]
        assert (sig["herkunft"], sig["urteil"]) == ("lernlauf", "offen") and abs(sig["dauer_s"] - 20) < 1.5
        assert {q["quelle"] for q in sig["quellen"]} == {"a", "b"}
        assert (await c.get("/api/v1/lernlauf")).json()["laeufe"] == [], "Hören ist kein Lauf"
        assert list((tmp_path / "daten" / "lernlauf" / "arbeit").iterdir()) == [], "der Ton bleibt nicht"


async def test_kurzes_hoeren_und_ausgeschaltet_lernt_nichts(tmp_path: Path):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app(tmp_path)), base_url="http://filter", headers=RADIOHUB) as c:
        await hoeren(c, "kurz", np.concatenate([klang(30, 1), SPOT, klang(30, 2)]))              # 80 s: zu kurz
        assert (await c.put("/api/v1/lernlauf", json={"beim_hoeren": False})).json()["beim_hoeren"] is False
        await hoeren(c, "a", np.concatenate([klang(60, 1), SPOT, klang(60, 2)]))
        await hoeren(c, "b", np.concatenate([klang(45, 3), SPOT, klang(75, 4)]))
        assert (await c.get("/api/v1/signaturen")).json()["signaturen"] == []
        assert list((tmp_path / "daten" / "lernlauf" / "arbeit").iterdir()) == [], "der Ton bleibt nicht"
