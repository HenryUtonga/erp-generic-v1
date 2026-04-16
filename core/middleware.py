from django.contrib import messages
from django.shortcuts import redirect


class AuditModeReadOnlyMiddleware:
    """
    If a user is in audit mode, allow read-only requests only.
    Blocks write methods across the whole system and sends the user back
    with a friendly message instead of showing a blank error page.
    """

    WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        audit_mode = bool(request.session.get("audit_mode", False))

        if (
            user is not None
            and user.is_authenticated
            and audit_mode
            and request.method in self.WRITE_METHODS
        ):
            messages.error(request, "Audit mode is read-only. This action is not allowed.")
            return redirect(request.META.get("HTTP_REFERER", "/"))

        return self.get_response(request)
