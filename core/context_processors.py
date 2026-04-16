def audit_context(request):
    user = getattr(request, "user", None)

    is_auditor = bool(
        user is not None
        and user.is_authenticated
        and user.groups.filter(name="AUDITORS").exists()
    )

    return {
        "is_auditor": is_auditor,
        "audit_mode": bool(request.session.get("audit_mode", False)),
    }
