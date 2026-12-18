"""Load the model settings and the prices used in the study."""

import json
from functools import cache
from pathlib import Path

from mase.openrouter import OpenRouterProfile
from mase.provider_types import OpenRouterPrice, OpenRouterTarget


@cache
def profiles() -> dict[str, OpenRouterProfile]:
    data = json.loads(Path(__file__).with_name("models.json").read_bytes())
    return {
        name: OpenRouterProfile(
            OpenRouterTarget.model_validate_json(json.dumps(record["target"])),
            OpenRouterPrice.model_validate_json(json.dumps(record["price"])),
        )
        for name, record in data.items()
    }
