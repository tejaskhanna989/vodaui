from __future__ import annotations

class PowerService:
    """Power actions are modeled; actual hardware power control requires target integration."""

    def __init__(self):
        self.last_action: str | None = None
        self.screen_on = True

    def menu_actions(self) -> list[dict[str, str]]:
        return [
            {"id": "sleep", "label": "Sleep"},
            {"id": "restart", "label": "Restart"},
            {"id": "power_off", "label": "Power Off"},
            {"id": "cancel", "label": "Cancel"},
        ]

    def perform(self, action: str) -> dict[str, str]:
        if action not in {"sleep", "restart", "power_off", "cancel"}:
            raise ValueError(f"Unknown power action: {action}")
        self.last_action = action
        if action == "sleep":
            self.screen_on = False
            return {"status": "ok", "action": action, "message": "Screen sleep requested."}
        if action == "cancel":
            return {"status": "ok", "action": action, "message": "Power menu closed."}
        # restart/poweroff are staged requests in simulation/without target init hookup
        return {"status": "requested", "action": action, "message": f"{action.replace('_', ' ').title()} requested (target service integration required)."}

    def wake(self) -> None:
        self.screen_on = True
        self.last_action = "wake"

    def toggle_screen(self) -> None:
        self.screen_on = not self.screen_on
        self.last_action = "wake" if self.screen_on else "sleep"
