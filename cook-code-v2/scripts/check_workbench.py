"""Check the local workbench using persisted recipes; no physical device commands are sent."""
import json
import re

import httpx


def main() -> None:
    with httpx.Client(base_url="http://127.0.0.1:8003", timeout=30) as client:
        def get(path):
            response = client.get(path)
            response.raise_for_status()
            return response.json()

        health = get("/api/health")
        recipes = get("/api/recipes")
        assert recipes, "No persisted recipe is available; import a recipe before this check"
        recipe_id = recipes[0]["recipe_id"]
        process = get(f"/api/recipes/{recipe_id}/process")
        devices = get("/api/devices")
        graph = get(f"/api/recipes/{recipe_id}/graph")
        response = client.post("/api/agent/jobs", json={"message": f"{recipe_id} BTBU 执行工艺"})
        response.raise_for_status()
        job_id = response.json()["job_id"]
        events = client.get(f"/api/jobs/{job_id}/events")
        events.raise_for_status()
        assert "event: complete" in events.text, events.text
        job = get(f"/api/jobs/{job_id}")
        result = job["result"]["result"]
        asset = get(result["url"])
        repeat = client.post(f"/api/recipes/{recipe_id}/execution", json={"device_id": "btbu_robot"})
        repeat.raise_for_status()
        assert repeat.json()["status"] == "HIT"
        page = client.get("/")
        page.raise_for_status()
        for path in re.findall(r'(?:src|href)="(/assets/[^\"]+)"', page.text):
            client.get(path).raise_for_status()
        with httpx.Client(base_url="http://127.0.0.1:5173", timeout=10) as frontend:
            frontend.get("/").raise_for_status()
            proxy = frontend.get("/api/health")
            proxy.raise_for_status()
            assert proxy.json()["version"] == health["version"]
        print(json.dumps({"version": health["version"], "recipe_id": recipe_id,
                          "agent_mode": job["result"]["mode"], "process_schema": process["schema_version"],
                          "devices": list(devices["devices"]), "execution": result["status"],
                          "repeat": repeat.json()["status"], "asset_id": asset["asset_id"],
                          "requires_review": result["requires_review"], "dispatched": result["dispatched"],
                          "graph_nodes": len(graph.get("nodes", graph.get("projection", {}).get("nodes", []))),
                          "sse_complete": True, "frontend_proxy": "ok", "built_assets": "ok"}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
