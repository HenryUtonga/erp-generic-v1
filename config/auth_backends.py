from django_auth_ldap.backend import LDAPBackend


class NormalizedLDAPBackend(LDAPBackend):
    """
    Forces short usernames: 'hutonga@meramalawi.mw' -> 'hutonga'
    This ensures Django Admin always resolves to the same Django user record.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if isinstance(username, str) and "@" in username:
            username = username.split("@", 1)[0]
        return super().authenticate(request, username=username, password=password, **kwargs)
