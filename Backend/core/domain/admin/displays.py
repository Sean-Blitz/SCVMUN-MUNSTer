"""Read model for the admin Displays tab.

The tab edits four conference-wide features (broadcasts, checklist labels, per-school
checklist ticks and the timeline) plus the committee list they target. Each used to be read
with its own request, with the per-school ticks fanned out as one request per school. That
made a single tab activation exceed the proxy's rate limit on a real conference.

This module composes the existing domain reads into one snapshot. It deliberately keeps the
writes in their own modules: a write is a user action with its own validation and audit
entry, while this is the one read the tab needs on entry, refresh and after a mutation.
"""

from sqlalchemy.orm import Session

from core.domain.admin import broadcasts as broadcasts_domain
from core.domain.admin import committees as committees_domain
from core.domain.admin import schedule as schedule_domain
from core.domain import login_links as login_links_domain
from schemas.response_models import DisplaysOverviewResponse


def get_displays_overview(db: Session) -> DisplaysOverviewResponse:
    """Everything the Displays tab reads, in one response.

    Each component reuses the domain function behind its existing endpoint, so ordering and
    inclusion rules (expired broadcasts stay visible to the editor; the timeline is earliest
    first) cannot drift between the old reads and this one.
    """
    return DisplaysOverviewResponse(
        broadcasts=broadcasts_domain.list_broadcasts(db).broadcasts,
        loginLinks=login_links_domain.list_login_links(db).links,
        committees=committees_domain.list_committees(db),
        checklist=schedule_domain.get_checklist(db),
        schoolChecklists=schedule_domain.get_all_school_checklists(db),
        timeline=schedule_domain.get_timeline(db),
    )
