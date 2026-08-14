from __future__ import annotations

from collections.abc import Callable

import pytest

from deepwork.models import ResearchLevel, RiskLevel, TaskProfile


@pytest.fixture
def profile_factory() -> Callable[..., TaskProfile]:
    def make_profile(
        *,
        task_id: str = "task-test",
        level: ResearchLevel = ResearchLevel.FEATURE,
        external: bool = False,
    ) -> TaskProfile:
        return TaskProfile(
            task_id=task_id,
            summary="Test task",
            intent="Implement a test feature",
            research_level=level,
            reason_codes=("test",),
            risk={"security": RiskLevel.LOW},
            uncertainty="low",
            blast_radius="local",
            temporal_sensitivity="low",
            requires_external_research=external,
            requires_repo_reconnaissance=level >= ResearchLevel.LOCALIZED,
            semantic_review_required=False,
        )

    return make_profile
