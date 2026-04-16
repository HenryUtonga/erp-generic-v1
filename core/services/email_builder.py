from __future__ import annotations


def build_workflow_email(
    *,
    workflow_type: str,
    reference: str,
    action_label: str,
    recipient_name: str | None = None,
    subject_text: str = "",
    status_text: str = "",
    required_action: str = "",
    link: str = "",
    extra_lines: list[str] | None = None,
    approved: bool = False,
) -> tuple[str, str]:
    """
    Returns (subject, body) in a consistent MERA MIS workflow email format.
    """

    workflow_type = (workflow_type or "").strip()
    reference = (reference or "").strip()
    action_label = (action_label or "").strip()
    recipient_name = (recipient_name or "User").strip()
    subject_text = (subject_text or "").strip()
    status_text = (status_text or "").strip()
    required_action = (required_action or "").strip()
    link = (link or "").strip()
    extra_lines = extra_lines or []

    if approved:
        subject = f"[MERA MIS] {workflow_type} Approved: {reference}"
    else:
        subject = f"[MERA MIS] Action Required: {workflow_type} – {reference}"

    lines: list[str] = [
        f"Dear {recipient_name},",
        "",
    ]

    if approved:
        lines.append(f"A {workflow_type.lower()} has been approved.")
    else:
        lines.append(f"A {workflow_type.lower()} requires your attention.")

    lines.extend(
        [
            "",
            f"Reference: {reference}",
        ]
    )

    if subject_text:
        lines.append(f"Subject/Purpose: {subject_text}")

    if status_text:
        lines.append(f"Status: {status_text}")

    if action_label:
        lines.append(f"Event: {action_label}")

    if required_action:
        lines.append(f"Required Action: {required_action}")

    for item in extra_lines:
        item = (item or "").strip()
        if item:
            lines.append(item)

    if link:
        lines.extend(
            [
                "",
                "Open the item using the link below:",
                link,
            ]
        )

    lines.extend(
        [
            "",
            "Regards,",
            "MERA MIS System",
        ]
    )

    body = "\n".join(lines)
    return subject, body
