"""Per-channel structured run outcome.

Why this exists
---------------
A multi-channel run is *not* one report -- it is N independent reports, one per
YouTube channel. Historically every channel wrote its own Markdown block into
``GITHUB_STEP_SUMMARY`` in the order it finished, so the Job Summary was a
stack of near-identical tables with no index and no single "did anything fail"
signal at the top.

``ChannelOutcome`` captures one channel's result so the CLI can:

* print a compact, mobile-readable **roll-up table** at the very top,
* keep per-channel detail below it,
* decide the process exit code from one place (any channel failed => non-zero),
* tolerate a channel that crashed before it produced a ``RunReport``.
"""

from __future__ import annotations

from dataclasses import dataclass

from yt_pipeline.models import RunReport


@dataclass
class ChannelOutcome:
    """One channel's result for the current invocation."""

    channel_id: str
    name: str
    report: RunReport | None = None
    error: str = ""

    @property
    def crashed(self) -> bool:
        """True when the channel raised before returning any report."""
        return self.report is None

    @property
    def ok(self) -> bool:
        """True when the channel ran and had no failed items."""
        return self.report is not None and self.report.failed_count == 0

    @property
    def uploaded(self) -> int:
        return self.report.uploaded_count if self.report else 0

    @property
    def queued(self) -> int:
        return self.report.queued_count if self.report else 0

    @property
    def rejected(self) -> int:
        if not self.report:
            return 0
        return self.report.rejected_quality_count + self.report.rejected_duplicate_count

    @property
    def failed(self) -> int:
        # A crash counts as a failure even though there is no report to ask.
        if self.report is None:
            return 1
        return self.report.failed_count

    @property
    def discovered(self) -> int:
        return self.report.discovered_count if self.report else 0

    def status_label(self) -> str:
        """Short, phone-friendly status used in the roll-up table."""
        if self.crashed:
            return "CRASHED"
        if not self.ok:
            return "FAILED"
        if self.uploaded:
            return "UPLOADED"
        return "OK"

    def upload_links(self) -> list[tuple[str, str, str]]:
        """``(filename, video_id, scheduled_label)`` for everything uploaded this run."""
        if not self.report:
            return []
        return [
            (rec.filename, rec.youtube_video_id, rec.scheduled_label)
            for rec in self.report.records
            if rec.youtube_video_id
        ]


def render_multi_channel_rollup(outcomes: list[ChannelOutcome]) -> str:
    """Render the at-a-glance table that goes at the *top* of the Job Summary."""
    total_uploaded = sum(o.uploaded for o in outcomes)
    total_queued = sum(o.queued for o in outcomes)
    total_failed = sum(o.failed for o in outcomes)
    bad = [o for o in outcomes if not o.ok]

    lines = [
        "## Multi-Channel Run Summary",
        "",
        f"**{len(outcomes)} channel(s)** · {total_uploaded} uploaded · "
        f"{total_queued} queued · {total_failed} failed",
        "",
        "| Channel | Status | Discovered | Uploaded | Queued | Rejected | Failed |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for o in outcomes:
        label = o.name if o.name and o.name != o.channel_id else o.channel_id
        emoji = {"UPLOADED": "🎬", "OK": "✅", "FAILED": "⚠️", "CRASHED": "💥"}[
            o.status_label()
        ]
        lines.append(
            f"| `{o.channel_id}` ({label}) | {emoji} `{o.status_label()}` | "
            f"{o.discovered} | {o.uploaded} | {o.queued} | {o.rejected} | {o.failed} |"
        )

    if total_uploaded:
        lines.extend(["", "### Uploaded this run", ""])
        for o in outcomes:
            for filename, video_id, scheduled in o.upload_links():
                when = f" — {scheduled}" if scheduled else ""
                lines.append(
                    f"- `{o.channel_id}` · https://youtu.be/{video_id} "
                    f"(`{filename}`){when}"
                )

    if bad:
        lines.extend(["", "### Channels needing attention", ""])
        for o in bad:
            reason = o.error or (
                o.report.errors[0] if o.report and o.report.errors else "see channel detail below"
            )
            lines.append(f"- **`{o.channel_id}`** — {reason}")

    return "\n".join(lines) + "\n"
