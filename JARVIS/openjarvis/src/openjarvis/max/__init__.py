"""MAX — AI Kingdom Autonomous AI Developer (built on OpenJarvis).

Single-agent architecture with 10 internal capability engines:
1. Reasoning Engine
2. Planning Engine
3. Coding Engine
4. Research Engine
5. Testing Engine
6. Debugging Engine
7. Memory Engine
8. Task Management Engine
9. Security Engine
10. Reporting Engine
"""

from __future__ import annotations

from openjarvis.max.agent import MaxAgent
from openjarvis.max.config import MaxConfig, load_max_config

__all__ = ["MaxAgent", "MaxConfig", "load_max_config"]
