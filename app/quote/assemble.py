"""Assemble a QuoteDocument from project metadata + a priced estimate."""

from ..engine.models import Estimate
from .models import ProjectInfo, QuoteDocument


def assemble_quote(project: ProjectInfo, estimate: Estimate) -> QuoteDocument:
    # A quote that priced one scope but is labeled with another's identity is the
    # exact scope-confusion RULES.md §3 warns about. Refuse the mismatch.
    if project.project_id != estimate.project_id:
        raise ValueError(
            f"project_id mismatch: project {project.project_id!r} vs "
            f"estimate {estimate.project_id!r}"
        )
    return QuoteDocument(project=project, estimate=estimate)
