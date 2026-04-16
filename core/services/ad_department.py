from django.conf import settings
import ldap


def ldap_user_attributes(username):
    username = (username or "").split("@", 1)[0].strip()
    if not username:
        return {}

    conn = ldap.initialize(settings.AUTH_LDAP_SERVER_URI)
    conn.set_option(ldap.OPT_REFERRALS, 0)
    conn.simple_bind_s(settings.AUTH_LDAP_BIND_DN, settings.AUTH_LDAP_BIND_PASSWORD)

    results = conn.search_s(
        "DC=meramalawi,DC=mw",
        ldap.SCOPE_SUBTREE,
        f"(sAMAccountName={username})",
        [
            "department",
            "title",
            "physicalDeliveryOfficeName",
            "distinguishedName",
            "memberOf",
            "manager",
        ],
    )

    for dn, data in results:
        if dn and isinstance(data, dict):
            clean = {}
            for key, values in data.items():
                clean[key] = [
                    v.decode("utf-8", errors="ignore") if isinstance(v, bytes) else str(v)
                    for v in values
                ]
            return clean

    return {}


def map_department_text_to_code(department_text):
    department_text = (department_text or "").upper()

    if "ICT" in department_text or "INFORMATION" in department_text or "COMMUNICATION" in department_text:
        return "ICT"

    if "HUMAN RESOURCE" in department_text or department_text == "HR":
        return "HR"

    if "FINANCE" in department_text or department_text == "FIN":
        return "FIN"

    if "PROCUREMENT" in department_text or department_text == "PROC":
        return "PROC"

    if "LEGAL" in department_text:
        return "LA"

    if "ECONOMIC" in department_text:
        return "ER"

    if "ELECTRICITY" in department_text or "RENEWABLE" in department_text:
        return "ERE"

    if "LIQUID FUELS" in department_text or "GAS" in department_text:
        return "LFG"

    if "CONSUMER" in department_text or "PUBLIC RELATIONS" in department_text:
        return "CAPR"

    if "AUDIT" in department_text:
        return "IA"

    if (
        "MONITORING" in department_text
        or "EVALUATION" in department_text
        or "M&E" in department_text
        or "M AND E" in department_text
        or "M&E OFFICE" in department_text
    ):
        return "M&E"

    if "ADMIN" in department_text or "ADMINISTRATION" in department_text:
        return "ADMIN"

    return "ADMIN"


def get_user_department_code(user):
    username = (getattr(user, "username", "") or "").lower()

    candidates = {
        "department": getattr(user, "department", None),
        "dept": getattr(user, "dept", None),
        "division": getattr(user, "division", None),
        "directorate": getattr(user, "directorate", None),
        "ou": getattr(user, "ou", None),
    }

    ldap_attrs = {}
    try:
        ldap_attrs = ldap_user_attributes(username)
    except Exception:
        pass

    ldap_department = ", ".join(ldap_attrs.get("department", []))
    ldap_title = ", ".join(ldap_attrs.get("title", []))
    ldap_office = ", ".join(ldap_attrs.get("physicalDeliveryOfficeName", []))
    ldap_dn = ", ".join(ldap_attrs.get("distinguishedName", []))
    ldap_memberof = " | ".join(ldap_attrs.get("memberOf", []))

    candidates.update({
        "ldap_department": ldap_department,
        "ldap_title": ldap_title,
        "ldap_office": ldap_office,
        "ldap_dn": ldap_dn,
        "ldap_memberof": ldap_memberof,
    })

    department_text = " ".join(
        str(v).strip().upper()
        for v in candidates.values()
        if v not in [None, ""]
    )

    return map_department_text_to_code(department_text)

def get_user_manager_dn(username):
    username = (username or "").split("@", 1)[0].strip().lower()
    if not username:
        return None

    try:
        ldap_attrs = ldap_user_attributes(username)
    except Exception:
        return None

    manager_values = ldap_attrs.get("manager", [])
    if manager_values:
        return manager_values[0].strip()

    return None


def get_user_manager_username(username):
    manager_dn = get_user_manager_dn(username)
    if not manager_dn:
        return None

    parts = [part.strip() for part in manager_dn.split(",")]
    for part in parts:
        if part.upper().startswith("CN="):
            common_name = part[3:].strip()
            break
    else:
        return None

    from django.contrib.auth import get_user_model

    User = get_user_model()

    exact_match = User.objects.filter(
        first_name__iexact=common_name.split(" ", 1)[0],
        last_name__iexact=common_name.split(" ", 1)[1] if " " in common_name else "",
        is_active=True,
    ).first()
    if exact_match:
        return exact_match.username

    fallback = User.objects.filter(
        is_active=True,
    ).filter(
        first_name__icontains=common_name.split(" ", 1)[0]
    )

    if " " in common_name:
        fallback = fallback.filter(last_name__icontains=common_name.split(" ", 1)[1])

    fallback_user = fallback.order_by("username").first()
    if fallback_user:
        return fallback_user.username

    return None


def get_user_manager(user):
    from django.contrib.auth import get_user_model

    username = (getattr(user, "username", "") or "").strip().lower()
    manager_username = get_user_manager_username(username)
    if not manager_username:
        return None

    User = get_user_model()
    return User.objects.filter(username=manager_username, is_active=True).first()


from django.contrib.auth.models import Group
from django.contrib.auth import get_user_model


def get_memo_ceo_user():
    """
    Returns the single active user in CEO group.
    This is the final approver for memos.
    """

    User = get_user_model()

    try:
        group = Group.objects.get(name="CEO")
    except Group.DoesNotExist:
        return None

    users = User.objects.filter(groups=group, is_active=True)

    if users.count() == 1:
        return users.first()

    return None

